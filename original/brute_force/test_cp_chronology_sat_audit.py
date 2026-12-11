"""Adversarial checks for the independent original-model SAT witness audit."""

from pathlib import Path
import tempfile
import unittest

from .cp_chronology_sat_audit import verify_sat_assignment


class SatAssignmentTests(unittest.TestCase):
    def verify(self, formula, witness):
        with tempfile.TemporaryDirectory() as folder:
            cnf, log = Path(folder) / "input.cnf", Path(folder) / "witness.log"
            cnf.write_text(formula)
            log.write_text(witness)
            return verify_sat_assignment(cnf, log)

    def test_checks_multiline_clauses_and_complete_assignment(self):
        result = self.verify("c retained comment\np cnf 3 3\n1 -2\n0 2 3 0\n-3 0\n",
                             "s SATISFIABLE\nv 1 2\nv -3 0\n")
        self.assertEqual(result["clauses_checked"], 3)
        self.assertTrue(result["every_clause_satisfied"])

    def test_rejects_false_unit_even_with_sat_status(self):
        with self.assertRaisesRegex(ValueError, "unsatisfied"):
            self.verify("p cnf 1 1\n1 0\n", "s SATISFIABLE\nv -1 0\n")

    def test_rejects_missing_and_conflicting_variables(self):
        for witness in ("s SATISFIABLE\nv 1 0\n", "s SATISFIABLE\nv 1 -1 2 0\n"):
            with self.assertRaises(ValueError):
                self.verify("p cnf 2 1\n1 2 0\n", witness)

    def test_rejects_truncated_clause_and_forged_count(self):
        for formula in ("p cnf 1 1\n1\n", "p cnf 1 2\n1 0\n"):
            with self.assertRaises(ValueError):
                self.verify(formula, "s SATISFIABLE\nv 1 0\n")


if __name__ == "__main__":
    unittest.main()
