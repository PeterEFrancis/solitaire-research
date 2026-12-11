"""Reproduce the exact deal-family results and an independent native audit."""

from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time

from .blocker_counting import bonferroni_components
from .foundation_counting import bounded_partitions, braid_count, foundation_only_count
from .resource_blockers import resource_components
from .standard_bounds import direct_foundation_win_lower_bound


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rational_record(value: Fraction) -> dict:
    return {"numerator": str(value.numerator), "denominator": str(value.denominator), "value": float(value)}


def build_auditor(binary: Path, source_name: str = "foundation_audit.cpp") -> dict:
    compiler = shutil.which("clang++") or shutil.which("g++") or shutil.which("c++")
    if compiler is None:
        raise RuntimeError("a C++17 compiler is required for the independent audit")
    command = [compiler, "-std=c++17", "-O3", "-pthread"]
    if platform.system() == "Darwin":
        sdk = Path(subprocess.check_output(["xcrun", "--show-sdk-path"], text=True).strip())
        command += ["-isysroot", str(sdk)]
        headers = sdk / "usr/include/c++/v1"
        if headers.is_dir():
            command += ["-isystem", str(headers)]
    command += [str(HERE / source_name), "-o", str(binary)]
    subprocess.run(command, check=True)
    return {
        "command": command,
        "compiler_version": subprocess.check_output([compiler, "--version"], text=True).strip(),
        "binary_sha256": digest(binary),
    }


def run_study(games: int, seed: int, threads: int) -> dict:
    if games < 1 or threads < 1:
        raise ValueError("games and threads must be positive")
    started = time.perf_counter()
    print("Computing the exact foundation-only count", flush=True)
    count_started = time.perf_counter()
    foundation = foundation_only_count()
    foundation["elapsed_seconds"] = time.perf_counter() - count_started
    probability = Fraction(int(foundation["probability_numerator"]), int(foundation["probability_denominator"]))
    catalan = math.comb(48, 24) // 25
    finite_pass = probability * Fraction(catalan, math.factorial(24))
    old_lower = direct_foundation_win_lower_bound()

    print("Computing exact blocker intersection sums", flush=True)
    bound_started = time.perf_counter()
    first, second = bonferroni_components()
    resource_first, resource_cross, resource_pairs = resource_components()
    loss_lower = first - second + resource_first - resource_cross - resource_pairs
    blocker = {
        "event_count": 88,
        "pair_intersections": 3828,
        "first_sum": rational_record(first + resource_first),
        "second_sum": rational_record(second + resource_cross + resource_pairs),
        "baseline_loss_lower": rational_record(first - second),
        "resource_extension": {
            "first_sum": rational_record(resource_first),
            "old_new_intersection_sum": rational_record(resource_cross),
            "new_new_intersection_sum": rational_record(resource_pairs),
        },
        "loss_lower": rational_record(loss_lower),
        "solvability_upper": rational_record(1 - loss_lower),
        "elapsed_seconds": time.perf_counter() - bound_started,
        "scope": "one-card, two-column twin, and same-column shared-resource locks; any stock rules",
    }

    print("Building and running the independent game simulator", flush=True)
    with tempfile.TemporaryDirectory(prefix="solitaire-family-audit-") as directory:
        binary = Path(directory) / "foundation-audit"
        build = build_auditor(binary)
        exact_audits = []
        for ranks, suits, columns in ((2, 4, 3), (3, 3, 3)):
            audit = json.loads(subprocess.check_output([
                str(binary), "--n", str(ranks), "--suits", str(suits),
                "--columns", str(columns), "--exhaustive",
            ], text=True))
            expected = int(foundation_only_count(ranks, suits, tuple(range(1, columns + 1)))["winning_ordered_deals"])
            if audit["wins"] != expected:
                raise AssertionError("native exhaustive simulation disagrees with exact count")
            audit["recurrence_wins"] = expected
            exact_audits.append(audit)
        sample_audit = json.loads(subprocess.check_output([
            str(binary), "--games", str(games), "--seed", str(seed), "--threads", str(threads),
        ], text=True))
        print("Independently recomputing every destination coefficient", flush=True)
        reference_binary = Path(directory) / "foundation-reference"
        reference_build = build_auditor(reference_binary, "foundation_reference_native.cpp")
        reference_run = subprocess.run([str(reference_binary)], text=True, capture_output=True, check=True)
        reference = json.loads(reference_run.stdout)
        if reference["status"] != "complete" or reference["completed_shapes"] != 102:
            raise AssertionError("positive reference did not complete all destination shapes")
        positive_weighted_total = 0
        seen_destinations = set()
        for coefficient in reference["coefficients"]:
            destination = tuple(coefficient["destination"])
            if destination in seen_destinations:
                raise AssertionError("duplicate positive-reference destination")
            seen_destinations.add(destination)
            weight = math.factorial(4) // math.prod(math.factorial(count) for count in Counter(destination).values())
            weight *= math.prod(math.comb(13, height) for height in destination)
            if int(coefficient["weight"]) != weight:
                raise AssertionError("positive-reference weight differs from independent calculation")
            positive_count = int(coefficient["count"])
            if positive_count != braid_count((2, 3, 4, 5, 6, 7), destination):
                raise AssertionError("positive reference disagrees on a destination coefficient")
            positive_weighted_total += weight * positive_count
        if seen_destinations != set(bounded_partitions(27, 4, 13)):
            raise AssertionError("positive reference did not enumerate the required shapes")
        if positive_weighted_total != int(reference["weighted_total"]):
            raise AssertionError("positive-reference weighted total differs")
        independent_winning_deals = positive_weighted_total * math.factorial(25)
        if independent_winning_deals != int(foundation["winning_ordered_deals"]):
            raise AssertionError("independent full standard-deck count differs")
        reference["winning_ordered_deals"] = str(independent_winning_deals)
        reference["all_coefficients_agree"] = True
        reference["build"] = reference_build
    expected_wins = games * float(probability)
    sample_audit["expected_wins_from_exact_count"] = expected_wins
    sample_audit["standard_deviations_from_exact_expectation"] = (
        (sample_audit["wins"] - expected_wins)
        / math.sqrt(expected_wins * (1 - float(probability)))
    )
    sample_audit["interpretation"] = "Independent consistency check; the exact result does not depend on sampling or PRNG quality."

    sources = [
        "foundation_counting.py", "foundation_audit.cpp", "blocker_counting.py",
        "standard_bounds.py", "deal_family_study.py", "test_foundation_counting.py",
        "test_blocker_counting.py",
        "resource_blockers.py", "test_resource_blockers.py",
        "foundation_reference_native.cpp",
    ]
    return {
        "schema_version": 1,
        "status": "exact combinatorial results with independently simulated audits",
        "foundation_only": foundation,
        "finite_pass_draw_one_lower_bound": {
            **rational_record(finite_pass),
            "stock_cards": 24,
            "one_pass_emission_orders": str(catalan),
            "scope": "draw-one Klondike, even with zero stock recycles",
            "historical_lower": rational_record(old_lower),
            "improvement_factor": float(finite_pass / old_lower),
        },
        "blocker_bound": blocker,
        "native_exhaustive_audits": exact_audits,
        "native_standard_sample_audit": sample_audit,
        "independent_positive_standard_count": reference,
        "provenance": {
            "platform": platform.platform(),
            "python": sys.version,
            "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "source_sha256": {name: digest(HERE / name) for name in sources},
            "build": build,
            "elapsed_seconds": time.perf_counter() - started,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-games", type=int, default=100_000_000)
    parser.add_argument("--seed", type=int, default=2026112007)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--output", type=Path, default=HERE / "results/deal-family-study.json")
    args = parser.parse_args()
    result = run_study(args.audit_games, args.seed, args.threads)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Saved {args.output}", flush=True)


if __name__ == "__main__":
    main()
