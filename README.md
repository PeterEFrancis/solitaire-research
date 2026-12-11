# Solitaire Research

Experiments in Klondike strategy, trained computer players, and exact solvability of smaller solitaire games.

**[Read the strategy guide](https://peterefrancis.com/solitaire-research/)** — the front page compares draw-one, draw-three, limited or unlimited recycles, foundation-return versions of each non-Vegas game, and the specified Vegas rules. It separates full-information computer models from observable scorecards and includes saved weights, uncertainty, and reproducible evidence. The canonical [Markdown guide](original/strategy-guide.md) is also available in this repository.

For Vegas, the guide reports the **distribution of net earnings**, using $5 per foundation card less a $52 entry cost. The payout-focused full-information model averaged −$5.78 per deal over 2,500,000 primary deals, with a −$17 median and a 25.68% chance of profit. The [complete enlarged results](original/brute_force/results/large-sample-study.json) include the payout distribution and the separate 500,000-deal check; these are measured computer outcomes, not established human results.

The [original progress graphs and milestone statistics](https://peterefrancis.com/solitaire-research/#progress-and-winning) cover the original five variants. They show eventual win rates among attempts reaching each foundation-card or observed-card threshold. Their [complete data](original/brute_force/results/large-sample-study.json) counts each deal once per threshold and distinguishes observed cards from the full-information player's ability to peek. The [milestone tables](original/brute_force/results/large-sample-milestones.json) give the first measured card counts reaching 50%, 75%, 90%, 95%, and 99% win rates, using 2,500,000 primary deals and a separate 500,000-deal check per variant.

The [four foundation-return variants](https://peterefrancis.com/solitaire-research/#foundation-returns) repeat training, selection, confirmation, and enlarged evaluation. Their [separate enlarged results](original/brute_force/results/rollback-large-sample-study.json) use 2,500,000 primary and 500,000 replication deals per player and variant. Because returning a card can lower the foundation count, their progress curves use the **maximum foundation count reached during an attempt**, recorded separately from its final count. Vegas has no foundation-return extension.

For draw-one and draw-three unlimited, the [stock-cycle graphs](https://peterefrancis.com/solitaire-research/#stock-cycles) show eventual win rates among attempts that reached each cycle, alongside the number of qualifying attempts. Cycle 1 is the initial pass; each recycle starts the next. Both earlier wins and earlier losses are excluded from later-cycle groups.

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

The original profiles are `draw1_limited`, `draw1_unlimited`, `draw3_limited`, `draw3_unlimited`, and `vegas`. Each non-Vegas profile also has an `_rollback` version, making nine profiles. Policies: `full`, `visible`, `simple_eight`, and `portfolio`; `profit` is additionally available for Vegas. Full/profit models can inspect hidden cards. The portfolio retries a known deal with several frozen policies; it is not an ordinary player's strategy. Python playback and native benchmarks use different shuffle implementations.

## Reproduce and check

The original enlarged evaluation runs all five frozen headline players and all five playable scorecards on 2,500,000 primary deals and 500,000 separate replication deals each: **30,000,000 attempts**. The [fixed protocol](original/brute_force/results/large-sample.protocol.json) records the seeds, policies, and move budget. Primary and replication use disjoint indexed seed streams; variants and players share deals within each stream. No weights were retuned during that evaluation.

The four new versions have their own [training protocol](original/brute_force/results/rollback-study.protocol.json), frozen policies, and [enlarged protocol](original/brute_force/results/rollback-large-sample.protocol.json). Their two reported players per variant add **24,000,000 attempts**, with the same primary and replication sizes. New training and data stay separate from the original study. The [executed-build manifest](original/brute_force/results/rollback-executed-build/manifest.json) archives the exact macOS executable and sidecars, including hashes and pinned-checkpoint recovery details. From `original/`, verify them with `python3 -m brute_force.rollback_large_sample_study --check` and `python3 -m brute_force.rollback_large_sample_milestones --check`. The progress and cycle plotters accept `--report original/brute_force/results/rollback-large-sample-study.json`; the new figure names preserve the originals.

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
