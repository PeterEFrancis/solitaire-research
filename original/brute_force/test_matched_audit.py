from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from brute_force.matched_audit import (
    AuditJournal,
    BridgeWorker,
    StudyView,
    exhausted_cpu_ids,
    normalize_result,
    pending_ids,
    primitive_certificate,
    selected_ids,
    stage_summary,
)
from brute_force.solvitaire_test_adapter import constructed_foundation_win


RULES = "klondike: draw3, unlimited redeals, foundation rollback"


class MatchedAuditTests(unittest.TestCase):
    def test_eager_selection_uses_sealed_nonwins_and_independent_prefix(self):
        statuses = bytes((0, 1, 2, 3, 4, 2))
        priorities = [0, 1, 5, 2, 4, 3]
        self.assertEqual(selected_ids(statuses, priorities, priority_prefix=4), [3, 5])
        self.assertEqual(selected_ids(statuses, priorities, maximum=3), [3, 5, 4])

    def test_unknown_outcomes_never_replace_a_fixed_selected_identity(self):
        statuses = bytes((2, 2, 1, 3, 4))
        priorities = [3, 0, 1, 4, 2]
        fixed = selected_ids(statuses, priorities, maximum=2)
        self.assertEqual(fixed, [1, 4])
        for labels in ({1: "unknown", 4: "loss"}, {1: "win", 4: "unknown"}):
            self.assertEqual(selected_ids(statuses, priorities, maximum=2), fixed)
            self.assertEqual(sum(labels[identity] == "unknown" for identity in fixed), 1)
        self.assertEqual(list(statuses), [2, 2, 1, 3, 4])

    def test_final_stage_counts_missing_and_unresolved_without_extra_eager_substitutes(self):
        statuses = bytes((2, 2, 1, 3, 4))
        priorities = [3, 0, 1, 4, 2]
        outcomes = {1: {"trusted_label": "unknown"}, 4: {"trusted_label": "loss"}, 0: {"trusted_label": "win"}}
        report = stage_summary(statuses, priorities, outcomes, 2)
        self.assertEqual(report["selected_ids"], [1, 4])
        self.assertEqual((report["audit_wins"], report["audit_losses"], report["audit_unknown"]), (0, 1, 1))
        self.assertEqual(report["extra_eager_results_excluded"], 1)
        del outcomes[4]
        report = stage_summary(statuses, priorities, outcomes, 2)
        self.assertEqual(report["audit_unknown"], 2)
        self.assertEqual(report["selected_cases_without_completed_outcome"], 1)
        with self.assertRaises(ValueError):
            stage_summary(bytes((2, 0)), [0, 1], {}, 2)

    def test_prioritized_retry_changes_effort_without_changing_eligible_cases(self):
        eligible = [9, 5, 3, 2, 4]
        outcomes = {9: {"trusted_label": "unknown"}, 5: {"trusted_label": "loss"},
                    2: {"trusted_label": "win"}, 7: {"trusted_label": "unknown"}}
        self.assertEqual(pending_ids(eligible, outcomes, {3}), [4])
        self.assertEqual(pending_ids(eligible, outcomes, {3}, retry_unknown=True), [9, 4])
        self.assertEqual(pending_ids(eligible, outcomes, {3}, only_retry_unknown=True), [9])
        self.assertEqual(eligible, [9, 5, 3, 2, 4])

    def test_cpu_retry_resume_skips_spent_budgets_but_not_crashes_or_early_wall_caps(self):
        base = {"trusted_label": "unknown", "solver_status": "timed-out", "budget_clock": "cpu",
                "native_invoked": True, "oracle_binary_sha256": "same", "cache_capacity": 1000,
                "solver_cpu_ms": 5001}
        events = [{**base, "id": 1}, {**base, "id": 2, "solver_cpu_ms": 2000},
                  {**base, "id": 3, "solver_status": "transport-error"},
                  {**base, "id": 4, "oracle_binary_sha256": "different"},
                  {**base, "id": 5, "cache_capacity": 2000}]
        self.assertEqual(exhausted_cpu_ids(events, "same", 5000, 1000), {1})
        self.assertEqual(exhausted_cpu_ids(events, "same", 10000, 1000), set())

    def test_only_exact_full_rule_unsolvable_result_becomes_loss(self):
        deal = list(range(52))
        raw = {"id": 4, "canonical_deal": deal, "streamliners": "none", "rules": RULES, "status": "unsolvable"}
        self.assertEqual(normalize_result(4, deal, raw)["trusted_label"], "loss")
        for status in ("timed-out", "memory-limit-reached", "terminated", "error", "predicted_loss"):
            self.assertEqual(normalize_result(4, deal, {**raw, "status": status})["trusted_label"], "unknown")
        for change in ({"id": 5}, {"canonical_deal": list(reversed(deal))}, {"streamliners": "both"}, {"rules": "draw one"}):
            self.assertEqual(normalize_result(4, deal, {**raw, **change})["trusted_label"], "unknown")

    def test_sv_win_expands_to_a_complete_frozen_checker_certificate(self):
        deal, response = constructed_foundation_win()
        result = primitive_certificate(deal, response)
        self.assertTrue(result["sv_macro_checker"]["independently_verified"])
        self.assertTrue(result["root_primitive_checker"]["independently_verified"])
        self.assertEqual(result["root_primitive_checker"]["moves"], 60)
        full = {**response, "id": 7, "canonical_deal": deal, "streamliners": "none", "rules": RULES}
        self.assertEqual(normalize_result(7, deal, full)["trusted_label"], "win")
        invalid = deepcopy(full)
        invalid["moves"][28]["count"] = 1
        bad = normalize_result(7, deal, invalid)
        self.assertEqual(bad["trusted_label"], "unknown")
        self.assertEqual(bad["reason"], "invalid-winning-certificate")

    def test_journal_preserves_unknowns_and_recovers_selected_inflight_case(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempts.jsonl"
            journal = AuditJournal(path)
            first = journal.schedule({"id": 2, "priority": 1, "phase1_code": 2})
            journal.finish(first, {"trusted_label": "unknown", "solver_status": "timed-out"})
            journal.schedule({"id": 3, "priority": 4, "phase1_code": 3})
            journal.close()
            with path.open("ab") as output:
                output.write(b'{"event":"completed",')
            reopened = AuditJournal(path)
            self.assertEqual(set(reopened.outcomes()), {2, 3})
            self.assertEqual(reopened.outcomes()[2]["solver_status"], "timed-out")
            self.assertEqual(reopened.outcomes()[3]["solver_status"], "controller-interrupted")
            self.assertTrue(list(Path(folder).glob("attempts.jsonl.partial-recovery-*")))
            retried = reopened.schedule({"id": 2, "priority": 1, "phase1_code": 2})
            reopened.finish(retried, {"trusted_label": "loss", "solver_status": "unsolvable"})
            self.assertEqual(reopened.outcomes()[2]["trusted_label"], "loss")
            self.assertEqual(len(reopened.completed), 3)
            reopened.close()

    def test_conflicting_trusted_labels_are_retained_and_halt_processing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempts.jsonl"
            journal = AuditJournal(path)
            first = journal.schedule({"id": 0, "priority": 0, "phase1_code": 2})
            journal.finish(first, {"trusted_label": "loss"})
            second = journal.schedule({"id": 0, "priority": 0, "phase1_code": 2})
            with self.assertRaises(RuntimeError):
                journal.finish(second, {"trusted_label": "win"})
            journal.close()
            self.assertEqual(len(path.read_text().splitlines()), 4)
            with self.assertRaises(RuntimeError):
                AuditJournal(path)

    def test_persistent_worker_handles_multiple_cases_without_replacement(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            script = root / "fake-oracle"
            script.write_text(f"#!{sys.executable}\n" + "import json,sys\nfor line in sys.stdin:\n r=json.loads(line)\n print(json.dumps({'id':r['id'],'canonical_deal':r['deal'],'streamliners':'none','rules':" + repr(RULES) + ",'status':'timed-out','solver_cpu_ms':0.25,'budget_clock':'wall'}),flush=True)\n")
            script.chmod(0o755)
            worker = BridgeWorker(script, hashlib.sha256(script.read_bytes()).hexdigest(), root / "stderr.log", timeout_ms=50)
            try:
                first = worker.query(1, list(range(52)))
                pid = worker.process.pid
                second = worker.query(2, list(reversed(range(52))))
                self.assertEqual(worker.process.pid, pid)
                self.assertEqual(first["trusted_label"], "unknown")
                self.assertEqual(second["raw"]["id"], 2)
                self.assertEqual(second["solver_cpu_ms"], 0.25)
            finally:
                worker.close()

    def test_verified_closure_can_prove_loss_without_starting_native_solver(self):
        trapped = [0, 15, 41, 1]  # AC,3D,3H beneath 2C in the four-card pile.
        remaining = [card for card in range(52) if card not in trapped]
        deal = remaining[:6] + trapped + remaining[6:]
        with tempfile.TemporaryDirectory() as folder:
            worker = BridgeWorker(Path('/nonexistent-native-binary'), 'not-used', Path(folder) / 'stderr', use_closure=True)
            result = worker.query(9, deal)
            self.assertEqual(result["trusted_label"], "loss")
            self.assertTrue(result["certificate"]["independently_verified"])
            self.assertFalse(result["native_invoked"])
            self.assertIsNone(worker.process)
            with patch.object(worker.closure, "verify_certificate", return_value=False):
                rejected = worker.query(9, deal)
            self.assertEqual(rejected["trusted_label"], "unknown")
            self.assertFalse(rejected["native_invoked"])

    def test_closure_nonrefutation_is_unknown_and_cpu_budget_preserves_wall_guard(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cheap = BridgeWorker(Path('/not-needed'), 'unused', root / 'cheap.log', closure_only=True)
            result = cheap.query(0, list(range(52)))
            self.assertEqual(result["trusted_label"], "unknown")
            self.assertEqual(result["solver_status"], "relaxation-not-refuted")
            self.assertIsNone(cheap.process)
            script = root / 'cpu-oracle'
            script.write_text(f"#!{sys.executable}\n" + "import json,sys\nfor line in sys.stdin:\n r=json.loads(line)\n print(json.dumps({'id':r['id'],'canonical_deal':r['deal'],'streamliners':'none','rules':" + repr(RULES) + ",'status':'timed-out','solver_cpu_ms':25.0,'budget_clock':'cpu','requested_cpu_timeout_ms':r['cpu_timeout_ms'],'received_wall_guard_ms':r['timeout_ms']}),flush=True)\n")
            script.chmod(0o755)
            worker = BridgeWorker(script, hashlib.sha256(script.read_bytes()).hexdigest(), root / 'cpu.log',
                                  timeout_ms=25, budget_clock='cpu', wall_cap_multiple=7)
            try:
                reply = worker.query(1, list(range(52)))
                self.assertEqual(reply["raw"]["requested_cpu_timeout_ms"], 25)
                self.assertEqual(reply["raw"]["received_wall_guard_ms"], 175)
                self.assertEqual(reply["trusted_label"], "unknown")
                self.assertNotEqual(reply.get("reason"), "oracle-budget-mode-mismatch")
            finally:
                worker.close()

    def test_oracle_crash_is_unknown_and_next_case_uses_a_fresh_process(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            script = root / "crashing-oracle"
            script.write_text(f"#!{sys.executable}\nimport os,sys\nsys.stdin.readline()\nos._exit(2)\n")
            script.chmod(0o755)
            worker = BridgeWorker(script, hashlib.sha256(script.read_bytes()).hexdigest(), root / "stderr.log", timeout_ms=50)
            try:
                for identity in (3, 4):
                    result = worker.query(identity, list(range(52)))
                    self.assertEqual(result["trusted_label"], "unknown")
                    self.assertEqual(result["solver_status"], "transport-error")
                    self.assertIsNone(worker.process)
            finally:
                worker.close()

    def test_sealed_phase_one_labels_cannot_be_rewritten_by_audit(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "phase1-status.u8"
            view = StudyView.__new__(StudyView)
            view.directory, view.count, view.previous_statuses = root, 4, None
            path.write_bytes(bytes((1, 2, 0, 0)))
            view.snapshot()
            path.write_bytes(bytes((1, 2, 3, 0)))
            view.snapshot()
            path.write_bytes(bytes((1, 1, 3, 0)))
            with self.assertRaises(RuntimeError):
                view.snapshot()


if __name__ == "__main__":
    unittest.main()
