"""Check the independent positive recurrence and its resource guard."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

from brute_force.foundation_reference import (
    PositiveBraidCounter,
    ReferenceLimitExceeded,
)


def _run_small_reference_check():
    # Linux preserves getrusage's RSS high-water mark across exec. Forking
    # directly from the SciPy-loaded suite can therefore put a fresh Python
    # worker over the guard before it counts anything. Exec a small stdlib-only
    # launcher first; its new worker forks from the launcher's small image.
    launcher = (
        "import subprocess, sys; "
        "completed = subprocess.run([sys.executable, '-c', sys.argv[1]], timeout=110); "
        "sys.exit(completed.returncode)"
    )
    worker = (
        "import json; "
        "from brute_force.foundation_reference import _rss_bytes, verify_small; "
        "result = verify_small(); "
        "result['worker_peak_rss_bytes'] = _rss_bytes(); "
        "print(json.dumps(result, sort_keys=True))"
    )
    return subprocess.run(
        [sys.executable, "-S", "-c", launcher, worker],
        cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
        timeout=120,
    )


class FoundationReferenceTests(unittest.TestCase):
    def test_both_independent_recursions_agree_on_all_small_shapes(self):
        # verify_small deliberately guards TOTAL process RSS at 256 MiB. The
        # full research suite may already have imported SciPy/native fixtures;
        # isolate this resource-bounded comparison instead of weakening its
        # guard or changing the audited counting implementation.
        completed = _run_small_reference_check()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result["comparisons"], 420)
        self.assertTrue(result["state_guard_verified"])
        self.assertLess(result["worker_peak_rss_bytes"], 256 * 1024**2)

    def test_small_reference_check_isolates_a_resident_parent(self):
        # Keep the deliberate resident allocation out of the unittest process:
        # its permanent high-water mark would affect later guarded tests.
        probe = """
import json
from brute_force.foundation_reference import (
    PositiveBraidCounter, ReferenceLimitExceeded, _rss_bytes,
)
from brute_force.test_foundation_reference import _run_small_reference_check

resident = bytearray(300 * 1024**2)
for offset in range(0, len(resident), 4096):
    resident[offset] = 1
parent_peak = _rss_bytes()
try:
    PositiveBraidCounter(max_memory_mb=256).count((1,), (1,))
except ReferenceLimitExceeded as error:
    assert "process memory guard reached" in str(error), str(error)
else:
    raise AssertionError("the unchanged guard accepted a resident parent over 256 MiB")
completed = _run_small_reference_check()
assert completed.returncode == 0, completed.stderr
print(json.dumps({
    "resident_allocation_bytes": len(resident),
    "parent_peak_rss_bytes": parent_peak,
    "direct_guard_rejected": True,
    "worker": json.loads(completed.stdout),
}, sort_keys=True))
"""
        completed = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
            timeout=150,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertGreater(result["parent_peak_rss_bytes"], 256 * 1024**2)
        self.assertTrue(result["direct_guard_rejected"])
        self.assertEqual(result["worker"]["comparisons"], 420)
        self.assertTrue(result["worker"]["state_guard_verified"])
        self.assertLess(result["worker"]["worker_peak_rss_bytes"], 256 * 1024**2)

    def test_destination_relabeling_retains_counted_assignments(self):
        expected = 30072  # de Ruiter (2012), section 5.7.
        for symmetry in (False, True):
            counter = PositiveBraidCounter(canonical_destinations=symmetry)
            self.assertEqual(counter.count((1, 4, 5), (4, 6)), expected)
            self.assertEqual(counter.count((5, 1, 4), (6, 4)), expected)

    def test_limited_reference_does_not_return_an_incomplete_count(self):
        counter = PositiveBraidCounter(max_states=1)
        with self.assertRaises(ReferenceLimitExceeded):
            counter.count((2, 2), (2, 2))


if __name__ == "__main__":
    unittest.main()
