"""Enlarged, resumable evaluation of four new foundation-return variants.

From original/::

    python3 -m brute_force.large_sample_native --output /private/tmp/solitaire-rollback-native
    python3 -m brute_force.rollback_large_sample_study --collect
    python3 -m brute_force.rollback_large_sample_study --check

Primary and replication are independent indexed-deal streams. Profiles and
policies deliberately share indexed deals within each stream. Checkpoints are
validated before resuming; no old player is trained or reselected.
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
from . import large_sample_native
from .compare_policies import wilson_interval, write_report
from .cycle_study import cycle_curve, decode_cycles
from .progress_study import LABELS as BASE_LABELS, digest, threshold_curve, validate_observed
from .variant_study import ROLLBACK_PROFILES as PROFILES, configuration
from .vegas_earnings import RESULTS


REPORT_FILE = "rollback-large-sample-study.json"
PROTOCOL_FILE = "rollback-large-sample.protocol.json"
CHUNK_SIZE = 250000
MAX_STEPS = 1000
STREAMS = {"primary": {"seed": 2026121093, "deals": 2500000},
           "replication": {"seed": 2026121094, "deals": 500000}}
TIERS = ("headline", "scorecard")
GOLDEN = 0x9e3779b97f4a7c15
MODULUS = 1 << 64
ARRAYS = ("wins", "foundations", "observed", "cycles", "peak_foundations")
COUNTERS = ("benchmark_deals", "model_attempts", "model_wins", "model_steps",
            "model_foundation_cards", "model_foundation_cards_squared", "model_cutoffs",
            "exact_fallbacks", "benchmark_outcomes_bytes", "benchmark_foundations_bytes",
            "benchmark_observed_bytes", "benchmark_cycles_bytes", "benchmark_peak_foundations_bytes",
            "model_foundation_returns", "model_rollback_attempts")
LABELS = {profile: BASE_LABELS[profile.removesuffix("_rollback")] + " / foundation return"
          for profile in PROFILES}


def canonical_digest(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def family(tier, profile):
    return "full" if tier == "headline" else "simple_eight"


def chunk_seed(seed, start):
    return (seed + start * GOLDEN) % MODULUS


def streams_overlap(seed_a, count_a, seed_b, count_b):
    """Whether indexed uint64 RNG seeds intersect, not merely base-seed equality."""
    if not 0 < count_a < MODULUS or not 0 < count_b < MODULUS:
        raise ValueError("invalid stream lengths")
    offset = ((seed_b - seed_a) * pow(GOLDEN, -1, MODULUS)) % MODULUS
    return offset < count_a or MODULUS - offset < count_b


def frozen_inputs(results_dir):
    raw = {name: (results_dir / f"rollback-study.{name}.json").read_bytes()
           for name in ("protocol", "confirmation", "selected-policies")}
    old, confirmation, frozen = [json.loads(data) for data in raw.values()]
    hashes = {name + "_sha256": digest(data) for name, data in raw.items()}
    if not confirmation.get("complete") or not frozen.get("complete"):
        raise ValueError("original study and frozen policy selection must be complete")
    if confirmation["frozen_policies_sha256"] != hashes["selected-policies_sha256"]:
        raise ValueError("frozen policy file changed after original confirmation")
    if set(frozen["variants"]) != set(PROFILES) or set(confirmation["variants"]) != set(PROFILES):
        raise ValueError("rollback study must contain exactly the four non-Vegas return variants")
    if (old["native_source_sha256"] != digest(large_sample_native.SOURCE.read_bytes())
            or old["options"]["max_steps"] != MAX_STEPS):
        raise ValueError("playing engine or move budget changed since original study")
    policies = {}
    for tier in TIERS:
        policies[tier] = {}
        for profile in PROFILES:
            selected = frozen["variants"][profile]
            if (selected["config"] != configuration(profile)
                    or confirmation["variants"][profile]["config"] != configuration(profile)):
                raise ValueError("frozen variant rules changed")
            weights = selected["policies"][family(tier, profile)]
            if set(weights) != set(PARAMETER_NAMES) or not all(math.isfinite(v) for v in weights.values()):
                raise ValueError("invalid or incomplete frozen weights")
            policies[tier][profile] = weights
    return old, hashes, policies


def verify_build(manifest, binary=None):
    hashes = large_sample_native.source_hashes()
    if (manifest.get("schema_version") != 1 or manifest["source_hashes"] != hashes
            or manifest["generated_source"]["sha256"] != hashes["generated_source"]):
        raise ValueError("combined telemetry source/build provenance changed")
    if binary is not None:
        if digest(binary.read_bytes()) != manifest["binary"]["sha256"]:
            raise ValueError("combined telemetry binary checksum mismatch")
        if digest(Path(manifest["generated_source"]["path"]).read_bytes()) != hashes["generated_source"]:
            raise ValueError("retained generated telemetry source checksum mismatch")


def protocol_body(manifest, results_dir):
    old, hashes, policies = frozen_inputs(results_dir)
    verify_build(manifest)
    past = {name: {"seed": old["seeds"][name], "deals": old["options"][name + "_deals"]}
            for name in ("train", "validation", "test")}
    past["earlier_progress_validation"] = {"seed": 2026112091, "deals": 50000}
    past.update({"original_training": {"seed": 2026092601, "deals": 5000},
                 "original_validation": {"seed": 2026092602, "deals": 50000},
                 "original_confirmation": {"seed": 2026092699, "deals": 250000},
                 "original_large_primary": {"seed": 2026112093, "deals": 2500000},
                 "original_large_replication": {"seed": 2026112094, "deals": 500000},
                 "rollback_native_smoke": {"seed": 2026121000, "deals": 1000}})
    reference = list(past.items())
    separation = []
    for name, stream in STREAMS.items():
        for earlier_name, earlier in reference:
            if streams_overlap(stream["seed"], stream["deals"], earlier["seed"], earlier["deals"]):
                raise ValueError(f"indexed seed streams overlap: {name} and {earlier_name}")
            separation.append([name, earlier_name])
        reference.append((name, stream))
    return {"schema_version": 1,
            "purpose": "Enlarged empirical evaluation of all four frozen rollback headline players and all four "
                       "frozen eight-feature scorecards; no training, curve fitting, or policy selection.",
            "streams": STREAMS, "chunk_size": CHUNK_SIZE, "max_steps": MAX_STEPS,
            "profiles": list(PROFILES), "tiers": list(TIERS), "original_study": hashes,
            "policies": {tier: {profile: {"policy": family(tier, profile), "config": configuration(profile),
                                          "weights_sha256": canonical_digest(policies[tier][profile])}
                                for profile in PROFILES} for tier in TIERS},
            "build_manifest": manifest, "indexed_seed_multiplier": GOLDEN,
            "analysis_source_hashes": {
                name: digest(Path(__file__).with_name(name).read_bytes())
                for name in ("rollback_large_sample_study.py", "compare_policies.py",
                             "progress_study.py", "cycle_study.py")
            },
            "seed_formula": "(base_seed + index * indexed_seed_multiplier) modulo 2^64; chunks use "
                            "base_seed + start_index * multiplier, preserving one contiguous indexed stream.",
            "past_streams": past, "verified_nonoverlap_pairs": separation,
            "pairing": "Every current policy and rule profile shares the same indexed deals within a "
                       "stream. Primary and replication and recorded past streams have disjoint RNG seed indices.",
            "execution": "One model-only attempt per policy/deal, 1000 selected moves maximum, "
                         "no exact fallback or policy restarts. Headline players run before scorecards.",
            "retention": "Per indexed deal: uint8 win, uint8 final foundation count, uint8 maximum foundation count, uint8 distinct "
                         "observed identities, uint16 little-endian stock passes begun. Gzip mtime is zero.",
            "foundation_progress_measure": "maximum_during_attempt",
            "foundation_progress_definition": "Maximum simultaneous foundation occupancy during the attempt; terminal foundation occupancy is retained separately because rollback can lower it.",
            "observation_definition": "Distinct identities exposed in face-up tableau, foundations, or "
                                      "waste top; packet interiors count only when exposed, with perfect memory.",
            "cycle_definition": "Passes begun: initial pass is one; each actual selected recycle adds one.",
            "earnings_definition": "Not applicable: this study contains no Vegas game."}


def load_protocol(results_dir, manifest=None):
    path = results_dir / PROTOCOL_FILE
    if path.exists():
        protocol = json.loads(path.read_bytes())
        if manifest is not None and protocol["build_manifest"] != manifest:
            raise ValueError("existing protocol is tied to a different executable build")
        expected = protocol_body(protocol["build_manifest"], results_dir)
        if {k: v for k, v in protocol.items() if k != "created_at_utc"} != expected:
            raise ValueError("large-sample protocol or its inputs changed")
    else:
        if manifest is None:
            raise ValueError("missing large-sample protocol")
        protocol = {**protocol_body(manifest, results_dir),
                    "created_at_utc": datetime.now(timezone.utc).isoformat()}
        write_report(path, protocol)
    return protocol, digest(path.read_bytes())


def chunk_file(tier, split, profile, start):
    return f"rollback-large-sample-checkpoints/{tier}.{split}.{profile}.{start:07d}.json"


def array_file(tier, split, profile, start, name):
    encoding = "u16le" if name == "cycles" else "u8"
    return f"rollback-large-sample-outcomes/{tier}.{split}.{profile}.{start:07d}.{name}.{encoding}.gz"


def chunk_identity(tier, split, profile, start, protocol_hash, protocol):
    stream = STREAMS[split]
    return {"schema_version": 1, "complete": True, "tier": tier, "split": split, "variant": profile,
            "policy": family(tier, profile), "config": configuration(profile), "start_index": start,
            "sample_size": min(CHUNK_SIZE, stream["deals"] - start),
            "base_seed": stream["seed"], "chunk_seed": chunk_seed(stream["seed"], start),
            "max_steps": MAX_STEPS, "protocol_sha256": protocol_hash,
            "selected_policies_sha256": protocol["original_study"]["selected-policies_sha256"],
            "frozen_weights_sha256": protocol["policies"][tier][profile]["weights_sha256"],
            "binary_sha256": protocol["build_manifest"]["binary"]["sha256"]}


def validate_arrays(arrays, counters, size, config):
    if config.get("allow_foundation_to_tableau") is not True:
        raise ValueError("return study requires the explicit enabled foundation-return rule")
    wins, foundations, observed = [arrays[name] for name in ARRAYS[:3]]
    if any(len(arrays[name]) != size for name in ARRAYS[:3]):
        raise ValueError("per-deal byte count differs from planned chunk size")
    if any(w not in (0, 1) or f > 52 or bool(w) != (f == 52) for w, f in zip(wins, foundations)):
        raise ValueError("invalid win/foundation outcome")
    peaks = arrays["peak_foundations"]
    if (len(peaks) != size or any(not f <= p <= 52 or bool(w) != (p == 52)
                                  for w, f, p in zip(wins, foundations, peaks))):
        raise ValueError("maximum foundation counts conflict with terminal outcomes")
    validate_observed(observed, wins, peaks)
    cycles = decode_cycles(arrays["cycles"], size, MAX_STEPS)
    limit = config["max_recycles"]
    if limit is not None and any(c > limit + 1 for c in cycles):
        raise ValueError("stock passes exceed rule-specific limit")
    expected = {"benchmark_deals": size, "model_attempts": size, "model_wins": sum(wins),
                "model_foundation_cards": sum(foundations),
                "model_foundation_cards_squared": sum(f * f for f in foundations),
                "exact_fallbacks": 0, "benchmark_outcomes_bytes": size,
                "benchmark_foundations_bytes": size, "benchmark_observed_bytes": size,
                "benchmark_cycles_bytes": size * 2, "benchmark_peak_foundations_bytes": size}
    if any(counters.get(key) != value for key, value in expected.items()):
        raise ValueError("native aggregates disagree with retained indexed outcomes")
    if not (0 <= counters["model_steps"] <= size * MAX_STEPS
            and 0 <= counters["model_cutoffs"] <= size - sum(wins)
            and counters["model_cutoffs"] * MAX_STEPS <= counters["model_steps"]
            and counters["model_foundation_cards"] <= counters["model_steps"]
            and sum(c - 1 for c in cycles) <= counters["model_steps"]):
        raise ValueError("invalid move, cutoff, or recycle aggregate")
    if not (0 <= counters["model_rollback_attempts"] <= size
            and counters["model_rollback_attempts"] <= counters["model_foundation_returns"] <= counters["model_steps"]):
        raise ValueError("invalid foundation-return telemetry")
    if (sum(p > f for p, f in zip(peaks, foundations)) > counters["model_rollback_attempts"]
            or sum(p - f for p, f in zip(peaks, foundations)) > counters["model_foundation_returns"]):
        raise ValueError("foundation decreases exceed recorded return moves or attempts")
    return cycles


def verify_chunk(record, expected, results_dir):
    if any(record.get(key) != value for key, value in expected.items()) or set(record["outcomes"]) != set(ARRAYS):
        raise ValueError("checkpoint differs from fixed study protocol")
    arrays = {}
    for name, provenance in record["outcomes"].items():
        filename = array_file(expected["tier"], expected["split"], expected["variant"], expected["start_index"], name)
        if provenance["file"] != filename:
            raise ValueError("unexpected retained outcome filename")
        compressed = (results_dir / filename).read_bytes()
        raw = gzip.decompress(compressed)
        if (digest(compressed) != provenance["gzip_sha256"] or digest(raw) != provenance["sha256"]
                or len(raw) != provenance["bytes"] or compressed[4:8] != b"\0" * 4):
            raise ValueError("retained outcome hash, length, or gzip timestamp mismatch")
        arrays[name] = raw
    validate_arrays(arrays, record["native_counters"], expected["sample_size"], expected["config"])
    return arrays


def collect_chunk(expected, weights, binary, threads, results_dir):
    config = expected["config"]
    if digest(binary.read_bytes()) != expected.get("binary_sha256"):
        raise ValueError("frozen native executable changed before chunk collection")
    with tempfile.TemporaryDirectory(prefix="solitaire-large-") as directory:
        temp = Path(directory)
        command = [str(binary), "--n", "13", "--draw-count", str(config["draw_count"]),
                   "--max-recycles", str(-1 if config["max_recycles"] is None else config["max_recycles"]),
                   "--model-only", "--model-max-steps", str(MAX_STEPS), "--model-weights",
                   ",".join(format(weights[name], ".17g") for name in PARAMETER_NAMES),
                   "--benchmark-deals", str(expected["sample_size"]),
                   "--benchmark-seed", str(expected["chunk_seed"]), "--threads", str(threads),
                   "--benchmark-outcomes", str(temp / "wins"),
                   "--benchmark-foundations", str(temp / "foundations"),
                   "--benchmark-observed", str(temp / "observed"),
                   "--benchmark-cycles", str(temp / "cycles"),
                   "--benchmark-peak-foundations", str(temp / "peak_foundations"),
                   "--allow-foundation-to-tableau"]
        if not config["allow_tableau_stack_splitting"]:
            command.append("--no-tableau-splitting")
        completed = subprocess.run(command, capture_output=True, text=True, check=True)
        if digest(binary.read_bytes()) != expected["binary_sha256"]:
            raise ValueError("frozen native executable changed during chunk collection")
        fields = dict(line.split(" ", 1) for line in completed.stdout.splitlines())
        if (fields.get("allow_foundation_to_tableau") != "1"
                or int(fields["draw_count"]) != config["draw_count"]
                or int(fields["max_recycles"]) != (-1 if config["max_recycles"] is None else config["max_recycles"])
                or fields.get("allow_tableau_stack_splitting") != "1"):
            raise ValueError("native benchmark rules disagree with the frozen return profile")
        counters = {name: int(fields[name]) for name in COUNTERS}
        arrays = {name: (temp / name).read_bytes() for name in ARRAYS}
        validate_arrays(arrays, counters, expected["sample_size"], config)
    outcomes = {}
    for name, raw in arrays.items():
        filename = array_file(expected["tier"], expected["split"], expected["variant"], expected["start_index"], name)
        path = results_dir / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        compressed = gzip.compress(raw, mtime=0)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_bytes(compressed)
        temporary.replace(path)
        outcomes[name] = {"file": filename, "sha256": digest(raw), "gzip_sha256": digest(compressed), "bytes": len(raw)}
    return {**expected, "outcomes": outcomes, "native_counters": counters,
            "collected_at_utc": datetime.now(timezone.utc).isoformat(),
            "elapsed_seconds": float(fields["elapsed_seconds"]), "threads": threads}


def collect(binary, threads, results_dir=RESULTS, manifest_path=None):
    binary = binary.resolve()
    manifest = json.loads((manifest_path or Path(str(binary) + ".build.json")).read_bytes())
    verify_build(manifest, binary)
    protocol, protocol_hash = load_protocol(results_dir, manifest)
    _, _, policies = frozen_inputs(results_dir)
    finished = 0
    for tier in TIERS:
        for split, stream in STREAMS.items():
            for profile in PROFILES:
                for start in range(0, stream["deals"], CHUNK_SIZE):
                    expected = chunk_identity(tier, split, profile, start, protocol_hash, protocol)
                    path = results_dir / chunk_file(tier, split, profile, start)
                    description = f"{tier}/{split}/{profile} [{start:,}, {start + expected['sample_size']:,})"
                    if path.exists():
                        verify_chunk(json.loads(path.read_bytes()), expected, results_dir)
                        print("Verified existing", description, flush=True)
                    else:
                        print("Collecting", description, flush=True)
                        record = collect_chunk(expected, policies[tier][profile], binary, threads, results_dir)
                        write_report(path, record)
                        verify_chunk(record, expected, results_dir)
                        print("Retained", description, flush=True)
                    finished += expected["sample_size"]
                    print(f"Verified {finished:,} / 24,000,000 planned attempts.", flush=True)


def variant_report(tier, split, profile, protocol, protocol_hash, results_dir):
    chunks, arrays, counters = [], {name: bytearray() for name in ARRAYS}, {name: 0 for name in COUNTERS}
    for start in range(0, STREAMS[split]["deals"], CHUNK_SIZE):
        filename = chunk_file(tier, split, profile, start)
        raw = (results_dir / filename).read_bytes()
        record = json.loads(raw)
        expected = chunk_identity(tier, split, profile, start, protocol_hash, protocol)
        part = verify_chunk(record, expected, results_dir)
        for name in ARRAYS:
            arrays[name].extend(part[name])
        for name in COUNTERS:
            counters[name] += record["native_counters"][name]
        chunks.append({"file": filename, "sha256": digest(raw), "start_index": start,
                       "sample_size": expected["sample_size"]})
    size = STREAMS[split]["deals"]
    cycles = validate_arrays(arrays, counters, size, configuration(profile))
    wins, foundations, observed = [arrays[name] for name in ARRAYS[:3]]
    peaks = arrays["peak_foundations"]
    rows, histogram = cycle_curve(cycles, wins)
    return {"variant": profile, "label": LABELS[profile], "policy": family(tier, profile),
            "config": configuration(profile), "sample_size": size, "wins": sum(wins),
            "win_probability": sum(wins) / size, "win_wilson_95_ci": list(wilson_interval(sum(wins), size)),
            "test_seed": STREAMS[split]["seed"], "max_steps": MAX_STEPS,
            "total_steps": counters["model_steps"], "cutoffs": counters["model_cutoffs"],
            "exact_fallbacks": counters["exact_fallbacks"],
            "foundation_cards_total": counters["model_foundation_cards"],
            "foundation_cards_squared_total": counters["model_foundation_cards_squared"],
            "mean_foundations": counters["model_foundation_cards"] / size,
            "foundation_progress_measure": "maximum_during_attempt",
            "mean_peak_foundations": sum(peaks) / size,
            "peak_exceeds_final_attempts": sum(p > f for p, f in zip(peaks, foundations)),
            "foundation_return_moves": counters["model_foundation_returns"],
            "foundation_return_attempts": counters["model_rollback_attempts"],
            "selected_policies_sha256": protocol["original_study"]["selected-policies_sha256"],
            "frozen_weights_sha256": protocol["policies"][tier][profile]["weights_sha256"],
            "chunks": chunks,
            "curves": {"foundation": {"rows": threshold_curve(peaks, wins)},
                       "observed": {"rows": threshold_curve(observed, wins, minimum=7)}},
            "cycles": {"rows": rows, "histogram": histogram, "max_cycles": max(cycles)}}


def build_report(results_dir: Path = RESULTS):
    protocol, protocol_hash = load_protocol(results_dir)
    datasets = {}
    for split, stream in STREAMS.items():
        variants = {}
        for profile in PROFILES:
            headline = variant_report("headline", split, profile, protocol, protocol_hash, results_dir)
            headline["scorecard"] = variant_report("scorecard", split, profile, protocol, protocol_hash, results_dir)
            variants[profile] = headline
        datasets[split] = {"sample_size_per_variant": stream["deals"], "test_seed": stream["seed"], "variants": variants}
    return {"schema_version": 1, "complete": True, "protocol_file": PROTOCOL_FILE,
            "protocol_sha256": protocol_hash, "original_study": protocol["original_study"],
            "source_hashes": protocol["build_manifest"]["source_hashes"],
            "binary_sha256": protocol["build_manifest"]["binary"]["sha256"],
            "total_attempts": sum(s["deals"] for s in STREAMS.values()) * len(PROFILES) * len(TIERS),
            "interpretation": "Frozen single-attempt players and eight-feature scorecards; primary and "
                              "replication are separate. Pointwise Wilson intervals describe conditional "
                              "rates, not individual-board guarantees or causal effects of progress.",
            "observation_definition": protocol["observation_definition"],
            "foundation_progress_measure": protocol["foundation_progress_measure"],
            "cycle_definition": protocol["cycle_definition"], **datasets}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--binary", type=Path, default=Path("/private/tmp/solitaire-rollback-native"))
    parser.add_argument("--build-manifest", type=Path)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--results-dir", type=Path, default=RESULTS)
    args = parser.parse_args()
    if args.collect and args.check:
        parser.error("choose collection or verification")
    if args.threads < 1:
        parser.error("threads must be positive")
    if args.collect:
        collect(args.binary, args.threads, args.results_dir, args.build_manifest)
    expected = build_report(args.results_dir)
    path = args.results_dir / REPORT_FILE
    if args.check:
        if json.loads(path.read_bytes()) != expected:
            parser.exit(1, "Large-sample report differs from retained outcomes.\n")
        print("Verified all 24,000,000 attempts, both independent streams, and every reported statistic.")
    else:
        write_report(path, expected)
        print("Wrote", path)


if __name__ == "__main__":
    main()
