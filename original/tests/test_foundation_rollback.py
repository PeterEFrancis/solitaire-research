"""Foundation rollback rules, policy features, and playable variant records."""

from collections import Counter, deque
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from solitaire import Card, DeckConfig, GameState, Move, MoveKind
from solitaire.parameter_store import load_parameters_for_config, save_parameter_record
from solitaire.player import FEATURE_COUNT, PARAMETER_NAMES, move_features
from solitaire.play_variant import describe_move, native_policy_moves, play_policy
from solitaire.train import build_parser, moves_to_unseen_positions
from solitaire.variants import (
    DEFAULT_ROLLBACK_POLICY_PATH, DEFAULT_VARIANT_POLICY_PATH, ROLLBACK_BASE_VARIANTS,
    VARIANT_CONFIGS, config_record, default_variant_policy_path, load_variant_policy,
    variant_config,
)


def essential_position(rollback=True):
    """Every physical card in a four-rank deck, including foundation prefixes.

    The red Two covers its own Ace and the black Three that could support it.
    Its other black Three is on foundation. Returning that Three to the red
    King frees the Two and starts the winning foundation sequence.
    """
    config = DeckConfig(n=4, k=2, t=4, max_recycles=None,
                        allow_foundation_to_tableau=rollback)
    return GameState(config,
                     ((Card(1, 1), Card(2, 3), Card(1, 2, True)),
                      (Card(1, 4, True),), (Card(0, 4, True),), (Card(2, 4, True),)),
                     (Card(1, 3),), (), (3, 0, 2, 4))


def card_multiset(state):
    result = Counter((card.suit, card.rank)
                     for pile in (*state.tableau, state.stock, state.waste) for card in pile)
    result.update((suit, rank)
                  for suit, top in enumerate(state.foundations) for rank in range(1, top + 1))
    return result


class FoundationRollbackTests(unittest.TestCase):
    def test_new_rule_is_opt_in_and_vegas_stays_without_rollback(self):
        self.assertFalse(DeckConfig().allow_foundation_to_tableau)
        self.assertFalse(variant_config("vegas").allow_foundation_to_tableau)
        self.assertNotIn("vegas_rollback", VARIANT_CONFIGS)
        for name in ROLLBACK_BASE_VARIANTS:
            original, enabled = variant_config(name), variant_config(name + "_rollback")
            self.assertEqual(replace(original, allow_foundation_to_tableau=True), enabled)
            self.assertNotEqual(original.rule_key(), enabled.rule_key())
            self.assertNotIn("allow_foundation_to_tableau", config_record(original))
            self.assertIs(config_record(enabled)["allow_foundation_to_tableau"], True)
        with self.assertRaisesRegex(ValueError, "boolean"):
            DeckConfig(allow_foundation_to_tableau=1)

    def test_only_top_card_can_return_and_all_cards_are_conserved(self):
        initial = essential_position()
        move = Move(MoveKind.FOUNDATION_TO_TABLEAU, source_index=0, dest_index=1)
        self.assertIn(move, initial.legal_moves())
        result = initial.apply_move(move, validate=True)
        self.assertEqual(result.foundations, (2, 0, 2, 4))
        self.assertEqual(result.tableau[1][-1], Card(0, 3, True))
        self.assertEqual(result.stock, initial.stock)
        self.assertEqual(result.waste, initial.waste)
        self.assertEqual(result.recycles_used, initial.recycles_used)
        self.assertEqual(result.steps, initial.steps + 1)
        self.assertEqual(card_multiset(result), card_multiset(initial))
        with self.assertRaises(ValueError):
            initial.apply_move(replace(move, count=2))
        with self.assertRaises(ValueError):
            initial.apply_move(replace(move, source_index=1))  # Empty foundation.
        with self.assertRaises(ValueError):
            initial.apply_move(replace(move, source_index=-1))

    def test_disabled_rule_and_illegal_destination_are_rejected(self):
        move = Move(MoveKind.FOUNDATION_TO_TABLEAU, source_index=0, dest_index=1)
        without = essential_position(False)
        self.assertNotIn(move, without.legal_moves())
        with self.assertRaises(ValueError):
            without.apply_move(move)
        enabled = essential_position()
        for destination in (0, 2, 4):  # Wrong rank/color, wrong color, absent column.
            with self.assertRaises(ValueError):
                enabled.apply_move(replace(move, dest_index=destination))

    def test_new_moves_append_without_changing_legacy_generator_ties(self):
        disabled = essential_position(False)
        enabled = replace(disabled, config=replace(disabled.config, allow_foundation_to_tableau=True))
        existing = tuple(move for move in enabled.legal_moves() if move.kind != MoveKind.FOUNDATION_TO_TABLEAU)
        self.assertEqual(existing, disabled.legal_moves())
        self.assertEqual(enabled.legal_moves()[:len(existing)], existing)

    def test_rollback_is_required_for_an_independently_exhausted_position(self):
        initial = essential_position()
        sequence = [
            Move(MoveKind.FOUNDATION_TO_TABLEAU, 0, 1),
            Move(MoveKind.TABLEAU_TO_TABLEAU, 0, 1),
            Move(MoveKind.TABLEAU_TO_FOUNDATION, 0),
            Move(MoveKind.TABLEAU_TO_FOUNDATION, 0),
            Move(MoveKind.TABLEAU_TO_FOUNDATION, 1),
            Move(MoveKind.DRAW), Move(MoveKind.WASTE_TO_FOUNDATION),
            Move(MoveKind.TABLEAU_TO_FOUNDATION, 1),
            Move(MoveKind.TABLEAU_TO_FOUNDATION, 1),
            Move(MoveKind.TABLEAU_TO_FOUNDATION, 2),
            Move(MoveKind.TABLEAU_TO_FOUNDATION, 3),
        ]
        state = initial
        for move in sequence:
            state = state.apply_move(move, validate=True)
            self.assertEqual(card_multiset(state), card_multiset(initial))
        self.assertTrue(state.is_won())

        # Exhaust every state rather than treating a search timeout as a loss.
        disabled = essential_position(False)
        seen, queue = {disabled.position_key()}, deque((disabled,))
        while queue:
            current = queue.popleft()
            self.assertFalse(current.is_won())
            for move in current.legal_moves():
                following = current.apply_move(move, validate=True)
                key = following.position_key()
                if key not in seen:
                    seen.add(key)
                    queue.append(following)
        self.assertEqual(len(seen), 22)

    def test_features_describe_rollback_as_building_not_stock_or_promotion(self):
        state = essential_position()
        move = Move(MoveKind.FOUNDATION_TO_TABLEAU, 0, 1)
        features = dict(zip(PARAMETER_NAMES, move_features(state, move)))
        self.assertEqual(features["tableau_build"], 1)
        self.assertEqual(features["destination_run"], 1)
        self.assertEqual(features["foundation_move"], -1)
        for name in ("safe_foundation", "foundation_rank", "foundation_lag",
                     "foundation_support_demand", "unsafe_foundation_distance", "stock_action",
                     "recycle", "recycle_pressure", "waste_to_tableau", "waste_play_recycle_pressure",
                     "tableau_to_tableau", "tableau_to_foundation", "source_hidden", "reveal_hidden",
                     "empty_source", "productive_stack_length"):
            self.assertEqual(features[name], 0, name)

    def test_foundation_kings_and_queens_participate_in_tableau_features(self):
        state = GameState(DeckConfig(n=4, k=2, t=2, allow_foundation_to_tableau=True),
                          ((), ()), (), (), (4, 3, 0, 0))
        move = Move(MoveKind.FOUNDATION_TO_TABLEAU, 0, 0)
        features = dict(zip(PARAMETER_NAMES, move_features(state, move)))
        self.assertEqual(features["empty_king"], 1)
        self.assertEqual(features["empty_king_queen_access"], 1)
        selected = native_policy_moves(state)
        self.assertIn(move, selected)
        self.assertNotIn(replace(move, dest_index=1), selected)
        next_state = state.apply_move(move)
        self.assertIn("from foundation to T1", describe_move(state, move, next_state))

    def test_foundation_reversal_cycle_is_detected_without_banning_rollback(self):
        initial = essential_position()
        move = Move(MoveKind.FOUNDATION_TO_TABLEAU, 0, 1)
        following = initial.apply_move(move)
        reverse = Move(MoveKind.TABLEAU_TO_FOUNDATION, 1)
        self.assertIn(reverse, following.legal_moves())
        self.assertEqual(following.apply_move(reverse).position_key(), initial.position_key())
        self.assertNotIn(reverse, moves_to_unseen_positions(following, {initial.position_key()}))
        self.assertNotEqual(initial.position_key(), essential_position(False).position_key())

    def test_parameter_records_keep_rollback_and_legacy_rules_separate(self):
        original = variant_config("draw3_unlimited")
        enabled = variant_config("draw3_unlimited_rollback")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "parameters.json"
            save_parameter_record(original, [1.0] * FEATURE_COUNT, path=path)
            self.assertIsNone(load_parameters_for_config(enabled, path))
            save_parameter_record(enabled, [2.0] * FEATURE_COUNT, path=path)
            self.assertEqual(load_parameters_for_config(original, path), [1.0] * FEATURE_COUNT)
            self.assertEqual(load_parameters_for_config(enabled, path), [2.0] * FEATURE_COUNT)
            records = json.loads(path.read_text())["records"]
            self.assertNotIn("allow_foundation_to_tableau", records[0])
            self.assertIs(records[1]["allow_foundation_to_tableau"], True)

    def test_policy_loader_requires_matching_rollback_flag_and_defaults(self):
        self.assertEqual(default_variant_policy_path("draw1_limited"), DEFAULT_VARIANT_POLICY_PATH)
        self.assertEqual(default_variant_policy_path("draw1_limited_rollback"), DEFAULT_ROLLBACK_POLICY_PATH)
        config = config_record(variant_config("draw1_limited_rollback"))
        data = {"schema_version": 1, "variants": {
            "draw1_limited_rollback": {"config": config, "parameters": {}, "policies": {"full": {}}},
            "draw1_limited": {"config": config, "parameters": {}, "policies": {"full": {}}},
        }}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "selected.json"
            path.write_text(json.dumps(data))
            loaded, weights = load_variant_policy("draw1_limited_rollback", path=path)
            self.assertTrue(loaded.allow_foundation_to_tableau)
            self.assertEqual(weights, [0.0] * FEATURE_COUNT)
            with self.assertRaisesRegex(ValueError, "stored rules"):
                load_variant_policy("draw1_limited", path=path)
            config.pop("allow_foundation_to_tableau")
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "stored rules"):
                load_variant_policy("draw1_limited_rollback", path=path)

    def test_training_cli_can_select_the_rule(self):
        args = build_parser().parse_args(["--allow-foundation-to-tableau"])
        self.assertTrue(args.allow_foundation_to_tableau)


if __name__ == "__main__":
    unittest.main()
