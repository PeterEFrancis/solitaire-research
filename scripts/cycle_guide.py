"""Render the unlimited-stock-cycle comparison from retained attempt counts."""

def cycle_section(results, table, large=None):
    if large is None:
        raise ValueError("Cycle graphs require the verified enlarged study")
    report = large["primary"]
    profiles = ("draw1_unlimited", "draw3_unlimited")
    variants = [{**report["variants"][profile], **report["variants"][profile]["cycles"]}
                for profile in profiles]
    sample_size = report["sample_size_per_variant"]
    maximum = max(variant["max_cycles"] for variant in variants)
    thresholds = sorted({k for k in (1, 2, 3, 4, 5, 10, 20, maximum) if k <= maximum})
    rows = []
    for threshold in thresholds:
        row = [str(threshold)]
        for variant in variants:
            point = next((p for p in variant["rows"] if p["threshold"] == threshold), None)
            row.extend((f"{point['deals_reaching']:,}", f"{point['win_probability']:.2%}")
                       if point is not None and point["deals_reaching"] else ("0", "—"))
        rows.append(row)
    return (
        "### Stock cycles in the unlimited games {#stock-cycles}\n\n"
        "For draw one and draw three with unlimited recycles, these graphs show the **eventual win rate among attempts "
        "that reached at least a given stock cycle**. Cycle 1 is the initial pass through the stock; each actual recycle "
        "starts the next cycle. Thus cycle 3 means the initial pass plus two recycles. We count **passes begun**, not "
        "completed passes.\n\n"
        "![Unlimited draw-one and draw-three: measured eventual win rates by stock cycles reached, with confidence intervals and the number of qualifying attempts.]"
        "(brute_force/results/unlimited-cycle-progress.png)\n\n"
        "The upper panels show measured win rates with pointwise 95% Wilson intervals. The lower panels show how many "
        "attempts reached each cycle, on a logarithmic count axis; late-cycle percentages can represent small samples. "
        "Tall error bars at the far right show uncertainty from those tiny groups. "
        "The graphs include the full observed range and use no curve fits.\n\n"
        + table(("Cycle reached", "Draw one: attempts", "Draw one: win rate", "Draw three: attempts", "Draw three: win rate"), rows)
        + "\n\nAt cycle k, the numerator is **eventual winners that reached cycle k**, and the denominator is **all attempts "
        "that reached cycle k**. Both earlier wins and earlier losses leave the later-cycle groups. Unlike the foundation "
        "and observed-card graphs, these percentages can rise or fall. They do not measure the benefit of granting one "
        "more recycle, or the fraction of wins completed by a given cycle.\n\n"
        f"We used the same {sample_size:,} new held-out deals for each frozen unlimited player. Instrumentation recorded actual "
        "selected recycle moves separately from the engine's normalized unlimited-recycle state. The counters do not affect "
        "move scores or decisions; replay tests checked that instrumentation preserved play. The 1,000-move budget and the "
        "player's repeated-position stopping rule still apply.\n\n"
        "[Complete cycle statistics](brute_force/results/large-sample-study.json) · "
        "[Run protocol](brute_force/results/large-sample.protocol.json) · "
        "[Download graph SVG](brute_force/results/unlimited-cycle-progress.svg). "
        "From `original/`, verify with `python3 -m brute_force.large_sample_study --check`; from the repository root, regenerate "
        "the figure with `python3 scripts/plot_cycles.py --report original/brute_force/results/large-sample-study.json` (Matplotlib)."
    )
