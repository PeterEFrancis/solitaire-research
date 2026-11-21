"""Indexed chunk semantics and combined telemetry equivalence."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from brute_force.large_sample_study import GOLDEN, MODULUS, STREAMS, chunk_seed, frozen_inputs, streams_overlap
from brute_force.vegas_earnings import RESULTS
from solitaire.player import PARAMETER_NAMES


class IndexedStreamTests(unittest.TestCase):
    def test_chunk_seed_is_contiguous_including_uint64_wrap(self):
        seed = MODULUS - 2
        for start in (0, 17, 4000000):
            for offset in (0, 1, 72):
                self.assertEqual(chunk_seed(chunk_seed(seed, start), offset), chunk_seed(seed, start + offset))

    def test_stream_overlap_checks_positions_in_both_directions(self):
        self.assertTrue(streams_overlap(100, 10, chunk_seed(100, 9), 2))
        self.assertFalse(streams_overlap(100, 10, chunk_seed(100, 10), 2))
        self.assertTrue(streams_overlap(chunk_seed(100, 9), 2, 100, 10))
        self.assertTrue(streams_overlap(100, 10, chunk_seed(100, MODULUS - 1), 2))
        a, b = STREAMS.values()
        self.assertFalse(streams_overlap(a["seed"], a["deals"], b["seed"], b["deals"]))


@unittest.skipUnless(os.environ.get("LARGE_NATIVE_TEST_BINARY"), "set LARGE_NATIVE_TEST_BINARY for native parity")
class CombinedTelemetryTests(unittest.TestCase):
    def benchmark(self, binary, config, weights, seed, deals, threads, outputs):
        with tempfile.TemporaryDirectory(prefix="large-native-parity-") as directory:
            path = Path(directory)
            command = [str(binary), "--n", "13", "--model-only", "--draw-count", str(config["draw_count"]),
                       "--max-recycles", str(-1 if config["max_recycles"] is None else config["max_recycles"]),
                       "--model-max-steps", "1000", "--model-weights",
                       ",".join(format(weights[name], ".17g") for name in PARAMETER_NAMES),
                       "--benchmark-deals", str(deals), "--benchmark-seed", str(seed), "--threads", str(threads)]
            if not config["allow_tableau_stack_splitting"]:
                command.append("--no-tableau-splitting")
            for name in outputs:
                command.extend(["--benchmark-" + ("outcomes" if name == "wins" else name), str(path / name)])
            run = subprocess.run(command, check=True, capture_output=True, text=True)
            fields = dict(line.split(" ", 1) for line in run.stdout.splitlines())
            counters = {name: int(fields[name]) for name in ("model_steps", "model_cutoffs", "model_wins",
                        "model_foundation_cards", "model_foundation_cards_squared", "exact_fallbacks")}
            return {name: (path / name).read_bytes() for name in outputs}, counters

    def test_all_ten_policies_match_separate_telemetry_and_uneven_chunks(self):
        binary = Path(os.environ["LARGE_NATIVE_TEST_BINARY"])
        observed_binary = Path(os.environ.get("OBSERVED_NATIVE_TEST_BINARY", "/private/tmp/solitaire-progress-native"))
        cycle_binary = Path(os.environ.get("CYCLE_NATIVE_TEST_BINARY", "/private/tmp/solitaire-cycles-native"))
        old, _, policies = frozen_inputs(RESULTS)
        frozen = json.loads((RESULTS / "variant-study.selected-policies.json").read_bytes())
        seed = old["seeds"]["test"]  # Existing old-study stream, disjoint from new study.
        for tier, profiles in policies.items():
            for profile, weights in profiles.items():
                config = frozen["variants"][profile]["config"]
                with self.subTest(tier=tier, profile=profile):
                    names = ("wins", "foundations", "observed", "cycles")
                    complete, counters = self.benchmark(binary, config, weights, seed, 73, 1, names)
                    for separate, selected in ((observed_binary, names[:3]),
                                               (cycle_binary, ("wins", "foundations", "cycles"))):
                        baseline, baseline_counts = self.benchmark(separate, config, weights, seed, 73, 1, selected)
                        self.assertEqual(baseline_counts, counters)
                        self.assertEqual(baseline, {name: complete[name] for name in selected})
                    chunks, chunk_counts = {name: bytearray() for name in names}, {key: 0 for key in counters}
                    for start, size in ((0, 17), (17, 23), (40, 33)):
                        raw, part_counts = self.benchmark(binary, config, weights, chunk_seed(seed, start), size, 3, names)
                        for name in names:
                            chunks[name].extend(raw[name])
                        for name in counters:
                            chunk_counts[name] += part_counts[name]
                    self.assertEqual(complete, chunks)
                    self.assertEqual(counters, chunk_counts)


if __name__ == "__main__":
    unittest.main()
