"""Collect fresh, paired-deal validation for previously fitted progress curves.

From original/::

    python3 -m brute_force.progress_validation --collect
    python3 -m brute_force.progress_validation --check

The five playing policies stay frozen. Validation counts never select or refit
their weights or the curve parameters. --check needs only retained records.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import json
import math
from pathlib import Path
import subprocess
import tempfile

from solitaire.player import PARAMETER_NAMES
from .compare_policies import write_report
from . import progress_native
from .historical_native import archived_builders, builder_hashes, matching_builder, matching_source
from .progress_study import LABELS, digest, policy, threshold_curve, validate_observed
from .variant_study import PROFILES, configuration
from .vegas_earnings import RESULTS


SEED = 2026112091
DEALS = 50_000
MAX_STEPS = 1000
PROTOCOL_FILE = "progress-validation.protocol.json"
REPORT_FILE = "progress-validation.json"
CANDIDATES = ["ordinary_logistic", "baseline_logistic", "baseline_gompertz",
              "baseline_reflected_gompertz", "baseline_probit", "baseline_beta_cdf",
              "survival_beta", "survival_weibull"]
OBSERVATION_DEFINITION = (
    "Cumulative distinct identities actually exposed: initial face-up tableau, later "
    "tableau reveals, foundations, and each waste top. Draw-three packet interiors "
    "are not counted until exposed. Memory persists through recycling and burial; "
    "model peeking and deductions are excluded."
)


def frozen_inputs(results_dir):
    raw = {name: (results_dir / f"variant-study.{name}.json").read_bytes()
           for name in ("protocol", "confirmation", "selected-policies")}
    original, confirmation, frozen = [json.loads(data) for data in raw.values()]
    hashes = {name + "_sha256": digest(data) for name, data in raw.items()}
    if not confirmation.get("complete") or not frozen.get("complete"):
        raise ValueError("original study and policy selection must be complete")
    if confirmation["frozen_policies_sha256"] != hashes["selected-policies_sha256"]:
        raise ValueError("frozen policies changed after original confirmation")
    if original["options"]["max_steps"] != MAX_STEPS or SEED in original["seeds"].values():
        raise ValueError("validation must preserve the move budget and use a fresh seed")
    matching_source("native_solver.cpp", original["native_source_sha256"], current=progress_native.SOURCE)
    policies = {}
    for profile in PROFILES:
        selected = frozen["variants"][profile]
        if (selected["config"] != configuration(profile)
                or confirmation["variants"][profile]["config"] != configuration(profile)):
            raise ValueError(f"rules changed for {profile}")
        weights = selected["policies"][policy(profile)]
        if set(weights) != set(PARAMETER_NAMES) or not all(math.isfinite(v) for v in weights.values()):
            raise ValueError(f"invalid frozen weights for {profile}")
        policies[profile] = weights
    return hashes, policies


def source_hashes(expected=None):
    builder = progress_native
    if expected is not None:
        requested = {"source": expected["native_source_sha256"],
                     "generated_source": expected["observed_source_sha256"],
                     "builder": expected["builder_sha256"]}
        builder = matching_builder("progress", progress_native, requested)
    hashes = builder_hashes("progress", builder)
    return {"native_source_sha256": hashes["source"],
            "observed_source_sha256": hashes["generated_source"],
            "builder_sha256": hashes["builder"]}


def verify_manifest(manifest, binary=None):
    expected = source_hashes({"native_source_sha256": manifest["source"]["sha256"],
                              "observed_source_sha256": manifest["generated_source"]["sha256"],
                              "builder_sha256": manifest["builder"]["sha256"]})
    if (manifest.get("schema_version") != 1
            or manifest["source"]["sha256"] != expected["native_source_sha256"]
            or manifest["generated_source"]["sha256"] != expected["observed_source_sha256"]
            or manifest["builder"]["sha256"] != expected["builder_sha256"]):
        raise ValueError("build manifest does not match the frozen source and telemetry builder")
    if binary is not None:
        if manifest["binary"]["sha256"] != digest(binary.read_bytes()):
            raise ValueError("binary differs from build manifest")
        generated = Path(manifest["generated_source"]["path"])
        if digest(generated.read_bytes()) != expected["observed_source_sha256"]:
            raise ValueError("retained generated native source differs from build manifest")
    return expected


def protocol_body(results_dir):
    hashes, _ = frozen_inputs(results_dir)
    original = json.loads((results_dir / "variant-study.protocol.json").read_bytes())
    protocol_path = results_dir / PROTOCOL_FILE
    if protocol_path.exists():
        # Recorded hashes select the version, then exact source and generated
        # text are independently recomputed; copied hashes cannot pass alone.
        sources = source_hashes(json.loads(protocol_path.read_bytes())["sources"])
    else:
        sources = source_hashes()
        if sources["native_source_sha256"] != original["native_source_sha256"]:
            historical = archived_builders().progress
            actual = builder_hashes("progress", historical)
            sources = {"native_source_sha256": actual["source"],
                       "observed_source_sha256": actual["generated_source"],
                       "builder_sha256": actual["builder"]}
    if sources["native_source_sha256"] != original["native_source_sha256"]:
        raise ValueError("validation telemetry must use the original playing source")
    return {
        "schema_version": 1,
        "purpose": "Fresh-deal validation of curve fits trained on the original 250000-deal "
                   "progress study. No playing-policy tuning and no curve refitting on validation.",
        "test_seed": SEED, "sample_size_per_variant": DEALS, "max_steps": MAX_STEPS,
        "profiles": list(PROFILES), "candidate_families": CANDIDATES,
        "policies": {profile: policy(profile) for profile in PROFILES},
        "configs": {profile: configuration(profile) for profile in PROFILES},
        "original_study": hashes, "sources": sources,
        "deal_generation": "Native benchmark shuffles: seed + index * 0x9e3779b97f4a7c15 "
                           "modulo 2^64, index 0 through 49999; identical indexed deals across profiles.",
        "curve_fit_restriction": "Candidate coefficients and any baseline win-rate parameter "
                                 "are frozen using original study data before inspecting fresh outcomes.",
        "counting": "One byte per deal for win, terminal foundation count, and terminal distinct "
                    "observed-card count. Counts are monotone, so terminal values are maxima.",
        "observation_definition": OBSERVATION_DEFINITION,
        "execution": "One model-only attempt per deal; no exact fallback, restarts, or foundation returns.",
        "uncertainty": "Validation thresholds overlap within deals; threshold counts are not independent.",
    }


def ensure_protocol(results_dir):
    expected = protocol_body(results_dir)
    path = results_dir / PROTOCOL_FILE
    if path.exists():
        protocol = json.loads(path.read_bytes())
        if {key: value for key, value in protocol.items() if key != "created_at_utc"} != expected:
            raise ValueError("existing validation protocol differs from this fixed experiment")
    else:
        protocol = {**expected, "created_at_utc": datetime.now(timezone.utc).isoformat()}
        write_report(path, protocol)
    return protocol


def validate_outcomes(arrays, counts):
    wins, foundations, observed = [arrays[key] for key in ("wins", "foundations", "observed")]
    if any(len(data) != DEALS for data in arrays.values()):
        raise ValueError("outcome byte counts differ from planned sample size")
    if any(w not in (0, 1) or f > 52 or bool(w) != (f == 52)
           for w, f in zip(wins, foundations)):
        raise ValueError("invalid win or foundation outcome")
    validate_observed(observed, wins, foundations)
    totals = {"benchmark_deals": DEALS, "model_attempts": DEALS, "model_wins": sum(wins),
              "model_foundation_cards": sum(foundations),
              "model_foundation_cards_squared": sum(f * f for f in foundations),
              "exact_fallbacks": 0,
              **{f"benchmark_{name}_bytes": DEALS for name in ("outcomes", "foundations", "observed")}}
    for field, expected in totals.items():
        if counts[field] != expected:
            raise ValueError(f"native aggregate or retained count mismatch: {field}")
    if not (0 <= counts["model_steps"] <= DEALS * MAX_STEPS
            and 0 <= counts["model_cutoffs"] <= DEALS - sum(wins)):
        raise ValueError("invalid move or cutoff count")


def outcome_file(profile, name):
    return f"progress-validation-outcomes/{profile}.{policy(profile)}.{name}.u8.gz"


def profile_report(profile, arrays, counters, retained, elapsed, threads):
    return {
        "schema_version": 1, "variant": profile, "label": LABELS[profile],
        "policy": policy(profile), "config": configuration(profile),
        "sample_size": DEALS, "wins": sum(arrays["wins"]), "test_seed": SEED,
        "max_steps": MAX_STEPS, "native_counters": counters, "outcomes": retained,
        "native_elapsed_seconds": elapsed, "threads": threads,
        "estimand": "P(eventual win under the fixed policy | attempt ever reaches at least threshold)",
        "curves": {
            "foundation": {"rows": threshold_curve(arrays["foundations"], arrays["wins"])},
            "observed": {"rows": threshold_curve(arrays["observed"], arrays["wins"], minimum=7)},
        },
    }


def collect_profile(profile, weights, binary, threads, results_dir):
    draw, recycles, splitting = PROFILES[profile]
    with tempfile.TemporaryDirectory(prefix="solitaire-progress-validation-") as directory:
        temp = Path(directory)
        command = [str(binary), "--n", "13", "--draw-count", str(draw), "--max-recycles",
                   str(-1 if recycles is None else recycles), "--model-only", "--model-max-steps",
                   str(MAX_STEPS), "--model-weights",
                   ",".join(format(weights[name], ".17g") for name in PARAMETER_NAMES),
                   "--benchmark-deals", str(DEALS), "--benchmark-seed", str(SEED), "--threads", str(threads),
                   "--benchmark-outcomes", str(temp / "wins.u8"),
                   "--benchmark-foundations", str(temp / "foundations.u8"),
                   "--benchmark-observed", str(temp / "observed.u8")]
        if not splitting:
            command.append("--no-tableau-splitting")
        print(f"Collecting {DEALS:,} fresh {profile}/{policy(profile)} attempts…", flush=True)
        run = subprocess.run(command, capture_output=True, text=True, check=True)
        fields = dict(line.split(" ", 1) for line in run.stdout.splitlines())
        counter_names = ("benchmark_deals", "model_attempts", "model_wins", "model_steps",
                         "model_foundation_cards", "model_foundation_cards_squared", "model_cutoffs",
                         "exact_fallbacks", "benchmark_outcomes_bytes", "benchmark_foundations_bytes",
                         "benchmark_observed_bytes")
        counters = {key: int(fields[key]) for key in counter_names}
        arrays = {key: (temp / f"{key}.u8").read_bytes() for key in ("wins", "foundations", "observed")}
        validate_outcomes(arrays, counters)
    retained = {}
    for name, raw in arrays.items():
        compressed = gzip.compress(raw, mtime=0)
        file = outcome_file(profile, name)
        path = results_dir / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(compressed)
        retained[name] = {"file": file, "sha256": digest(raw), "gzip_sha256": digest(compressed),
                          "bytes": len(raw)}
    print(f"Verified and retained all {DEALS:,} {profile} outcomes.", flush=True)
    return profile_report(profile, arrays, counters, retained, float(fields["elapsed_seconds"]), threads)


def collect(binary, threads, manifest_path, results_dir):
    if (results_dir / REPORT_FILE).exists():
        raise ValueError("validation report already exists; use --check to verify retained outcomes")
    protocol = ensure_protocol(results_dir)  # Written before any fresh deal is played.
    _, policies = frozen_inputs(results_dir)
    binary = binary.resolve()
    manifest = json.loads(manifest_path.read_bytes())
    if verify_manifest(manifest, binary) != protocol["sources"]:
        raise ValueError("collection build differs from the frozen validation protocol")
    records = {profile: collect_profile(profile, policies[profile], binary, threads, results_dir)
               for profile in PROFILES}
    report = {
        "schema_version": 1, "complete": True, "collected_at_utc": datetime.now(timezone.utc).isoformat(),
        "test_seed": SEED, "sample_size_per_variant": DEALS, "max_steps": MAX_STEPS,
        "protocol_file": PROTOCOL_FILE, "protocol_sha256": digest((results_dir / PROTOCOL_FILE).read_bytes()),
        "original_study": protocol["original_study"], "sources": protocol["sources"],
        "build_manifest": manifest, "binary_sha256": manifest["binary"]["sha256"],
        "observation_definition": OBSERVATION_DEFINITION, "variants": records,
    }
    write_report(results_dir / REPORT_FILE, report)
    check(results_dir)


def check(results_dir):
    protocol_path = results_dir / PROTOCOL_FILE
    protocol = json.loads(protocol_path.read_bytes())
    if {key: value for key, value in protocol.items() if key != "created_at_utc"} != protocol_body(results_dir):
        raise ValueError("retained validation protocol changed")
    report = json.loads((results_dir / REPORT_FILE).read_bytes())
    expected = {"schema_version": 1, "complete": True, "test_seed": SEED,
                "sample_size_per_variant": DEALS, "max_steps": MAX_STEPS,
                "protocol_file": PROTOCOL_FILE, "protocol_sha256": digest(protocol_path.read_bytes()),
                "original_study": protocol["original_study"], "sources": protocol["sources"],
                "observation_definition": OBSERVATION_DEFINITION}
    if any(report.get(key) != value for key, value in expected.items()) or set(report["variants"]) != set(PROFILES):
        raise ValueError("validation report differs from its frozen protocol")
    if verify_manifest(report["build_manifest"]) != protocol["sources"]:
        raise ValueError("report build differs from the frozen validation protocol")
    if report["binary_sha256"] != report["build_manifest"]["binary"]["sha256"]:
        raise ValueError("binary provenance mismatch")
    for profile, record in report["variants"].items():
        arrays = {}
        if set(record["outcomes"]) != {"wins", "foundations", "observed"}:
            raise ValueError("missing retained outcome array")
        for name, provenance in record["outcomes"].items():
            if provenance["file"] != outcome_file(profile, name):
                raise ValueError("unexpected outcome filename")
            compressed = (results_dir / provenance["file"]).read_bytes()
            raw = gzip.decompress(compressed)
            if (digest(compressed) != provenance["gzip_sha256"] or digest(raw) != provenance["sha256"]
                    or len(raw) != provenance["bytes"] or compressed[4:8] != b"\0" * 4):
                raise ValueError("retained outcome checksum, length, or gzip timestamp mismatch")
            arrays[name] = raw
        validate_outcomes(arrays, record["native_counters"])
        reconstructed = profile_report(profile, arrays, record["native_counters"], record["outcomes"],
                                       record["native_elapsed_seconds"], record["threads"])
        if record != reconstructed:
            raise ValueError(f"retained curves or metadata differ from reconstructed outcomes: {profile}")
    print("Verified frozen protocol, build provenance, every retained byte array, and all ten curves.")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--collect", action="store_true")
    action.add_argument("--check", action="store_true")
    action.add_argument("--protocol-only", action="store_true")
    parser.add_argument("--binary", type=Path, default=Path("/private/tmp/solitaire-progress-native"))
    parser.add_argument("--build-manifest", type=Path)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--results-dir", type=Path, default=RESULTS)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("--threads must be positive")
    if args.collect:
        collect(args.binary, args.threads, args.build_manifest or Path(str(args.binary) + ".build.json"),
                args.results_dir)
    elif args.check:
        check(args.results_dir)
    else:
        ensure_protocol(args.results_dir)
        print("Wrote or verified fixed validation protocol before outcome collection.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
