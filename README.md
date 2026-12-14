# Solitaire Research

Experiments in Klondike strategy, trained computer players, and exact solvability of smaller solitaire games.

**[Read the nine-game strategy guide](https://peterefrancis.com/solitaire-research/#all-nine-games)** — every rules, results, scorecard, and progress table uses the same order: draw-one and draw-three games with four or unlimited stock passes, each with foundation returns off and on, followed by Vegas. It separates full-information computer models from observable scorecards and includes saved weights, uncertainty, and reproducible evidence. The canonical [Markdown guide](original/strategy-guide.md) is also available in this repository.

For Vegas, the guide reports the **distribution of net earnings**, using $5 per foundation card less a $52 entry cost. The payout-focused full-information model averaged −$5.78 per deal over 2,500,000 primary deals, with a −$17 median and a 25.68% chance of profit. The [complete enlarged results](original/brute_force/results/large-sample-study.json) include the payout distribution and the separate 500,000-deal check; these are measured computer outcomes, not established human results.

The [progress graphs and milestone statistics](https://peterefrancis.com/solitaire-research/#progress-and-winning) cover **all nine games** with identical graph and table formats. They show eventual win rates among attempts reaching each maximum-foundation or observed-card threshold, using 2,500,000 primary deals and a separate 500,000-deal check per game. Each deal counts once per threshold; observed cards exclude the full-information player's ability to peek. A foundation return can lower current occupancy, so progress uses the **maximum foundation count reached during an attempt**, not its terminal count. With returns forbidden, final and maximum counts agree. The two retained evidence cohorts have separate results for [returns off, including Vegas](original/brute_force/results/large-sample-study.json) and [returns on](original/brute_force/results/rollback-large-sample-study.json), and milestone records for [returns off](original/brute_force/results/large-sample-milestones.json) and [returns on](original/brute_force/results/rollback-large-sample-milestones.json).

For all four unlimited-pass games, the [stock-cycle graphs and tables](https://peterefrancis.com/solitaire-research/#stock-cycles) show eventual win rates among attempts that reached each cycle, alongside the number of qualifying attempts. Cycle 1 is the initial pass; each recycle starts the next. Both earlier wins and earlier losses are excluded from later-cycle groups.

- [Klondike engine and research](original/README.md)
- [Exact solvability experiments](original/brute_force/README.md)
- [One-color solitaire research](one-color/README.md)

Source, saved parameters, result summaries, and packaged datasets are versioned. Local compiled executables, Python caches, and unfinished solver checkpoints are excluded; the large finished datasets remain available in compressed form.

## Run a selected player

Python 3.10+ runs the engine and playback without third-party packages. A C++17 compiler is needed for native benchmarks.

```sh
python3 scripts/build_native.py
cd original
python3 -m solitaire.play_variant draw3_unlimited --policy simple_eight --seed 7
python3 -m solitaire.play_variant draw3_unlimited_rollback --policy simple_eight --seed 7
python3 -m solitaire.play_variant vegas --policy profit --seed 7
python3 -m solitaire.play_variant draw1_unlimited --policy portfolio --seed 7 \
  --format json --output /tmp/solitaire-trace.json
```

The nine game identifiers are the four draw/pass combinations `draw1_limited`, `draw1_unlimited`, `draw3_limited`, and `draw3_unlimited`, each with returns forbidden or an `_rollback` suffix for returns allowed, plus `vegas`. Policies: `full`, `visible`, `simple_eight`, and `portfolio`; `profit` is additionally available for Vegas. Full/profit models can inspect hidden cards. The portfolio retries a known deal with several frozen policies; it is not an ordinary player's strategy. Python playback and native benchmarks use different shuffle implementations.

## Reproduce and check

The nine-game enlarged evaluation contains **54,000,000 attempts**: two frozen players per game, each on 2,500,000 primary and 500,000 separate replication deals. The actual evidence retains two distinct collection cohorts: **30,000,000 attempts** for return-disabled games including Vegas, with its [training protocol](original/brute_force/results/variant-study.protocol.json) and [enlarged protocol](original/brute_force/results/large-sample.protocol.json); and **24,000,000 attempts** for return-enabled games, with its [training protocol](original/brute_force/results/rollback-study.protocol.json) and [enlarged protocol](original/brute_force/results/rollback-large-sample.protocol.json). The cohorts use different seed sets. Within each cohort, primary and replication streams are disjoint, and players and games share indexed deals within a stream. No evaluation results retuned weights; samples and cohorts are not pooled.

The [executed-build manifest](original/brute_force/results/rollback-executed-build/manifest.json) archives the exact macOS executable and sidecars for the return-enabled cohort, including hashes and pinned-checkpoint recovery details. From `original/`, verify that cohort with `python3 -m brute_force.rollback_large_sample_study --check` and `python3 -m brute_force.rollback_large_sample_milestones --check`. The progress and cycle plotters accept either cohort's report through `--report` and retain distinct figure filenames.

From `original/`, verify the current data with `python3 -m brute_force.large_sample_study --check` and `python3 -m brute_force.large_sample_milestones --check`. Reproduce or resume the enlarged run with:

```sh
python3 -m brute_force.large_sample_native --output /tmp/solitaire-large
python3 -m brute_force.large_sample_study --collect --binary /tmp/solitaire-large
```

Collection saves and validates 250,000-deal checkpoints. An existing run is bound to its recorded executable build; retain that executable to resume it. To use a different build, start in a separate results directory with the frozen input records. The progress, cycle, and Vegas plotters accept `--report original/brute_force/results/large-sample-study.json --split primary`; plotting requires Matplotlib.

The original training and comparison study remains archived. From `original/`, `python3 -m brute_force.variant_study --output-prefix my-variant-study` repeats training, validation, and independent confirmation. It can take substantial time; the saved study uses 1,000 moves per policy attempt. Unlimited refers to the game rules, not an unlimited computation budget. See the guide for the exact protocol and platform caveats.

The engine and playback remain dependency-free. The full research test suite also checks statistical confidence intervals and requires the optional SciPy dependency: `python3 -m pip install 'scipy>=1.14,<2'`. Then run `python3 -m unittest discover` separately in `original/` and `one-color/`. From the repository root, `python3 -m unittest discover -s scripts -p 'test_*.py'` checks the foundation-return report guards. Set `NATIVE_SOLVER_TEST_BINARY` to the absolute path of the built native executable to include native transition, scoring, and benchmark checks. Set `ROLLBACK_NATIVE_TESTS=1` to compile and run the foundation-return transition, feature-parity, and peak-progress checks. Plot generation additionally needs Matplotlib; plot `--check` commands do not.

From `original/`, `python3 -m brute_force.verify_variant_study` independently checks saved outcomes, confidence intervals, paired comparisons, portfolio aggregation, and provenance. Rebuilt executables can differ by platform; use its optional `--binary` argument only to verify the exact recorded study executable.

From `original/`, `python3 -m brute_force.vegas_earnings --check` verifies the earnings report against the saved outcomes. Omit `--check` to regenerate its JSON. The archived chart can be regenerated with `python3 scripts/plot_vegas_earnings.py --report original/brute_force/results/vegas-earnings.json --output /tmp/archived-vegas-chart`; plotting requires Matplotlib.

From `original/`, `python3 -m brute_force.progress_study --check` verifies all progress curves against retained per-deal observations and original confirmation outcomes. To recollect observations, build an isolated instrumented executable and replay the frozen deals:

```sh
python3 -m brute_force.progress_native --output /tmp/solitaire-progress
python3 -m brute_force.progress_study --collect --binary /tmp/solitaire-progress
```

Collection requires byte-for-byte agreement with all original wins and foundation counts. The frozen native source is preserved. From the repository root, `python3 scripts/plot_progress.py` regenerates the current empirical PNG/SVG progress figures with Matplotlib. The webpage reports measured milestones without curve fitting or interpolation. The following smaller-sample checks remain available for the archived development runs. From `original/`, `python3 -m brute_force.progress_validation --check` verifies the fresh outcomes, and `python3 -m brute_force.progress_milestones --check` verifies every milestone and its preceding threshold. These checks use only the standard library.

From `original/`, `python3 -m brute_force.cycle_study --check` verifies the unlimited-cycle data against retained per-deal cycle counts and the original study. Recollection uses an isolated `python3 -m brute_force.cycle_native --output /tmp/solitaire-cycles` build, then `python3 -m brute_force.cycle_study --collect --binary /tmp/solitaire-cycles`. From the root, `python3 scripts/plot_cycles.py` regenerates the current enlarged cycle figure with Matplotlib.

The Pages site renders `docs/index.md`, generated from the canonical guide with `python3 scripts/build_pages.py`. GitHub checks that the page remains synchronized.
