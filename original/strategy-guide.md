# Solitaire Research: how rules change strategy

<!-- BEGIN GENERATED VARIANT STUDY -->

This guide studies **nine Klondike games**, with the same reporting format for every rule set. Draw count, stock-pass limits, tableau-transfer rules, and permission to return foundation cards define the game. Corresponding return-disabled and return-enabled rules appear next to one another throughout, with Vegas last.

Start with [all nine games at a glance](#all-nine-games), read [how the player works](#how-the-player-works), inspect the [headline results](#what-the-independent-test-found) or [playable scorecards](#a-scorecard-for-each-rule), and use the [feature reference](#feature-catalog) for definitions.

<a id="foundation-returns"></a>
<a id="the-original-five-games"></a>
<a id="the-five-games"></a>

## All nine games at a glance {#all-nine-games}

| Game | Cards per draw | Maximum stock passes | Foundation → tableau | Headline primary win rate | Eight-feature primary win rate |
|:--|:--|:--|:--|:--|:--|
| Draw one / four passes / returns off | 1 | 4 | Not allowed | 54.35% | 49.06% |
| Draw one / four passes / returns on | 1 | 4 | Allowed | 56.99% | 48.91% |
| Draw one / unlimited / returns off | 1 | Unlimited | Not allowed | 55.97% | 50.16% |
| Draw one / unlimited / returns on | 1 | Unlimited | Allowed | 59.21% | 49.56% |
| Draw three / four passes / returns off | 3 | 4 | Not allowed | 10.94% | 10.38% |
| Draw three / four passes / returns on | 3 | 4 | Allowed | 13.43% | 11.55% |
| Draw three / unlimited / returns off | 3 | Unlimited | Not allowed | 16.51% | 14.85% |
| Draw three / unlimited / returns on | 3 | Unlimited | Allowed | 19.55% | 15.93% |
| Vegas / one pass / returns off | 1 | 1 | Not allowed | 2.83% | 2.53% |

Each percentage uses **2,500,000 primary deals** for that game’s frozen player and **one attempt per deal**. These are policy win rates, not exact winnability or measured human performance. The headline uses full information; the eight-feature scorecard uses visible information. The Vegas headline was selected for payout rather than wins.

### Rules shared and varied

| Game | Cards per draw | Maximum stock passes | Splitting face-up runs | Foundation → tableau |
|:--|:--|:--|:--|:--|
| Draw one / four passes / returns off | 1 | 4 | Allowed | Not allowed |
| Draw one / four passes / returns on | 1 | 4 | Allowed | Allowed |
| Draw one / unlimited / returns off | 1 | Unlimited | Allowed | Not allowed |
| Draw one / unlimited / returns on | 1 | Unlimited | Allowed | Allowed |
| Draw three / four passes / returns off | 3 | 4 | Allowed | Not allowed |
| Draw three / four passes / returns on | 3 | 4 | Allowed | Allowed |
| Draw three / unlimited / returns off | 3 | Unlimited | Allowed | Not allowed |
| Draw three / unlimited / returns on | 3 | Unlimited | Allowed | Allowed |
| Vegas / one pass / returns off | 1 | 1 | Whole visible run | Not allowed |

All games use 52 cards and seven tableau columns. The **tableau** builds downward in alternating colours, with Kings in empty columns. The **stock** supplies the draw; only the top of the **waste** can be played. The four **foundations** build upward by suit from Ace to King. Four passes means the initial stock pass plus three recycles. Draw three turns up at most three remaining cards; the other cards in the packet become playable only when exposed. Splitting means moving the end of a face-up run. Vegas moves the whole visible run between columns, while an individual top card can still move to a foundation.

Where foundation returns are allowed, only the top card of a nonempty foundation may move back. It must build on an exposed opposite-colour card one rank higher, or be a King placed into an empty column. Its foundation height decreases by one. A foundation cannot supply an entire run or place a card in the stock or waste. This move is also called *worrying back* or *rollback*. It is a rule permission, not a requirement to return a card.

**Unlimited stock passes do not mean unlimited computation.** Each greedy trajectory has a 1,000-move cap and repeated-position avoidance. Allowing another legal move cannot reduce optimal winnability, but it can worsen a greedy player’s choices. These separately selected policies do not isolate a causal rule effect.

## How the computer chooses a move {#how-the-player-works}

The central experiment is a weighted scorecard. We designed measurements called **features** for a candidate move: does it uncover a card, does it advance a foundation, how many cards does it transfer, and what opportunities does it leave? The computer multiplies each measurement by a weight, adds the contributions, and plays the eligible move with the highest total.

> **Move score = (weight × feature value) + (weight × feature value) + …**

A yes/no feature contributes either its weight or zero. A count contributes its weight multiplied by that count. Several features can apply to the same move. The weights express tradeoffs: a move can receive a bonus for uncovering a card and a penalty for moving a long stack. These scores rank moves; they are not probabilities of winning or dollar payouts.

The program recomputes the scores after every move. It excludes moves returning to a position already visited during that attempt, removes redundant whole-column relocations to empty columns, and uses fixed tie-breaking. Some features examine the immediate resulting position and its available moves. A single scorecard follows one greedy trajectory; it does not search a branching tree of long continuations. The foundation-return variants can legally move foundation cards back to the tableau along that trajectory. If no eligible continuation remains, that attempt ends.

**Information matters.** The full-information scorecard may inspect the identity of a card before revealing or drawing it. For example, it can reward uncovering a particular ace. The visible scorecards can reward uncovering *some* card, but cannot use the unknown card's identity to choose the move. The playable scorecards also exclude buried-waste memory. All measured players use exact position bookkeeping to avoid cycles; their computer performance is not a measurement of human play.

## Which player is reported? {#player-definitions}

A **policy** is one fixed set of weights, together with the move-selection and bookkeeping rules. This page reports the best selected **single-attempt** computer policy for each rule set. Its weights were chosen on validation deals before the final test. Each attempt starts from the original deal and follows one sequence of moves.

For the eight non-Vegas games, selection prioritized complete wins. For Vegas, selection prioritized foundation cards and therefore earnings. In the saved parameter files these policies are named `full` and `profit`, respectively. Both may use all 42 features, including hidden-card information; some coefficients are zero. Full information does not imply exhaustive search or optimal decisions.

The separate **eight-feature scorecards** are compact, observable strategies for readers who want playing priorities. Each variant has its own weights, in multiples of one half, and its computer-executed results are shown with the scorecard. Those rates should not be confused with the headline full-information results or with measured human performance.

### How the weights were chosen

The features were designed by us; the experiments searched for useful weights. The reported players were selected by directly evaluating changes to the greedy scorecard. The method is **coordinate search**: raise or lower a weight, replay the same training deals, and retain the better candidate. The variant study also tried small random changes to several weights at once. It did not use gradient descent to fit these final policies.

For each variant, training, selection, and evaluation use separate deals:

1. **Train on 5,000 deals.** Compare starting policies, changes to individual weights, and 24 random mutation proposals per policy family. Each mutation proposes changes to three weights. Reusing the same deals makes candidate comparisons less noisy.
2. **Select on 50,000 different deals.** Evaluate up to four leading candidates plus the family's starting policy. Select the individual players from these validation results.
3. **Evaluate the fixed players on 2,500,000 primary deals and 500,000 separate replication deals.** The headline player and eight-feature scorecard face the same indexed deals for each variant. The two samples are reported separately, and neither is used to choose weights or features.

Most selections prioritize complete wins, breaking ties by foundation cards and then fewer moves. The separate Vegas payout policy prioritizes foundation cards, because each earns $5. The search was limited to the candidates tried; it does not establish the best possible weights or best possible player. The [computation section](#search-confirmation-and-computation-limits) records the seeds, candidate counts, and stopping rules.

“Independent test” means deals held out from training and selection. It does not mean an outside group replicated the result or that a separately written engine verified every game. The saved-outcome checks verify consistency of the reported evidence.

### Why these eight features?

The eight features are observable measurements chosen using the fitted model and feature-removal experiments. All nine scorecards use these same eight features, with weights optimized separately for each variant. They are not the result of an exhaustive subset search or simply the eight largest coefficients. Feature scales differ, and their effects interact, so a large weight alone is not a measure of importance.

The eight terms reward foundation support, revealing cards, and productive transfers; they also distinguish waste play, drawing, and recycling. Their precise meanings and weights are in the [scorecards](#a-scorecard-for-each-rule). The [complete feature reference](#feature-catalog) explains all 42 measurements, including the features that require hidden information.

<a id="foundation-return-results"></a>

## Results on held-out deals {#what-the-independent-test-found}

Each row reports one frozen, selected single-attempt player on **2,500,000 primary deals**. “Selected” means chosen on validation deals among the candidates searched, not proven optimal. The **separate check** is the win rate on **500,000 replication deals**; the samples are not pooled.

| Game | Selection objective | Complete wins | Primary win rate | 95% interval | Separate check | Nonzero weights |
|:--|:--|:--|:--|:--|:--|:--|
| Draw one / four passes / returns off | Complete wins | 1,358,709 | 54.3484% | 54.287 to 54.410% | 54.2750% | 35 |
| Draw one / four passes / returns on | Complete wins | 1,424,794 | 56.9918% | 56.930 to 57.053% | 57.0564% | 37 |
| Draw one / unlimited / returns off | Complete wins | 1,399,153 | 55.9661% | 55.905 to 56.028% | 55.9196% | 34 |
| Draw one / unlimited / returns on | Complete wins | 1,480,340 | 59.2136% | 59.153 to 59.275% | 59.3232% | 35 |
| Draw three / four passes / returns off | Complete wins | 273,401 | 10.9360% | 10.897 to 10.975% | 10.9324% | 23 |
| Draw three / four passes / returns on | Complete wins | 335,826 | 13.4330% | 13.391 to 13.475% | 13.4022% | 29 |
| Draw three / unlimited / returns off | Complete wins | 412,715 | 16.5086% | 16.463 to 16.555% | 16.5438% | 36 |
| Draw three / unlimited / returns on | Complete wins | 488,779 | 19.5512% | 19.502 to 19.600% | 19.6158% | 36 |
| Vegas / one pass / returns off | Earnings / foundation cards | 70,775 | 2.8310% | 2.811 to 2.852% | 2.8682% | 35 |

The 95% Wilson intervals describe marginal sampling uncertainty under the seeded-shuffle IID-uniform Monte Carlo interpretation. They are not simultaneous intervals and do not cover uncertainty in implementation, model design, or policy selection. Failed attempts remain unclassified for solvability. The two rule cohorts use distinct seed sets and protocols, described in [methods](#search-confirmation-and-computation-limits); adjacent rows do not imply paired cross-cohort deals. Changing a rule also changes its selected weights. These are computer-policy results, not established human win rates. The [published winnability estimates](#published-results) and [earlier-research comparison](#earlier-research) require matching rules and methods.

### Computer-executed eight-feature scorecards

Each compact scorecard uses the same primary and replication indexed deals as its game’s headline player. Exact bookkeeping, cycle avoidance, and tie-breaking are part of the experiment. The Vegas compact scorecard was selected for complete wins; its payout has not been separately optimized.

| Game | Complete wins | Eight-feature primary win rate | 95% interval | Separate check |
|:--|:--|:--|:--|:--|
| Draw one / four passes / returns off | 1,226,485 | 49.0594% | 48.997 to 49.121% | 49.0416% |
| Draw one / four passes / returns on | 1,222,660 | 48.9064% | 48.844 to 48.968% | 48.9472% |
| Draw one / unlimited / returns off | 1,254,001 | 50.1600% | 50.098 to 50.222% | 50.1494% |
| Draw one / unlimited / returns on | 1,239,022 | 49.5609% | 49.499 to 49.623% | 49.6430% |
| Draw three / four passes / returns off | 259,468 | 10.3787% | 10.341 to 10.417% | 10.3596% |
| Draw three / four passes / returns on | 288,670 | 11.5468% | 11.507 to 11.586% | 11.5516% |
| Draw three / unlimited / returns off | 371,157 | 14.8463% | 14.802 to 14.890% | 14.8120% |
| Draw three / unlimited / returns on | 398,189 | 15.9276% | 15.882 to 15.973% | 15.9508% |
| Vegas / one pass / returns off | 63,372 | 2.5349% | 2.515 to 2.554% | 2.5730% |

<a id="foundation-return-scorecards"></a>

## A scorecard for each game {#a-scorecard-for-each-rule}

Score every eligible legal move and choose the highest total. Each game has its own frozen **eight-feature weights**, using currently visible information without hidden identities or buried-waste memory. The features were chosen for observability and simplicity, informed by fitted weights and feature-removal experiments; they are not a proven best subset. **L** is the transferred stack’s length and **h** is its source’s face-down-card count before a reveal.

The foundation-support test passes for an Ace promoted to its foundation, or a promotion whose opposite-colour foundations have both reached at least one rank below the moving card. It tests tableau support, not whether immediately removing a waste card is best under draw-three packet timing. The player does not force these moves, and failing the test does not make a promotion illegal.

| Term | Meaning and feature value |
|:--|:--|
| [S: Foundation support](#feature-safe-foundation) | 1 only for a promotion to a foundation passing the support test; 0 for returns and other moves. |
| [R: Reveal](#feature-reveal-hidden) | 1 if the move uncovers a face-down tableau card. |
| [B: Tableau cards](#feature-tableau-build) | Cards placed onto the tableau: 1 from waste or an allowed foundation return, or L in a tableau transfer. |
| [D: Stock action](#feature-stock-action) | 1 for drawing or recycling; a draw-three action still counts as 1. |
| [W: Waste play](#feature-waste-to-tableau) | 1 when the waste top moves onto the tableau. |
| [H: Reveal depth](#feature-reveal-depth) | h hidden cards in the source before a revealing move; 0 if nothing is revealed. |
| [C: Recycle](#feature-recycle) | 1 for recycling, in addition to D. |
| [P: Productive transfer](#feature-productive-stack-length) | L for a tableau transfer revealing a card or emptying its source; otherwise 0. |

| Game | S | R | B | D | W | H | C | P |
|:--|:--|:--|:--|:--|:--|:--|:--|:--|
| Draw one / four passes / returns off | 11.5 | 5 | −1 | −1 | 3.5 | 1 | −3.5 | 1 |
| Draw one / four passes / returns on | 11.5 | 5.5 | −1 | −1 | 2 | 1 | −3.5 | 1 |
| Draw one / unlimited / returns off | 11 | 5 | −1 | −1 | 2 | 1 | 1.5 | 1 |
| Draw one / unlimited / returns on | 13.5 | 4 | −1 | −1 | 2 | 1.5 | −3 | 1 |
| Draw three / four passes / returns off | 13.5 | 7 | −1 | −2 | 2 | 1 | −3 | 1 |
| Draw three / four passes / returns on | 6.5 | 3 | −1 | −2 | 1.5 | 1 | −4 | 1 |
| Draw three / unlimited / returns off | 11.5 | 3.5 | −1 | −0.5 | 2 | 1 | −1 | 1 |
| Draw three / unlimited / returns on | 10 | 5 | −1 | −1 | 2 | 1 | −2 | 1 |
| Vegas / one pass / returns off | 6.5 | 3 | −1 | −1 | 2.5 | 1 | 0.5 | 1 |

The following totals are computed separately from each row’s weights. In particular, **H need not equal 1**: a reveal contributes R + H × h. A legal foundation return has B = 1 and S = R = D = W = H = C = P = 0, so the compact score is its B coefficient.

| Game | Draw | Recycle | Waste → tableau | Supported promotion, no reveal | Foundation → tableau |
|:--|:--|:--|:--|:--|:--|
| Draw one / four passes / returns off | −1 | −4.5 | 2.5 | 11.5 | Unavailable |
| Draw one / four passes / returns on | −1 | −4.5 | 1 | 11.5 | −1 |
| Draw one / unlimited / returns off | −1 | 0.5 | 1 | 11 | Unavailable |
| Draw one / unlimited / returns on | −1 | −4 | 1 | 13.5 | −1 |
| Draw three / four passes / returns off | −2 | −5 | 1 | 13.5 | Unavailable |
| Draw three / four passes / returns on | −2 | −6 | 0.5 | 6.5 | −1 |
| Draw three / unlimited / returns off | −0.5 | −1.5 | 1 | 11.5 | Unavailable |
| Draw three / unlimited / returns on | −1 | −3 | 1 | 10 | −1 |
| Vegas / one pass / returns off | −1 | Unavailable | 1.5 | 6.5 | Unavailable |

| Game | Transfer revealing a card | Transfer emptying source, no reveal | Other tableau transfer | Extra score when a promotion reveals a card |
|:--|:--|:--|:--|:--|
| Draw one / four passes / returns off | 5 + h | 0 | −L | 5 + h |
| Draw one / four passes / returns on | 5.5 + h | 0 | −L | 5.5 + h |
| Draw one / unlimited / returns off | 5 + h | 0 | −L | 5 + h |
| Draw one / unlimited / returns on | 4 + 1.5h | 0 | −L | 4 + 1.5h |
| Draw three / four passes / returns off | 7 + h | 0 | −L | 7 + h |
| Draw three / four passes / returns on | 3 + h | 0 | −L | 3 + h |
| Draw three / unlimited / returns off | 3.5 + h | 0 | −L | 3.5 + h |
| Draw three / unlimited / returns on | 5 + h | 0 | −L | 5 + h |
| Vegas / one pass / returns off | 3 + h | 0 | −L | 3 + h |

For example, with draw one, unlimited passes and returns enabled, R = 4 and H = 1.5. Revealing a card above four hidden cards contributes **4 + 1.5 × 4 = 10**, in addition to any tableau-placement or productive-transfer terms. The player adds every applicable contribution before comparing moves. A foundation promotion failing the support test still receives any reveal bonus.

The full and visible-only models retain 42 available feature slots. Their [signed foundation progress](#feature-foundation-move) feature is +1 for promotion, −1 for a return and 0 otherwise; a positive weight discourages returns without banning them. Other destination and successor features can outweigh it. This signed feature is absent from the compact eight-feature scorecard.

The program excludes repeated positions and redundant whole-column relocations to empty columns. Fixed ties favour stock actions, then waste moves, then tableau-source moves left to right, then foundation returns. Within each tableau source, promotions precede transfers, which are generated longest first. Equivalent empty destinations use the first column. A return immediately followed by a promotion may revisit a position and be rejected.

## Turning the scores into play

Uncover blocked columns, use the foundation-support test, and distinguish productive transfers from rearrangement. The coefficients express competing priorities, not unconditional instructions. A reserve card may still be needed as an intermediate tableau support.

Unlimited stock passes let the player revisit stock cards later, changing waste urgency compared with a last pass, without guaranteeing progress. Under draw three, removing cards changes later packet alignment. Inspect the exposed waste card; one-card stock habits need rethinking.

Some buried draw-three packet cards were never exposed on top. Their identities are not automatically valid memory features. The eight-feature scorecards therefore omit all three waste-history features in every variant. The headline computer players can inspect hidden identities through successor scoring; their rates are not established human-performance rates.

<a id="foundation-return-training"></a>

## Training, confirmation, and computation limits {#search-confirmation-and-computation-limits}

The nine games use the same coordinate-search workflow. Each policy family starts from rule-sensitive weights, tries individual weight changes and **24 sparse mutation proposals**, then evaluates up to four leading candidates plus the starting policy on validation deals. Each mutation changes three weights. The search is limited to candidates actually tried, not exhaustive or a proof of best weights. Unlimited-pass models fix consumed-pass-pressure coefficients to zero.

The evidence comes from **two separately frozen collection cohorts**, with the seeds below. Foundation-return permission identifies the cohort; the order of presentation does not imply common deals across cohorts. Each cohort keeps training, validation, confirmation, enlarged primary, and replication samples separate. No confirmation or enlarged result selects weights or features.

| Collection cohort | Training deals | Training seed | Validation deals | Validation seed | Confirmation deals | Confirmation seed |
|:--|:--|:--|:--|:--|:--|:--|
| Returns off, including Vegas | 5,000 | 2026092601 | 50,000 | 2026092602 | 250,000 | 2026092699 |
| Returns on | 5,000 | 2026121001 | 50,000 | 2026121002 | 250,000 | 2026121099 |

Both enlarged studies use **2,500,000 primary deals and 500,000 separate replication deals per game**. Headline and compact players share indexed deals within a game and sample. The protocols retain their distinct enlarged seeds and indexed ranges; rates are not pooled across samples or cohorts. Complete wins are the objective except for the Vegas payout policy.

| Game | Training candidate evaluations | Headline nonzero weights | Visible nonzero weights | Eight-feature nonzero weights | Portfolio policies |
|:--|:--|:--|:--|:--|:--|
| Draw one / four passes / returns off | 239 | 35 | 23 | 8 | 5 |
| Draw one / four passes / returns on | 239 | 37 | 26 | 8 | 6 |
| Draw one / unlimited / returns off | 231 | 34 | 21 | 8 | 6 |
| Draw one / unlimited / returns on | 230 | 35 | 24 | 8 | 6 |
| Draw three / four passes / returns off | 240 | 23 | 23 | 8 | 6 |
| Draw three / four passes / returns on | 240 | 29 | 23 | 8 | 6 |
| Draw three / unlimited / returns off | 231 | 36 | 21 | 8 | 6 |
| Draw three / unlimited / returns on | 230 | 36 | 23 | 8 | 6 |
| Vegas / one pass / returns off | 340 | 35 | 23 | 8 | 6 |

### Confirmation comparisons

The following uses **250,000 held-out confirmation deals per game**, before the enlarged evaluation. `full` and `visible` are win-focused single-attempt policies; `simple_eight` is the compact scorecard. `portfolio` tries several frozen policies on a deal and succeeds if any wins, spending multiple attempts. Vegas also has a separately selected `profit` policy, which supplies its enlarged headline. Visible-only excludes hidden identity features; full and profit may peek.

| Game | Confirmation policy | Attempts per deal | Win rate | 95% interval |
|:--|:--|:--|:--|:--|
| Draw one / four passes / returns off | full | 1 | 54.3632% | 54.168 to 54.558% |
| Draw one / four passes / returns off | visible | 1 | 50.9080% | 50.712 to 51.104% |
| Draw one / four passes / returns off | simple_eight | 1 | 49.1440% | 48.948 to 49.340% |
| Draw one / four passes / returns off | portfolio | 5 | 65.3200% | 65.133 to 65.506% |
| Draw one / four passes / returns on | full | 1 | 56.9300% | 56.736 to 57.124% |
| Draw one / four passes / returns on | visible | 1 | 54.1024% | 53.907 to 54.298% |
| Draw one / four passes / returns on | simple_eight | 1 | 48.7832% | 48.587 to 48.979% |
| Draw one / four passes / returns on | portfolio | 6 | 66.5724% | 66.387 to 66.757% |
| Draw one / unlimited / returns off | full | 1 | 56.0012% | 55.807 to 56.196% |
| Draw one / unlimited / returns off | visible | 1 | 51.7768% | 51.581 to 51.973% |
| Draw one / unlimited / returns off | simple_eight | 1 | 50.2260% | 50.030 to 50.422% |
| Draw one / unlimited / returns off | portfolio | 6 | 68.2348% | 68.052 to 68.417% |
| Draw one / unlimited / returns on | full | 1 | 59.1236% | 58.931 to 59.316% |
| Draw one / unlimited / returns on | visible | 1 | 54.7832% | 54.588 to 54.978% |
| Draw one / unlimited / returns on | simple_eight | 1 | 49.4772% | 49.281 to 49.673% |
| Draw one / unlimited / returns on | portfolio | 6 | 69.3964% | 69.215 to 69.577% |
| Draw three / four passes / returns off | full | 1 | 10.9476% | 10.826 to 11.071% |
| Draw three / four passes / returns off | visible | 1 | 10.5976% | 10.478 to 10.719% |
| Draw three / four passes / returns off | simple_eight | 1 | 10.3824% | 10.263 to 10.503% |
| Draw three / four passes / returns off | portfolio | 6 | 16.0768% | 15.933 to 16.221% |
| Draw three / four passes / returns on | full | 1 | 13.4460% | 13.313 to 13.580% |
| Draw three / four passes / returns on | visible | 1 | 12.1380% | 12.011 to 12.267% |
| Draw three / four passes / returns on | simple_eight | 1 | 11.5924% | 11.467 to 11.718% |
| Draw three / four passes / returns on | portfolio | 6 | 18.4236% | 18.272 to 18.576% |
| Draw three / unlimited / returns off | full | 1 | 16.5932% | 16.448 to 16.740% |
| Draw three / unlimited / returns off | visible | 1 | 15.7584% | 15.616 to 15.902% |
| Draw three / unlimited / returns off | simple_eight | 1 | 14.8720% | 14.733 to 15.012% |
| Draw three / unlimited / returns off | portfolio | 6 | 28.2364% | 28.060 to 28.413% |
| Draw three / unlimited / returns on | full | 1 | 19.5872% | 19.432 to 19.743% |
| Draw three / unlimited / returns on | visible | 1 | 17.4192% | 17.271 to 17.568% |
| Draw three / unlimited / returns on | simple_eight | 1 | 15.9488% | 15.806 to 16.093% |
| Draw three / unlimited / returns on | portfolio | 6 | 33.0680% | 32.884 to 33.253% |
| Vegas / one pass / returns off | full | 1 | 3.0440% | 2.977 to 3.112% |
| Vegas / one pass / returns off | visible | 1 | 2.6300% | 2.568 to 2.693% |
| Vegas / one pass / returns off | simple_eight | 1 | 2.5828% | 2.521 to 2.646% |
| Vegas / one pass / returns off | portfolio | 6 | 3.8960% | 3.821 to 3.973% |
| Vegas / one pass / returns off | profit | 1 | 2.8536% | 2.789 to 2.920% |

### Baselines and paired gains

The **Stage 8 vector** and **starting eight-feature vector** are reapplied under each game’s own rules on its confirmation deals. These are common-game baselines, not rates transplanted from another rule or cohort.

| Game | Stage 8 baseline | 95% interval | Starting eight-feature baseline | 95% interval |
|:--|:--|:--|:--|:--|
| Draw one / four passes / returns off | 54.3632% | 54.168 to 54.558% | 48.9852% | 48.789 to 49.181% |
| Draw one / four passes / returns on | 53.7988% | 53.603 to 53.994% | 48.2856% | 48.090 to 48.482% |
| Draw one / unlimited / returns off | 54.6848% | 54.490 to 54.880% | 49.8840% | 49.688 to 50.080% |
| Draw one / unlimited / returns on | 54.5076% | 54.312 to 54.703% | 49.2388% | 49.043 to 49.435% |
| Draw three / four passes / returns off | 5.7500% | 5.659 to 5.842% | 10.2656% | 10.147 to 10.385% |
| Draw three / four passes / returns on | 5.8176% | 5.727 to 5.910% | 10.7380% | 10.617 to 10.860% |
| Draw three / unlimited / returns off | 13.5448% | 13.411 to 13.680% | 14.7696% | 14.631 to 14.909% |
| Draw three / unlimited / returns on | 14.8876% | 14.749 to 15.028% | 15.9488% | 15.806 to 16.093% |
| Vegas / one pass / returns off | 0.7104% | 0.678 to 0.744% | 2.5828% | 2.521 to 2.646% |

Paired gains compare policies on the **same indexed deals within one game**. Net wins equal candidate-only wins minus baseline-only wins; dividing by the confirmation count gives the gain. Intervals use the recorded paired normal approximation, are marginal rather than simultaneous, and do not identify a causal rule effect. Portfolio gains spend multiple attempts.

| Game | Paired comparison | Net wins | Gain (percentage points) | 95% paired interval (points) |
|:--|:--|:--|:--|:--|
| Draw one / four passes / returns off | full vs Stage 8 vector | +0 | +0.0000 | +0.0000 to +0.0000 |
| Draw one / four passes / returns off | visible vs Stage 8 vector | -8,638 | −3.4552 | −3.6138 to −3.2966 |
| Draw one / four passes / returns off | simple_eight vs Starting eight-feature | +397 | +0.1588 | +0.1159 to +0.2017 |
| Draw one / four passes / returns off | portfolio vs Selected full | +27,392 | +10.9568 | +10.8344 to +11.0792 |
| Draw one / four passes / returns on | full vs Stage 8 vector | +7,828 | +3.1312 | +3.0020 to +3.2604 |
| Draw one / four passes / returns on | visible vs Stage 8 vector | +759 | +0.3036 | +0.1378 to +0.4694 |
| Draw one / four passes / returns on | simple_eight vs Starting eight-feature | +1,244 | +0.4976 | +0.4411 to +0.5541 |
| Draw one / four passes / returns on | portfolio vs Selected full | +24,106 | +9.6424 | +9.5267 to +9.7581 |
| Draw one / unlimited / returns off | full vs Stage 8 vector | +3,291 | +1.3164 | +1.1674 to +1.4654 |
| Draw one / unlimited / returns off | visible vs Stage 8 vector | -7,270 | −2.9080 | −3.0709 to −2.7451 |
| Draw one / unlimited / returns off | simple_eight vs Starting eight-feature | +855 | +0.3420 | +0.2874 to +0.3966 |
| Draw one / unlimited / returns off | portfolio vs Selected full | +30,584 | +12.2336 | +12.1052 to +12.3620 |
| Draw one / unlimited / returns on | full vs Stage 8 vector | +11,540 | +4.6160 | +4.4765 to +4.7555 |
| Draw one / unlimited / returns on | visible vs Stage 8 vector | +689 | +0.2756 | +0.1048 to +0.4464 |
| Draw one / unlimited / returns on | simple_eight vs Starting eight-feature | +596 | +0.2384 | +0.1927 to +0.2841 |
| Draw one / unlimited / returns on | portfolio vs Selected full | +25,682 | +10.2728 | +10.1538 to +10.3918 |
| Draw three / four passes / returns off | full vs Stage 8 vector | +12,994 | +5.1976 | +5.0685 to +5.3267 |
| Draw three / four passes / returns off | visible vs Stage 8 vector | +12,119 | +4.8476 | +4.7192 to +4.9760 |
| Draw three / four passes / returns off | simple_eight vs Starting eight-feature | +292 | +0.1168 | +0.0735 to +0.1601 |
| Draw three / four passes / returns off | portfolio vs Selected full | +12,823 | +5.1292 | +5.0427 to +5.2157 |
| Draw three / four passes / returns on | full vs Stage 8 vector | +19,071 | +7.6284 | +7.4908 to +7.7660 |
| Draw three / four passes / returns on | visible vs Stage 8 vector | +15,801 | +6.3204 | +6.1866 to +6.4542 |
| Draw three / four passes / returns on | simple_eight vs Starting eight-feature | +2,136 | +0.8544 | +0.7862 to +0.9226 |
| Draw three / four passes / returns on | portfolio vs Selected full | +12,444 | +4.9776 | +4.8923 to +5.0629 |
| Draw three / unlimited / returns off | full vs Stage 8 vector | +7,621 | +3.0484 | +2.8922 to +3.2046 |
| Draw three / unlimited / returns off | visible vs Stage 8 vector | +5,534 | +2.2136 | +2.0529 to +2.3743 |
| Draw three / unlimited / returns off | simple_eight vs Starting eight-feature | +256 | +0.1024 | +0.0655 to +0.1393 |
| Draw three / unlimited / returns off | portfolio vs Selected full | +29,108 | +11.6432 | +11.5175 to +11.7689 |
| Draw three / unlimited / returns on | full vs Stage 8 vector | +11,749 | +4.6996 | +4.5362 to +4.8630 |
| Draw three / unlimited / returns on | visible vs Stage 8 vector | +6,329 | +2.5316 | +2.3669 to +2.6963 |
| Draw three / unlimited / returns on | simple_eight vs Starting eight-feature | +0 | +0.0000 | +0.0000 to +0.0000 |
| Draw three / unlimited / returns on | portfolio vs Selected full | +33,702 | +13.4808 | +13.3469 to +13.6147 |
| Vegas / one pass / returns off | full vs Stage 8 vector | +5,834 | +2.3336 | +2.2687 to +2.3985 |
| Vegas / one pass / returns off | visible vs Stage 8 vector | +4,799 | +1.9196 | +1.8582 to +1.9810 |
| Vegas / one pass / returns off | simple_eight vs Starting eight-feature | +0 | +0.0000 | +0.0000 to +0.0000 |
| Vegas / one pass / returns off | portfolio vs Selected full | +2,130 | +0.8520 | +0.8160 to +0.8880 |
| Vegas / one pass / returns off | profit vs Stage 8 vector | +5,358 | +2.1432 | +2.0799 to +2.2065 |

All enlarged attempts use the frozen model alone, without exact-search fallback. “Held out” does not mean an external replication or an independently implemented solver audit of every policy trajectory.

### Runs stopped by the move limit

All nine games use a **1,000-move cap**. The following counts are unsuccessful primary attempts stopped by that cap. Zero means no trajectory was cut short by the move budget; it is not a count of wins, losses, or unsolvable deals. An attempt can also end when pruning and repeated-position avoidance leave no eligible move. Raising the cap does not extend a trajectory that has already ended that way.

| Game | Headline cutoffs | Eight-feature cutoffs | Primary deals |
|:--|:--|:--|:--|
| Draw one / four passes / returns off | 0 | 0 | 2,500,000 |
| Draw one / four passes / returns on | 29,421 | 88,353 | 2,500,000 |
| Draw one / unlimited / returns off | 0 | 0 | 2,500,000 |
| Draw one / unlimited / returns on | 91,647 | 151,663 | 2,500,000 |
| Draw three / four passes / returns off | 0 | 0 | 2,500,000 |
| Draw three / four passes / returns on | 17,924 | 46,296 | 2,500,000 |
| Draw three / unlimited / returns off | 0 | 0 | 2,500,000 |
| Draw three / unlimited / returns on | 50,664 | 82,433 | 2,500,000 |
| Vegas / one pass / returns off | 0 | 0 | 2,500,000 |

### How the headline players use foundation returns

The counts below record actual selected return moves, including unsuccessful attempts. Mean returns includes zero-return attempts and can exceed one. Ending below an earlier maximum explains why return-enabled progress uses recorded peaks rather than final occupancy.

| Game | Attempts using ≥1 return | Mean returns per attempt | Ending below maximum foundation count |
|:--|:--|:--|:--|
| Draw one / four passes / returns off | Not allowed | Not allowed | 0.0000% |
| Draw one / four passes / returns on | 91.2897% | 23.2209 | 35.9435% |
| Draw one / unlimited / returns off | Not allowed | Not allowed | 0.0000% |
| Draw one / unlimited / returns on | 48.1920% | 8.6472 | 33.5029% |
| Draw three / four passes / returns off | Not allowed | Not allowed | 0.0000% |
| Draw three / four passes / returns on | 85.6998% | 28.9664 | 58.5846% |
| Draw three / unlimited / returns off | Not allowed | Not allowed | 0.0000% |
| Draw three / unlimited / returns on | 70.1569% | 15.9929 | 56.4496% |
| Vegas / one pass / returns off | Not allowed | Not allowed | 0.0000% |

## Progress and winning chances {#progress-and-winning}

<a id="foundation-return-progress"></a>

The same progress measures are reported for **all nine games**, using their frozen headline players: the win-focused player in the eight draw-one and draw-three games, and the payout-focused player in Vegas. Every evaluation allows one attempt of at most 1,000 selected moves, with repeated-position avoidance and no exact-search fallback. The primary and replication samples remain separate.

The returns-off and returns-on evaluations use **different deal cohorts**. Within each cohort the games share indexed deals; an off/on pair is not a paired comparison on common deals. Sample sizes below apply to each game in that cohort, not to a pooled collection of games.

| Evaluation cohort | Primary deals per game | Primary seed | Replication deals per game | Replication seed |
|:--|:--|:--|:--|:--|
| Returns off | 2,500,000 | 2026112093 | 500,000 | 2026112094 |
| Returns on | 2,500,000 | 2026121093 | 500,000 | 2026121094 |

At threshold x, the graphs ask: **among attempts that reached at least x cards, what fraction eventually won?** Each attempt counts once at each threshold it reaches.

> **Measured win rate = winning attempts reaching x ÷ all attempts reaching x.**

Foundation progress means the **maximum number of cards simultaneously in foundations during the attempt** in every game. With returns off, the count never decreases, so the final count is also its maximum. With returns on, the maximum is recorded separately from the final count; returning a card does not erase a threshold already reached. This is a count of cards, not a count of promotion moves.

Observed progress counts **distinct card identities actually exposed**: the initial seven face-up tableau cards, later tableau reveals, and each exposed waste top. Previously seen identities remain counted through burial, recycling and foundation returns. In draw three, a packet's other cards count only when individually exposed. This assumes perfect memory and excludes deductions about unseen identities, even though these computer policies can inspect hidden identities. Observing all 52 cards does not itself win the game.

### How many cards for a 50% win rate? {#progress-milestones}

Each entry is the first whole-card threshold where the measured eventual win rate reaches or exceeds 50%, taken directly from integer counts without curve fitting or interpolation.

| Game | Win rate before play | Foundation maximum for ≥50% | Observed cards for ≥50% |
|:--|:--|:--|:--|
| Draw one / four passes / returns off | 54.35% | Already (0) | Already (7) |
| Draw one / four passes / returns on | 56.99% | Already (0) | Already (7) |
| Draw one / unlimited / returns off | 55.97% | Already (0) | Already (7) |
| Draw one / unlimited / returns on | 59.21% | Already (0) | Already (7) |
| Draw three / four passes / returns off | 10.94% | 14 | 46 |
| Draw three / four passes / returns on | 13.43% | 12 | 45 |
| Draw three / unlimited / returns off | 16.51% | 12 | 44 |
| Draw three / unlimited / returns on | 19.55% | 11 | 43 |
| Vegas / one pass / returns off | 2.83% | 20 | 52 |

**Already** means that the player's measured rate reaches the target at the initial threshold (zero foundation cards or seven observed cards). **Not reached** means no measured threshold attained the target. The five target rates below use the same table format for every game; whole-card jumps can pass a target, so the actual measured rate is also shown.

These are fixed-policy continuation rates, not optimal-play position values, human win rates or guarantees for an individual deal. Every winner reaches every card threshold, so each curve's winning numerator stays fixed as its qualifying group shrinks. Both card-count curves are therefore nondecreasing by construction. They do not measure the causal benefit of moving one more card. Connecting lines join measured points; shading shows pointwise 95% Wilson intervals. Overlapping thresholds are dependent, and these intervals do not give uncertainty bounds for a milestone's location.

### Draw one / four passes / returns off {#progress-draw1-limited}

![Draw one / four passes / returns off: measured eventual win rates by maximum foundation cards and distinct observed identities, with pointwise intervals.](brute_force/results/draw1_limited-progress.png)

| Target win rate | Foundation maximum | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | Already (0) | 54.35% | Already (7) | 54.35% |
| 75% | 12 | 77.05% | 45 | 76.89% |
| 90% | 18 | 90.48% | 49 | 94.29% |
| 95% | 22 | 95.08% | 50 | 98.21% |
| 99% | 31 | 99.11% | 51 | 99.33% |

Of **1,361,269 primary attempts** that observed all 52 identities, **1,358,709 eventually won (99.81%)**. [Download graph SVG](brute_force/results/draw1_limited-progress.svg).

### Draw one / four passes / returns on {#progress-draw1-limited-rollback}

<a id="draw-one--four-passes--foundation-returns"></a>
<a id="draw-one-four-passes-foundation-returns"></a>

![Draw one / four passes / returns on: measured eventual win rates by maximum foundation cards and distinct observed identities, with pointwise intervals.](brute_force/results/draw1_limited_rollback-progress.png)

| Target win rate | Foundation maximum | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | Already (0) | 56.99% | Already (7) | 56.99% |
| 75% | 11 | 76.15% | 44 | 76.46% |
| 90% | 18 | 91.32% | 48 | 91.52% |
| 95% | 22 | 95.63% | 49 | 95.83% |
| 99% | 30 | 99.18% | 50 | 99.18% |

Of **1,426,447 primary attempts** that observed all 52 identities, **1,424,794 eventually won (99.88%)**. [Download graph SVG](brute_force/results/draw1_limited_rollback-progress.svg).

### Draw one / unlimited / returns off {#progress-draw1-unlimited}

![Draw one / unlimited / returns off: measured eventual win rates by maximum foundation cards and distinct observed identities, with pointwise intervals.](brute_force/results/draw1_unlimited-progress.png)

| Target win rate | Foundation maximum | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | Already (0) | 55.97% | Already (7) | 55.97% |
| 75% | 11 | 76.99% | 44 | 76.37% |
| 90% | 17 | 90.21% | 48 | 91.66% |
| 95% | 22 | 95.58% | 49 | 95.94% |
| 99% | 31 | 99.20% | 50 | 99.19% |

Of **1,399,153 primary attempts** that observed all 52 identities, **1,399,153 eventually won (100.00%)**. [Download graph SVG](brute_force/results/draw1_unlimited-progress.svg).

### Draw one / unlimited / returns on {#progress-draw1-unlimited-rollback}

<a id="draw-one--unlimited--foundation-returns"></a>
<a id="draw-one-unlimited-foundation-returns"></a>

![Draw one / unlimited / returns on: measured eventual win rates by maximum foundation cards and distinct observed identities, with pointwise intervals.](brute_force/results/draw1_unlimited_rollback-progress.png)

| Target win rate | Foundation maximum | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | Already (0) | 59.21% | Already (7) | 59.21% |
| 75% | 11 | 77.09% | 43 | 75.46% |
| 90% | 17 | 90.03% | 48 | 92.70% |
| 95% | 22 | 95.66% | 49 | 96.71% |
| 99% | 30 | 99.17% | 50 | 99.68% |

Of **1,480,397 primary attempts** that observed all 52 identities, **1,480,340 eventually won (>99.99%)**. [Download graph SVG](brute_force/results/draw1_unlimited_rollback-progress.svg).

### Draw three / four passes / returns off {#progress-draw3-limited}

![Draw three / four passes / returns off: measured eventual win rates by maximum foundation cards and distinct observed identities, with pointwise intervals.](brute_force/results/draw3_limited-progress.png)

| Target win rate | Foundation maximum | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | 14 | 52.38% | 46 | 50.39% |
| 75% | 20 | 76.52% | 50 | 81.38% |
| 90% | 27 | 91.30% | 52 | 96.46% |
| 95% | 31 | 95.23% | 52 | 96.46% |
| 99% | 39 | 99.01% | Not reached | — |

Of **283,421 primary attempts** that observed all 52 identities, **273,401 eventually won (96.46%)**. [Download graph SVG](brute_force/results/draw3_limited-progress.svg).

### Draw three / four passes / returns on {#progress-draw3-limited-rollback}

<a id="draw-three--four-passes--foundation-returns"></a>
<a id="draw-three-four-passes-foundation-returns"></a>

![Draw three / four passes / returns on: measured eventual win rates by maximum foundation cards and distinct observed identities, with pointwise intervals.](brute_force/results/draw3_limited_rollback-progress.png)

| Target win rate | Foundation maximum | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | 12 | 51.70% | 45 | 53.02% |
| 75% | 18 | 78.26% | 49 | 81.65% |
| 90% | 23 | 90.74% | 51 | 94.84% |
| 95% | 27 | 95.79% | 52 | 98.78% |
| 99% | 34 | 99.27% | Not reached | — |

Of **339,985 primary attempts** that observed all 52 identities, **335,826 eventually won (98.78%)**. [Download graph SVG](brute_force/results/draw3_limited_rollback-progress.svg).

### Draw three / unlimited / returns off {#progress-draw3-unlimited}

![Draw three / unlimited / returns off: measured eventual win rates by maximum foundation cards and distinct observed identities, with pointwise intervals.](brute_force/results/draw3_unlimited-progress.png)

| Target win rate | Foundation maximum | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | 12 | 54.77% | 44 | 50.55% |
| 75% | 17 | 76.02% | 49 | 81.70% |
| 90% | 23 | 90.46% | 51 | 93.61% |
| 95% | 28 | 95.69% | 52 | 98.17% |
| 99% | 35 | 99.11% | Not reached | — |

Of **420,407 primary attempts** that observed all 52 identities, **412,715 eventually won (98.17%)**. [Download graph SVG](brute_force/results/draw3_unlimited-progress.svg).

### Draw three / unlimited / returns on {#progress-draw3-unlimited-rollback}

<a id="draw-three--unlimited--foundation-returns"></a>
<a id="draw-three-unlimited-foundation-returns"></a>

![Draw three / unlimited / returns on: measured eventual win rates by maximum foundation cards and distinct observed identities, with pointwise intervals.](brute_force/results/draw3_unlimited_rollback-progress.png)

| Target win rate | Foundation maximum | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | 11 | 53.37% | 43 | 51.29% |
| 75% | 17 | 78.00% | 48 | 78.61% |
| 90% | 22 | 90.13% | 50 | 91.60% |
| 95% | 26 | 95.30% | 51 | 95.56% |
| 99% | 33 | 99.05% | Not reached | — |

Of **495,835 primary attempts** that observed all 52 identities, **488,779 eventually won (98.58%)**. [Download graph SVG](brute_force/results/draw3_unlimited_rollback-progress.svg).

### Vegas / one pass / returns off {#progress-vegas}

![Vegas / one pass / returns off: measured eventual win rates by maximum foundation cards and distinct observed identities, with pointwise intervals.](brute_force/results/vegas-progress.png)

| Target win rate | Foundation maximum | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | 20 | 50.07% | 52 | 60.99% |
| 75% | 25 | 76.68% | Not reached | — |
| 90% | 29 | 90.19% | Not reached | — |
| 95% | 32 | 95.47% | Not reached | — |
| 99% | 37 | 99.19% | Not reached | — |

Of **116,053 primary attempts** that observed all 52 identities, **70,775 eventually won (60.99%)**. [Download graph SVG](brute_force/results/vegas-progress.svg).

### How stable are the milestones? {#progress-milestone-check}

<a id="foundation-return-milestone-check"></a>

Each game's frozen player is checked on its cohort's separate replication deals, without retuning. Agreement means the same first integer threshold, including a target not reached in either sample.

| Evaluation cohort | 50% crossings agreeing | All five targets agreeing |
|:--|:--|:--|
| Returns off | 9 / 10 | 47 / 50 |
| Returns on | 8 / 8 | 39 / 40 |

Across all nine games, **17 of 18** 50% crossings agree; across both measures and all five targets, **86 of 90** agree. These are **counts of comparisons**, not pooled winning attempts or a combined win probability. Each crossing still compares one game's primary sample with that same game's replication sample.

| Game | Measure | Target | Primary threshold | Replication threshold |
|:--|:--|:--|:--|:--|
| Draw three / four passes / returns off | Foundation maximum | 90% | 27 | 26 |
| Draw three / four passes / returns on | Foundation maximum | 99% | 34 | 33 |
| Draw three / unlimited / returns off | Foundation maximum | 50% | 12 | 11 |
| Draw three / unlimited / returns off | Foundation maximum | 95% | 28 | 27 |

A crossing is an estimated whole-card boundary. Small sampling differences can shift it by a card. Pointwise rate intervals do not describe uncertainty in the crossing's location.

### Stock passes in the four unlimited games {#stock-cycles}

<a id="foundation-return-cycles"></a>

All four unlimited games use the same reporting format below. **Pass 1 is the initial stock pass**; each actual selected recycle begins the next pass. Counts measure passes begun, not completed. Returning a foundation card is not a stock recycle.

At pass k, the denominator is all attempts reaching at least that pass, and the numerator is the eventual winners among them. Earlier winners and failures both leave later groups, so these rates can rise or fall. They do not measure the benefit of granting another recycle. The graphs show primary-sample rates with pointwise intervals and qualifying counts across the full observed range; late-pass groups may be small. The tables keep primary and replication counts separate.

#### Draw one / unlimited / returns off {#stock-cycles-draw1-unlimited}

| Pass begun | Primary attempts | Primary win rate | Replication attempts | Replication win rate |
|:--|:--|:--|:--|:--|
| 1 | 2,500,000 | 55.97% | 500,000 | 55.92% |
| 2 | 2,494,255 | 55.87% | 498,883 | 55.83% |
| 3 | 2,242,407 | 51.50% | 448,437 | 51.45% |
| 4 | 1,838,620 | 42.62% | 367,596 | 42.50% |
| 5 | 1,583,771 | 36.33% | 316,881 | 36.19% |
| 10 | 805,555 | 17.39% | 161,306 | 17.20% |
| 20 | 163,206 | 4.52% | 32,669 | 4.39% |
| 84 | 1 | 0.00% | 1 | 0.00% |
| 85 | 0 | — | 1 | 0.00% |

#### Draw one / unlimited / returns on {#stock-cycles-draw1-unlimited-rollback}

| Pass begun | Primary attempts | Primary win rate | Replication attempts | Replication win rate |
|:--|:--|:--|:--|:--|
| 1 | 2,500,000 | 59.21% | 500,000 | 59.32% |
| 2 | 2,489,997 | 59.06% | 498,061 | 59.18% |
| 3 | 2,122,567 | 52.60% | 424,566 | 52.71% |
| 4 | 1,552,552 | 37.39% | 310,253 | 37.48% |
| 5 | 1,270,846 | 26.96% | 254,393 | 27.17% |
| 10 | 817,375 | 11.59% | 164,041 | 11.80% |
| 20 | 509,445 | 4.82% | 102,092 | 4.97% |
| 215 | 3 | 0.00% | 1 | 0.00% |

#### Draw three / unlimited / returns off {#stock-cycles-draw3-unlimited}

| Pass begun | Primary attempts | Primary win rate | Replication attempts | Replication win rate |
|:--|:--|:--|:--|:--|
| 1 | 2,500,000 | 16.51% | 500,000 | 16.54% |
| 2 | 2,454,242 | 16.72% | 491,069 | 16.76% |
| 3 | 2,177,297 | 17.04% | 436,033 | 17.07% |
| 4 | 1,788,256 | 15.18% | 358,212 | 15.21% |
| 5 | 1,371,867 | 11.93% | 274,574 | 11.98% |
| 10 | 237,900 | 1.12% | 47,409 | 1.17% |
| 20 | 4,179 | 0.00% | 838 | 0.00% |
| 32 | 2 | 0.00% | 1 | 0.00% |

#### Draw three / unlimited / returns on {#stock-cycles-draw3-unlimited-rollback}

| Pass begun | Primary attempts | Primary win rate | Replication attempts | Replication win rate |
|:--|:--|:--|:--|:--|
| 1 | 2,500,000 | 19.55% | 500,000 | 19.62% |
| 2 | 2,466,918 | 19.79% | 493,259 | 19.86% |
| 3 | 2,361,484 | 20.07% | 471,892 | 20.16% |
| 4 | 2,183,240 | 19.44% | 436,196 | 19.51% |
| 5 | 1,968,878 | 17.91% | 393,628 | 17.98% |
| 10 | 1,150,490 | 10.64% | 229,900 | 10.74% |
| 20 | 588,330 | 5.84% | 117,964 | 5.94% |
| 212 | 2 | 0.00% | 1 | 0.00% |
| 214 | 2 | 0.00% | 0 | — |

**Returns off: unlimited draw one and draw three, primary samples.**

![Returns off: both unlimited games' measured eventual win rates and qualifying attempt counts by stock pass begun.](brute_force/results/unlimited-cycle-progress.png)

[Download graph SVG](brute_force/results/unlimited-cycle-progress.svg).

**Returns on: unlimited draw one and draw three, primary samples.**

![Returns on: both unlimited games' measured eventual win rates and qualifying attempt counts by stock pass begun.](brute_force/results/rollback-unlimited-cycle-progress.png)

[Download graph SVG](brute_force/results/rollback-unlimited-cycle-progress.svg).

### Progress data and reproduction {#progress-data}

The two evaluation archives retain each threshold's denominator, win count, probability and interval. Milestone records include the preceding threshold, so crossings can be checked with integer arithmetic before percentages are rounded. Neither replication was pooled with its primary sample or used to select weights.

| Cohort | Study and protocol | Milestones |
|:--|:--|:--|
| Returns off | [Study](brute_force/results/large-sample-study.json) · [Protocol](brute_force/results/large-sample.protocol.json) | [Milestones](brute_force/results/large-sample-milestones.json) |
| Returns on | [Study](brute_force/results/rollback-large-sample-study.json) · [Protocol](brute_force/results/rollback-large-sample.protocol.json) | [Milestones](brute_force/results/rollback-large-sample-milestones.json) |

From the repository root, each study's empirical progress and stock-pass figures can be regenerated with scripts/plot_progress.py and scripts/plot_cycles.py, passing its study JSON with --report. From original/, the large_sample_study and rollback_large_sample_study modules verify retained outcomes with --check; their corresponding large_sample_milestones modules verify the milestone records. Plotting requires Matplotlib; the empirical checks use the standard library.

## Published winnability results {#published-results}

**A deal's winnability and a player's win rate answer different questions.** A deal is winnable if some legal sequence completes it. A particular player can fail to find that sequence. Published solver studies examine *thoughtful Klondike*: all card identities are known, while movement and reveal rules still apply. The estimates below use unlimited recycles and allow partial tableau transfers. [Blake and Gent, §2](https://arxiv.org/html/1906.12314v6#S2) and [§4.3](https://arxiv.org/html/1906.12314v6#S4.SS3)

| Variant | Foundation → tableau moves | Estimated winnable deals | Published source |
|:--|:--|:--|:--|
| Draw one / unlimited | Forbidden | 90.204% ± 0.093 percentage points | [Blake and Gent, Table 3](https://arxiv.org/html/1906.12314v6#S4.T3) |
| Draw one / unlimited | Allowed | 90.454% ± 0.090 percentage points | [Dang et al., §5](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S5) |
| Draw three / unlimited | Forbidden | 81.536% ± 0.055 percentage points | [Dang et al., §6.3](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S6.SS3) |
| Draw three / unlimited | Allowed | 81.942% ± 0.080 percentage points | [Dang et al., §5](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S5) |

These are **95% confidence intervals from sampled deals**, not exact fractions over every shuffle. Unresolved searches are accounted for conservatively. Blake and Gent's often-quoted estimates with foundation returns are 90.480% ± 0.116 points and 81.945% ± 0.084 points. Dang and colleagues refined these by resolving additional deals; their no-return draw-three estimate uses two million fully classified deals. [Blake and Gent, §8.1](https://arxiv.org/html/1906.12314v6#S8.SS1); [Dang et al., §§5 and 6.3](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S6.SS3)

### How can a solver know a deal is winnable?

A verified legal winning sequence certifies a win. A complete, correct search or another sound proof can establish impossibility. A timeout establishes neither. A website can therefore supply guaranteed-winnable deals by retaining only deals for which it has found solutions. Such a pool need not represent uniformly random deals. Solvitaire uses backtracking search; Dang and colleagues also use constraint models to establish whether solutions exist. [Solvitaire's search method](https://arxiv.org/html/1906.12314v6#S5); [constraint models](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S3)

### What this means for our results

The selected unlimited draw-one policies win **55.97% with returns off** and **59.21% with returns on**; the unlimited draw-three policies win **16.51% with returns off** and **19.55% with returns on**, on their primary samples. All four can inspect hidden identities. Their greedy trajectories, cycle avoidance and 1,000-move cap differ from the published solvers’ solution search. Each published row must be matched to the corresponding return permission. Those published solvers have not classified our greedy-policy test deals, and failed policy attempts remain unclassified. The separate [fresh-deck experiment](#riffle-solvability) classifies its own sampled cohort with audited solvers. The unlimited estimates do not describe our four-pass or Vegas games.

**The optimal success rate with genuinely hidden information remains open.** A winning line may require an irreversible choice before the relevant card is observed. Thoughtful winnability gives an upper bound on what a player could achieve under matching rules; it does not supply an optimal observable strategy. [Blake and Gent, §10](https://arxiv.org/html/1906.12314v6#S10)

### References for the solver results

- Charlie Blake and Ian Gent, [*The Winnability of Klondike Solitaire and Many Other Patience Games*](https://doi.org/10.1613/jair.1.17167), *Journal of Artificial Intelligence Research*, 85, Article 21 (2026). [Open full text](https://arxiv.org/html/1906.12314v6). Earlier preprints circulated before the journal publication.
- Nguyen Dang, Ian P. Gent, Peter Nightingale, Felix Ulrich-Oltean and Jack Waller, [*Constraint Models for Klondike*](https://doi.org/10.4230/LIPIcs.CP.2025.9), *CP 2025*, LIPIcs 340, Article 9 (2025). [Open full text](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html). This paper refines results available in the earlier Solvitaire preprint.

## Solvability after shuffling a new deck {#riffle-solvability}

How does shuffling an ordered deck change its winnability? We measured **thoughtful draw-three Klondike with unlimited complete-stock redeals and no foundation returns**, allowing partial packed tableau transfers. Every card identity is known to the solver, and a deal counts as winnable when a legal sequence puts all 52 cards onto the foundations.

Every trial starts from the same new-deck order, **top to bottom: A♣–K♣, A♦–K♦, K♥–A♥, K♠–A♠**. After shuffling, cards are dealt in the usual shrinking rows, left to right: seven cards, then six, down to one. The remaining cards become the stock in draw order. These results apply to this starting order and dealing convention.

We used **forward Gilbert–Shannon–Reeds riffles**: a binomial cut followed by an order-preserving interleaving, with each next card drawn from a packet in proportion to its remaining size. Each positive shuffle count has **10,000 independent trials**, with a fresh ordered deck for every trial. Zero shuffles has one deterministic deal. Each point therefore samples its own GSR shuffle distribution. [Bayer and Diaconis, *Trailing the Dovetail Shuffle to its Lair*](https://www.stat.berkeley.edu/~aldous/157/Papers/bayer_diaconis.pdf)

All **100,001 deals were classified**, with no unresolved cases. Winning sequences were independently replayed without foundation returns; loss labels use completed audited searches or verified deadlock certificates. The [study protocol, solver evidence, and verification record](brute_force/results/riffle-study/README.md) describe the checks.

![Solvability versus the number of riffle shuffles, with one-standard-deviation sampling error bars](brute_force/results/riffle-study/solvability-vs-riffles.png)

**Error bars show ±1 sampling standard deviation of the estimated proportion**, computed as `sqrt(p_hat × (1 − p_hat) / N)`. They describe sampling uncertainty under the seeded Monte Carlo model. The unshuffled deck is solvable and has zero sampling uncertainty. These one-standard-deviation bars use a different convention from the 95% confidence intervals elsewhere in this guide. Straight segments connect the measured points as a visual guide.

| Riffles | Deals | Winnable deals | Solvability | ±1 SD (percentage points) |
|:--|:--|:--|:--|:--|
| 0 | 1 | 1 | 100.00% | 0 (exact) |
| 1 | 10,000 | 9,244 | 92.44% | 0.264 |
| 2 | 10,000 | 8,231 | 82.31% | 0.382 |
| 3 | 10,000 | 8,257 | 82.57% | 0.379 |
| 4 | 10,000 | 8,181 | 81.81% | 0.386 |
| 5 | 10,000 | 8,263 | 82.63% | 0.379 |
| 6 | 10,000 | 8,152 | 81.52% | 0.388 |
| 7 | 10,000 | 8,080 | 80.80% | 0.394 |
| 8 | 10,000 | 8,113 | 81.13% | 0.391 |
| 9 | 10,000 | 8,183 | 81.83% | 0.386 |
| 10 | 10,000 | 8,139 | 81.39% | 0.389 |

Most of the observed decline occurs in the first two riffles. Later measurements fluctuate around 81–83%; the graph displays those measured values without fitting a curve. [Full shuffle-count data](brute_force/results/riffle-study/data.csv) · [Vector graph](brute_force/results/riffle-study/solvability-vs-riffles.svg)

### Cyclic cuts without shuffling {#cyclic-new-deck-cuts}

Even a cut can change solvability. A cyclic rotation by **k** moves the original top **k** cards to the bottom, preserves their order, and then deals normally, with no riffle shuffles. We checked **all 52 rotations**, including the uncut deck, under the same rules.

Exactly **5 rotations are unsolvable**:

| Top cards moved to the bottom | New top card |
|:--|:--|
| 27 | Q♥ |
| 32 | 7♥ |
| 39 | K♠ |
| 41 | J♠ |
| 44 | 8♠ |

The other **47 rotations are winnable**. Every winning sequence was independently replayed, every loss exhausted the audited search graph, and no rotation remains unresolved. This is a complete enumeration of the 52 cut positions, so there is no sampling error for the count. [All 52 rotation results](brute_force/results/riffle-study/cyclic-rotations/data.csv) · [Rotation evidence](brute_force/results/riffle-study/cyclic-rotations/summary.json)

## How these results compare with earlier research {#earlier-research}

Published win rates provide useful context for this player. A fair comparison also needs the same rules, access to card information and computational limits. These earlier experiments used different combinations of those conditions.

**The Microsoft-based 13.05% benchmark is real, but its setup differs.** Yan, Diaconis, Rusmevichientong and Van Roy studied thoughtful solitaire: all card identities were known, draw three had unlimited redeals, and tableau transfers had to move the entire face-up block. Their heuristic won 13.05% of 10,000 games, with a reported 99% interval of ±0.882 percentage points. Its initial scores were +5 for tableau→foundation and waste→tableau, −10 for foundation→tableau, and zero otherwise. King scores and tie priorities also depended on Queen availability and the source column's hidden-card count; remaining ties were random. It suppressed tableau juggling and stopped after an unproductive stock cycle. See [*Solitaire: Man Versus Machine*, rules on PDF p3, heuristic on pp4–5 and results on p7](https://proceedings.neurips.cc/paper_files/paper/2004/file/48c3ec5c3a93a9e294a8a6392ccedeb4-Paper.pdf). This is the NIPS 2004 paper commonly cited with its 2005 proceedings date.

**A later paper provides a different random/greedy comparison.** Bjarnason, Fern and Tadepalli reported **7.135% random** and **12.992% greedy**, each over one million games. Their draw-three game allowed unlimited redeals and partial tableau transfers, with hidden tableau cards but known stock cards. The K+ representation combined stock turns with card plays, offering all stock plays reachable through drawing. They rejected repeated states and used a greedy completion search once no tableau cards remained hidden, including for the random policy. Thus their random benchmark is not the same experiment as choosing among our individual draw, recycle and card-move actions. See [*Lower Bounding Klondike Solitaire with Monte-Carlo Planning*, printed pp26–28](https://cdn.aaai.org/ojs/13363/13363-40-16880-1-2-20201228.pdf).

**The remembered “about 8%” has an older source too.** Aldous and Diaconis report that Amy Rabb's computer won about 8% under draw-three rules with unlimited cycles and only the top card exposed. That account does not establish that the program chose uniformly among legal moves. We therefore do not label this figure a verified random-play baseline. See [their 1999 paper, §6.1, printed p429](https://www.stat.berkeley.edu/~aldous/Papers/me86.pdf).

**We have not performed a matched replication of these historical benchmarks.** Both historical algorithm studies allowed returning foundation cards to the tableau. Our nine-game study reports both return permissions, but matching that permission alone does not align the experiments. Stock information, tableau-transfer rules, action representation, tie-breaking, completion search and stopping conditions can still differ. Our greedy-policy attempts use repeated-position avoidance and a 1,000-move cap. Listing these differences does not establish which ones caused a performance gap.

A four-pass result cannot establish that a player is worse than random by comparison with an unlimited-redeal benchmark. Conversely, a larger percentage does not by itself establish superiority over earlier work. A matched comparison would run the published strategies and this player on common deals with explicitly aligned rules, information and computational limits.

## Vegas: what do you earn per $52 deal? {#vegas-earnings}

The advisor-inspired Vegas game uses draw one, one pass, and whole visible-run transfers. Pay **$52 for the deck and receive $5 per foundation card**: net earnings are **5 × foundation cards − 52**. Turning a card face up earns nothing. These are the rules of this experiment, not a claim about every casino.

The main earnings policy is the **payout-focused policy**, selected to maximize foundation cards, with 35 nonzero weights. On 2,500,000 fresh primary deals, its **mean net return was −$5.78 per deal; the median was −$17.00.** It made a profit on 25.6848% of deals and a loss on 74.3152%. It lost the entire $52 stake on 0.4572% and completed all 52 foundation cards on 2.8310%. This fixed policy can inspect the full deal; these are computer results, not measured human earnings.

**Exactly breaking even is impossible:** ten foundation cards return $50, a $2 loss; eleven return $55, a $3 profit. Possible net returns run from −$52 to +$208 in $5 steps.

The 5th, 25th, 50th, 75th, and 95th percentiles of individual net returns were −$42.00, −$27.00, −$17.00, +$3.00, +$53.00, respectively. The mean's 95% confidence interval is −$5.83 to −$5.72. This normal-approximation interval describes uncertainty in the **average**, not a range containing 95% of individual deal outcomes. The return distribution is uneven: frequent losses coexist with a smaller chance of much larger positive payouts.

![Distribution of net earnings from the payout-focused Vegas policy: losses are common, with a smaller positive-return tail extending to a $208 net win.](brute_force/results/vegas-earnings.png)

*Net earnings for the payout-focused policy on 2,500,000 primary deals.*

| Foundation cards | Net earnings | Deals | Probability |
|:--|:--|:--|:--|
| 0 | −$52.00 | 11,431 | 0.4572% |
| 1–5 | −$47.00 to −$27.00 | 809,015 | 32.3606% |
| 6–10 | −$22.00 to −$2.00 | 1,037,433 | 41.4973% |
| 11–15 | +$3.00 to +$23.00 | 393,742 | 15.7497% |
| 16–25 | +$28.00 to +$73.00 | 161,122 | 6.4449% |
| 26–51 | +$78.00 to +$203.00 | 16,482 | 0.6593% |
| 52 | +$208.00 | 70,775 | 2.8310% |

**These results do not isolate the value of splitting stacks.** The Vegas rules change both the stock-pass limit and permission to split face-up runs. Comparing Vegas with a four-pass game cannot tell us how much of the difference comes from splitting alone. That requires a matched one-pass comparison with splitting allowed and forbidden; this study has not performed it.

On the separate 500,000-deal check, the same policy's mean net return was −$5.71, with a 95% interval of −$5.83 to −$5.59. These attempts are not pooled into the primary distribution.

The [complete study results](brute_force/results/large-sample-study.json) include the 53-point earnings distribution, quantiles, event probabilities, and provenance for both samples. Its Vegas headline record uses the frozen `profit` policy. The [study analyzer](brute_force/large_sample_study.py) reconstructs these statistics from the retained outcomes, using the [payout analyzer](brute_force/vegas_earnings.py). Verify the results with:

```bash
cd original
python3 -m brute_force.large_sample_study --check
```

To regenerate the chart with the [plotting script](../scripts/plot_vegas_earnings.py), run `python3 scripts/plot_vegas_earnings.py --report original/brute_force/results/large-sample-study.json --split primary` from the repository root with the optional Matplotlib dependency installed.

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

**Visible · binary.** `safe_foundation` applies only to promotions from the waste or tableau to a foundation. It is 1 if the card is an ace, or if both opposite-color foundations have reached at least one rank below it. It is 0 for foundation returns and other moves.

*Example:* Moving the 5 of clubs to its foundation gives 1 when both red foundations have reached at least 4. This is a tableau-support test, not a theorem that immediately playing the card is always best. Removing a waste card can also change draw-three packet timing; the benchmarks do not force this move.

#### 6. Signed foundation progress {#feature-foundation-move}

**Visible · signed numeric.** `foundation_move` is +1 for a legal move from the waste or tableau to a foundation, whether or not it passes the support test. It is −1 for an allowed foundation-to-tableau return and 0 for other moves. When foundation returns are forbidden, so this remains a 0/1 indicator.

*Example:* Playing an exposed 3 onto its suit's 2 gives +1. Returning that 3 to an opposite-colour 4 gives −1. A move between tableau columns gives 0. This term is available to the full and visible-only models; the eight-feature scorecard does not use it.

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

**Visible · numeric.** `foundation_lag` applies only to promotions from the waste or tableau to a foundation. It is the highest foundation height minus the current height of the receiving foundation, measured before the move. It is 0 for foundation returns and other moves.

*Example:* If the highest foundation is at 9 and clubs are at 3, playing the 4 of clubs gives 9 − 3 = 6.

#### 42. Gap in foundation support {#feature-unsafe-foundation-distance}

**Visible · numeric.** `unsafe_foundation_distance` applies only to promotions from the waste or tableau to a foundation. For a card of rank r, it is r − 1 minus the lower of the two opposite-color foundation heights, with negative values replaced by 0. It grades the shortfall in feature 1's support test. It is 0 for foundation returns and other moves.

*Example:* Promoting a black 5 when the lower red foundation is at 2 gives 4 − 2 = 2. If both red foundations have reached 4, the value is 0.

### Tableau transfers and reveals

#### 2. Uncovering a face-down card {#feature-reveal-hidden}

**Visible · binary.** `reveal_hidden` is 1 when a tableau move, either to another column or to a foundation, uncovers a face-down card in its source.

*Example:* Moving a visible 7–6 run off a face-down card gives 1. Its value does not depend on the identity of the card being uncovered.

#### 4. Cards placed onto the tableau {#feature-tableau-build}

**Visible · numeric.** `tableau_build` is the number of cards placed onto a tableau column, from another column, the waste, or an allowed foundation return.

*Example:* A three-card transfer gives 3; a waste-to-tableau move or a foundation return gives 1. A promotion into a foundation gives 0.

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

<a id="foundation-return-reproduction"></a>

## Evidence and reproduction

The presentation is unified; the two frozen evidence cohorts remain distinct. Their records retain every policy, denominator, seed, indexed deal range, source hash, executable hash and outcome hash.

| Collection cohort | Protocol | Training and validation | Frozen weights | Confirmation | Enlarged results | Enlarged protocol | Progress milestones |
|:--|:--|:--|:--|:--|:--|:--|:--|
| Returns off, including Vegas | [Protocol](brute_force/results/variant-study.protocol.json) | [Training](brute_force/results/variant-study.training.json) | [Selected policies](brute_force/results/variant-study.selected-policies.json) | [Confirmation](brute_force/results/variant-study.confirmation.json) | [Enlarged results](brute_force/results/large-sample-study.json) | [Enlarged protocol](brute_force/results/large-sample.protocol.json) | [Milestones](brute_force/results/large-sample-milestones.json) |
| Returns on | [Protocol](brute_force/results/rollback-study.protocol.json) | [Training](brute_force/results/rollback-study.training.json) | [Selected policies](brute_force/results/rollback-study.selected-policies.json) | [Confirmation](brute_force/results/rollback-study.confirmation.json) | [Enlarged results](brute_force/results/rollback-large-sample-study.json) | [Enlarged protocol](brute_force/results/rollback-large-sample.protocol.json) | [Milestones](brute_force/results/rollback-large-sample-milestones.json) |

Descriptive logistic fits are retained for [returns off](brute_force/results/progress-logistic.json) and [returns on](brute_force/results/rollback-progress-logistic.json). They do not select policies or determine the public whole-card milestones. Empirical counts and Wilson intervals supply the displayed progress graphs.

The study runners for [returns off](brute_force/variant_study.py) and [returns on](brute_force/rollback_study.py), and the enlarged collectors for [returns off](brute_force/large_sample_study.py) and [returns on](brute_force/rollback_large_sample_study.py), document the workflow. The [executed-build manifest](brute_force/results/rollback-executed-build/manifest.json) retains the exact macOS executable, generated source and build sidecar used for the return-enabled cohort, with hashes and pinned-checkpoint recovery instructions. The no-return cohort’s historical sources and required build hashes remain pinned by its protocol. Use a fresh prefix or results directory for a new experiment; preserve the published records. Rebuilding with another C++ library or platform can change shuffled deals, so exact native replay requires the recorded build.

From `original/`, verify each cohort separately:

```bash
python3 -m brute_force.verify_variant_study --prefix brute_force/results/variant-study
python3 -m brute_force.verify_variant_study --prefix brute_force/results/rollback-study
python3 -m brute_force.large_sample_study --check
python3 -m brute_force.rollback_large_sample_study --check
python3 -m brute_force.large_sample_milestones --check
python3 -m brute_force.rollback_large_sample_milestones --check
```

Build and play a selected policy from the repository root:

```bash
python3 scripts/build_native.py
cd original
python3 -m solitaire.play_variant draw3_unlimited --policy full --seed 7
python3 -m solitaire.play_variant draw3_unlimited_rollback --policy full --seed 7
```

Use `--policy simple_eight` for the compact scorecard, or `vegas --policy profit` for the payout player. Python’s seeded deal is not an indexed native replay. Other game identifiers are `draw1_limited`, `draw1_limited_rollback`, `draw1_unlimited`, `draw1_unlimited_rollback`, `draw3_limited`, and `draw3_limited_rollback`.

From the repository root, regenerate figures using the relevant report:

```bash
python3 scripts/plot_progress.py --report original/brute_force/results/large-sample-study.json
python3 scripts/plot_progress.py --report original/brute_force/results/rollback-large-sample-study.json
python3 scripts/plot_cycles.py --report original/brute_force/results/large-sample-study.json
python3 scripts/plot_cycles.py --report original/brute_force/results/rollback-large-sample-study.json
python3 scripts/fit_progress.py --report original/brute_force/results/large-sample-study.json --check
python3 scripts/fit_progress.py --report original/brute_force/results/rollback-large-sample-study.json --check
```

Empirical and frozen-fit arithmetic checks use the standard library. Regenerating figures requires Matplotlib; refitting the descriptive logistic curves additionally requires SciPy. The [guide generator](../scripts/update_strategy_guide.py) derives the tables and assembles the [explanatory sections](guide-sections/players-and-training.md).

<!-- END GENERATED VARIANT STUDY -->
