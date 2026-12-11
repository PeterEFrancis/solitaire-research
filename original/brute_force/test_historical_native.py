"""Historical evidence remains verifiable without weakening source checks."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from . import cycle_native, large_sample_native, progress_native
from . import historical_native as historical
from .large_sample_study import verify_build as verify_large_build
from . import progress_validation
from .verify_variant_study import ALL_PROFILES, PROFILES, config_for, normalized


RESULTS = Path(__file__).resolve().parent / "results"


class HistoricalSourceTests(unittest.TestCase):
    def test_archived_transformers_reproduce_every_frozen_generated_hash(self):
        current_paths = (progress_native.SOURCE, cycle_native.SOURCE, large_sample_native.SOURCE)
        old = historical.archived_builders()
        large = json.loads((RESULTS / "large-sample.protocol.json").read_text())["build_manifest"]
        progress = json.loads((RESULTS / "progress-study.collection.json").read_text())["variants"]["draw1_limited"]["build_manifest"]
        cycle = json.loads((RESULTS / "cycle-study.collection.json").read_text())["variants"]["draw1_unlimited"]["build_manifest"]
        for kind, module, manifest in (("progress", old.progress, progress), ("cycle", old.cycle, cycle)):
            actual = historical.builder_hashes(kind, module)
            self.assertEqual(actual, {name: manifest[name]["sha256"] for name in actual})
        self.assertEqual(old.large.source_hashes(), large["source_hashes"])
        self.assertEqual(current_paths, (progress_native.SOURCE, cycle_native.SOURCE, large_sample_native.SOURCE))
        self.assertEqual(old.large.progress_native, old.progress)
        self.assertEqual(old.large.cycle_native, old.cycle)
        self.assertEqual(old.cycle.replace_once, old.progress.replace_once)

    def test_matching_current_source_does_not_require_any_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "new.cpp"
            path.write_text("new legitimate source\n")
            checksum = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(historical.matching_source("native_solver.cpp", checksum, current=path,
                                                       archive=Path(directory) / "absent"), path)

    def test_matching_current_builders_do_not_depend_on_the_archive(self):
        for kind, module in (("large", large_sample_native), ("progress", progress_native), ("cycle", cycle_native)):
            with self.subTest(kind=kind):
                expected = historical.builder_hashes(kind, module)
                self.assertIs(historical.matching_builder(kind, module, expected,
                                                         archive=Path("/nonexistent-historical-archive")), module)

    def test_mismatched_current_source_uses_only_exact_pinned_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "different.cpp"
            path.write_text("new engine\n")
            expected = historical.ARCHIVE_HASHES["native_solver.cpp"]
            self.assertEqual(historical.matching_source("native_solver.cpp", expected, current=path),
                             historical.ARCHIVE / "native_solver.cpp")
            with self.assertRaisesRegex(ValueError, "no current or pinned"):
                historical.matching_source("native_solver.cpp", "0" * 64, current=path)
            with self.assertRaisesRegex(ValueError, "unavailable"):
                historical.matching_source("native_solver.cpp", expected, current=path,
                                           archive=Path(directory) / "absent")

    def test_missing_tampered_or_redeclared_archive_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "archive"
            shutil.copytree(historical.ARCHIVE, archive)
            (archive / "cycle_native.py").write_text("# altered\n")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                historical.archived_builders(archive)
            manifest = json.loads((archive / "manifest.json").read_text())
            manifest["files_sha256"]["cycle_native.py"] = historical.digest(archive / "cycle_native.py")
            (archive / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "manifest differs"):
                historical.archived_builders(archive)
            shutil.copy2(historical.ARCHIVE / "manifest.json", archive / "manifest.json")
            (archive / "cycle_native.py").unlink()
            with self.assertRaisesRegex(ValueError, "unavailable"):
                historical.archived_builders(archive)

    def test_forged_generated_source_or_builder_hash_cannot_pass(self):
        manifest = json.loads((RESULTS / "large-sample.protocol.json").read_text())["build_manifest"]
        verify_large_build(manifest)
        for field in ("native_source", "generated_source", "builder", "observation_builder", "cycle_builder"):
            with self.subTest(field=field):
                altered = deepcopy(manifest)
                altered["source_hashes"][field] = "0" * 64
                with self.assertRaises(ValueError):
                    verify_large_build(altered)
        altered = deepcopy(manifest)
        altered["generated_source"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            verify_large_build(altered)

    def test_explicit_wrong_binary_is_not_excused_by_historical_sources(self):
        manifest = json.loads((RESULTS / "large-sample.protocol.json").read_text())["build_manifest"]
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "wrong-executable"
            binary.write_bytes(b"different executable")
            with self.assertRaisesRegex(ValueError, "binary checksum"):
                verify_large_build(manifest, binary)

    def test_independent_variant_verifier_preserves_base_profiles_and_adds_four(self):
        self.assertEqual(tuple(PROFILES), ("draw1_limited", "draw1_unlimited", "draw3_limited", "draw3_unlimited", "vegas"))
        self.assertEqual(len(ALL_PROFILES), 9)
        self.assertNotIn("vegas_rollback", ALL_PROFILES)
        for name in PROFILES:
            self.assertNotIn("allow_foundation_to_tableau", config_for(name))
            if name != "vegas":
                record = config_for(name + "_rollback")
                self.assertIs(record.pop("allow_foundation_to_tableau"), True)
                self.assertEqual(record, config_for(name))
        weights = {"recycle_pressure": 3, "waste_play_recycle_pressure": 2}
        self.assertEqual(normalized(weights, "draw3_unlimited_rollback"),
                         {"recycle_pressure": 0, "waste_play_recycle_pressure": 0})

    def test_progress_validation_recomputes_its_archived_protocol_sources(self):
        protocol = json.loads((RESULTS / "progress-validation.protocol.json").read_text())
        self.assertEqual(progress_validation.protocol_body(RESULTS),
                         {key: value for key, value in protocol.items() if key != "created_at_utc"})
        self.assertEqual(progress_validation.source_hashes(protocol["sources"]), protocol["sources"])
        forged = dict(protocol["sources"], observed_source_sha256="0" * 64)
        with self.assertRaises(ValueError):
            progress_validation.source_hashes(forged)


if __name__ == "__main__":
    unittest.main()
