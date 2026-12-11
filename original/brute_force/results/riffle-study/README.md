# Solvability after riffle shuffling

**Complete: all 100,001 sampled decks have a verified winning or losing classification.** [CSV counts and statistics](data.csv) · [Independent verification](verification.json).

![Solvability versus riffle count](solvability-vs-riffles.png)

| Riffles | Wins | Losses | Unresolved | Solvable sample fraction | ±1 SD (percentage points) |
|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 100.00% | 0.000 |
| 1 | 9,244 | 756 | 0 | 92.44% | 0.264 |
| 2 | 8,231 | 1,769 | 0 | 82.31% | 0.382 |
| 3 | 8,257 | 1,743 | 0 | 82.57% | 0.379 |
| 4 | 8,181 | 1,819 | 0 | 81.81% | 0.386 |
| 5 | 8,263 | 1,737 | 0 | 82.63% | 0.379 |
| 6 | 8,152 | 1,848 | 0 | 81.52% | 0.388 |
| 7 | 8,080 | 1,920 | 0 | 80.80% | 0.394 |
| 8 | 8,113 | 1,887 | 0 | 81.13% | 0.391 |
| 9 | 8,183 | 1,817 | 0 | 81.83% | 0.386 |
| 10 | 8,139 | 1,861 | 0 | 81.39% | 0.389 |

The error bars describe the estimated fraction’s sampling standard deviation. The zero-shuffle point is exact.

## Experiment

There are **100,001 sample identities**: one deterministic unshuffled deck at `n=0`, and **10,000 independent samples at each `n=1,…,10`**. Samples are IID within each positive shuffle-count stratum under the Monte Carlo interpretation of the seeded PRNG. Every sample restarts from the same new deck and applies exactly `n` forward riffles. Repeated permutations retain their sampling weight.

The starting deck, top to bottom, is **A♣–K♣, A♦–K♦, K♥–A♥, K♠–A♠**. A forward Gilbert–Shannon–Reeds riffle uses a binomial cut followed by a uniformly chosen order-preserving interleaving. The implementation draws 52 fair bits, cuts at their population count, and consumes the corresponding packet for each output bit. See [Bayer and Diaconis, *Trailing the Dovetail Shuffle to its Lair*](https://www.stat.berkeley.edu/~aldous/157/Papers/bayer_diaconis.pdf).

Cards are dealt in the usual shrinking rows, left to right: seven cards, then six, down to one. Remaining stock retains its draw order. Solver input concatenates the seven completed piles bottom to top, then the stock. The rules are **thoughtful Klondike, draw three, unlimited complete-stock redeals, all legal partial packed tableau transfers, Kings into empty columns, and no foundation rollback**. Solvability means that a legal winning sequence exists with all hidden cards known.

The frozen seed is `2026121001`. Each `(n, index)` receives its own SHA-256-derived `random.Random` seed. [protocol.json](protocol.json) records the full deck, sampling/dealing conventions, original source hashes, and initial oracle. [phases.jsonl](phases.jsonl) records subsequent source/binary hashes and search budgets. Retries preserve the original sample identities and permutations.

## Uncertainty and outcome evidence

For `W` confirmed wins, `L` confirmed losses, and `U` unresolved searches, the denominator remains `N=W+L+U`. The sample's solvable fraction lies in **`[W/N, (W+U)/N]`**. This computational range is separate from sampling uncertainty; unresolved searches are retained throughout.

For a fully classified sample, the plotted one-standard-deviation sampling error is **`sqrt(p_hat*(1-p_hat)/N)`**. This is the standard error of the estimated proportion, rather than the standard deviation of an individual win/loss outcome. With unresolved deals, the plot uses the largest standard error over the possible sample proportions. Hollow markers show the computational interval's midpoint as a visual anchor; that midpoint is not a resolved solvability estimate. Amber segments show the computational range. The single unshuffled deck has zero sampling error.

Every accepted candidate win has a physical move sequence replayed independently against the original deal, including stock timing, hidden cards, conservation, and the final foundations. Foundation-source moves are rejected. Completed physical searches, audited raw-graph exhaustions, and independently verified initial-deal deadlock certificates supply loss evidence. Budget exhaustion and errors remain unresolved.

The audited raw solver uses `NoPruner`, `gen_moves(false)`, and disabled foundation rollback. Its visible-tableau/stock abstraction preserves every physical winning path. The approved variants have these binary SHA-256 values:

| Variant | SHA-256 | Proof |
|---|---|---|
| Raw baseline | `e287447e158facc730ad084b3340151a607318e28510094a77d86ad14707b750` | [Forward simulation and encoding audit](raw-loss-oracle-audit.md) |
| Conservative tableau-only promotion | `05b995a4f3651f270ae3a58b5393237300704c4bd8f627763b7e3fe520561ec5` | [Promotion audit](raw-safe-tableau-oracle-audit.md) |
| Two-level tableau-only promotion | `1e8b0c297bc82bd93186ab9610dc06d9eb307c9176c4873b6869455e097e2809` | [Two-level proof](raw-2level-tableau-oracle-audit.md) |

These approvals cover tableau promotion only. [Initial-deal stock-aware certificates](stock-aware-initial-oracle-proof.md) additionally use a monotone first-event proof and an independent closed-certificate verifier. Detailed JSON audits retain exact scope, source hashes, and verification results.

## Reproduction

From the repository root, regenerate the PNG and SVG with Python 3 and Matplotlib:

```sh
python3 scripts/plot_riffle_study.py \
  --report original/brute_force/results/riffle-study/summary.json \
  --output original/brute_force/results/riffle-study/solvability-vs-riffles \
  --connect
```

The session's plotting interpreter is `/tmp/solitaire-riffle-plot-env/bin/python`. The plotter also supports `--check` and an optional straight `--connect` visual guide.

To regenerate the fixed samples in a fresh output directory, use an explicit-deal Solvitaire bridge binary compatible with [riffle_study.py](../../riffle_study.py):

```sh
cd original
python3 -m brute_force.riffle_study \
  --binary /path/to/solvitaire_bridge_all_groups \
  --output brute_force/results/riffle-study-fresh \
  --samples 10000 --seed 2026121001 --order mirrored \
  --workers 8 --timeout-ms 1000 --batch-size 250
```

To build the retained two-level raw classifier on another machine, start at the repository root with Git and Rustup installed:

```sh
repo_root="$(pwd)"
study_dir="$repo_root/original/brute_force/results/riffle-study"
build_dir="$(mktemp -d "${TMPDIR:-/tmp}/solitaire-riffle-build.XXXXXX")"
git clone https://github.com/vuonghy2442/lonelybot "$build_dir/lonelybot"
git -C "$build_dir/lonelybot" checkout --detach 41023bcd7cd9ea90bfbe9540d0220289b564e3fb
git -C "$build_dir/lonelybot" apply "$study_dir/lonelybot-raw-2level-safe-tableau-engine.patch"
cp "$study_dir/Cargo.lock" "$build_dir/lonelybot/Cargo.lock"
mkdir -p "$build_dir/lonelybot/lonecli/src/bin"
cp "$study_dir/lonelybot_raw_2level_safe_tableau.rs" "$build_dir/lonelybot/lonecli/src/bin/"
printf '\nserde_json = "1.0.117"\n' >> "$build_dir/lonelybot/lonecli/Cargo.toml"
rustup toolchain install 1.100.0 --profile minimal
cargo +1.100.0 build --manifest-path "$build_dir/lonelybot/Cargo.toml" \
  --target-dir "$build_dir/target" --release -p lonecli \
  --bin lonelybot_raw_2level_safe_tableau --locked
```

The executable is `$build_dir/target/release/lonelybot_raw_2level_safe_tableau`. Use it in place of the session path below. Published hashes identify the original binaries; a rebuild may differ. Record and validate the rebuilt binary against the retained source and configuration audits before enabling its hash as a loss oracle.

To resume unresolved identities in this cohort with the audited two-level raw binary, run from `original/`:

```sh
python3 -m brute_force.riffle_candidate \
  --output brute_force/results/riffle-study \
  --binary /tmp/solitaire-riffle/build/lonelybot_raw_2level_safe_tableau \
  --audited-raw-losses-sha256 1e8b0c297bc82bd93186ab9610dc06d9eb307c9176c4873b6869455e097e2809 \
  --max-visits 100000000 --time-limit-ms 20000 \
  --workers 8 --batch-size 250
```

The hash guard ties accepted exhaustions to the audited binary. Build manifests such as [solver-build.json](solver-build.json), [lonelybot-raw-build.json](lonelybot-raw-build.json), and [lonelybot-raw-safe-build.json](lonelybot-raw-safe-build.json), together with retained `*-engine.patch` files, bridge sources, and [Cargo.lock](Cargo.lock), record pinned upstream sources, toolchains, and build commands. The raw baseline is pinned to Lonelybot commit `41023bcd7cd9ea90bfbe9540d0220289b564e3fb`; each later variant's audit records its exact changes.

Retained Lonelybot source snapshots are distributed under the [upstream MIT license](LONELYBOT-LICENSE). Solvitaire is distributed under [GPL version 2 or later](SOLVITAIRE-LICENSE).

[outcomes.jsonl.gz](outcomes.jsonl.gz) packages the complete append log and physical witnesses; the latest record per identity determines the current summary. Versioned runner snapshots and phase input/output files preserve earlier stages without changing the cohort.

The uncompressed `outcomes.jsonl` is local resumable scratch and is ignored by Git. Restore it with `gzip -dc outcomes.jsonl.gz > outcomes.jsonl` if needed. Phase request bindings and hard-case sidecars are packaged in [phase-inputs.tar.gz](phase-inputs.tar.gz); extract that archive into this directory before rerunning the independent binding audit.
