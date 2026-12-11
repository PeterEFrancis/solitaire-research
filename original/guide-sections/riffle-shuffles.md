## Solvability after shuffling a new deck {#riffle-solvability}

How does shuffling an ordered deck change its winnability? We measured **thoughtful draw-three Klondike with unlimited complete-stock redeals and no foundation returns**, allowing partial packed tableau transfers. Every card identity is known to the solver, and a deal counts as winnable when a legal sequence puts all 52 cards onto the foundations.

Every trial starts from the same new-deck order, **top to bottom: A♣–K♣, A♦–K♦, K♥–A♥, K♠–A♠**. After shuffling, cards are dealt in the usual shrinking rows, left to right: seven cards, then six, down to one. The remaining cards become the stock in draw order. These results apply to this starting order and dealing convention.

We used **forward Gilbert–Shannon–Reeds riffles**: a binomial cut followed by an order-preserving interleaving, with each next card drawn from a packet in proportion to its remaining size. Each positive shuffle count has **10,000 independent trials**, with a fresh ordered deck for every trial. Zero shuffles has one deterministic deal. Each point therefore samples its own GSR shuffle distribution. [Bayer and Diaconis, *Trailing the Dovetail Shuffle to its Lair*](https://www.stat.berkeley.edu/~aldous/157/Papers/bayer_diaconis.pdf)

All **{{riffle_decks}} deals were classified**, with no unresolved cases. Winning sequences were independently replayed without foundation returns; loss labels use completed audited searches or verified deadlock certificates. The [study protocol, solver evidence, and verification record](brute_force/results/riffle-study/README.md) describe the checks.

![Solvability versus the number of riffle shuffles, with one-standard-deviation sampling error bars](brute_force/results/riffle-study/solvability-vs-riffles.png)

**Error bars show ±1 sampling standard deviation of the estimated proportion**, computed as `sqrt(p_hat × (1 − p_hat) / N)`. They describe sampling uncertainty under the seeded Monte Carlo model. The unshuffled deck is solvable and has zero sampling uncertainty. These one-standard-deviation bars use a different convention from the 95% confidence intervals elsewhere in this guide. Straight segments connect the measured points as a visual guide.

{{riffle_rates}}

Most of the observed decline occurs in the first two riffles. Later measurements fluctuate around 81–83%; the graph displays those measured values without fitting a curve. [Full shuffle-count data](brute_force/results/riffle-study/data.csv) · [Vector graph](brute_force/results/riffle-study/solvability-vs-riffles.svg)

### Cyclic cuts without shuffling {#cyclic-new-deck-cuts}

Even a cut can change solvability. A cyclic rotation by **k** moves the original top **k** cards to the bottom, preserves their order, and then deals normally, with no riffle shuffles. We checked **all 52 rotations**, including the uncut deck, under the same rules.

Exactly **{{cyclic_losses}} rotations are unsolvable**:

{{cyclic_losing_cuts}}

The other **{{cyclic_wins}} rotations are winnable**. Every winning sequence was independently replayed, every loss exhausted the audited search graph, and no rotation remains unresolved. This is a complete enumeration of the 52 cut positions, so there is no sampling error for the count. [All 52 rotation results](brute_force/results/riffle-study/cyclic-rotations/data.csv) · [Rotation evidence](brute_force/results/riffle-study/cyclic-rotations/summary.json)
