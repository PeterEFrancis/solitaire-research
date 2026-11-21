"""Empirical eventual-win rates conditional on beginning another stock pass.

From original/::

    python3 -m brute_force.cycle_native
    python3 -m brute_force.cycle_study --collect
    python3 -m brute_force.cycle_study --check

Replays the original held-out attempts with the frozen full-information players.
Every original win and foundation-count byte and aggregate move/cutoff count
must match. Verification subsequently uses retained records, without a binary.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from solitaire.player import PARAMETER_NAMES
from . import cycle_native, progress_native
from .compare_policies import wilson_interval, write_report
from .progress_study import LABELS, digest, load_inputs
from .vegas_earnings import RESULTS


PROFILES = ("draw1_unlimited", "draw3_unlimited")
COLLECTION_FILE = "cycle-study.collection.json"
REPORT_FILE = "cycle-study.json"
DEFINITION = ("Stock passes begun: every deal starts in pass 1; each actual chosen recycle "
              "begins the next pass. A pass need not be completed. Counts are separate from "
              "the normalized unlimited-rule recycle field and never affect policy decisions.")


def decode_cycles(raw, sample_size, max_steps):
    if len(raw) != 2 * sample_size:
        raise ValueError("cycle output must contain exactly two bytes per indexed deal")
    cycles = [value for (value,) in struct.iter_unpack("<H", raw)]
    if not cycles or any(not 1 <= count <= max_steps + 1 for count in cycles):
        raise ValueError("cycle count outside initial-pass/move-budget range")
    return cycles


def cycle_curve(cycles, wins):
    if not cycles or len(cycles) != len(wins) or any(w not in (0, 1) for w in wins):
        raise ValueError("need equally sized cycle counts and binary outcomes")
    if any(not isinstance(c, int) or c < 1 for c in cycles):
        raise ValueError("stock pass counts must be positive integers")
    maximum = max(cycles)
    counts, winners = [0] * (maximum + 1), [0] * (maximum + 1)
    for count, won in zip(cycles, wins):
        counts[count] += 1
        winners[count] += won
    histogram = [{"cycles": count, "deals": counts[count], "wins": winners[count]}
                 for count in range(1, maximum + 1)]
    reached = won = 0
    rows = []
    for threshold in range(maximum, 0, -1):
        reached += counts[threshold]
        won += winners[threshold]
        rows.append({"threshold": threshold, "deals_reaching": reached, "wins": won,
                     "win_probability": won / reached,
                     "wilson_95_ci": list(wilson_interval(won, reached))})
    return list(reversed(rows)), histogram


def cycle_file(profile):
    return f"cycle-study-outcomes/{profile}.full.cycles.u16le.gz"


def verify_build(manifest, binary=None):
    hashes = {"source": digest(cycle_native.SOURCE.read_bytes()),
              "generated_source": digest(cycle_native.generate_source(cycle_native.SOURCE.read_text()).encode()),
              "builder": digest(Path(cycle_native.__file__).read_bytes()),
              "compiler_helper": digest(Path(progress_native.__file__).read_bytes())}
    if manifest.get("schema_version") != 1 or any(manifest[key]["sha256"] != value
                                                  for key, value in hashes.items()):
        raise ValueError("cycle build provenance differs from the frozen source or telemetry builder")
    if binary is not None:
        if digest(binary.read_bytes()) != manifest["binary"]["sha256"]:
            raise ValueError("cycle binary does not match build provenance")
        if digest(Path(manifest["generated_source"]["path"]).read_bytes()) != hashes["generated_source"]:
            raise ValueError("generated cycle source does not match build provenance")


def collect_profile(profile, binary, threads, manifest, results_dir):
    protocol, config, evaluation, weights, wins, foundations, source = load_inputs(profile, results_dir)
    if config["max_recycles"] is not None:
        raise ValueError("cycle study requires unlimited recycling")
    verify_build(manifest, binary)
    with tempfile.TemporaryDirectory(prefix="solitaire-cycles-") as directory:
        temp = Path(directory)
        command = [str(binary), "--n", "13", "--draw-count", str(config["draw_count"]),
                   "--max-recycles", "-1", "--model-only", "--model-max-steps",
                   str(protocol["options"]["max_steps"]), "--model-weights",
                   ",".join(format(weights[name], ".17g") for name in PARAMETER_NAMES),
                   "--benchmark-deals", str(len(wins)), "--benchmark-seed", str(protocol["seeds"]["test"]),
                   "--threads", str(threads), "--benchmark-outcomes", str(temp / "wins.u8"),
                   "--benchmark-foundations", str(temp / "foundations.u8"),
                   "--benchmark-cycles", str(temp / "cycles.u16le")]
        print(f"Replaying {len(wins):,} frozen {profile}/full attempts for stock passes…", flush=True)
        completed = subprocess.run(command, capture_output=True, text=True, check=True)
        fields = dict(line.split(" ", 1) for line in completed.stdout.splitlines())
        if (temp / "wins.u8").read_bytes() != wins or (temp / "foundations.u8").read_bytes() != foundations:
            raise ValueError("cycle telemetry changed an original win/foundation outcome")
        for field, expected in (("benchmark_deals", len(wins)), ("model_attempts", len(wins)),
                                ("model_wins", sum(wins)), ("exact_fallbacks", 0),
                                ("model_steps", evaluation["steps"]), ("model_cutoffs", evaluation["cutoffs"]),
                                ("model_foundation_cards", sum(foundations)),
                                ("model_foundation_cards_squared", sum(f * f for f in foundations)),
                                ("benchmark_cycles_bytes", 2 * len(wins))):
            if int(fields[field]) != expected:
                raise ValueError(f"cycle replay changed original {field}")
        raw = (temp / "cycles.u16le").read_bytes()
        cycles = decode_cycles(raw, len(wins), protocol["options"]["max_steps"])
        if sum(c - 1 for c in cycles) > evaluation["steps"]:
            raise ValueError("more selected recycles than played moves")
    compressed = gzip.compress(raw, mtime=0)
    path = results_dir / cycle_file(profile)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(compressed)
    print(f"Verified every original {profile} outcome; retained pass counts.", flush=True)
    return {"schema_version": 1, "complete": True, "variant": profile, "policy": "full", "config": config,
            "sample_size": len(wins), "test_seed": protocol["seeds"]["test"],
            "max_steps": protocol["options"]["max_steps"], "source": source,
            "cycles_file": cycle_file(profile), "cycles_sha256": digest(raw),
            "cycles_gzip_sha256": digest(compressed), "cycles_bytes": len(raw),
            "replay_matches_every_original_win_and_foundation_count": True,
            "model_steps": int(fields["model_steps"]), "cutoffs": int(fields["model_cutoffs"]),
            "exact_fallbacks": int(fields["exact_fallbacks"]),
            "native_elapsed_seconds": float(fields["elapsed_seconds"]), "threads": threads,
            "collected_at_utc": datetime.now(timezone.utc).isoformat(),
            "build_manifest": manifest, "binary_sha256": manifest["binary"]["sha256"]}


def collect(binary, threads, results_dir=RESULTS, manifest_path=None):
    binary = binary.resolve()
    manifest = json.loads((manifest_path or Path(str(binary) + ".build.json")).read_bytes())
    records = {profile: collect_profile(profile, binary, threads, manifest, results_dir) for profile in PROFILES}
    write_report(results_dir / COLLECTION_FILE, {"schema_version": 1, "complete": True, "variants": records})


def profile_report(profile, record, results_dir):
    protocol, config, evaluation, _, wins, _, source = load_inputs(profile, results_dir)
    expected = {"schema_version": 1, "complete": True, "variant": profile, "policy": "full", "config": config,
                "sample_size": len(wins), "test_seed": protocol["seeds"]["test"],
                "max_steps": protocol["options"]["max_steps"], "source": source,
                "cycles_file": cycle_file(profile), "cycles_bytes": len(wins) * 2,
                "replay_matches_every_original_win_and_foundation_count": True,
                "model_steps": evaluation["steps"], "cutoffs": evaluation["cutoffs"], "exact_fallbacks": 0}
    if any(record.get(key) != value for key, value in expected.items()):
        raise ValueError("cycle collection disagrees with frozen original study")
    verify_build(record["build_manifest"])
    if record["binary_sha256"] != record["build_manifest"]["binary"]["sha256"]:
        raise ValueError("cycle binary provenance mismatch")
    compressed = (results_dir / cycle_file(profile)).read_bytes()
    raw = gzip.decompress(compressed)
    if (digest(raw) != record["cycles_sha256"] or digest(compressed) != record["cycles_gzip_sha256"]
            or compressed[4:8] != b"\0" * 4):
        raise ValueError("cycle outcome checksum or fixed gzip timestamp mismatch")
    cycles = decode_cycles(raw, len(wins), protocol["options"]["max_steps"])
    if sum(c - 1 for c in cycles) > evaluation["steps"]:
        raise ValueError("cycle count exceeds aggregate move budget")
    rows, histogram = cycle_curve(cycles, wins)
    return {"variant": profile, "label": LABELS[profile], "policy": "full", "config": config,
            "sample_size": len(wins), "wins": sum(wins), "max_cycles": max(cycles),
            "test_seed": protocol["seeds"]["test"], "max_steps": protocol["options"]["max_steps"],
            "source": {**source, "cycles_file": cycle_file(profile), "cycles_sha256": digest(raw),
                       "cycles_gzip_sha256": digest(compressed)}, "rows": rows, "histogram": histogram}


def build_report(results_dir: Path = RESULTS):
    raw = (results_dir / COLLECTION_FILE).read_bytes()
    collection = json.loads(raw)
    if (collection.get("schema_version") != 1 or collection.get("complete") is not True
            or set(collection.get("variants", {})) != set(PROFILES)):
        raise ValueError("cycle collection must contain both completed unlimited profiles")
    return {"schema_version": 1, "collection_file": COLLECTION_FILE, "collection_sha256": digest(raw),
            "cycle_definition": DEFINITION,
            "estimand": "P(eventual win under this frozen policy | attempt begins at least stock pass k)",
            "counting": "Each attempt contributes once to each pass it begins. Both the denominator and "
                        "winning numerator are restricted to attempts reaching that pass. A win in an "
                        "earlier pass is absent from later-pass numerators; the curve need not be increasing.",
            "interpretation": "Descriptive selection among this player's attempts, not the effect of "
                              "choosing another recycle or a guarantee for a particular board.",
            "uncertainty": "Pointwise 95% Wilson intervals for fixed-policy conditional rates. "
                           "Successive thresholds reuse overlapping attempts; far-tail samples can be small.",
            "variants": {profile: profile_report(profile, collection["variants"][profile], results_dir)
                         for profile in PROFILES}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--binary", type=Path, default=Path("/private/tmp/solitaire-cycles-native"))
    parser.add_argument("--build-manifest", type=Path)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--results-dir", type=Path, default=RESULTS)
    args = parser.parse_args()
    if args.collect and args.check:
        parser.error("choose collection or verification")
    if args.threads < 1:
        parser.error("--threads must be positive")
    if args.collect:
        collect(args.binary, args.threads, args.results_dir, args.build_manifest)
    expected = build_report(args.results_dir)
    path = args.results_dir / REPORT_FILE
    if args.check:
        if json.loads(path.read_bytes()) != expected:
            parser.exit(1, "Cycle report differs from retained evidence.\n")
        print("Verified both cycle curves against retained passes and original held-out outcomes.")
    else:
        write_report(path, expected)
        print("Wrote", path)


if __name__ == "__main__":
    main()
