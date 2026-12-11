"""Independent retained-report reconstruction and optional real chunk parity.

The native QA uses only the already excluded 2026121000 smoke-test stream.
It neither selects policies nor consumes any enlarged-study sample deal.
"""

import gzip
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from solitaire.player import PARAMETER_NAMES
from . import rollback_large_sample_study as study


def synthetic_counters(arrays):
    size = len(arrays["wins"])
    result = {name: 0 for name in study.COUNTERS}
    result.update(
        benchmark_deals=size, model_attempts=size, model_wins=sum(arrays["wins"]),
        model_steps=100 * size, model_foundation_cards=sum(arrays["foundations"]),
        model_foundation_cards_squared=sum(x * x for x in arrays["foundations"]),
        benchmark_outcomes_bytes=size, benchmark_foundations_bytes=size,
        benchmark_observed_bytes=size, benchmark_cycles_bytes=2 * size,
        benchmark_peak_foundations_bytes=size,
        model_foundation_returns=10 * size, model_rollback_attempts=size,
    )
    return result


class RetainedRollbackReportTests(unittest.TestCase):
    def fixture(self, root, stream="primary", tier="headline", profile="draw1_limited_rollback"):
        raw = {
            "wins": bytes((0, 0, 1, 0, 1)),
            "foundations": bytes((8, 12, 52, 0, 52)),
            "peak_foundations": bytes((15, 12, 52, 3, 52)),
            "observed": bytes((20, 18, 52, 7, 52)),
            "cycles": struct.pack("<5H", 1, 4, 2, 1, 4),
        }
        protocol = {
            "original_study": {"selected-policies_sha256": "a" * 64},
            "policies": {name: {variant: {"weights_sha256": "c" * 64} for variant in study.PROFILES}
                         for name in study.TIERS},
            "build_manifest": {"binary": {"sha256": "b" * 64}},
        }
        records = []
        for start in range(0, 5, 3):
            expected = study.chunk_identity(tier, stream, profile, start, "d" * 64, protocol)
            count = expected["sample_size"]
            part = {name: values[2 * start:2 * (start + count)] if name == "cycles"
                    else values[start:start + count] for name, values in raw.items()}
            provenance = {}
            for name, values in part.items():
                filename = study.array_file(tier, stream, profile, start, name)
                path = root / filename
                path.parent.mkdir(parents=True, exist_ok=True)
                compressed = gzip.compress(values, mtime=0)
                path.write_bytes(compressed)
                provenance[name] = {"file": filename, "sha256": study.digest(values),
                                    "gzip_sha256": study.digest(compressed), "bytes": len(values)}
            record = {**expected, "outcomes": provenance, "native_counters": synthetic_counters(part)}
            path = root / study.chunk_file(tier, stream, profile, start)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(record, sort_keys=True))
            records.append((record, expected, part))
        return protocol, raw, records

    def test_reconstructs_outcomes_and_curves_independently_across_uneven_chunks(self):
        streams = {"primary": {"seed": 2026121000, "deals": 5}}
        with tempfile.TemporaryDirectory() as directory, patch.object(study, "STREAMS", streams), \
                patch.object(study, "CHUNK_SIZE", 3):
            root = Path(directory)
            protocol, raw, records = self.fixture(root)
            report = study.variant_report("headline", "primary", "draw1_limited_rollback",
                                          protocol, "d" * 64, root)
            self.assertEqual(report["sample_size"], 5)
            self.assertEqual(report["wins"], 2)
            self.assertEqual(report["foundation_cards_total"], 124)
            self.assertEqual(report["foundation_cards_squared_total"], 8**2 + 12**2 + 2 * 52**2)
            self.assertEqual(report["mean_foundations"], 124 / 5)
            self.assertEqual(report["mean_peak_foundations"], 134 / 5)
            self.assertEqual(report["peak_exceeds_final_attempts"], 2)
            self.assertEqual([chunk["start_index"] for chunk in report["chunks"]], [0, 3])
            self.assertEqual([chunk["sample_size"] for chunk in report["chunks"]], [3, 2])
            for name, values in (("foundation", raw["peak_foundations"]), ("observed", raw["observed"])):
                for row in report["curves"][name]["rows"]:
                    indices = [i for i, maximum in enumerate(values) if maximum >= row["threshold"]]
                    self.assertEqual(row["deals_reaching"], len(indices))
                    self.assertEqual(row["wins"], sum(raw["wins"][i] for i in indices))
            # The peak curve must include a failed attempt that ended below10.
            row10 = next(row for row in report["curves"]["foundation"]["rows"] if row["threshold"] == 10)
            self.assertEqual((row10["deals_reaching"], row10["wins"]), (4, 2))
            self.assertEqual(report["foundation_progress_measure"], "maximum_during_attempt")
            cycles = (1, 4, 2, 1, 4)
            for row in report["cycles"]["rows"]:
                indices = [i for i, cycle in enumerate(cycles) if cycle >= row["threshold"]]
                self.assertEqual(row["deals_reaching"], len(indices))
                self.assertEqual(row["wins"], sum(raw["wins"][i] for i in indices))

    def test_checkpoint_identity_and_content_are_both_verified(self):
        streams = {"primary": {"seed": 2026121000, "deals": 5}}
        with tempfile.TemporaryDirectory() as directory, patch.object(study, "STREAMS", streams), \
                patch.object(study, "CHUNK_SIZE", 3):
            root = Path(directory)
            _, _, records = self.fixture(root)
            record, expected, _ = records[0]
            self.assertEqual(set(study.verify_chunk(record, expected, root)), set(study.ARRAYS))
            wrong = {**record, "chunk_seed": expected["chunk_seed"] + 1}
            with self.assertRaisesRegex(ValueError, "protocol"):
                study.verify_chunk(wrong, expected, root)
            path = root / record["outcomes"]["peak_foundations"]["file"]
            original = path.read_bytes()
            changed = bytearray(original)
            changed[4] = 1  # Valid gzip timestamp is nevertheless outside the frozen format.
            path.write_bytes(changed)
            record["outcomes"]["peak_foundations"]["gzip_sha256"] = study.digest(changed)
            with self.assertRaises(ValueError):
                study.verify_chunk(record, expected, root)
            # A fully rehashed record still cannot claim a peak below final
            # occupancy. This exercises semantic validation beyond checksums.
            bad_peak = bytes((7, 12, 52))
            packed = gzip.compress(bad_peak, mtime=0)
            path.write_bytes(packed)
            record["outcomes"]["peak_foundations"].update(
                sha256=study.digest(bad_peak), gzip_sha256=study.digest(packed),
            )
            with self.assertRaisesRegex(ValueError, "maximum"):
                study.verify_chunk(record, expected, root)


@unittest.skipUnless(os.environ.get("ROLLBACK_COLLECTION_TEST_BINARY"),
                     "set ROLLBACK_COLLECTION_TEST_BINARY for real indexed/chunk parity")
class RealRollbackChunkParityTests(unittest.TestCase):
    def benchmark(self, root, profile, weights, start, count, threads):
        root.mkdir(parents=True, exist_ok=True)
        config = study.configuration(profile)
        command = [os.environ["ROLLBACK_COLLECTION_TEST_BINARY"], "--n", "13", "--model-only",
                   "--model-max-steps", "1000", "--allow-foundation-to-tableau",
                   "--draw-count", str(config["draw_count"]), "--max-recycles",
                   str(-1 if config["max_recycles"] is None else config["max_recycles"]),
                   "--benchmark-seed", str(study.chunk_seed(2026121000, start)),
                   "--benchmark-deals", str(count), "--threads", str(threads),
                   "--model-weights", ",".join(format(weights.get(name, 0), ".17g") for name in PARAMETER_NAMES)]
        paths = {}
        for name in study.ARRAYS:
            paths[name] = root / name
            option = {"wins": "outcomes", "peak_foundations": "peak-foundations"}.get(name, name)
            command.extend(["--benchmark-" + option, str(paths[name])])
        result = subprocess.run(command, check=True, capture_output=True, text=True, timeout=120)
        fields = dict(line.split(" ", 1) for line in result.stdout.splitlines())
        self.assertEqual(fields["allow_foundation_to_tableau"], "1")
        arrays = {name: path.read_bytes() for name, path in paths.items()}
        counters = {name: int(fields[name]) for name in study.COUNTERS}
        study.validate_arrays(arrays, counters, count, config)
        return arrays, counters

    def test_all_four_profiles_reuse_workers_without_changing_indexed_results(self):
        weights = {"safe_foundation": 8, "reveal_hidden": 5, "tableau_build": -1,
                   "foundation_move": 1, "stock_action": -1, "waste_to_tableau": 2}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for profile in study.PROFILES:
                with self.subTest(profile=profile):
                    whole, total = self.benchmark(root / profile / "whole", profile, weights, 0, 73, 1)
                    threaded, parallel = self.benchmark(root / profile / "threaded", profile, weights, 0, 73, 3)
                    self.assertEqual(whole, threaded)
                    self.assertEqual(total, parallel)
                    joined = {name: bytearray() for name in study.ARRAYS}
                    sums = {name: 0 for name in study.COUNTERS}
                    for start, size in ((0, 17), (17, 23), (40, 33)):
                        arrays, counters = self.benchmark(root / profile / str(start), profile, weights,
                                                          start, size, 2)
                        for name in study.ARRAYS:
                            joined[name].extend(arrays[name])
                        for name in study.COUNTERS:
                            sums[name] += counters[name]
                    self.assertEqual(whole, joined)
                    self.assertEqual(total, sums)


if __name__ == "__main__":
    unittest.main()
