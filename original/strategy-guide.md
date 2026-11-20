# Solitaire Research: how rules change strategy

<!-- BEGIN GENERATED VARIANT STUDY -->

How well can a simple computer scorecard play Klondike, and what can a person learn from it? This guide presents our **best selected single-attempt player for each rule set**, tested on **250,000 fresh deals per version**. The computer can inspect hidden cards. A separate eight-feature scorecard uses visible information and gives practical playing priorities. Neither optimal play nor human performance has been established.

Start with [how the player works](#how-the-player-works), inspect the [results](#what-the-independent-test-found), or look up a measurement in the [42-feature reference](#feature-catalog).

## The five games

| Variant | Cards per draw | Maximum stock passes | Splitting face-up stacks |
|:--|:--|:--|:--|
| Draw one / four passes | 1 | 4 | Allowed |
| Draw one / unlimited | 1 | Unlimited | Allowed |
| Draw three / four passes | 3 | 4 | Allowed |
| Draw three / unlimited | 3 | Unlimited | Allowed |
| Vegas / one pass | 1 | 1 | Whole visible run only |

All versions use 52 cards, seven tableau columns, alternating descending building, kings in empty columns, and ascending suit foundations with no return moves. Four passes includes three recycles. Draw three turns up at most three remaining cards; only the waste's top card is playable. Vegas transfers move the entire visible run; individual top cards may still go to foundations.

The **tableau** is the seven working columns. The **stock** is the reserve you draw from; drawn cards accumulate in the **waste**, whose top card can be played. The four **foundations** build upward by suit from ace to king. **Splitting a stack** means moving only the end of a face-up run, leaving some face-up cards in its source.

**Unlimited is a rule, not an unlimited computation.** Every trajectory in this study has a 1,000-move cap and repeated-position avoidance. A cutoff is a policy failure within that budget, not a proof that the deal is unsolvable.

## How the computer chooses a move {#how-the-player-works}

The central experiment is a weighted scorecard. We designed measurements called **features** for a candidate move: does it uncover a card, does it advance a foundation, how many cards does it transfer, and what opportunities does it leave? The computer multiplies each measurement by a weight, adds the contributions, and plays the eligible move with the highest total.

> **Move score = (weight × feature value) + (weight × feature value) + …**

A yes/no feature contributes either its weight or zero. A count contributes its weight multiplied by that count. Several features can apply to the same move. The weights express tradeoffs: a move can receive a bonus for uncovering a card and a penalty for moving a long stack. These scores rank moves; they are not probabilities of winning or dollar payouts.

The program recomputes the scores after every move. It excludes moves returning to a position already visited during that attempt, removes redundant whole-column relocations to empty columns, and uses fixed tie-breaking. Some features examine the immediate resulting position and its available moves. A single scorecard does not search a branching tree of long continuations or undo a poor choice. If no eligible continuation remains, that attempt ends.

**Information matters.** The full-information scorecard may inspect the identity of a card before revealing or drawing it. For example, it can reward uncovering a particular ace. The visible scorecards can reward uncovering *some* card, but cannot use the unknown card's identity to choose the move. The playable scorecards also exclude buried-waste memory. All measured players use exact position bookkeeping to avoid cycles; their computer performance is not a measurement of human play.

## Which player is reported? {#player-definitions}

A **policy** is one fixed set of weights, together with the move-selection and bookkeeping rules. This page reports the best selected **single-attempt** computer policy for each rule set. Its weights were chosen on validation deals before the final test. Each attempt starts from the original deal and follows one sequence of moves.

For the four draw-one/draw-three variants, selection prioritized complete wins. For Vegas, selection prioritized foundation cards and therefore earnings. In the saved parameter files these policies are named `full` and `profit`, respectively. Both may use all 42 features, including hidden-card information; some coefficients are zero. Full information does not imply exhaustive search or optimal decisions.

The separate **eight-feature scorecards** are compact, observable strategies for readers who want playing priorities. Their weights were retuned for each variant, in multiples of one half, and their computer-executed results are shown with the scorecards. Those rates should not be confused with the headline full-information results or with measured human performance.

Older development versions, alternative policy families, and experiments that retry a deal remain in the research archive. They are not part of the headline single-attempt results.

### How the weights were chosen

The features were designed by us; the experiments searched for useful weights. The reported players were selected by directly evaluating changes to the greedy scorecard. The method is **coordinate search**: raise or lower a weight, replay the same training deals, and retain the better candidate. The variant study also tried small random changes to several weights at once. It did not use gradient descent to fit these final policies.

For each variant, the current study used this sequence:

1. **Train on 5,000 deals.** Compare starting policies, changes to individual weights, and 24 random mutation proposals per policy family. Each mutation proposes changes to three weights. Reusing the same deals makes candidate comparisons less noisy.
2. **Select on 50,000 different deals.** Evaluate up to four leading candidates plus the family's starting policy. Select the individual players from these validation results.
3. **Freeze the choices, then test on 250,000 new deals.** No test result chooses a weight or a feature subset. All the reported players face the same indexed test deals for a given variant.

Most selections prioritize complete wins, breaking ties by foundation cards and then fewer moves. The separate Vegas payout policy prioritizes foundation cards, because each earns $5. The search was limited to the candidates tried; it does not establish the best possible weights or best possible player. The [computation section](#search-confirmation-and-computation-limits) records the seeds, candidate counts, and stopping rules.

“Independent test” means deals held out from training and selection. It does not mean an outside group replicated the result or that a separately written engine verified every game. The saved-outcome checks verify consistency of the reported evidence.

### Why these eight features?

We chose compact, observable candidates informed by the fitted model and feature-removal experiments, then evaluated them on separate training, validation, and confirmation deals. The variant study kept the eight feature identities fixed and retuned their weights. We did not exhaustively search every eight-feature subset or select the eight largest coefficients. Feature scales differ, and their effects interact, so a large weight alone is not a measure of importance.

The eight terms reward foundation support, revealing cards, and productive transfers; they also distinguish waste play, drawing, and recycling. Their precise meanings and weights are in the [scorecards](#a-scorecard-for-each-rule). The [complete feature reference](#feature-catalog) explains all 42 measurements, including the features that require hidden information.

## Results on held-out deals {#what-the-independent-test-found}

Each row reports **one selected computer player, one attempt per deal**. “Best” means selected on validation deals among the candidates searched; it is not a claim of optimality. Each player can inspect the complete deal through its features. The first four players were selected for complete wins. Vegas uses the payout-focused player selected for foundation cards and earnings, so its full-win rate is a secondary result.

**Complete wins** counts games with all 52 cards in the foundations, out of 250,000. **Win rate** is that count divided by the number of deals. **Nonzero weights** counts the features with a nonzero coefficient, out of 42 available. A coefficient can be nonzero even if its feature never applies under that rule.

| Variant | Selection objective | Complete wins | Win rate | 95% interval | Nonzero weights |
|:--|:--|:--|:--|:--|:--|
| Draw one / four passes | Complete wins | 135,908 | 54.3632% | 54.168 to 54.558% | 35 |
| Draw one / unlimited | Complete wins | 140,003 | 56.0012% | 55.807 to 56.196% | 34 |
| Draw three / four passes | Complete wins | 27,369 | 10.9476% | 10.826 to 11.071% | 23 |
| Draw three / unlimited | Complete wins | 41,483 | 16.5932% | 16.448 to 16.740% | 36 |
| Vegas / one pass | Earnings / foundation cards | 7,134 | 2.8536% | 2.789 to 2.920% | 35 |

The 95% Wilson intervals describe sampling uncertainty for each frozen player's win rate. They assume IID-uniform sampling as an interpretation of seeded shuffles, are marginal rather than simultaneous, and do not cover uncertainty about model design or implementation. A failed attempt does not prove that the deal is unsolvable.

The test deals were held out from training and model selection; “independent” does not mean an external replication. Cross-rule comparisons also change selected weights, so they do not isolate the effect of a single rule. The [published winnability estimates](#published-results) put these policy win rates in context. The [earlier-research comparison](#earlier-research) explains why other published win rates need matching rules and methods.

## A scorecard for each rule

For a playable strategy, use this simpler **eight-feature scorecard**, separately tuned for each rule set. It uses currently visible cards and counts, with no hidden identities or buried-waste memory. These are compact alternatives to the full-information computer player above, and their measured rates are reported separately below. The eight features were chosen for observability and simplicity, informed by fitted weights and feature-removal experiments; they are not a proven best subset.

Score each eligible legal move and take the highest score. These are the frozen eight-feature weights. **L** is a transferred stack's length and **h** is the source column's face-down-card count before a revealing move. The feature called **safe foundation** is an ace, or a legal foundation move whose opposite-color foundations have both reached at least one rank below the moving card. This tests tableau support; it does not prove that immediately removing a waste card is best under draw-three packet timing. The benchmark does not force these moves, and failing the test does not make a foundation move illegal.

| Term | Meaning and feature value |
|:--|:--|
| [S: Foundation support](#feature-safe-foundation) | 1 for a foundation move passing the support test above; otherwise 0. |
| [R: Reveal](#feature-reveal-hidden) | 1 if the move uncovers a face-down tableau card. |
| [B: Tableau cards](#feature-tableau-build) | Number of cards placed onto the tableau: 1 from waste or L in a transfer. |
| [D: Stock action](#feature-stock-action) | 1 for drawing or recycling; a draw-three action still counts as 1. |
| [W: Waste play](#feature-waste-to-tableau) | 1 when the waste top moves onto the tableau. |
| [H: Reveal depth](#feature-reveal-depth) | h hidden cards in the source before a revealing move; 0 if nothing is revealed. |
| [C: Recycle](#feature-recycle) | 1 for a recycle, in addition to D. Drawing alone gives 0 here. |
| [P: Productive transfer](#feature-productive-stack-length) | L for a tableau transfer revealing a card or emptying its source; otherwise 0. |

| Variant | S | R | B | D | W | H | C | P |
|:--|:--|:--|:--|:--|:--|:--|:--|:--|
| Draw one / four passes | 11.5 | 5 | −1 | −1 | 3.5 | 1 | −3.5 | 1 |
| Draw one / unlimited | 11 | 5 | −1 | −1 | 2 | 1 | 1.5 | 1 |
| Draw three / four passes | 13.5 | 7 | −1 | −2 | 2 | 1 | −3 | 1 |
| Draw three / unlimited | 11.5 | 3.5 | −1 | −0.5 | 2 | 1 | −1 | 1 |
| Vegas / one pass | 6.5 | 3 | −1 | −1 | 2.5 | 1 | 0.5 | 1 |

Coefficients: foundation-support test **S**, reveal **R**, tableau cards **B**, stock action **D**, waste-to-tableau **W**, reveal depth **H**, recycle **C**, productive transfer **P**. Their common B=−1, P=1, H=1 simplify the scores below.

| Move | Draw 1 / four | Draw 1 / unlimited | Draw 3 / four | Draw 3 / unlimited | Vegas |
|:--|:--|:--|:--|:--|:--|
| Draw | −1 | −1 | −2 | −0.5 | −1 |
| Recycle | −4.5 | 0.5 | −5 | −1.5 | Unavailable |
| Waste to tableau | 2.5 | 1 | 1 | 1 | 1.5 |
| Foundation passing support test, no reveal | 11.5 | 11 | 13.5 | 11.5 | 6.5 |
| Tableau transfer revealing a card | 5 + h | 5 + h | 7 + h | 3.5 + h | 3 + h |
| Transfer emptying source, no reveal | 0 | 0 | 0 | 0 | 0 |
| Other tableau transfer | −L | −L | −L | −L | −L |
| Bonus when a foundation move reveals a card | 5 + h | 5 + h | 7 + h | 3.5 + h | 3 + h |

### Worked example: adding the contributions

In draw-one/unlimited, suppose a legal three-card tableau transfer uncovers a card in a source with four hidden cards. The four contributing scorecard features have values B=3, R=1, H=4, and P=3. Multiplying by that row's weights gives:

> **3 × (−1) + 5 + 4 × 1 + 3 × 1 = 9.**

A foundation move passing the support test without revealing a card scores 11; drawing scores −1. The player compares the totals for all eligible moves. If the foundation move also reveals a card, it receives the reveal and depth contributions too.

For example, in Vegas a revealing transfer with four face-down cards in its source scores 7 (independent of run length), beating a nonrevealing foundation move passing the support test at 6.5; drawing scores −1. In unlimited draw-one, recycling scores 0.5. A foundation move failing the support test starts at 0 and still receives any reveal bonus.

Vegas has no recycle or partial-run transfer. Revealing and emptying are mutually exclusive. The program excludes repeated positions and redundant whole-column relocations to empty columns. Ties favor stock actions, then waste moves, then tableau sources left to right; foundations precede transfers, generated longest first. Equivalent empty destinations use the first column.

### Measured performance of the playable scorecards

These are **computer-executed scorecards** on the same 250,000 held-out deals per variant. Exact bookkeeping, cycle avoidance, and tie-breaking are part of the experiment. A person may use the priorities, but these percentages are not established human win rates. The Vegas scorecard was selected for wins; its earnings have not been separately optimized.

| Variant | Eight-feature win rate | 95% interval |
|:--|:--|:--|
| Draw one / four passes | 49.1440% | 48.948 to 49.340% |
| Draw one / unlimited | 50.2260% | 50.030 to 50.422% |
| Draw three / four passes | 10.3824% | 10.263 to 10.503% |
| Draw three / unlimited | 14.8720% | 14.733 to 15.012% |
| Vegas / one pass | 2.5828% | 2.521 to 2.646% |

## Turning the scores into play

Uncover blocked columns, use the foundation-support test, and distinguish productive transfers from rearrangement. The coefficients express competing priorities, not unconditional instructions. A reserve card may still be needed as an intermediate tableau support.

Unlimited draw-one allows returning later, changing waste urgency compared with a last pass, without guaranteeing progress. Under draw three, removing cards changes later packet alignment. Inspect the exposed waste card; one-card stock habits need rethinking.

Some buried draw-three packet cards were never exposed on top. Their identities are not automatically valid memory features. The eight-feature scorecards therefore omit all three waste-history features in every variant. The headline computer players can inspect hidden identities through successor scoring; their rates are not established human-performance rates.

## Published winnability results {#published-results}

**A deal's winnability and a player's win rate answer different questions.** A deal is winnable if some legal sequence completes it. A particular player can fail to find that sequence. Published solver studies examine *thoughtful Klondike*: all card identities are known, while movement and reveal rules still apply. The estimates below use unlimited recycles and allow partial tableau transfers. [Blake and Gent, §2](https://arxiv.org/html/1906.12314v6#S2) and [§4.3](https://arxiv.org/html/1906.12314v6#S4.SS3)

| Variant | Foundation → tableau moves | Estimated winnable deals | Published source |
|:--|:--|:--|:--|
| Draw one / unlimited | Allowed | 90.454% ± 0.090 percentage points | [Dang et al., §5](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S5) |
| Draw three / unlimited | Allowed | 81.942% ± 0.080 percentage points | [Dang et al., §5](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S5) |
| Draw one / unlimited | Forbidden, as in our game | 90.204% ± 0.093 percentage points | [Blake and Gent, Table 3](https://arxiv.org/html/1906.12314v6#S4.T3) |
| Draw three / unlimited | Forbidden, as in our game | 81.536% ± 0.055 percentage points | [Dang et al., §6.3](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S6.SS3) |

These are **95% confidence intervals from sampled deals**, not exact fractions over every shuffle. Unresolved searches are accounted for conservatively. Blake and Gent's often-quoted estimates with foundation returns are 90.480% ± 0.116 points and 81.945% ± 0.084 points. Dang and colleagues refined these by resolving additional deals; their no-return draw-three estimate uses two million fully classified deals. [Blake and Gent, §8.1](https://arxiv.org/html/1906.12314v6#S8.SS1); [Dang et al., §§5 and 6.3](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S6.SS3)

### How can a solver know a deal is winnable?

A verified legal winning sequence certifies a win. A complete, correct search or another sound proof can establish impossibility. A timeout establishes neither. A website can therefore supply guaranteed-winnable deals by retaining only deals for which it has found solutions. Such a pool need not represent uniformly random deals. Solvitaire uses backtracking search; Dang and colleagues also use constraint models to establish whether solutions exist. [Solvitaire's search method](https://arxiv.org/html/1906.12314v6#S5); [constraint models](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S3)

### What this means for our results

Our selected unlimited players win about **56.00% in draw one** and **16.59% in draw three**. They can inspect hidden cards, so lack of hidden-card access does not explain their gap from the published thoughtful estimates. They follow one greedy trajectory, with cycle avoidance and a 1,000-move cap; the published solvers search for solutions. The no-return rows are the closer rule comparisons. We have not run those solvers on our test deals, and do not classify our failed attempts as impossible. The unlimited estimates do not describe our four-pass or Vegas games.

**The optimal success rate with genuinely hidden information remains open.** A winning line may require an irreversible choice before the relevant card is observed. Thoughtful winnability gives an upper bound on what a player could achieve under matching rules; it does not supply an optimal observable strategy. [Blake and Gent, §10](https://arxiv.org/html/1906.12314v6#S10)

### References for the solver results

- Charlie Blake and Ian Gent, [*The Winnability of Klondike Solitaire and Many Other Patience Games*](https://doi.org/10.1613/jair.1.17167), *Journal of Artificial Intelligence Research*, 85, Article 21 (2026). [Open full text](https://arxiv.org/html/1906.12314v6). Earlier preprints circulated before the journal publication.
- Nguyen Dang, Ian P. Gent, Peter Nightingale, Felix Ulrich-Oltean and Jack Waller, [*Constraint Models for Klondike*](https://doi.org/10.4230/LIPIcs.CP.2025.9), *CP 2025*, LIPIcs 340, Article 9 (2025). [Open full text](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html). This paper refines results available in the earlier Solvitaire preprint.

## How these results compare with earlier research {#earlier-research}

Published win rates provide useful context for this player. A fair comparison also needs the same rules, access to card information and computational limits. These earlier experiments used different combinations of those conditions.

**The Microsoft-based 13.05% benchmark is real, but its setup differs.** Yan, Diaconis, Rusmevichientong and Van Roy studied thoughtful solitaire: all card identities were known, draw three had unlimited redeals, and tableau transfers had to move the entire face-up block. Their heuristic won 13.05% of 10,000 games, with a reported 99% interval of ±0.882 percentage points. Its initial scores were +5 for tableau→foundation and waste→tableau, −10 for foundation→tableau, and zero otherwise. King scores and tie priorities also depended on Queen availability and the source column's hidden-card count; remaining ties were random. It suppressed tableau juggling and stopped after an unproductive stock cycle. See [*Solitaire: Man Versus Machine*, rules on PDF p3, heuristic on pp4–5 and results on p7](https://proceedings.neurips.cc/paper_files/paper/2004/file/48c3ec5c3a93a9e294a8a6392ccedeb4-Paper.pdf). This is the NIPS 2004 paper commonly cited with its 2005 proceedings date.

**A later paper provides a different random/greedy comparison.** Bjarnason, Fern and Tadepalli reported **7.135% random** and **12.992% greedy**, each over one million games. Their draw-three game allowed unlimited redeals and partial tableau transfers, with hidden tableau cards but known stock cards. The K+ representation combined stock turns with card plays, offering all stock plays reachable through drawing. They rejected repeated states and used a greedy completion search once no tableau cards remained hidden, including for the random policy. Thus their random benchmark is not the same experiment as choosing among our individual draw, recycle and card-move actions. See [*Lower Bounding Klondike Solitaire with Monte-Carlo Planning*, printed pp26–28](https://cdn.aaai.org/ojs/13363/13363-40-16880-1-2-20201228.pdf).

**The remembered “about 8%” has an older source too.** Aldous and Diaconis report that Amy Rabb's computer won about 8% under draw-three rules with unlimited cycles and only the top card exposed. That account does not establish that the program chose uniformly among legal moves. We therefore do not label this figure a verified random-play baseline. See [their 1999 paper, §6.1, printed p429](https://www.stat.berkeley.edu/~aldous/Papers/me86.pdf).

**We have not performed a matched replication of these historical benchmarks.** Both historical algorithm studies allowed returning foundation cards to the tableau; our rules forbid it. Stock information, tableau-transfer rules, action representation, tie-breaking, completion search and stopping conditions also differ. Our attempts use repeated-position avoidance and a 1,000-move cap. Listing these differences does not establish which ones caused a performance gap.

A four-pass result cannot establish that a player is worse than random by comparison with an unlimited-redeal benchmark. Conversely, a larger percentage does not by itself establish superiority over earlier work. A matched comparison would run the published strategies and this player on common deals with explicitly aligned rules, information and computational limits.

## Vegas: what do you earn per $52 deal? {#vegas-earnings}

The advisor-inspired Vegas game uses draw one, one pass, and whole visible-run transfers. Pay **$52 for the deck and receive $5 per foundation card**: net earnings are **5 × foundation cards − 52**. Turning a card face up earns nothing. These are the rules of this experiment, not a claim about every casino.

The main earnings policy is the **payout-focused policy**, selected before confirmation to maximize foundation cards, with 35 nonzero weights. On 250,000 fresh confirmation deals, its **mean net return was −$5.73 per deal; the median was −$17.00.** It made a profit on 25.7260% of deals and a loss on 74.2740%. It lost the entire $52 stake on 0.4700% and completed all 52 foundation cards on 2.8536%. This fixed policy can inspect the full deal; these are computer results, not measured human earnings.

**Exactly breaking even is impossible:** ten foundation cards return $50, a $2 loss; eleven return $55, a $3 profit. Possible net returns run from −$52 to +$208 in $5 steps.

The 5th, 25th, 50th, 75th, and 95th percentiles of individual net returns were −$42.00, −$27.00, −$17.00, +$3.00, +$53.00, respectively. The mean's 95% confidence interval is −$5.90 to −$5.56. This normal-approximation interval describes uncertainty in the **average**, not a range containing 95% of individual deal outcomes. The return distribution is uneven: frequent losses coexist with a smaller chance of much larger positive payouts.

![Distribution of net earnings from the payout-focused Vegas policy: losses are common, with a smaller positive-return tail extending to a $208 net win.](brute_force/results/vegas-earnings.png)

*Net earnings for the frozen payout-focused policy on 250,000 confirmation deals. The chart and table summarize the saved outcomes; no new deals or policy fitting were used.*

| Foundation cards | Net earnings | Deals | Probability |
|:--|:--|:--|:--|
| 0 | −$52.00 | 1,175 | 0.4700% |
| 1–5 | −$47.00 to −$27.00 | 81,094 | 32.4376% |
| 6–10 | −$22.00 to −$2.00 | 103,416 | 41.3664% |
| 11–15 | +$3.00 to +$23.00 | 39,377 | 15.7508% |
| 16–25 | +$28.00 to +$73.00 | 16,086 | 6.4344% |
| 26–51 | +$78.00 to +$203.00 | 1,718 | 0.6872% |
| 52 | +$208.00 | 7,134 | 2.8536% |

**These results do not isolate the value of splitting stacks.** The Vegas rules change both the stock-pass limit and permission to split face-up runs. Comparing Vegas with a four-pass game cannot tell us how much of the difference comes from splitting alone. That requires a matched one-pass comparison with splitting allowed and forbidden; this study has not performed it.

The [complete 53-point earnings distributions](brute_force/results/vegas-earnings.json) contain every foundation count, net return, probability, quantile, and source hash. The payout-focused player is the `profit` record; other research records remain available in the data archive. The [earnings analyzer](brute_force/vegas_earnings.py) reconstructs them from the frozen confirmation outcomes. This is a new summary of existing test data; it changes no policy and makes no new selection. From the repository root, verify it with:

```bash
cd original
python3 -m brute_force.vegas_earnings --check
```

To regenerate the chart with the [plotting script](../scripts/plot_vegas_earnings.py), run `python3 scripts/plot_vegas_earnings.py` from the repository root with the optional Matplotlib dependency installed.

## Progress, winning chances, and logistic fits {#progress-and-winning}

This section covers **all five variants**, using the same selected single-attempt players as the main results: the win-focused player for draw one and draw three, and the payout-focused player for Vegas. Each uses 250,000 held-out deals. We replayed the frozen policies to record observations, requiring an exact match to every original win/loss and final foundation count, plus aggregate moves and cutoffs. No player was retuned.

At a threshold x, each graph asks: **among attempts that reached at least x cards, what fraction eventually won?** Each deal counts once per threshold, regardless of how long it stayed there. These are fixed-policy continuation rates; they do not determine whether a different continuation could win.

> **Conditional win rate = winning attempts reaching x ÷ all attempts reaching x.**

The left graph counts foundation cards. The right counts **distinct cards actually observed**: the initial seven face-up tableau cards, later tableau reveals, and each exposed waste top. Previously seen cards remain counted through burial and recycling, and cards in foundations remain counted. In draw three, the other cards in a newly drawn packet are not counted until individually exposed. This assumes perfect memory and excludes deductions about unseen identities and the model's ability to peek. It measures what has been exposed during the attempt, even though the computer policy itself has access to hidden identities.

All these games forbid foundation returns, so foundation counts never decrease. Cumulative observed counts never decrease either. The maximum reached can therefore be read from the final count. At 52 foundation cards the game is already won; observing all 52 cards is a different milestone.

| Variant | Before play | Reached 20 foundations | Reached 30 foundations | Observed all 52 |
|:--|:--|:--|:--|:--|
| Draw one / four passes | 54.36% | 93.14% | 98.86% | 99.81% |
| Draw one / unlimited | 56.00% | 93.95% | 98.97% | 100.00% |
| Draw three / four passes | 10.95% | 76.40% | 94.42% | 96.55% |
| Draw three / unlimited | 16.59% | 84.72% | 97.06% | 98.07% |
| Vegas / one pass | 2.85% | 50.66% | 92.24% | 60.76% |

**These are conditional comparisons, not causal effects.** Every winner reaches every threshold, so the numerator stays fixed while the qualifying group shrinks. Both empirical curves must be nondecreasing by construction. The curves are not human win rates or optimal-play probabilities. Shading shows pointwise 95% Wilson intervals for the empirical proportions; overlapping thresholds do not provide independent observations or simultaneous bands.

### Reading the logistic fits {#progress-logistic-models}

We fit two simple descriptive families separately to each curve, then display the one with smaller unweighted root-mean-square error (RMSE). Both estimate two coefficients, **b** and **m**:

> **p(x) ≈ c + (1 − c) / (1 + exp[−b(x − m)]).**

For an **ordinary logistic**, c=0. For a **baseline-adjusted logistic**, c is fixed at that player's overall win rate. It is a lower asymptote, not a constraint that the fitted curve exactly match the first empirical point.

**m** is the card count halfway between the curve's asymptotes: its fitted probability is (1+c)/2. It means a 50% chance only when c=0. **b** controls steepness. In the ordinary model, each additional card multiplies the conditional odds by exp(b), and the odds double over ln(2)/b cards. With a nonzero floor, that interpretation applies to the rescaled probability q=(p−c)/(1−c), not to the actual win odds.

The tables give the fitted probability at m in parentheses. Any midpoint outside the measured card-count range is an extrapolation, not a milestone reached during play.

We fit foundation thresholds 0–51, excluding 52 because it is already a win, and observed thresholds 7–52. RMSE and maximum errors below are in **percentage points**. The fits and family choice describe these same data; they have not been independently validated. We do not report coefficient p-values or standard errors that would incorrectly treat the thresholds as independent trials. The exact empirical probabilities remain the primary results.

### Draw one / four passes {#progress-draw1-limited}

![Draw one / four passes: eventual win probability against foundation cards and observed cards, with fitted logistic curves.](brute_force/results/draw1_limited-progress-logistic.png)

| Curve | Displayed model | Floor c | Slope b | Midpoint m (win chance) | RMSE (pp) | Max error (pp) |
|:--|:--|:--|:--|:--|:--|:--|
| Foundation cards | Baseline-adjusted | 54.3632% | 0.26636 | 12.53 (77.2%) | 1.075 | 2.427 |
| Observed cards | Baseline-adjusted | 54.3632% | 0.38367 | 44.67 (77.2%) | 1.041 | 3.474 |

Of **136,160 attempts** that observed all 52 cards, **135,908 eventually won (99.81%)**. [Empirical curves without fits](brute_force/results/draw1_limited-progress.png) · [Download fitted-curve SVG](brute_force/results/draw1_limited-progress-logistic.svg).

### Draw one / unlimited {#progress-draw1-unlimited}

![Draw one / unlimited: eventual win probability against foundation cards and observed cards, with fitted logistic curves.](brute_force/results/draw1_unlimited-progress-logistic.png)

| Curve | Displayed model | Floor c | Slope b | Midpoint m (win chance) | RMSE (pp) | Max error (pp) |
|:--|:--|:--|:--|:--|:--|:--|
| Foundation cards | Baseline-adjusted | 56.0012% | 0.26489 | 11.92 (78.0%) | 1.083 | 2.567 |
| Observed cards | Baseline-adjusted | 56.0012% | 0.37002 | 44.05 (78.0%) | 1.038 | 3.625 |

Of **140,003 attempts** that observed all 52 cards, **140,003 eventually won (100.00%)**. [Empirical curves without fits](brute_force/results/draw1_unlimited-progress.png) · [Download fitted-curve SVG](brute_force/results/draw1_unlimited-progress-logistic.svg).

### Draw three / four passes {#progress-draw3-limited}

![Draw three / four passes: eventual win probability against foundation cards and observed cards, with fitted logistic curves.](brute_force/results/draw3_limited-progress-logistic.png)

| Curve | Displayed model | Floor c | Slope b | Midpoint m (win chance) | RMSE (pp) | Max error (pp) |
|:--|:--|:--|:--|:--|:--|:--|
| Foundation cards | Ordinary | 0.0000% | 0.17968 | 13.60 (50.0%) | 0.713 | 2.951 |
| Observed cards | Baseline-adjusted | 10.9476% | 0.28504 | 46.08 (55.5%) | 2.717 | 10.442 |

Of **28,348 attempts** that observed all 52 cards, **27,369 eventually won (96.55%)**. **The observed-card logistic underestimates the final point by 10.44 percentage points**; it misses part of the sharp final increase. Use the empirical rate for this milestone. [Empirical curves without fits](brute_force/results/draw3_limited-progress.png) · [Download fitted-curve SVG](brute_force/results/draw3_limited-progress-logistic.svg).

### Draw three / unlimited {#progress-draw3-unlimited}

![Draw three / unlimited: eventual win probability against foundation cards and observed cards, with fitted logistic curves.](brute_force/results/draw3_unlimited-progress-logistic.png)

| Curve | Displayed model | Floor c | Slope b | Midpoint m (win chance) | RMSE (pp) | Max error (pp) |
|:--|:--|:--|:--|:--|:--|:--|
| Foundation cards | Ordinary | 0.0000% | 0.18294 | 10.83 (50.0%) | 0.943 | 4.477 |
| Observed cards | Baseline-adjusted | 16.5932% | 0.26380 | 44.69 (58.3%) | 2.597 | 8.662 |

Of **42,300 attempts** that observed all 52 cards, **41,483 eventually won (98.07%)**. **The observed-card logistic underestimates the final point by 8.66 percentage points**; it misses part of the sharp final increase. Use the empirical rate for this milestone. [Empirical curves without fits](brute_force/results/draw3_unlimited-progress.png) · [Download fitted-curve SVG](brute_force/results/draw3_unlimited-progress-logistic.svg).

### Vegas / one pass {#progress-vegas}

![Vegas / one pass: eventual win probability against foundation cards and observed cards, with fitted logistic curves.](brute_force/results/vegas-progress-logistic.png)

| Curve | Displayed model | Floor c | Slope b | Midpoint m (win chance) | RMSE (pp) | Max error (pp) |
|:--|:--|:--|:--|:--|:--|:--|
| Foundation cards | Ordinary | 0.0000% | 0.23487 | 19.86 (50.0%) | 0.635 | 1.920 |
| Observed cards | Baseline-adjusted | 2.8536% | 0.45045 | 51.52 (51.4%) | 1.121 | 4.045 |

Of **11,742 attempts** that observed all 52 cards, **7,134 eventually won (60.76%)**. [Empirical curves without fits](brute_force/results/vegas-progress.png) · [Download fitted-curve SVG](brute_force/results/vegas-progress-logistic.svg).

### Why the Vegas foundation curve looks logistic {#why-logistic}

The ordinary fit is **p(k) ≈ 1 / (1 + exp[−0.23487(k − 19.86)])**. A memorable approximation is **p(k) ≈ 1 / (1 + 2^((20 − k)/3))**: about 50% at 20 foundation cards, with conditional odds doubling roughly every three additional cards. Its coefficients summarize this policy's attempts; they are not universal constants of Klondike.

There is a direct mathematical interpretation. Let W be the number of wins and L(k) the number of losing attempts that reached at least k foundations. Then **p(k)=W/(W+L(k))**, so **p(k)/(1−p(k))=W/L(k)**. If the remaining group of losing attempts shrinks approximately exponentially with k, the odds grow approximately exponentially and p(k) looks logistic. This is an empirical explanation in terms of the distribution of failed attempts, not a proof that one extra foundation card causes a fixed benefit.

For this fit, RMSE is 0.635 percentage points and maximum error is 1.920 points. The main discrepancy is near the start; a logistic also approaches 100% asymptotically, while reaching 52 foundations is an exact win. In Vegas, observing all cards can leave one-pass waste access blocked, so the observed-card curve need not approach 100% over the physically possible range. Do not extrapolate either fit beyond its card-count domain.

### Data and reproduction

The [complete progress data](brute_force/results/progress-study.json) includes every threshold's denominator, win count, probability, and interval. The [fit records](brute_force/results/progress-logistic.json) retain both descriptive families and their errors. [Replay provenance](brute_force/results/progress-study.collection.json) binds observations to the frozen study and an isolated recording build; the original engine source is preserved.

From `original/`, verify with `python3 -m brute_force.progress_study --check`. From the repository root, verify fit arithmetic with `python3 scripts/fit_progress.py --check`. Generate empirical figures with `python3 scripts/plot_progress.py` (Matplotlib), or refit and render fitted figures with `python3 scripts/fit_progress.py` (SciPy and Matplotlib).

## Training, confirmation, and computation limits {#search-confirmation-and-computation-limits}

Training used 5,000 common deals (seed 2026092601), rule-sensitive starting points, a coordinate sweep, and 24 sparse mutation proposals per family. The training record contains 231–340 distinct candidate evaluations per variant across its families. Up to 4 leading candidates plus the family's starting policy were evaluated on 50,000 different deals (seed 2026092602). Validation selected the single policies. Complete wins were primary, except for the Vegas foundation objective.

All selections were frozen before the 250,000-deal confirmation (seed 2026092699). Every frozen policy was reported. The test selected no weights. The front page presents the selected single-attempt players and playable scorecards; the complete research records retain the other evaluations. This search was not exhaustive. Unlimited-pass models fixed consumed-pass-pressure coefficients to zero.

### Runs stopped by the move limit

**No tested run was stopped by the 1,000-move limit.** The table counts runs that reached this limit without winning. A zero means no run was cut short by the move budget; it is not a win count, loss count, or count of unsolvable deals. A run can also stop when no eligible continuation remains after move pruning and repeated-position avoidance. That is a failure of this policy's trajectory, not a proof that the deal cannot be won. Increasing the move limit alone cannot extend a trajectory that has already stopped this way.

This table follows the selected single-attempt players in the main results, including the payout-focused Vegas player.

| Variant | Attempts stopped by the move limit | Test deals |
|:--|:--|:--|
| Draw one / four passes | 0 | 250,000 |
| Draw one / unlimited | 0 | 250,000 |
| Draw three / four passes | 0 | 250,000 |
| Draw three / unlimited | 0 | 250,000 |
| Vegas / one pass | 0 | 250,000 |

## All 42 features explained {#feature-catalog}

A feature describes a candidate move or the position it would produce. The player multiplies each feature's value by its weight, adds the contributions, and chooses the highest-scoring eligible move. Several features can apply to the same move. For example, recycling activates both the general stock-action feature and the additional recycle feature.

**Binary** features are 1 when their condition holds and 0 otherwise. **Numeric** features count cards, moves, ranks, or rank differences. Unless an entry says otherwise, its value is 0 when the move does not meet its conditions. Examples below give **feature values, before multiplication by weights**. Aces have rank 1 and kings rank 13; an empty foundation has height 0. Counts described as “before” refer to the position before the candidate move.

The information labels distinguish three categories:

- **Visible:** 28 features use the current face-up cards, foundation heights, column sizes, stock size, and pass count. Counting face-down cards does not require knowing their identities.
- **Hidden:** 11 features can use an identity that the player has not yet observed, by inspecting the result of a hypothetical move. The full model is allowed to peek at the actual deal this way. A feature need not involve a hidden card on every occasion to belong to this category.
- **Buried-waste memory:** three features inspect the waste card underneath the current top. In draw one, that card was previously exposed, so perfect memory or permitted waste inspection would suffice. In draw three, a buried packet card may never have been exposed as the waste top. The eight-feature scorecards exclude all three features in every variant, as well as the 11 hidden features.

These are 42 available feature slots, not necessarily 42 nonzero weights. A nonzero coefficient can also be inactive under particular rules: Vegas has no recycle move, for example. A larger coefficient does not by itself mean a more important feature. Binary indicators and card counts have different scales, several features overlap, and their contributions combine. Nor does a negative coefficient prove that a move is generally bad.

The numbers below are the features' positions in the saved parameter list, numbered 1–42; array indices in code start at 0. The definitions follow the [Python feature implementation](solitaire/player.py) and its [native counterpart](brute_force/native_solver.cpp). The [information audit](brute_force/results/human-strategy-candidates.json) records the feature masks used for the observable strategies.

### Foundation moves and support

#### 1. Foundation support test {#feature-safe-foundation}

**Visible · binary.** `safe_foundation` is 1 for a foundation move if the card is an ace, or if both opposite-color foundations have reached at least one rank below it.

*Example:* Moving the 5 of clubs to its foundation gives 1 when both red foundations have reached at least 4. This is a tableau-support test, not a theorem that immediately playing the card is always best. Removing a waste card can also change draw-three packet timing; the benchmarks do not force this move.

#### 6. Any foundation move {#feature-foundation-move}

**Visible · binary.** `foundation_move` is 1 for any legal move from the waste or tableau to a foundation, whether or not it passes the support test.

*Example:* Playing an exposed 3 onto its suit's 2 gives 1. A move between tableau columns gives 0.

#### 13. Covering a foundation-ready card {#feature-blocks-foundation}

**Visible · binary.** `blocks_foundation` is 1 when a tableau placement covers a destination's top card that could currently move to its foundation.

*Example:* Placing a black 4 on a red 5 gives 1 if that 5 was eligible for its foundation before the placement.

#### 14. Rank sent to foundation {#feature-foundation-rank}

**Visible · numeric.** `foundation_rank` is the rank of the card being moved to a foundation.

*Example:* Moving an 8 to its foundation gives 8; moving that same card onto the tableau gives 0.

#### 29. Visible cards needing support {#feature-foundation-support-demand}

**Visible · numeric.** `foundation_support_demand` counts opposite-color cards one rank below the card being promoted to foundation, among all face-up tableau cards and the waste top. These lower cards might need the promoted card as tableau support. They need not currently be movable.

*Example:* When promoting a black 5, two visible red 4s give a value of 2. An ace has no lower-rank cards to support, so its value is 0.

#### 41. Lag of the receiving foundation {#feature-foundation-lag}

**Visible · numeric.** `foundation_lag` applies to foundation moves. It is the highest foundation height minus the current height of the receiving foundation, measured before the move.

*Example:* If the highest foundation is at 9 and clubs are at 3, playing the 4 of clubs gives 9 − 3 = 6.

#### 42. Gap in foundation support {#feature-unsafe-foundation-distance}

**Visible · numeric.** `unsafe_foundation_distance` applies to foundation moves. For a card of rank r, it is r − 1 minus the lower of the two opposite-color foundation heights, with negative values replaced by 0. It grades the shortfall in feature 1's support test.

*Example:* Promoting a black 5 when the lower red foundation is at 2 gives 4 − 2 = 2. If both red foundations have reached 4, the value is 0.

### Tableau transfers and reveals

#### 2. Uncovering a face-down card {#feature-reveal-hidden}

**Visible · binary.** `reveal_hidden` is 1 when a tableau move, either to another column or to a foundation, uncovers a face-down card in its source.

*Example:* Moving a visible 7–6 run off a face-down card gives 1. Its value does not depend on the identity of the card being uncovered.

#### 4. Cards placed onto the tableau {#feature-tableau-build}

**Visible · numeric.** `tableau_build` is the number of cards placed onto a tableau column, from either another column or the waste.

*Example:* A three-card transfer gives 3; a waste-to-tableau move gives 1. A foundation move gives 0.

#### 7. Depth of a revealing move {#feature-reveal-depth}

**Visible · numeric.** `reveal_depth` is the number of face-down cards in the source before a move that uncovers one of them. It is 0 if the move reveals nothing.

*Example:* Revealing the topmost of four face-down cards gives 4, even though only one card turns face up. This distinguishes revealing deeply blocked columns from revealing nearly cleared ones.

#### 15. Hidden cards in the source {#feature-source-hidden}

**Visible · numeric.** `source_hidden` counts face-down cards in the source of any tableau-to-tableau or tableau-to-foundation move. Unlike feature 7, it applies even when the move does not uncover one.

*Example:* Moving the last card of a visible run while leaving other face-up cards above four face-down cards gives 4.

#### 20. Tableau to foundation {#feature-tableau-to-foundation}

**Visible · binary.** `tableau_to_foundation` is 1 when a card moves from a tableau column to a foundation.

*Example:* Promoting an exposed tableau ace gives 1. Promoting a waste ace gives 0 for this feature, although both moves activate feature 6.

#### 21. Tableau to tableau {#feature-tableau-to-tableau}

**Visible · binary.** `tableau_to_tableau` is 1 for a transfer between tableau columns, regardless of how many cards move.

*Example:* Moving a four-card run gives 1 here and 4 for feature 4.

#### 22. Rearrangement without an immediate reveal or clearing {#feature-non-reveal-tableau-move}

**Visible · binary.** `non_reveal_tableau_move` is 1 for a tableau transfer that neither uncovers a face-down card nor empties its source.

*Example:* Moving the end of a visible run while leaving another face-up card in the source gives 1. This records the immediate effect; it does not prove the rearrangement is useless.

#### 23. Length of a productive transfer {#feature-productive-stack-length}

**Visible · numeric.** `productive_stack_length` counts cards in a tableau-to-tableau transfer that either uncovers a face-down card or empties its source. Other moves give 0, including waste-to-tableau moves.

*Example:* A three-card transfer that reveals a card gives 3. In the eight-feature scorecards, its positive contribution cancels the per-card penalty from feature 4.

### Empty columns and destinations

#### 3. Filling an empty column with a king {#feature-empty-king}

**Visible · binary.** `empty_king` is 1 when a king, or a king-led run, moves into an empty column.

*Example:* Parking a waste king in a hole gives 1. This feature treats the last empty column and one of several empty columns alike.

#### 8. Emptying a source column {#feature-empty-source}

**Visible · binary.** `empty_source` is 1 when a tableau move removes every remaining card from its source, either to another column or to a foundation.

*Example:* Sending a column's sole ace to foundation gives 1. Moving its entire two-card run to another column also gives 1.

#### 11. Hidden cards under the destination {#feature-destination-hidden}

**Visible · numeric.** `destination_hidden` counts face-down cards in the destination before a tableau placement.

*Example:* Building onto a column with three face-down cards and two face-up cards gives 3. Building into an empty column gives 0.

#### 12. Visible cards in the destination {#feature-destination-run}

**Visible · numeric.** `destination_run` counts face-up cards in the destination before a tableau placement.

*Example:* Building onto that same column with three face-down cards and two face-up cards gives 2.

#### 16. Creating the first empty column {#feature-creates-first-empty}

**Visible · binary.** `creates_first_empty` is 1 when all seven columns are occupied before the move and the move empties its source.

*Example:* Clearing a column while the other six are occupied gives 1. Clearing a second column when a hole already exists gives 0.

#### 17. Creating a hole with a king available {#feature-first-empty-with-king}

**Visible · binary.** `first_empty_with_king` is 1 when the move creates the first empty column and the resulting position offers a legal king move into an empty column.

*Example:* Clearing a column while a king is on top of the waste gives 1. Creating an empty source does not itself uncover a hidden card, so checking king availability here does not require peeking.

### Visible stock timing and waste play

#### 5. Drawing or recycling {#feature-stock-action}

**Visible · binary.** `stock_action` is 1 for a draw or a recycle.

*Example:* Drawing a packet of three cards gives 1, not 3. Recycling also gives 1 and additionally activates feature 10.

#### 9. Playing the waste onto the tableau {#feature-waste-to-tableau}

**Visible · binary.** `waste_to_tableau` is 1 when the exposed waste card moves to a tableau column.

*Example:* Playing a waste 7 onto an opposite-color 8 gives 1. Playing it to foundation gives 0 for this feature.

#### 10. Recycling {#feature-recycle}

**Visible · binary.** `recycle` is 1 when the waste is turned back into stock. It is 0 for an ordinary draw.

*Example:* With stock empty, starting another permitted pass gives 1. Its weighted contribution is added to the stock-action contribution; this allows drawing and recycling to receive different scores.

#### 30. Number of the next recycle {#feature-recycle-pressure}

**Visible · numeric.** `recycle_pressure` is the number of recycles already used plus 1, only when recycling under a finite recycle limit. It is always 0 under unlimited-pass rules.

*Example:* On the second recycle of a limited-pass game, the value is 2. Drawing during that pass gives 0 for this feature.

#### 31. Stock size when drawing {#feature-draw-stock-remaining}

**Visible · numeric.** `draw_stock_remaining` is the stock size before a draw.

*Example:* If ten cards remain when considering a draw-three action, the value is 10, even though seven will remain afterward.

#### 38. Drawing past a playable waste card {#feature-draw-buries-playable-waste}

**Visible · binary.** `draw_buries_playable_waste` is 1 when drawing would cover the current waste top and that card currently has a legal tableau or foundation move.

*Example:* Drawing while a waste 7 can move onto an opposite-color 8 gives 1. The identity of the card about to be drawn is not needed.

#### 39. Pass pressure when playing the waste {#feature-waste-play-recycle-pressure}

**Visible · numeric.** `waste_play_recycle_pressure` is the number of recycles already used when a waste card moves to the tableau or a foundation, under a finite recycle limit. It is always 0 with unlimited passes.

*Example:* Playing a waste card after two recycles gives 2. Playing one on the first pass gives 0.

### Looking ahead at hidden cards

These features inspect the position after applying the candidate move. That successor can contain a card whose identity was unknown before the decision. Counts of follow-up moves count distinct rule-legal moves, not necessarily distinct cards or columns. These counts come before the player's selection filters: equivalent empty destinations or whole-column relocations can contribute even when the player would omit them, and previously visited positions are not excluded from these counts.

#### 18. Low rank of the newly revealed card {#feature-revealed-card-low-rank}

**Hidden · numeric.** `revealed_card_low_rank` is 14 minus the rank of a tableau card uncovered by the move, for a standard 13-rank deck. A move that reveals no card gives 0.

*Example:* Uncovering an ace gives 13, a 7 gives 7, and a king gives 1. Before making the move, a human does not know which value will apply.

#### 19. Newly revealed card ready for foundation {#feature-revealed-card-foundation-ready}

**Hidden · binary.** `revealed_card_foundation_ready` is 1 if a tableau card uncovered by the move can immediately enter its foundation in the resulting position.

*Example:* Uncovering the 3 of clubs when clubs are at 2 gives 1.

#### 24. Playability of the next drawn card {#feature-draw-playable}

**Hidden · binary.** `draw_playable` is 1 for a draw whose resulting waste top has a legal foundation or tableau move.

*Example:* A draw-three packet whose top card is a black 7 gives 1 if a red 8 can receive it. The other two packet cards are not what this feature scores.

#### 26. Queen access after moving a king {#feature-empty-king-queen-access}

**Hidden · numeric.** `empty_king_queen_access` counts legal queen-led moves onto a column just filled by a king or king-led run. It is 0 if the candidate did not fill an empty column this way.

*Example:* Moving a lone black king off a hidden red queen makes that queen a legal follow-up onto the king, contributing 1. This possibility is why the feature is excluded from the visible set, even though some queen opportunities are already visible.

#### 27. Next foundation opportunities {#feature-next-foundation-moves}

**Hidden · numeric.** `next_foundation_moves` counts all legal moves to foundations after the candidate move, including opportunities it did not create.

*Example:* If the resulting position has three exposed cards that can move to foundations, its value is 3. One might be a card just revealed from the stock or tableau.

#### 28. Next opportunities to uncover cards {#feature-next-reveal-moves}

**Hidden · numeric.** `next_reveal_moves` counts legal follow-up moves that would uncover a face-down tableau card, whether they move to another column or to a foundation.

*Example:* If the resulting position offers exactly two such moves, the value is 2. A newly revealed card can affect which follow-ups are legal.

#### 32. Tableau destinations for the newly revealed card {#feature-revealed-card-tableau-moves}

**Hidden · numeric.** `revealed_card_tableau_moves` counts tableau columns that could receive the card uncovered by the candidate move.

*Example:* A newly uncovered red 7 with two exposed black 8s available has value 2. This counts possible destinations, not a promise that either move improves the game.

#### 33. Foundation distance of the newly revealed card {#feature-revealed-card-foundation-distance}

**Hidden · numeric.** `revealed_card_foundation_distance` is the newly uncovered card's rank minus the next rank needed by its suit's foundation, with negative values replaced by 0. It is 0 when no card is uncovered.

*Example:* Uncovering a 7 when its foundation is at 4 gives 7 − 5 = 2: the 5 and 6 must be added before that 7 can enter.

#### 34. Next drawn card ready for foundation {#feature-draw-foundation-ready}

**Hidden · binary.** `draw_foundation_ready` is 1 for a draw whose resulting waste top can immediately move to foundation.

*Example:* Drawing the 3 of diamonds onto the waste when diamonds are at 2 gives 1.

#### 35. Tableau destinations for the next drawn card {#feature-draw-tableau-moves}

**Hidden · numeric.** `draw_tableau_moves` counts tableau destinations for the waste top produced by a draw.

*Example:* If that card is a red 7 and two exposed black 8s can receive it, the value is 2.

#### 40. Next opportunities to clear a column {#feature-next-empty-source-moves}

**Hidden · numeric.** `next_empty_source_moves` counts legal follow-up moves that remove every card from their tableau source, either to another column or to a foundation.

*Example:* If there are exactly two legal moves that clear a source column, the value is 2. Two destinations for the same complete run count as two moves, even though both would empty the same column.

### Remembering buried waste cards

These three features apply when playing the current waste top to either the tableau or a foundation. They inspect the new waste top underneath it and are 0 if the waste becomes empty. Their category assumes the draw-one memory convention described above; they are not included in the playable eight-feature scorecards.

#### 25. Playability of the waste card underneath {#feature-waste-unlocks-playable}

**Buried-waste memory · binary.** `waste_unlocks_playable` is 1 when removing the waste top exposes another waste card with a legal foundation or tableau move in the resulting position.

*Example:* Playing the waste top and uncovering an ace whose foundation is empty gives 1.

#### 36. Waste card underneath ready for foundation {#feature-waste-unlocks-foundation-ready}

**Buried-waste memory · binary.** `waste_unlocks_foundation_ready` is 1 when the waste card exposed by removal can immediately enter its foundation.

*Example:* Removing the top waste card to expose the 3 of diamonds when diamonds are at 2 gives 1.

#### 37. Tableau destinations for the waste card underneath {#feature-waste-unlocks-tableau-moves}

**Buried-waste memory · numeric.** `waste_unlocks_tableau_moves` counts tableau destinations for the waste card exposed by removal.

*Example:* Exposing a red 7 beneath the waste top gives 2 if two black 8s can receive it in the resulting position.

## Evidence and reproduction

The [frozen protocol](brute_force/results/variant-study.protocol.json), [training and validation record](brute_force/results/variant-study.training.json), [confirmation results](brute_force/results/variant-study.confirmation.json), and [selected weights](brute_force/results/variant-study.selected-policies.json) record the rules, seeds, and outcomes. Indexed outcomes, source hashes, and executable hashes document provenance. Different C++ standard-library shuffles can produce different deals; exact replay requires matching the build.

Build the native player from the repository root, then run a selected policy in Python:

```bash
python3 scripts/build_native.py
cd original
python3 -m solitaire.play_variant draw3_unlimited --policy full --seed 7
```

Python's seeded deal is not an indexed native replay. Use `--policy simple_eight` for the playable scorecard, or `vegas --policy profit` for the selected Vegas earnings player. Other variants are `draw1_limited`, `draw1_unlimited`, and `draw3_limited`. The [study runner](brute_force/variant_study.py) supplies the experimental protocol; [this report generator](../scripts/update_strategy_guide.py) derives tables from completed records and assembles the [explanatory sections](guide-sections/players-and-training.md). Older policies and experiments remain in the repository's research records.

<!-- END GENERATED VARIANT STUDY -->
