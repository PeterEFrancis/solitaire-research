#!/usr/bin/env python3
"""Fit descriptive logistic curves for all five frozen Klondike policies.

Generation requires SciPy and Matplotlib. ``--check`` uses only the standard
library to verify source hashes and the frozen fit's arithmetic; it does not
refit or certify that the nonlinear least-squares optimum was found.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

from plot_progress import DEFAULT_REPORT, ROLLBACK_PROFILES, validated_report, variant_label, policy_label


def expit(value):
    if value >= 0:
        return 1 / (1 + math.exp(-value))
    z = math.exp(value)
    return z / (1 + z)


def prediction(threshold, parameters):
    floor, b, m = (parameters[key] for key in ("floor", "b", "m"))
    return floor + (1 - floor) * expit(b * (threshold - m))


def selected_rows(report, kind):
    return [row for row in report["curves"][kind]["rows"]
            if kind != "foundation" or row["threshold"] < 52]


def summarize(rows, parameters, kind):
    b, m, floor = (parameters[key] for key in ("b", "m", "floor"))
    errors = [prediction(row["threshold"], parameters) - row["win_probability"]
              for row in rows]
    maximum_index = max(range(len(errors)), key=lambda i: abs(errors[i]))
    q = (.5 - floor) / (1 - floor)
    p50 = m + math.log(q / (1 - q)) / b if 0 < q < 1 else None
    comparisons = ((0, 10, 20, 30, 40, 51) if kind == "foundation"
                   else (7, 30, 40, 45, 50, 51, 52))
    return {
        "fit_thresholds": [row["threshold"] for row in rows],
        "threshold_for_probability_50_percent": p50,
        "probability_50_percent_is_extrapolated": (not rows[0]["threshold"] <= p50 <= rows[-1]["threshold"] if p50 is not None else None),
        "probability_50_percent_note": ("Finite model crossing; check whether it lies inside the fitted threshold domain" if p50 is not None else "No finite 50% crossing: the fixed floor is already at or above 50%"),
        "probability_at_core_midpoint": (1 + floor) / 2,
        "intercept_of_logistic_core": -b * m,
        "odds_multiplier_per_card": math.exp(b) if floor == 0 else None,
        "rescaled_odds_multiplier_per_card": math.exp(b),
        "rmse_percentage_points": 100 * math.sqrt(sum(error * error for error in errors) / len(errors)),
        "max_absolute_error_percentage_points": 100 * abs(errors[maximum_index]),
        "max_absolute_error_at_threshold": rows[maximum_index]["threshold"],
        "comparisons": [
            {"threshold": row["threshold"], "empirical_probability": row["win_probability"],
             "fitted_probability": prediction(row["threshold"], parameters),
             "error_percentage_points": 100 * (prediction(row["threshold"], parameters) - row["win_probability"])}
            for row in rows if row["threshold"] in comparisons
        ],
    }


def fit_variant(report):
    import numpy as np
    from scipy.optimize import least_squares
    from scipy.special import expit as vector_expit

    baseline = report["wins"] / report["sample_size"]
    fits = {}
    for kind in ("foundation", "observed"):
        rows = selected_rows(report, kind)
        x = np.array([row["threshold"] for row in rows], dtype=float)
        y = np.array([row["win_probability"] for row in rows], dtype=float)
        fits[kind] = {}
        for name, floor in (("ordinary", 0.0), ("baseline_adjusted", baseline)):
            def residual(parameters):
                b, m = parameters
                return floor + (1 - floor) * vector_expit(b * (x - m)) - y

            initial = [.25, 20.0 if kind == "foundation" else 52.0]
            optimized = least_squares(
                residual, initial, bounds=([1e-6, -200], [10, 250]),
                ftol=1e-13, xtol=1e-13, gtol=1e-13,
            )
            if not optimized.success:
                raise ValueError(f"Fit failed for {kind}/{name}: {optimized.message}")
            b, m = map(float, optimized.x)
            parameters = {"floor": floor, "ceiling": 1.0, "b": b, "m": m}
            fits[kind][name] = {
                "formula": "p(k) = floor + (1 - floor) / (1 + exp(-b * (k - m)))",
                "parameters": parameters,
                "optimizer": {"success": True, "status": int(optimized.status),
                              "evaluations": int(optimized.nfev), "optimality": float(optimized.optimality)},
                **summarize(rows, parameters, kind),
            }
        selected = min(("ordinary", "baseline_adjusted"),
                       key=lambda name: fits[kind][name]["rmse_percentage_points"])
        fits[kind]["selected_model"] = selected
        fits[kind]["selection"] = {
            "metric": "rmse_percentage_points", "direction": "minimize",
            "candidate_models": ["ordinary", "baseline_adjusted"],
            "estimated_parameters_per_model": 2,
            "interpretation": "Descriptive selection on the displayed thresholds, not an out-of-sample comparison",
        }
    return {
        "sample_size": report["sample_size"],
        "wins": report["wins"],
        "baseline_probability": baseline,
        "method": {
            "objective": "Unweighted nonlinear least squares on empirical threshold probabilities",
            "ordinary": "Two fitted parameters, positive slope b and midpoint m; floor 0 and ceiling 1 fixed",
            "baseline_adjusted": "Two fitted parameters; lower asymptote fixed at wins/sample_size and ceiling fixed at 1",
            "foundation_domain": "All integer thresholds 0 through 51; 52 excluded because it is already a win",
            "observed_domain": "All integer thresholds 7 through 52",
            "bounds": {"b": [1e-6, 10.0], "m": [-200.0, 250.0]},
            "dependence": "Thresholds share the same attempts; no independent-trial coefficient errors, p-values, or fit confidence intervals are reported",
            "interpretation": "Descriptive smoothing of one frozen policy's conditional outcomes; no policy training, causal effect, or optimal-play estimate",
            "floor_midpoint": "m is the halfway point between the fixed asymptotes; for a nonzero floor it is not the 50% probability threshold",
            "floor_odds": "exp(b) multiplies odds of the rescaled quantity (p-floor)/(1-floor), not the actual winning odds when floor is nonzero",
            "floor_at_start": "The baseline is a lower asymptote; the adjusted model is not constrained to equal it at the first observed threshold",
        },
        "fits": fits,
    }


def fit_report(study, digest, source_name):
    import scipy
    variants = {}
    for profile, report in study["variants"].items():
        variants[profile] = {
            "label": variant_label(profile, report), "policy": report["policy"],
            "config": report["config"], **fit_variant(report),
        }
    return {
        "schema_version": 1, "source_file": source_name, "source_sha256": digest,
        "scipy_version": scipy.__version__, "variants": variants,
    }


def check_variant(report, saved):
    if saved["sample_size"] != report["sample_size"] or saved["wins"] != report["wins"]:
        raise ValueError("Saved fit does not match its empirical report")
    baseline = report["wins"] / report["sample_size"]
    if saved["baseline_probability"] != baseline:
        raise ValueError("Wrong baseline probability")

    def compare(actual, expected, location):
        if isinstance(expected, dict):
            if not isinstance(actual, dict) or set(actual) != set(expected):
                raise ValueError(f"Wrong fields at {location}")
            for key, value in expected.items():
                compare(actual[key], value, location + "." + key)
        elif isinstance(expected, list):
            if not isinstance(actual, list) or len(actual) != len(expected):
                raise ValueError(f"Wrong length at {location}")
            for i, value in enumerate(expected):
                compare(actual[i], value, f"{location}[{i}]")
        elif isinstance(expected, float):
            if (isinstance(actual, bool) or not isinstance(actual, (int, float))
                    or not math.isfinite(actual)
                    or not math.isclose(actual, expected, rel_tol=1e-11, abs_tol=1e-11)):
                raise ValueError(f"Inconsistent value at {location}")
        elif actual != expected:
            raise ValueError(f"Inconsistent value at {location}")

    if set(saved["fits"]) != {"foundation", "observed"}:
        raise ValueError("Wrong curve names")
    for kind in ("foundation", "observed"):
        if set(saved["fits"][kind]) != {"ordinary", "baseline_adjusted", "selected_model", "selection"}:
            raise ValueError("Wrong model names")
        rows = selected_rows(report, kind)
        for name, floor in (("ordinary", 0.0), ("baseline_adjusted", baseline)):
            fit = saved["fits"][kind][name]
            p = fit["parameters"]
            if (p["floor"] != floor or p["ceiling"] != 1 or not 1e-6 <= p["b"] <= 10
                    or not -200 <= p["m"] <= 250 or fit["optimizer"]["success"] is not True):
                raise ValueError(f"Invalid coefficients for {kind}/{name}")
            expected = summarize(rows, p, kind)
            compare({key: fit[key] for key in expected}, expected, kind + "/" + name)
        expected_choice = min(("ordinary", "baseline_adjusted"),
                              key=lambda name: saved["fits"][kind][name]["rmse_percentage_points"])
        if saved["fits"][kind]["selected_model"] != expected_choice:
            raise ValueError(f"Wrong model selection for {kind}")
        compare(saved["fits"][kind]["selection"], {
            "metric": "rmse_percentage_points", "direction": "minimize",
            "candidate_models": ["ordinary", "baseline_adjusted"],
            "estimated_parameters_per_model": 2,
            "interpretation": "Descriptive selection on the displayed thresholds, not an out-of-sample comparison",
        }, kind + "/selection")


def check_fit(study, digest, saved):
    if (saved["schema_version"] != 1 or saved["source_sha256"] != digest
            or set(saved["variants"]) != set(study["variants"])):
        raise ValueError("Saved fits do not match the full empirical study")
    for profile in study["variants"]:
        report, fitted = study["variants"][profile], saved["variants"][profile]
        if (fitted["policy"] != report["policy"] or fitted["config"] != report["config"]
                or fitted["label"] != variant_label(profile, report)):
            raise ValueError(f"Wrong policy or configuration for {profile}")
        check_variant(report, fitted)


def plot_comparison(profile, report, saved, output_directory, source_digest):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter
    from plot_progress import PAPER, INK, MUTED, GRID, GREEN, BLUE

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "text.parse_math": False,
                         "text.color": INK, "axes.labelcolor": INK, "xtick.color": MUTED,
                         "ytick.color": MUTED, "svg.hashsalt": "solitaire-progress-logistic"})
    fig = plt.figure(figsize=(13.2, 7.6), facecolor=PAPER)
    fig.text(.075, .945, f"{variant_label(profile, report)}: logistic fits", fontsize=21, weight="bold")
    fig.text(.075, .898, "Eventual win probability among attempts reaching each threshold", color=MUTED, fontsize=12)
    fig.text(.075, .858, f"{report['sample_size']:,} held-out attempts · {policy_label(profile)} · full information", color=MUTED, fontsize=10)
    for left, kind, title in ((.075, "foundation", "Foundation cards"), (.57, "observed", "Cards revealed to a player")):
        ax = fig.add_axes((left, .30, .385, .48), facecolor=PAPER)
        rows = selected_rows(report, kind)
        x = [row["threshold"] for row in rows]
        y = [row["win_probability"] for row in rows]
        ax.set_axisbelow(True)
        ax.grid(axis="y", color=GRID, linewidth=.7)
        low = [row["wilson_95_ci"][0] for row in rows]
        high = [row["wilson_95_ci"][1] for row in rows]
        ax.fill_between(x, low, high, color=GREEN, alpha=.18, linewidth=0)
        ax.scatter(x, y, s=13, color=GREEN, label="Empirical rate (95% band)", zorder=4)
        smooth = [x[0] + (x[-1] - x[0]) * i / 400 for i in range(401)]
        selected = saved["fits"][kind]["selected_model"]
        fitted = saved["fits"][kind][selected]
        parameters = fitted["parameters"]
        model_label = "Ordinary logistic" if selected == "ordinary" else "Logistic with baseline floor"
        ax.plot(smooth, [prediction(k, parameters) for k in smooth], color=BLUE,
                linewidth=2, label=model_label)
        ax.set_xlim(x[0], 53)
        ax.set_ylim(0, 1.035)
        ax.set_yticks([0, .2, .4, .6, .8, 1])
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        ax.set_xticks([0, 10, 20, 30, 40, 51] if kind == "foundation" else [7, 15, 25, 35, 45, 52])
        ax.set_title(title, loc="left", pad=16, fontsize=15, weight="bold")
        foundation_label = ("Maximum foundation cards reached" if report["config"].get("allow_foundation_to_tableau", False)
                            else "Foundation cards reached")
        ax.set_xlabel(foundation_label if kind == "foundation" else "Distinct cards observed", labelpad=12)
        if kind == "foundation":
            ax.set_ylabel("Chance of eventually winning", labelpad=10)
        ax.tick_params(axis="both", length=0, pad=7)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.legend(loc="upper left" if kind == "observed" else "lower right", fontsize=8.5, frameon=False)
        fig.text(left, .185, f"RMSE {fitted['rmse_percentage_points']:.2f} pp · maximum error {fitted['max_absolute_error_percentage_points']:.2f} pp", color=MUTED, fontsize=10)
        fig.text(left, .145, f"b = {parameters['b']:.4f} · m = {parameters['m']:.2f} cards · floor = {parameters['floor']:.2%}", color=MUTED, fontsize=10)
    fig.text(.075, .095, "Unweighted least squares over the displayed thresholds; foundation 52 is excluded because it is already a win.", color=MUTED, fontsize=10)
    fig.text(.075, .060, "The lower-RMSE family is shown for each curve; both two-coefficient fits are retained in the data. Ceiling fixed at 100%.", color=MUTED, fontsize=9.5)
    fig.text(.075, .025, "Thresholds share attempts: fit selection is descriptive, with no out-of-sample, independent-trial, or causal claim.", color=MUTED, fontsize=9.5)
    stem = output_directory / f"{profile}-progress-logistic"
    description = f"Descriptive nonlinear least-squares logistic fits for {profile}. Empirical report SHA-256: " + source_digest
    fig.savefig(stem.with_suffix(".png"), dpi=190, metadata={"Description": description})
    fig.savefig(stem.with_suffix(".svg"), metadata={"Date": None, "Description": description})
    svg = stem.with_suffix(".svg")
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    plt.close(fig)
    print(f"Wrote {stem.with_suffix('.png')} and .svg")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--output-directory", type=Path, default=DEFAULT_REPORT.parent)
    parser.add_argument("--output", type=Path, help="Fit JSON destination; foundation-return studies have a separate default")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report, digest = validated_report(args.report)
    name = "rollback-progress-logistic.json" if set(report["variants"]) == set(ROLLBACK_PROFILES) else "progress-logistic.json"
    destination = args.output or args.output_directory / name
    if args.check:
        saved = json.loads(destination.read_text())
        check_fit(report, digest, saved)
        print("Frozen logistic fit matches its empirical source and recorded arithmetic; no refit performed.")
        return
    saved = fit_report(report, digest, args.report.name)
    check_fit(report, digest, saved)
    args.output_directory.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(saved, indent=2, sort_keys=True, allow_nan=False) + "\n")
    for profile in report["variants"]:
        fitted = saved["variants"][profile]
        for kind, fits in fitted["fits"].items():
            for name in ("ordinary", "baseline_adjusted"):
                fit = fits[name]
                print(profile, kind, name, fit["parameters"], "RMSE pp", fit["rmse_percentage_points"],
                      "max error pp", fit["max_absolute_error_percentage_points"])
        plot_comparison(profile, report["variants"][profile], fitted, args.output_directory, digest)


if __name__ == "__main__":
    main()
