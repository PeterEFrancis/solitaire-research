"""Opt-in native move/feature parity and nonmonotone progress regressions."""

from dataclasses import replace
import os
from pathlib import Path
import random
import subprocess
import tempfile
import unittest

from solitaire.game import Card, DeckConfig, GameState, Move, MoveKind, new_game
from solitaire.play_variant import native_policy_moves
from solitaire.player import PARAMETER_NAMES, move_features
from .large_sample_native import build_binary
from .progress_native import SOURCE, replace_once


def essential_position(rollback=True):
    """Physical four-rank position independently exhausted in Python tests."""
    return GameState(
        DeckConfig(n=4, k=2, t=4, max_recycles=None, allow_foundation_to_tableau=rollback),
        ((Card(1, 1), Card(2, 3), Card(1, 2, True)),
         (Card(1, 4, True),), (Card(0, 4, True),), (Card(2, 4, True),)),
        (Card(1, 3),), (), (3, 0, 2, 4),
    )


def encoded_state(state):
    def card_code(card):
        return card.suit * state.config.n + card.rank - 1 + (128 if card.face_up else 0)

    values = [*state.foundations, state.recycles_used, len(state.stock)]
    values.extend(map(card_code, state.stock))
    values.append(len(state.waste))
    values.extend(map(card_code, state.waste))
    for pile in state.tableau:
        values.append(len(pile))
        values.extend(map(card_code, pile))
    return values


@unittest.skipUnless(os.environ.get("ROLLBACK_NATIVE_TESTS"),
                     "set ROLLBACK_NATIVE_TESTS=1 to compile native rollback parity")
class NativeFoundationRollbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(prefix="rollback-native-tests-")
        cls.addClassCleanup(cls.directory.cleanup)
        directory = Path(cls.directory.name)
        cls.binary = directory / "combined"
        manifest = build_binary(cls.binary)
        compiler, flags = manifest["compiler"]["command"], manifest["flags"]
        generated = Path(manifest["generated_source"]["path"]).read_text()
        generated = replace_once(generated, "private:\n", "public:\n")
        generated = replace_once(generated, "int main(int argc, char** argv)", "int native_cli_main(int argc, char** argv)")
        source = directory / "harness.cpp"
        source.write_text(generated + r'''
State read_state(int columns) {
    State state{};
    unsigned value;
    for (auto& top : state.foundations) { std::cin >> value; top = value; }
    std::cin >> value; state.recycles = value;
    std::cin >> value; state.stock_size = value;
    for (int i = 0; i < state.stock_size; ++i) { std::cin >> value; state.stock[i] = value; }
    std::cin >> value; state.waste_size = value;
    for (int i = 0; i < state.waste_size; ++i) { std::cin >> value; state.waste[i] = value; }
    for (int c = 0; c < columns; ++c) {
        auto& pile = state.tableau[c];
        std::cin >> value; pile.size = value;
        for (int i = 0; i < pile.size; ++i) { std::cin >> value; pile.cards[i] = value; }
    }
    return state;
}
void write_state(const State& state, int columns) {
    for (auto top : state.foundations) std::cout << unsigned(top) << ' ';
    std::cout << unsigned(state.recycles) << ' ' << unsigned(state.stock_size) << ' ';
    for (int i = 0; i < state.stock_size; ++i) std::cout << unsigned(state.stock[i]) << ' ';
    std::cout << unsigned(state.waste_size) << ' ';
    for (int i = 0; i < state.waste_size; ++i) std::cout << unsigned(state.waste[i]) << ' ';
    for (int c = 0; c < columns; ++c) {
        const auto& pile = state.tableau[c]; std::cout << unsigned(pile.size) << ' ';
        for (int i = 0; i < pile.size; ++i) std::cout << unsigned(pile.cards[i]) << ' ';
    }
}
int main(int argc, char** argv) {
    std::string mode = argv[1];
    int n, columns, draw, recycles, splitting, rollback;
    while (std::cin >> n >> columns >> draw >> recycles >> splitting >> rollback) {
        State state = read_state(columns);
        std::array<double, kModelFeatureCount> weights{};
        if (mode == "exact") {
            Solver solver(n, columns, false, false, 100, weights,
                          recycles, 500000, false, draw, splitting, rollback);
            std::cout << solver.is_solvable(state) << ' ' << solver.exact_budget_exhaustions << '\n';
        } else if (mode == "telemetry") {
            weights[5] = -100; // Reward a return rather than a promotion.
            static Solver solver(n, columns, true, true, 1, weights,
                          recycles, 0, false, draw, splitting, rollback);
            solver.is_solvable(state);
            std::cout << unsigned(solver.last_model_foundation_cards) << ' '
                      << unsigned(solver.last_model_peak_foundation_cards) << ' '
                      << unsigned(solver.last_model_observed_cards) << ' '
                      << solver.last_model_cycles << ' ' << solver.model_steps << ' '
                      << solver.model_cutoffs << ' ' << solver.model_foundation_returns << ' '
                      << solver.model_rollback_attempts << '\n';
        } else {
            std::vector<std::array<double, kModelFeatureCount>> features;
            std::vector<Candidate> moves;
            for (size_t feature = 0; feature < kModelFeatureCount; ++feature) {
                weights.fill(0); weights[feature] = 1;
                Solver solver(n, columns, true, true, 100, weights,
                              recycles, 0, false, draw, splitting, rollback);
                moves.clear(); solver.generate_successors(state, moves, false);
                if (feature == 0) features.resize(moves.size());
                if (moves.size() != features.size()) return 3;
                for (size_t i = 0; i < moves.size(); ++i) features[i][feature] = moves[i].model_score;
            }
            std::cout << moves.size() << '\n';
            for (size_t i = 0; i < moves.size(); ++i) {
                write_state(moves[i].state, columns); std::cout << "| ";
                for (double value : features[i]) std::cout << value << ' ';
                std::cout << '\n';
            }
        }
    }
}
''')
        cls.harness = directory / "harness"
        subprocess.run([*compiler, *flags, str(source), "-o", str(cls.harness)],
                       check=True, capture_output=True, text=True, timeout=180)

    def query(self, mode, states):
        lines = []
        for state in states:
            config = state.config
            header = [config.n, len(state.tableau), config.draw_count,
                      -1 if config.max_recycles is None else config.max_recycles,
                      int(config.allow_tableau_stack_splitting), int(config.allow_foundation_to_tableau)]
            lines.append(" ".join(map(str, [*header, *encoded_state(state)])))
        process = subprocess.run([str(self.harness), mode], input="\n".join(lines) + "\n",
                                 check=True, capture_output=True, text=True, timeout=120)
        return process.stdout.splitlines()

    def assert_native_moves(self, states):
        lines = iter(self.query("moves", states))
        rollback_moves = 0
        for state in states:
            moves = native_policy_moves(state)
            self.assertEqual(int(next(lines)), len(moves))
            for move in moves:
                encoded, scores = next(lines).split("|")
                actual = list(map(int, encoded.split()))
                following = state.apply_move(move, validate=True)
                self.assertEqual(actual, encoded_state(following), (move, state))
                self.assertEqual(tuple(map(float, scores.split())), move_features(state, move), (move, state))
                rollback_moves += move.kind == MoveKind.FOUNDATION_TO_TABLEAU
        self.assertEqual(list(lines), [])
        return rollback_moves

    def test_all_42_features_and_ordered_successors_agree_on_rollback_paths(self):
        rng = random.Random(2026121001)
        states = [essential_position()]
        for draw in (1, 3):
            for recycles in (3, None):
                config = DeckConfig(n=4, k=2, t=4, draw_count=draw, max_recycles=recycles,
                                    allow_foundation_to_tableau=True)
                for _ in range(6):
                    state = new_game(config=config, seed=rng.randrange(1 << 32))
                    for step in range(60):
                        if step % 7 == 0:
                            states.append(state)
                        moves = native_policy_moves(state)
                        if not moves or state.is_won():
                            break
                        # Explore actual returns as well as foundation advances.
                        returns = [m for m in moves if m.kind == MoveKind.FOUNDATION_TO_TABLEAU]
                        move = rng.choice(returns if returns and step % 3 == 0 else moves)
                        state = state.apply_move(move, validate=True)
        self.assertGreater(self.assert_native_moves(states), 20)

    def test_exact_search_requires_return_in_the_verified_essential_position(self):
        self.assertEqual(self.query("exact", [essential_position(False), essential_position(True)]),
                         ["0 0", "1 0"])

    def test_peak_foundation_count_preserves_the_pre_return_threshold_and_resets(self):
        initial = essential_position()
        won = GameState(initial.config, ((), (), (), ()), (), (), (4, 4, 4, 4))
        self.assertEqual(self.query("telemetry", [initial, won, initial]),
                         ["8 9 13 1 1 1 1 1", "16 16 16 1 1 1 1 1", "8 9 13 1 2 2 2 2"])

    def test_peak_output_is_deterministic_and_keeps_final_outcomes_separate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base = [str(self.binary), "--n", "4", "--model-only", "--benchmark-deals", "97",
                    "--benchmark-seed", "2026121002", "--model-max-steps", "180",
                    "--allow-foundation-to-tableau", "--max-recycles", "-1", "--draw-count", "3"]
            outputs = {name: root / name for name in ("outcomes", "foundations", "observed", "cycles", "peak-foundations")}
            for name, path in outputs.items():
                base.extend(["--benchmark-" + name, str(path)])
            subprocess.run([*base, "--threads", "1"], check=True, capture_output=True, text=True)
            first = {name: path.read_bytes() for name, path in outputs.items()}
            subprocess.run([*base, "--threads", "3"], check=True, capture_output=True, text=True)
            self.assertEqual(first, {name: path.read_bytes() for name, path in outputs.items()})
            self.assertEqual(len(first["peak-foundations"]), 97)
            for win, final, peak, seen in zip(first["outcomes"], first["foundations"],
                                              first["peak-foundations"], first["observed"]):
                self.assertLessEqual(final, peak)
                self.assertLessEqual(peak, seen)
                self.assertEqual(win, int(final == 16))
            for name, path in outputs.items():
                if name == "peak-foundations":
                    continue
                invalid = [*base, "--benchmark-peak-foundations", str(path)]
                self.assertNotEqual(subprocess.run(invalid, capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
