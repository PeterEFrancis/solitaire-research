"""Conditional success curves for all five frozen confirmation players.

From original/, collect the additional observation counts once with::

    python3 -m brute_force.progress_native --output /tmp/solitaire-progress
    python3 -m brute_force.progress_study --collect --binary /tmp/solitaire-progress

Collection must reproduce every saved win and foundation-count byte. No policy
is fitted or selected. Subsequent generation and --check use retained records.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import tempfile

from solitaire.player import PARAMETER_NAMES
from .compare_policies import wilson_interval, write_report
from .vegas_earnings import RESULTS, read_foundations
from .variant_study import PROFILES, configuration
from . import progress_native
from .historical_native import builder_hashes, matching_builder


COLLECTION_FILE = "progress-study.collection.json"
REPORT_FILE = "progress-study.json"
LABELS = {"draw1_limited": "Draw one / four passes", "draw1_unlimited": "Draw one / unlimited",
          "draw3_limited": "Draw three / four passes", "draw3_unlimited": "Draw three / unlimited",
          "vegas": "Vegas / one pass"}


def policy(profile):
    return "profit" if profile == "vegas" else "full"


def observed_file(profile):
    return f"variant-study-outcomes/{profile}.{policy(profile)}.observed.u8.gz"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def threshold_curve(maxima: bytes, wins: bytes, minimum: int = 0) -> list[dict]:
    """Each attempt contributes once to each threshold it actually reaches."""
    if not maxima or len(maxima) != len(wins):
        raise ValueError("need equally sized, nonempty per-deal arrays")
    if not 0 <= minimum <= 52 or any(not minimum <= v <= 52 for v in maxima):
        raise ValueError("invalid per-deal maximum")
    if any(w not in (0, 1) for w in wins):
        raise ValueError("wins must be binary")
    counts, winners = [0] * 53, [0] * 53
    for maximum, won in zip(maxima, wins):
        counts[maximum] += 1
        winners[maximum] += won
    rows = []
    for threshold in range(minimum, 53):
        reached, won = sum(counts[threshold:]), sum(winners[threshold:])
        rows.append({
            "threshold": threshold, "deals_reaching": reached, "wins": won,
            "win_probability": won / reached if reached else None,
            "wilson_95_ci": list(wilson_interval(won, reached)) if reached else None,
        })
    return rows


def load_inputs(profile, results_dir: Path = RESULTS):
    raw = {kind: (results_dir / f"variant-study.{kind}.json").read_bytes()
           for kind in ("protocol", "confirmation", "selected-policies")}
    protocol, confirmation, frozen = (json.loads(raw[k]) for k in raw)
    if not confirmation.get("complete") or not frozen.get("complete"):
        raise ValueError("study records must be complete")
    if confirmation["frozen_policies_sha256"] != digest(raw["selected-policies"]):
        raise ValueError("frozen policies changed after confirmation")
    variant, selected = confirmation["variants"][profile], frozen["variants"][profile]
    if variant["config"] != configuration(profile) or selected["config"] != configuration(profile):
        raise ValueError("rules differ from the frozen variant")
    evaluation = variant["evaluations"][policy(profile)]
    foundations, provenance = read_foundations(evaluation, results_dir)
    wins = gzip.decompress((results_dir / evaluation["wins_file"]).read_bytes())
    if (digest(wins) != evaluation["wins_sha256"] or len(wins) != len(foundations)
            or any(w not in (0, 1) or bool(w) != (f == 52) for w, f in zip(wins, foundations))):
        raise ValueError("saved wins do not match foundation outcomes")
    if len(wins) != protocol["options"]["test_deals"]:
        raise ValueError("sample size differs from protocol")
    weights = selected["policies"][policy(profile)]
    if set(weights) != set(PARAMETER_NAMES):
        raise ValueError("incomplete frozen policy")
    source = {
        **{kind + "_sha256": digest(data) for kind, data in raw.items()},
        "wins_file": evaluation["wins_file"], "wins_sha256": digest(wins),
        "foundations_file": provenance["foundations_file"],
        "foundations_sha256": digest(foundations),
    }
    return protocol, variant["config"], evaluation, weights, wins, foundations, source


def validate_observed(observed: bytes, wins: bytes, foundations: bytes) -> None:
    if len(observed) != len(wins) or len(observed) != len(foundations) or not observed:
        raise ValueError("observation outcomes must match the saved sample")
    if any(not 7 <= r <= 52 or r < f or (w and r != 52)
           for r, w, f in zip(observed, wins, foundations)):
        raise ValueError("invalid observed count or winning attempt missing observed cards")


def collect_profile(profile, binary, threads, manifest, results_dir):
    protocol, config, evaluation, weights, wins, foundations, source = load_inputs(profile, results_dir)
    draw, recycles, splitting = PROFILES[profile]
    binary = binary.resolve()
    expected_hashes = {name: manifest[name]["sha256"] for name in ("source", "generated_source", "builder")}
    builder = matching_builder("progress", progress_native, expected_hashes)
    hashes = builder_hashes("progress", builder)
    base_digest, generated_digest = hashes["source"], hashes["generated_source"]
    binary_digest = digest(binary.read_bytes())
    if (manifest["source"]["sha256"] != base_digest
            or manifest["generated_source"]["sha256"] != generated_digest
            or manifest["binary"]["sha256"] != binary_digest):
        raise ValueError("build manifest does not match current sources and replay binary")
    with tempfile.TemporaryDirectory(prefix="solitaire-progress-") as directory:
        temp = Path(directory)
        command = [str(binary), "--n", "13", "--draw-count", str(draw),
                   "--max-recycles", str(-1 if recycles is None else recycles),
                   "--model-only", "--model-max-steps",
                   str(protocol["options"]["max_steps"]), "--model-weights",
                   ",".join(format(weights[name], ".17g") for name in PARAMETER_NAMES),
                   "--benchmark-deals", str(len(wins)), "--benchmark-seed", str(protocol["seeds"]["test"]),
                   "--threads", str(threads), "--benchmark-outcomes", str(temp / "wins.u8"),
                   "--benchmark-foundations", str(temp / "foundations.u8"),
                   "--benchmark-observed", str(temp / "observed.u8")]
        if not splitting:
            command.append("--no-tableau-splitting")
        print(f"Replaying {len(wins):,} frozen {profile}/{policy(profile)} attempts on {threads} threads…", flush=True)
        completed = subprocess.run(command, capture_output=True, text=True, check=True)
        fields = dict(line.split(" ", 1) for line in completed.stdout.splitlines())
        if ((temp / "wins.u8").read_bytes() != wins
                or (temp / "foundations.u8").read_bytes() != foundations):
            raise ValueError("replay changed at least one original outcome; results not saved")
        for field, expected in (("benchmark_deals", len(wins)), ("model_attempts", len(wins)),
                                ("model_wins", sum(wins)), ("exact_fallbacks", 0),
                                ("model_steps", evaluation["steps"]),
                                ("model_cutoffs", evaluation["cutoffs"])):
            if int(fields[field]) != expected:
                raise ValueError(f"replay disagrees with original {field}")
        observed = (temp / "observed.u8").read_bytes()
        validate_observed(observed, wins, foundations)
    destination = results_dir / observed_file(profile)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(gzip.compress(observed, mtime=0))
    record = {
        "schema_version": 1, "complete": True, "policy": policy(profile), "variant": profile,
        "collected_at_utc": datetime.now(timezone.utc).isoformat(),
        "sample_size": len(wins), "test_seed": protocol["seeds"]["test"],
        "max_steps": protocol["options"]["max_steps"], "config": config,
        "source": source, "observed_file": observed_file(profile), "observed_sha256": digest(observed),
        "replay_matches_every_original_win_and_foundation_count": True,
        "model_steps": int(fields["model_steps"]), "cutoffs": int(fields["model_cutoffs"]),
        "native_elapsed_seconds": float(fields["elapsed_seconds"]), "threads": threads,
        "platform": platform.platform(), "binary_sha256": binary_digest,
        "native_source_sha256": base_digest, "observed_source_sha256": generated_digest,
        "build_manifest": manifest,
        "observation_definition": "Cumulative distinct identities actually exposed: initial face-up tableau, "
        "later tableau reveals, foundations, and each waste top. Draw-three packet interiors are not counted "
        "until exposed. Memory persists through recycling and burial; model peeking and deductions are excluded.",
    }
    print(f"{profile}: matched all {len(wins):,} original outcomes; retained observed-card counts.", flush=True)
    return record


def collect(binary: Path, threads: int, results_dir: Path = RESULTS, *, build_manifest: Path | None = None):
    binary = binary.resolve()
    manifest = json.loads((build_manifest or Path(str(binary) + ".build.json")).read_text())
    records = {profile: collect_profile(profile, binary, threads, manifest, results_dir) for profile in PROFILES}
    write_report(results_dir / COLLECTION_FILE, {"schema_version": 1, "complete": True, "variants": records})


def profile_report(profile, collection, results_dir):
    protocol, config, evaluation, _, wins, foundations, source = load_inputs(profile, results_dir)
    if (collection.get("schema_version") != 1 or collection.get("complete") is not True
            or collection.get("source") != source or collection.get("config") != config
            or collection.get("policy") != policy(profile) or collection.get("variant") != profile
            or collection.get("sample_size") != len(wins)
            or collection.get("test_seed") != protocol["seeds"]["test"]
            or collection.get("max_steps") != protocol["options"]["max_steps"]
            or collection.get("model_steps") != evaluation["steps"]
            or collection.get("cutoffs") != evaluation["cutoffs"]
            or collection.get("replay_matches_every_original_win_and_foundation_count") is not True
            or collection.get("observed_file") != observed_file(profile)):
        raise ValueError("observation collection does not match the frozen study")
    manifest = collection["build_manifest"]
    expected_hashes = {name: manifest[name]["sha256"] for name in ("source", "generated_source", "builder")}
    builder = matching_builder("progress", progress_native, expected_hashes)
    hashes = builder_hashes("progress", builder)
    if (collection["native_source_sha256"] != hashes["source"]
            or collection["observed_source_sha256"] != hashes["generated_source"]
            or manifest["source"]["sha256"] != collection["native_source_sha256"]
            or manifest["generated_source"]["sha256"] != collection["observed_source_sha256"]
            or manifest["binary"]["sha256"] != collection["binary_sha256"]):
        raise ValueError("recorded build provenance differs from observation sources")
    observed = gzip.decompress((results_dir / observed_file(profile)).read_bytes())
    if digest(observed) != collection["observed_sha256"]:
        raise ValueError("observation outcome checksum mismatch")
    validate_observed(observed, wins, foundations)
    return {
        "schema_version": 1, "sample_size": len(wins), "wins": sum(wins),
        "variant": profile, "label": LABELS[profile], "policy": policy(profile), "config": config,
        "test_seed": protocol["seeds"]["test"], "max_steps": protocol["options"]["max_steps"],
        "source": {**source, "observed_file": observed_file(profile), "observed_sha256": digest(observed)},
        "estimand": "P(eventual win under this fixed policy | attempt ever reaches at least threshold)",
        "counting": "Each attempt appears once per threshold. Both recorded counts are monotone, "
        "so terminal counts equal maxima. Initial observed count is seven.",
        "observation_definition": collection["observation_definition"],
        "interpretation": "All winners reach every threshold, so each curve must be nondecreasing "
        "by construction. Association among selected attempts, not a causal effect or a claim of "
        "optimal or human performance. Foundation threshold 52 is already a win; observing 52 cards is not.",
        "uncertainty": "Pointwise 95% Wilson intervals for fixed-policy conditional proportions under "
        "IID-uniform interpretation of seeded shuffles; thresholds overlap, not simultaneous bands.",
        "curves": {
            "foundation": {"rows": threshold_curve(foundations, wins)},
            "observed": {"rows": threshold_curve(observed, wins, minimum=7)},
        },
    }


def build_report(results_dir: Path = RESULTS):
    raw = (results_dir / COLLECTION_FILE).read_bytes()
    collection = json.loads(raw)
    if (collection.get("schema_version") != 1 or collection.get("complete") is not True
            or set(collection.get("variants", {})) != set(PROFILES)):
        raise ValueError("collection must contain all five completed variants")
    return {"schema_version": 1, "collection_file": COLLECTION_FILE, "collection_sha256": digest(raw),
            "variants": {profile: profile_report(profile, collection["variants"][profile], results_dir)
                         for profile in PROFILES}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--binary", type=Path, default=Path(tempfile.gettempdir()) / "solitaire-progress")
    parser.add_argument("--build-manifest", type=Path, help="Defaults to BINARY.build.json")
    parser.add_argument("--threads", type=int, default=8)
    args = parser.parse_args()
    if args.collect and args.check:
        parser.error("choose collection or verification")
    if args.threads < 1:
        parser.error("threads must be positive")
    if args.collect:
        collect(args.binary, args.threads, build_manifest=args.build_manifest)
    expected = build_report()
    path = RESULTS / REPORT_FILE
    if args.check:
        if json.loads(path.read_text()) != expected:
            parser.exit(1, "Progress report is stale. Run python3 -m brute_force.progress_study.\n")
        print("All progress curves match retained observations and frozen confirmation outcomes.")
    else:
        write_report(path, expected)
        print("Wrote", path)


if __name__ == "__main__":
    main()
