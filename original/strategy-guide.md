# Solitaire Research: how rules change strategy

<!-- BEGIN GENERATED VARIANT STUDY -->

Four additional versions allow returning foundation cards to the tableau; their independently trained players, scorecards, and full analyses appear in [foundation returns](#foundation-returns). Together these make nine rule variants.

How well can a simple computer scorecard play Klondike, and what can a person learn from it? This guide presents our **best selected single-attempt player for each rule set**, tested on **2,500,000 fresh primary deals per version**. The computer can inspect hidden cards. A separate eight-feature scorecard uses visible information and gives practical playing priorities. These policy tests establish neither optimal play nor human performance.

Start with [how the player works](#how-the-player-works), inspect the [results](#what-the-independent-test-found), or look up a measurement in the [42-feature reference](#feature-catalog).

## The original five games

| Variant | Cards per draw | Maximum stock passes | Splitting face-up stacks |
|:--|:--|:--|:--|
| Draw one / four passes | 1 | 4 | Allowed |
| Draw one / unlimited | 1 | Unlimited | Allowed |
| Draw three / four passes | 3 | 4 | Allowed |
| Draw three / unlimited | 3 | Unlimited | Allowed |
| Vegas / one pass | 1 | 1 | Whole visible run only |

The original five versions use 52 cards, seven tableau columns, alternating descending building, kings in empty columns, and ascending suit foundations with no return moves. Four passes includes three recycles. Draw three turns up at most three remaining cards; only the waste's top card is playable. Vegas transfers move the entire visible run; individual top cards may still go to foundations.

The **tableau** is the seven working columns. The **stock** is the reserve you draw from; drawn cards accumulate in the **waste**, whose top card can be played. The four **foundations** build upward by suit from ace to king. **Splitting a stack** means moving only the end of a face-up run, leaving some face-up cards in its source.

**Unlimited is a rule, not an unlimited computation.** Each greedy policy trajectory has a 1,000-move cap and repeated-position avoidance. A cutoff is a policy failure within that budget, not a proof that the deal is unsolvable.

## How the computer chooses a move {#how-the-player-works}

The central experiment is a weighted scorecard. We designed measurements called **features** for a candidate move: does it uncover a card, does it advance a foundation, how many cards does it transfer, and what opportunities does it leave? The computer multiplies each measurement by a weight, adds the contributions, and plays the eligible move with the highest total.

> **Move score = (weight × feature value) + (weight × feature value) + …**

A yes/no feature contributes either its weight or zero. A count contributes its weight multiplied by that count. Several features can apply to the same move. The weights express tradeoffs: a move can receive a bonus for uncovering a card and a penalty for moving a long stack. These scores rank moves; they are not probabilities of winning or dollar payouts.

The program recomputes the scores after every move. It excludes moves returning to a position already visited during that attempt, removes redundant whole-column relocations to empty columns, and uses fixed tie-breaking. Some features examine the immediate resulting position and its available moves. A single scorecard follows one greedy trajectory; it does not search a branching tree of long continuations. The foundation-return variants can legally move foundation cards back to the tableau along that trajectory. If no eligible continuation remains, that attempt ends.

**Information matters.** The full-information scorecard may inspect the identity of a card before revealing or drawing it. For example, it can reward uncovering a particular ace. The visible scorecards can reward uncovering *some* card, but cannot use the unknown card's identity to choose the move. The playable scorecards also exclude buried-waste memory. All measured players use exact position bookkeeping to avoid cycles; their computer performance is not a measurement of human play.

## Which player is reported? {#player-definitions}

A **policy** is one fixed set of weights, together with the move-selection and bookkeeping rules. This page reports the best selected **single-attempt** computer policy for each rule set. Its weights were chosen on validation deals before the final test. Each attempt starts from the original deal and follows one sequence of moves.

For the draw-one/draw-three variants, including their foundation-return versions, selection prioritized complete wins. For Vegas, selection prioritized foundation cards and therefore earnings. In the saved parameter files these policies are named `full` and `profit`, respectively. Both may use all 42 features, including hidden-card information; some coefficients are zero. Full information does not imply exhaustive search or optimal decisions.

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

The eight features are observable measurements chosen using the fitted model and feature-removal experiments. All scorecards, including the foundation-return versions, use these same eight features, with weights optimized separately for each variant. They are not the result of an exhaustive subset search or simply the eight largest coefficients. Feature scales differ, and their effects interact, so a large weight alone is not a measure of importance.

The eight terms reward foundation support, revealing cards, and productive transfers; they also distinguish waste play, drawing, and recycling. Their precise meanings and weights are in the [scorecards](#a-scorecard-for-each-rule). The [complete feature reference](#feature-catalog) explains all 42 measurements, including the features that require hidden information.

## Original five games: results on held-out deals {#what-the-independent-test-found}

Each row below covers an original no-return variant and reports **one selected computer player, one attempt per deal**. “Best” means selected on validation deals among the candidates searched; it is not a claim of optimality. Each player can inspect the complete deal through its features. The first four players were selected for complete wins. Vegas uses the payout-focused player selected for foundation cards and earnings, so its full-win rate is a secondary result.

**Complete wins** counts games with all 52 cards in the foundations, out of 2,500,000. **Win rate** is that count divided by the number of deals. **Nonzero weights** counts the features with a nonzero coefficient, out of 42 available. A coefficient can be nonzero even if its feature never applies under that rule.

| Variant | Selection objective | Complete wins | Win rate | 95% interval | Nonzero weights | Separate check |
|:--|:--|:--|:--|:--|:--|:--|
| Draw one / four passes | Complete wins | 1,358,709 | 54.3484% | 54.287 to 54.410% | 35 | 54.2750% |
| Draw one / unlimited | Complete wins | 1,399,153 | 55.9661% | 55.905 to 56.028% | 34 | 55.9196% |
| Draw three / four passes | Complete wins | 273,401 | 10.9360% | 10.897 to 10.975% | 23 | 10.9324% |
| Draw three / unlimited | Complete wins | 412,715 | 16.5086% | 16.463 to 16.555% | 36 | 16.5438% |
| Vegas / one pass | Earnings / foundation cards | 70,775 | 2.8310% | 2.811 to 2.852% | 35 | 2.8682% |

Counts and confidence intervals use the 2,500,000-deal primary sample. **Separate check** gives the win rate on 500,000 additional deals per variant, using the same frozen players; these samples are not pooled.

The 95% Wilson intervals describe sampling uncertainty for each frozen player's win rate. They assume IID-uniform sampling as an interpretation of seeded shuffles, are marginal rather than simultaneous, and do not cover uncertainty about model design or implementation. A failed attempt does not prove that the deal is unsolvable.

The test deals were held out from training and model selection; “independent” does not mean an external replication. Cross-rule comparisons also change selected weights, so they do not isolate the effect of a single rule. The [published winnability estimates](#published-results) put these policy win rates in context. The [earlier-research comparison](#earlier-research) explains why other published win rates need matching rules and methods.

## Scorecards for the original five games {#a-scorecard-for-each-rule}

For a playable strategy, use this simpler **eight-feature scorecard**, separately tuned for each rule set. It uses currently visible cards and counts, with no hidden identities or buried-waste memory. These are compact alternatives to the full-information computer player above, and their measured rates are reported separately below. The eight features were chosen for observability and simplicity, informed by fitted weights and feature-removal experiments; they are not a proven best subset.

Score each eligible legal move and take the highest score. These are the frozen eight-feature weights. **L** is a transferred stack's length and **h** is the source column's face-down-card count before a revealing move. The feature called **safe foundation** tests only promotions from the waste or tableau to a foundation: an ace passes, as does a card whose opposite-color foundations have both reached at least one rank below it. Foundation returns give zero. This tests tableau support; it does not prove that immediately removing a waste card is best under draw-three packet timing. The benchmark does not force these moves, and failing the test does not make a foundation move illegal.

| Term | Meaning and feature value |
|:--|:--|
| [S: Foundation support](#feature-safe-foundation) | 1 for a move to a foundation passing the support test above; 0 for foundation returns and other moves. |
| [R: Reveal](#feature-reveal-hidden) | 1 if the move uncovers a face-down tableau card. |
| [B: Tableau cards](#feature-tableau-build) | Number of cards placed onto the tableau: 1 from waste or an allowed foundation return, or L in a tableau transfer. |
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

These are **computer-executed scorecards** on the same 2,500,000 held-out deals per variant. Exact bookkeeping, cycle avoidance, and tie-breaking are part of the experiment. A person may use the priorities, but these percentages are not established human win rates. The Vegas scorecard was selected for wins; its earnings have not been separately optimized.

| Variant | Eight-feature win rate | 95% interval | Separate check |
|:--|:--|:--|:--|
| Draw one / four passes | 49.0594% | 48.997 to 49.121% | 49.0416% |
| Draw one / unlimited | 50.1600% | 50.098 to 50.222% | 50.1494% |
| Draw three / four passes | 10.3787% | 10.341 to 10.417% | 10.3596% |
| Draw three / unlimited | 14.8463% | 14.802 to 14.890% | 14.8120% |
| Vegas / one pass | 2.5349% | 2.515 to 2.554% | 2.5730% |

## Turning the scores into play

Uncover blocked columns, use the foundation-support test, and distinguish productive transfers from rearrangement. The coefficients express competing priorities, not unconditional instructions. A reserve card may still be needed as an intermediate tableau support.

Unlimited draw-one allows returning later, changing waste urgency compared with a last pass, without guaranteeing progress. Under draw three, removing cards changes later packet alignment. Inspect the exposed waste card; one-card stock habits need rethinking.

Some buried draw-three packet cards were never exposed on top. Their identities are not automatically valid memory features. The eight-feature scorecards therefore omit all three waste-history features in every variant. The headline computer players can inspect hidden identities through successor scoring; their rates are not established human-performance rates.

## Foundation returns: four additional games {#foundation-returns}

Each non-Vegas rule now also has a version allowing a card to move **from a foundation back to the tableau**, often called *worrying back* or *foundation rollback*. Only the top card of a nonempty foundation may return. It must build on an exposed opposite-colour card one rank higher, or be a King placed into an empty column. Its foundation height decreases by one. A foundation cannot supply an entire run, and a returned card cannot be placed in the stock or waste. Vegas keeps its original rules.

| Variant | Cards per draw | Maximum stock passes | Splitting face-up runs | Foundation → tableau |
|:--|:--|:--|:--|:--|
| Draw one / four passes / foundation returns | 1 | 4 | Allowed | Allowed |
| Draw one / unlimited / foundation returns | 1 | Unlimited | Allowed | Allowed |
| Draw three / four passes / foundation returns | 3 | 4 | Allowed | Allowed |
| Draw three / unlimited / foundation returns | 3 | Unlimited | Allowed | Allowed |

The four versions retain the same 52 cards, seven starting columns, and reveal rules as their counterparts. Four passes still means the initial pass plus three recycles. Allowing another legal move cannot reduce optimal winnability, but it can change or worsen a particular greedy player's choices. These results evaluate newly selected policies; they do not isolate a causal effect of the rule alone.

### Foundation-return players on held-out deals {#foundation-return-results}

Each headline row uses a **newly trained win-focused full-information player**, with one attempt on each of **2,500,000 primary deals**. The eight-feature player was separately retuned using the same feature identities. Both frozen players also face **500,000 separate replication deals**. Replication is reported separately, without pooling or selecting weights from its results.

| Variant | Headline wins | Headline win rate | 95% interval | Separate check | Eight-feature win rate | 95% interval | Separate check |
|:--|:--|:--|:--|:--|:--|:--|:--|
| Draw one / four passes / foundation returns | 1,424,794 | 56.9918% | 56.930 to 57.053% | 57.0564% | 48.9064% | 48.844 to 48.968% | 48.9472% |
| Draw one / unlimited / foundation returns | 1,480,340 | 59.2136% | 59.153 to 59.275% | 59.3232% | 49.5609% | 49.499 to 49.623% | 49.6430% |
| Draw three / four passes / foundation returns | 335,826 | 13.4330% | 13.391 to 13.475% | 13.4022% | 11.5468% | 11.507 to 11.586% | 11.5516% |
| Draw three / unlimited / foundation returns | 488,779 | 19.5512% | 19.502 to 19.600% | 19.6158% | 15.9276% | 15.882 to 15.973% | 15.9508% |

These are policy win rates, not exact solvability probabilities. Wilson intervals are pointwise sampling intervals under the seeded-shuffle Monte Carlo interpretation. The new policies have access to foundation returns throughout training and evaluation. The original five rows retain their original frozen policies and outcomes. Different rule permissions and independently selected weights both affect comparisons.

Permission to return a card does not mean a player chooses to do so on every deal. The following primary-sample headline telemetry counts actual selected return moves, including unsuccessful attempts. **Mean returns** includes the zero-return attempts and can exceed one. **Ending below maximum** counts attempts whose final foundation occupancy was lower than an earlier maximum; this is why progress graphs need separately recorded peaks.

| Variant | Headline: attempts using ≥1 return | Mean returns per attempt | Ending below maximum foundation count |
|:--|:--|:--|:--|
| Draw one / four passes / foundation returns | 91.2897% | 23.2209 | 35.9435% |
| Draw one / unlimited / foundation returns | 48.1920% | 8.6472 | 33.5029% |
| Draw three / four passes / foundation returns | 85.6998% | 28.9664 | 58.5846% |
| Draw three / unlimited / foundation returns | 70.1569% | 15.9929 | 56.4496% |

### Eight-feature scorecards with foundation returns {#foundation-return-scorecards}

Use the same eight [feature definitions](#a-scorecard-for-each-rule), with the following separately selected weights. A legal **foundation → tableau move has B = 1**: it puts one card onto the tableau. For that move, S, R, D, W, H, C, and P are zero, so its score in this compact model is simply the row's **B coefficient**. It is not a foundation promotion, a waste play, a stock action, a reveal, or a productive tableau-to-tableau transfer. The full model can also score the destination and the resulting opportunities. In those larger models, [signed foundation progress](#feature-foundation-move) is +1 for a promotion and −1 for a return. A positive weight discourages returns rather than banning them; other feature contributions can outweigh it.

| Variant | S | R | B | D | W | H | C | P |
|:--|:--|:--|:--|:--|:--|:--|:--|:--|
| Draw one / four passes / foundation returns | 11.5 | 5.5 | −1 | −1 | 2 | 1 | −3.5 | 1 |
| Draw one / unlimited / foundation returns | 13.5 | 4 | −1 | −1 | 2 | 1.5 | −3 | 1 |
| Draw three / four passes / foundation returns | 6.5 | 3 | −1 | −2 | 1.5 | 1 | −4 | 1 |
| Draw three / unlimited / foundation returns | 10 | 5 | −1 | −1 | 2 | 1 | −2 | 1 |

The larger models retain the same 42 feature slots. The table counts selected nonzero coefficients, rather than treating every available feature as active. Visible-only models restrict which feature identities can receive nonzero weights, and the compact model uses the fixed eight terms above. The full coefficient maps are retained in the selected-policy artifact.

| Variant | Full: nonzero weights | Visible: nonzero weights | Eight-feature: nonzero weights | Portfolio policies |
|:--|:--|:--|:--|:--|
| Draw one / four passes / foundation returns | 37 | 26 | 8 | 6 |
| Draw one / unlimited / foundation returns | 35 | 24 | 8 | 6 |
| Draw three / four passes / foundation returns | 29 | 23 | 8 | 6 |
| Draw three / unlimited / foundation returns | 36 | 23 | 8 | 6 |

Ties and repeated-position avoidance are part of these computer-executed scorecards. A return followed immediately by a promotion can revisit a position, so enabling returns does not disable cycle detection. The same move cap applies. These percentages remain unmeasured as human performance.

### Training, confirmation, and multiple-attempt comparisons {#foundation-return-training}

The new variants repeat the original workflow: **5,000 training deals** (seed 2026121001), a coordinate sweep and **24 sparse mutation proposals per family**; then **50,000 selection deals** (seed 2026121002) evaluating up to 4 finalists plus the starting policy. Training contains 230–240 candidate evaluations per variant. Full, visible-only, and eight-feature players and the policy banks were frozen before **250,000 confirmation deals** (seed 2026121099). No confirmation, enlarged primary, or replication result chooses a weight.

The following table preserves the original confirmation comparison. **Portfolio** means trying several frozen policies on the same deal and counting success if any wins; it spends multiple attempts and is not the single-attempt headline player. Visible-only policies exclude hidden identities, while the full player may peek.

| Variant | Confirmation policy | Attempts per deal | Win rate | 95% interval |
|:--|:--|:--|:--|:--|
| Draw one / four passes / foundation returns | full | 1 | 56.9300% | 56.736 to 57.124% |
| Draw one / four passes / foundation returns | visible | 1 | 54.1024% | 53.907 to 54.298% |
| Draw one / four passes / foundation returns | simple_eight | 1 | 48.7832% | 48.587 to 48.979% |
| Draw one / four passes / foundation returns | portfolio | 6 | 66.5724% | 66.387 to 66.757% |
| Draw one / unlimited / foundation returns | full | 1 | 59.1236% | 58.931 to 59.316% |
| Draw one / unlimited / foundation returns | visible | 1 | 54.7832% | 54.588 to 54.978% |
| Draw one / unlimited / foundation returns | simple_eight | 1 | 49.4772% | 49.281 to 49.673% |
| Draw one / unlimited / foundation returns | portfolio | 6 | 69.3964% | 69.215 to 69.577% |
| Draw three / four passes / foundation returns | full | 1 | 13.4460% | 13.313 to 13.580% |
| Draw three / four passes / foundation returns | visible | 1 | 12.1380% | 12.011 to 12.267% |
| Draw three / four passes / foundation returns | simple_eight | 1 | 11.5924% | 11.467 to 11.718% |
| Draw three / four passes / foundation returns | portfolio | 6 | 18.4236% | 18.272 to 18.576% |
| Draw three / unlimited / foundation returns | full | 1 | 19.5872% | 19.432 to 19.743% |
| Draw three / unlimited / foundation returns | visible | 1 | 17.4192% | 17.271 to 17.568% |
| Draw three / unlimited / foundation returns | simple_eight | 1 | 15.9488% | 15.806 to 16.093% |
| Draw three / unlimited / foundation returns | portfolio | 6 | 33.0680% | 32.884 to 33.253% |

The confirmation also reapplies the pre-existing **Stage 8 weight vector** and the **starting eight-feature vector** under the new return-enabled rules. They are baseline policies in the same game, not the saved win rates from the old no-return sample.

| Variant | Stage 8 baseline | 95% interval | Starting eight-feature baseline | 95% interval |
|:--|:--|:--|:--|:--|
| Draw one / four passes / foundation returns | 53.7988% | 53.603 to 53.994% | 48.2856% | 48.090 to 48.482% |
| Draw one / unlimited / foundation returns | 54.5076% | 54.312 to 54.703% | 49.2388% | 49.043 to 49.435% |
| Draw three / four passes / foundation returns | 5.8176% | 5.727 to 5.910% | 10.7380% | 10.617 to 10.860% |
| Draw three / unlimited / foundation returns | 14.8876% | 14.749 to 15.028% | 15.9488% | 15.806 to 16.093% |

Paired comparisons use the same indexed confirmation deals for each candidate and its named baseline. The net count is candidate-only wins minus baseline-only wins; the gain divides that count by the fixed confirmation sample size. Intervals use the recorded **paired normal approximation**, are marginal rather than simultaneous, and do not isolate a rule change. Portfolio gains additionally spend multiple attempts.

| Variant | Paired comparison | Net wins | Gain (percentage points) | 95% paired interval (points) |
|:--|:--|:--|:--|:--|
| Draw one / four passes / foundation returns | full vs Stage 8 vector | +7,828 | +3.1312 | +3.0020 to +3.2604 |
| Draw one / four passes / foundation returns | visible vs Stage 8 vector | +759 | +0.3036 | +0.1378 to +0.4694 |
| Draw one / four passes / foundation returns | simple_eight vs Starting eight-feature | +1,244 | +0.4976 | +0.4411 to +0.5541 |
| Draw one / four passes / foundation returns | portfolio vs Selected full | +24,106 | +9.6424 | +9.5267 to +9.7581 |
| Draw one / unlimited / foundation returns | full vs Stage 8 vector | +11,540 | +4.6160 | +4.4765 to +4.7555 |
| Draw one / unlimited / foundation returns | visible vs Stage 8 vector | +689 | +0.2756 | +0.1048 to +0.4464 |
| Draw one / unlimited / foundation returns | simple_eight vs Starting eight-feature | +596 | +0.2384 | +0.1927 to +0.2841 |
| Draw one / unlimited / foundation returns | portfolio vs Selected full | +25,682 | +10.2728 | +10.1538 to +10.3918 |
| Draw three / four passes / foundation returns | full vs Stage 8 vector | +19,071 | +7.6284 | +7.4908 to +7.7660 |
| Draw three / four passes / foundation returns | visible vs Stage 8 vector | +15,801 | +6.3204 | +6.1866 to +6.4542 |
| Draw three / four passes / foundation returns | simple_eight vs Starting eight-feature | +2,136 | +0.8544 | +0.7862 to +0.9226 |
| Draw three / four passes / foundation returns | portfolio vs Selected full | +12,444 | +4.9776 | +4.8923 to +5.0629 |
| Draw three / unlimited / foundation returns | full vs Stage 8 vector | +11,749 | +4.6996 | +4.5362 to +4.8630 |
| Draw three / unlimited / foundation returns | visible vs Stage 8 vector | +6,329 | +2.5316 | +2.3669 to +2.6963 |
| Draw three / unlimited / foundation returns | simple_eight vs Starting eight-feature | +0 | +0.0000 | +0.0000 to +0.0000 |
| Draw three / unlimited / foundation returns | portfolio vs Selected full | +33,702 | +13.4808 | +13.3469 to +13.6147 |

All enlarged results use one model-only attempt and no exact-search fallback. The same **1,000-move cap** applies to headline and compact players.

| Variant | Headline cutoffs | Eight-feature cutoffs | Primary deals |
|:--|:--|:--|:--|
| Draw one / four passes / foundation returns | 29,421 | 88,353 | 2,500,000 |
| Draw one / unlimited / foundation returns | 91,647 | 151,663 | 2,500,000 |
| Draw three / four passes / foundation returns | 17,924 | 46,296 | 2,500,000 |
| Draw three / unlimited / foundation returns | 50,664 | 82,433 | 2,500,000 |

### Progress with foundation returns {#foundation-return-progress}

For these games, a foundation count can decrease. The foundation progress graphs therefore use each attempt's **maximum number of cards simultaneously in foundations**, recorded during play, rather than the terminal count or the number of promotion actions. A return does not erase an earlier reached threshold. The final foundation count remains the outcome used in the player summaries. The observed-card graph still counts distinct identities actually exposed, with perfect memory; returning a known card does not add another observation.

At threshold x the denominator is all attempts that ever reached x, and the numerator is eventual winners among those attempts. Each attempt counts once. These are empirical fixed-policy continuation rates, not optimal position values or a causal effect of placing another card in a foundation. The displayed crossings use integer counts without fitting or interpolation. **Already** means that the measured win fraction is already at least the target at the starting threshold: zero foundation cards or seven observed cards. **Not reached** means no measured threshold attained the target. Neither statement is a guarantee for an individual deal. Graph shading shows pointwise 95% Wilson intervals; the thresholds overlap within attempts.

| Variant | Win rate at deal | Maximum foundation cards for ≥50% | Observed cards for ≥50% |
|:--|:--|:--|:--|
| Draw one / four passes / foundation returns | 56.99% | Already (0) | Already (7) |
| Draw one / unlimited / foundation returns | 59.21% | Already (0) | Already (7) |
| Draw three / four passes / foundation returns | 13.43% | 12 | 45 |
| Draw three / unlimited / foundation returns | 19.55% | 11 | 43 |

#### Draw one / four passes / foundation returns

![Draw one / four passes / foundation returns: measured eventual wins by maximum foundation count and distinct observed identities.](brute_force/results/draw1_limited_rollback-progress.png)

| Target | Maximum foundation cards | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | Already (0) | 56.99% | Already (7) | 56.99% |
| 75% | 11 | 76.15% | 44 | 76.46% |
| 90% | 18 | 91.32% | 48 | 91.52% |
| 95% | 22 | 95.63% | 49 | 95.83% |
| 99% | 30 | 99.18% | 50 | 99.18% |

Of **1,426,447 attempts** that observed all 52 identities, **1,424,794 eventually won (99.88%)**. [Download graph SVG](brute_force/results/draw1_limited_rollback-progress.svg).

#### Draw one / unlimited / foundation returns

![Draw one / unlimited / foundation returns: measured eventual wins by maximum foundation count and distinct observed identities.](brute_force/results/draw1_unlimited_rollback-progress.png)

| Target | Maximum foundation cards | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | Already (0) | 59.21% | Already (7) | 59.21% |
| 75% | 11 | 77.09% | 43 | 75.46% |
| 90% | 17 | 90.03% | 48 | 92.70% |
| 95% | 22 | 95.66% | 49 | 96.71% |
| 99% | 30 | 99.17% | 50 | 99.68% |

Of **1,480,397 attempts** that observed all 52 identities, **1,480,340 eventually won (>99.99%)**. [Download graph SVG](brute_force/results/draw1_unlimited_rollback-progress.svg).

#### Draw three / four passes / foundation returns

![Draw three / four passes / foundation returns: measured eventual wins by maximum foundation count and distinct observed identities.](brute_force/results/draw3_limited_rollback-progress.png)

| Target | Maximum foundation cards | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | 12 | 51.70% | 45 | 53.02% |
| 75% | 18 | 78.26% | 49 | 81.65% |
| 90% | 23 | 90.74% | 51 | 94.84% |
| 95% | 27 | 95.79% | 52 | 98.78% |
| 99% | 34 | 99.27% | Not reached | — |

Of **339,985 attempts** that observed all 52 identities, **335,826 eventually won (98.78%)**. [Download graph SVG](brute_force/results/draw3_limited_rollback-progress.svg).

#### Draw three / unlimited / foundation returns

![Draw three / unlimited / foundation returns: measured eventual wins by maximum foundation count and distinct observed identities.](brute_force/results/draw3_unlimited_rollback-progress.png)

| Target | Maximum foundation cards | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | 11 | 53.37% | 43 | 51.29% |
| 75% | 17 | 78.00% | 48 | 78.61% |
| 90% | 22 | 90.13% | 50 | 91.60% |
| 95% | 26 | 95.30% | 51 | 95.56% |
| 99% | 33 | 99.05% | Not reached | — |

Of **495,835 attempts** that observed all 52 identities, **488,779 eventually won (98.58%)**. [Download graph SVG](brute_force/results/draw3_unlimited_rollback-progress.svg).

### Separate checks of the progress milestones {#foundation-return-milestone-check}

The 50% crossing agrees in **8 of 8 comparisons** between primary and replication. Across all five targets and both measures, **39 of 40 crossings agree**, including targets not reached in either sample. Pointwise Wilson bands describe conditional proportions, not uncertainty in the location of an estimated whole-card crossing.

| Variant | Measure | Target | Primary threshold | Replication threshold |
|:--|:--|:--|:--|:--|
| Draw three / four passes / foundation returns | Maximum foundation cards | 99% | 34 | 33 |

### Stock passes with foundation returns {#foundation-return-cycles}

The unlimited-return variants also record every actual stock pass begun. The initial pass is 1, and each selected recycle adds one. Returning a foundation card is not a stock recycle. At pass k the cohort contains only attempts that reached at least that pass, including both eventual wins and eventual failures. These percentages can rise or fall as earlier outcomes leave the group; they do not measure the benefit of one more pass.

![Unlimited games with foundation returns: eventual wins and counts of attempts reaching each stock pass.](brute_force/results/rollback-unlimited-cycle-progress.png)

| Pass reached | Draw one: attempts | Draw one: win rate | Draw three: attempts | Draw three: win rate |
|:--|:--|:--|:--|:--|
| 1 | 2,500,000 | 59.21% | 2,500,000 | 19.55% |
| 2 | 2,489,997 | 59.06% | 2,466,918 | 19.79% |
| 3 | 2,122,567 | 52.60% | 2,361,484 | 20.07% |
| 4 | 1,552,552 | 37.39% | 2,183,240 | 19.44% |
| 5 | 1,270,846 | 26.96% | 1,968,878 | 17.91% |
| 10 | 817,375 | 11.59% | 1,150,490 | 10.64% |
| 20 | 509,445 | 4.82% | 588,330 | 5.84% |
| 215 | 3 | 0.00% | 0 | — |

[Download graph SVG](brute_force/results/rollback-unlimited-cycle-progress.svg). Every observed pass is retained, with pointwise Wilson intervals and qualifying counts. The same fixed policy, repeated-position rule, and move budget apply throughout.

### Foundation-return evidence and reproduction {#foundation-return-reproduction}

The new [protocol](brute_force/results/rollback-study.protocol.json), [training and selection](brute_force/results/rollback-study.training.json), [frozen policies](brute_force/results/rollback-study.selected-policies.json), and [confirmation](brute_force/results/rollback-study.confirmation.json) are kept separately from the original five-game study. The [enlarged results](brute_force/results/rollback-large-sample-study.json), [enlarged protocol](brute_force/results/rollback-large-sample.protocol.json), and [milestones](brute_force/results/rollback-large-sample-milestones.json) retain both samples, all threshold denominators, policies, and source/outcome hashes. [Descriptive logistic fits](brute_force/results/rollback-progress-logistic.json) are archived separately; they are not used to select policies or locate the public milestones.

The [training runner](brute_force/rollback_study.py) repeats the coordinate, validation, and confirmation workflow. The [enlarged collector](brute_force/rollback_large_sample_study.py) resumes validated indexed checkpoints with its recorded executable; rebuilding on another platform is not an exact native replay. The [executed-build manifest](brute_force/results/rollback-executed-build/manifest.json) retains the exact macOS executable, generated source, and build sidecar, with hashes and pinned-checkpoint recovery instructions. Use a fresh output prefix or results directory for a new experiment, preserving the published records.

From `original/`, verify the confirmation and enlarged evidence, then play a selected return-enabled variant:

```bash
python3 -m brute_force.verify_variant_study --prefix brute_force/results/rollback-study
python3 -m brute_force.rollback_large_sample_study --check
python3 -m brute_force.rollback_large_sample_milestones --check
python3 -m solitaire.play_variant draw3_unlimited_rollback --policy full --seed 7
```

From the repository root, regenerate the new empirical progress and pass-count figures without changing the original images:

```bash
python3 scripts/plot_progress.py --report original/brute_force/results/rollback-large-sample-study.json
python3 scripts/plot_cycles.py --report original/brute_force/results/rollback-large-sample-study.json
python3 scripts/fit_progress.py --report original/brute_force/results/rollback-large-sample-study.json --check
```

Empirical plot checks and the frozen-fit arithmetic check use the standard library. Regenerating figures requires Matplotlib; refitting descriptive logistic curves additionally requires SciPy. Neither fit family changes the frozen policy or the directly measured progress milestones. Python playback uses a different shuffle from the indexed C++ benchmark, so a shared seed alone does not identify the same deal.

## Published winnability results {#published-results}

**A deal's winnability and a player's win rate answer different questions.** A deal is winnable if some legal sequence completes it. A particular player can fail to find that sequence. Published solver studies examine *thoughtful Klondike*: all card identities are known, while movement and reveal rules still apply. The estimates below use unlimited recycles and allow partial tableau transfers. [Blake and Gent, §2](https://arxiv.org/html/1906.12314v6#S2) and [§4.3](https://arxiv.org/html/1906.12314v6#S4.SS3)

| Variant | Foundation → tableau moves | Estimated winnable deals | Published source |
|:--|:--|:--|:--|
| Draw one / unlimited | Allowed, as in our return-enabled version | 90.454% ± 0.090 percentage points | [Dang et al., §5](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S5) |
| Draw three / unlimited | Allowed, as in our return-enabled version | 81.942% ± 0.080 percentage points | [Dang et al., §5](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S5) |
| Draw one / unlimited | Forbidden, as in our original version | 90.204% ± 0.093 percentage points | [Blake and Gent, Table 3](https://arxiv.org/html/1906.12314v6#S4.T3) |
| Draw three / unlimited | Forbidden, as in our original version | 81.536% ± 0.055 percentage points | [Dang et al., §6.3](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S6.SS3) |

These are **95% confidence intervals from sampled deals**, not exact fractions over every shuffle. Unresolved searches are accounted for conservatively. Blake and Gent's often-quoted estimates with foundation returns are 90.480% ± 0.116 points and 81.945% ± 0.084 points. Dang and colleagues refined these by resolving additional deals; their no-return draw-three estimate uses two million fully classified deals. [Blake and Gent, §8.1](https://arxiv.org/html/1906.12314v6#S8.SS1); [Dang et al., §§5 and 6.3](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S6.SS3)

### How can a solver know a deal is winnable?

A verified legal winning sequence certifies a win. A complete, correct search or another sound proof can establish impossibility. A timeout establishes neither. A website can therefore supply guaranteed-winnable deals by retaining only deals for which it has found solutions. Such a pool need not represent uniformly random deals. Solvitaire uses backtracking search; Dang and colleagues also use constraint models to establish whether solutions exist. [Solvitaire's search method](https://arxiv.org/html/1906.12314v6#S5); [constraint models](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html#S3)

### What this means for our results

Our original no-return unlimited players win about **55.97% in draw one** and **16.51% in draw three** on the primary sample. They can inspect hidden cards, so lack of hidden-card access does not explain their gap from the published thoughtful estimates. They follow one greedy trajectory, with cycle avoidance and a 1,000-move cap; the published solvers search for solutions. The no-return rows match our original unlimited rules, and the return-allowed rows match the new unlimited versions. Those published solvers have not classified our greedy-policy test deals, and failed policy attempts remain unclassified. The separate [fresh-deck experiment](#riffle-solvability) classifies its own sampled cohort with audited solvers. The unlimited estimates do not describe our four-pass or Vegas games.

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

**We have not performed a matched replication of these historical benchmarks.** Both historical algorithm studies allowed returning foundation cards to the tableau. Our original five variants forbid it, while the four new foundation-return versions allow it. Stock information, tableau-transfer rules, action representation, tie-breaking, completion search and stopping conditions can still differ. Our greedy-policy attempts use repeated-position avoidance and a 1,000-move cap. Listing these differences does not establish which ones caused a performance gap.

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

## Original five games: progress and winning chances {#progress-and-winning}

This section covers the **original five variants**, using the same selected single-attempt players as the main results: the win-focused player for draw one and draw three, and the payout-focused player for Vegas. The primary statistics use **2,500,000 held-out deals per variant**, with a separate 500,000-deal replication. Foundation counts, card observations, and stock cycles are recorded on the same attempts.

At a threshold x, each graph asks: **among attempts that reached at least x cards, what fraction eventually won?** Each deal counts once per threshold, regardless of how long it stayed there. These are fixed-policy continuation rates; they do not determine whether a different continuation could win.

> **Measured win rate = winning attempts reaching x ÷ all attempts reaching x.**

The left graph counts foundation cards. The right counts **distinct cards actually observed**: the initial seven face-up tableau cards, later tableau reveals, and each exposed waste top. Previously seen cards remain counted through burial and recycling, and cards in foundations remain counted. In draw three, the other cards in a newly drawn packet are not counted until individually exposed. This assumes perfect memory and excludes deductions about unseen identities and the model's ability to peek. It measures what has been exposed during the attempt, even though the computer policy itself has access to hidden identities.

These original five games forbid foundation returns, so foundation counts never decrease. Cumulative observed counts never decrease either. The maximum reached can therefore be read from the final count. At 52 foundation cards the game is already won; observing all 52 cards is a different milestone.

### How many cards for a 50% win rate? {#progress-milestones}

These are the **first whole-card thresholds** where the measured eventual win rate reaches or exceeds 50%. They are taken directly from the recorded attempts, without curve fitting or interpolation.

| Variant | Win rate before play | Foundation cards for ≥50% | Observed cards for ≥50% |
|:--|:--|:--|:--|
| Draw one / four passes | 54.35% | Already (0) | Already (7) |
| Draw one / unlimited | 55.97% | Already (0) | Already (7) |
| Draw three / four passes | 10.94% | 14 | 46 |
| Draw three / unlimited | 16.51% | 12 | 44 |
| Vegas / one pass | 2.83% | 20 | 52 |

**Already** means that this player's win rate exceeds 50% from the initial deal, with zero foundation cards and seven observed cards. It does not mean that every starting position is more likely than not to win. The tables below also give the 75%, 90%, 95%, and 99% milestones. Because cards come in whole numbers, the measured rate can jump past the target; we report the actual rate alongside the count. **Not reached** means that even the last measured threshold did not attain the target.

**These are conditional comparisons, not causal effects.** Every winner reaches every card-count threshold, so the numerator stays fixed while the qualifying group shrinks. Both card-count graphs must be nondecreasing by construction. These statistics are not human win rates, optimal-play probabilities, or guarantees for individual positions. The plotted points are empirical rates; connecting lines only join adjacent measured points. Shading shows pointwise 95% Wilson intervals. Overlapping thresholds are not independent, and these bands are not confidence intervals for the milestone's location.

### Draw one / four passes {#progress-draw1-limited}

![Draw one / four passes: measured eventual win rates against foundation cards and distinct observed cards, with pointwise intervals.](brute_force/results/draw1_limited-progress.png)

| Target win rate | Foundation cards | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | Already (0) | 54.35% | Already (7) | 54.35% |
| 75% | 12 | 77.05% | 45 | 76.89% |
| 90% | 18 | 90.48% | 49 | 94.29% |
| 95% | 22 | 95.08% | 50 | 98.21% |
| 99% | 31 | 99.11% | 51 | 99.33% |

Of **1,361,269 attempts** that observed all 52 cards, **1,358,709 eventually won (99.81%)**. [Download graph SVG](brute_force/results/draw1_limited-progress.svg).

### Draw one / unlimited {#progress-draw1-unlimited}

![Draw one / unlimited: measured eventual win rates against foundation cards and distinct observed cards, with pointwise intervals.](brute_force/results/draw1_unlimited-progress.png)

| Target win rate | Foundation cards | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | Already (0) | 55.97% | Already (7) | 55.97% |
| 75% | 11 | 76.99% | 44 | 76.37% |
| 90% | 17 | 90.21% | 48 | 91.66% |
| 95% | 22 | 95.58% | 49 | 95.94% |
| 99% | 31 | 99.20% | 50 | 99.19% |

Of **1,399,153 attempts** that observed all 52 cards, **1,399,153 eventually won (100.00%)**. [Download graph SVG](brute_force/results/draw1_unlimited-progress.svg).

### Draw three / four passes {#progress-draw3-limited}

![Draw three / four passes: measured eventual win rates against foundation cards and distinct observed cards, with pointwise intervals.](brute_force/results/draw3_limited-progress.png)

| Target win rate | Foundation cards | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | 14 | 52.38% | 46 | 50.39% |
| 75% | 20 | 76.52% | 50 | 81.38% |
| 90% | 27 | 91.30% | 52 | 96.46% |
| 95% | 31 | 95.23% | 52 | 96.46% |
| 99% | 39 | 99.01% | Not reached | — |

Of **283,421 attempts** that observed all 52 cards, **273,401 eventually won (96.46%)**. [Download graph SVG](brute_force/results/draw3_limited-progress.svg).

### Draw three / unlimited {#progress-draw3-unlimited}

![Draw three / unlimited: measured eventual win rates against foundation cards and distinct observed cards, with pointwise intervals.](brute_force/results/draw3_unlimited-progress.png)

| Target win rate | Foundation cards | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | 12 | 54.77% | 44 | 50.55% |
| 75% | 17 | 76.02% | 49 | 81.70% |
| 90% | 23 | 90.46% | 51 | 93.61% |
| 95% | 28 | 95.69% | 52 | 98.17% |
| 99% | 35 | 99.11% | Not reached | — |

Of **420,407 attempts** that observed all 52 cards, **412,715 eventually won (98.17%)**. [Download graph SVG](brute_force/results/draw3_unlimited-progress.svg).

### Vegas / one pass {#progress-vegas}

![Vegas / one pass: measured eventual win rates against foundation cards and distinct observed cards, with pointwise intervals.](brute_force/results/vegas-progress.png)

| Target win rate | Foundation cards | Win rate there | Observed cards | Win rate there |
|:--|:--|:--|:--|:--|
| 50% | 20 | 50.07% | 52 | 60.99% |
| 75% | 25 | 76.68% | Not reached | — |
| 90% | 29 | 90.19% | Not reached | — |
| 95% | 32 | 95.47% | Not reached | — |
| 99% | 37 | 99.19% | Not reached | — |

Of **116,053 attempts** that observed all 52 cards, **70,775 eventually won (60.99%)**. [Download graph SVG](brute_force/results/vegas-progress.svg).

### Stock cycles in the unlimited games {#stock-cycles}

For draw one and draw three with unlimited recycles, these graphs show the **eventual win rate among attempts that reached at least a given stock cycle**. Cycle 1 is the initial pass through the stock; each actual recycle starts the next cycle. Thus cycle 3 means the initial pass plus two recycles. We count **passes begun**, not completed passes.

![Unlimited draw-one and draw-three: measured eventual win rates by stock cycles reached, with confidence intervals and the number of qualifying attempts.](brute_force/results/unlimited-cycle-progress.png)

The upper panels show measured win rates with pointwise 95% Wilson intervals. The lower panels show how many attempts reached each cycle, on a logarithmic count axis; late-cycle percentages can represent small samples. Tall error bars at the far right show uncertainty from those tiny groups. The graphs include the full observed range and use no curve fits.

| Cycle reached | Draw one: attempts | Draw one: win rate | Draw three: attempts | Draw three: win rate |
|:--|:--|:--|:--|:--|
| 1 | 2,500,000 | 55.97% | 2,500,000 | 16.51% |
| 2 | 2,494,255 | 55.87% | 2,454,242 | 16.72% |
| 3 | 2,242,407 | 51.50% | 2,177,297 | 17.04% |
| 4 | 1,838,620 | 42.62% | 1,788,256 | 15.18% |
| 5 | 1,583,771 | 36.33% | 1,371,867 | 11.93% |
| 10 | 805,555 | 17.39% | 237,900 | 1.12% |
| 20 | 163,206 | 4.52% | 4,179 | 0.00% |
| 84 | 1 | 0.00% | 0 | — |

At cycle k, the numerator is **eventual winners that reached cycle k**, and the denominator is **all attempts that reached cycle k**. Both earlier wins and earlier losses leave the later-cycle groups. Unlike the foundation and observed-card graphs, these percentages can rise or fall. They do not measure the benefit of granting one more recycle, or the fraction of wins completed by a given cycle.

Each unlimited player is evaluated on the same 2,500,000 held-out deals. Cycle counts record actual recycle moves. Each attempt has a 1,000-move budget and uses repeated-position avoidance.

[Complete cycle statistics](brute_force/results/large-sample-study.json) · [Run protocol](brute_force/results/large-sample.protocol.json) · [Download graph SVG](brute_force/results/unlimited-cycle-progress.svg). From `original/`, verify with `python3 -m brute_force.large_sample_study --check`; from the repository root, regenerate the figure with `python3 scripts/plot_cycles.py --report original/brute_force/results/large-sample-study.json` (Matplotlib).

### How stable are these milestones? {#progress-milestone-check}

The replication evaluates the same players on **500,000 separate held-out deals per variant**, using the same indexed deals across variants and a 1,000-move limit. These are model-only attempts, with no exact-search fallback. Replication results are reported separately from the primary tables.

The 50% milestone agrees in **9 of 10 comparisons**. Across all five targets and both card counts, **47 of 50 entries agree**, including targets not reached in either sample. The changed milestones are listed below. The largest change is 1 card.

| Variant | Progress measure | Target | Primary 2,500,000 deals | Separate 500,000 deals |
|:--|:--|:--|:--|:--|
| Draw three / four passes | Foundation cards | 90% | 27 | 26 |
| Draw three / unlimited | Foundation cards | 50% | 12 | 11 |
| Draw three / unlimited | Foundation cards | 95% | 28 | 27 |

Treat a milestone as an estimated crossing, not a sharp boundary. For example, Draw three / unlimited has a measured 49.9545% win rate at 11 foundation cards in the primary sample and 50.0027% in the separate sample. Their first 50% crossings are 12 and 11 cards, respectively. A small sampling change can move the first whole-card threshold.

### Data and reproduction

The [study data](brute_force/results/large-sample-study.json) includes every threshold's denominator, win count, probability, and interval. The [milestone records](brute_force/results/large-sample-milestones.json) retain each crossing and the immediately preceding threshold, with the corresponding rates and sample counts. A crossing is checked using integer counts before rounding percentages. The [evaluation protocol](brute_force/results/large-sample.protocol.json) fixes the samples, seeds, policies, and move budget. Per-batch outcomes and hashes allow every statistic to be reconstructed. Primary and replication samples are separate; neither is used to select weights.

From `original/`, verify with `python3 -m brute_force.large_sample_study --check` and `python3 -m brute_force.large_sample_milestones --check`. From the repository root, regenerate empirical figures with `python3 scripts/plot_progress.py --report original/brute_force/results/large-sample-study.json` (Matplotlib).

## Original five games: training, evaluation, and computation limits {#search-confirmation-and-computation-limits}

For the original five games, training used 5,000 common deals (seed 2026092601), rule-sensitive starting points, a coordinate sweep, and 24 sparse mutation proposals per family. The training record contains 231–340 distinct candidate evaluations per variant across its families. Up to 4 leading candidates plus the family's starting policy were evaluated on 50,000 different deals (seed 2026092602). Validation selected the single policies. Complete wins were primary, except for the Vegas foundation objective.

This search was not exhaustive. Unlimited-pass models have consumed-pass-pressure coefficients fixed to zero.

Evaluation of these original five games uses 2,500,000 primary deals and 500,000 separate replication deals per variant. Both the headline player and eight-feature scorecard use the same indexed deals within each sample. Weights and features are fixed before evaluation; neither sample is used for selection, and both are separate from training and validation. The [evaluation protocol](brute_force/results/large-sample.protocol.json) records the seeds, indexed deal ranges, source hashes, policies, and move limit.

### Runs stopped by the move limit

**No primary-sample run in the original five games was stopped by the 1,000-move limit.** The table counts runs that reached this limit without winning. A zero means no run was cut short by the move budget; it is not a win count, loss count, or count of unsolvable deals. A run can also stop when no eligible continuation remains after move pruning and repeated-position avoidance. That is a failure of this policy's trajectory, not a proof that the deal cannot be won. Increasing the move limit alone cannot extend a trajectory that has already stopped this way.

The table follows the headline players, including the payout-focused Vegas player. The separate eight-feature column reports the scorecards on the same primary deals.

| Variant | Headline attempts stopped | Eight-feature attempts stopped | Primary deals |
|:--|:--|:--|:--|
| Draw one / four passes | 0 | 0 | 2,500,000 |
| Draw one / unlimited | 0 | 0 | 2,500,000 |
| Draw three / four passes | 0 | 0 | 2,500,000 |
| Draw three / unlimited | 0 | 0 | 2,500,000 |
| Vegas / one pass | 0 | 0 | 2,500,000 |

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

**Visible · signed numeric.** `foundation_move` is +1 for a legal move from the waste or tableau to a foundation, whether or not it passes the support test. It is −1 for an allowed foundation-to-tableau return and 0 for other moves. In the original five games, returns are forbidden, so this remains a 0/1 indicator.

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

## Evidence and reproduction

The [study results](brute_force/results/large-sample-study.json) and [evaluation protocol](brute_force/results/large-sample.protocol.json) document both samples, including the original ten frozen players. From `original/`, use `python3 -m brute_force.large_sample_study --check` to reconstruct and verify the statistics from retained outcomes.

The [training protocol](brute_force/results/variant-study.protocol.json), [training and validation record](brute_force/results/variant-study.training.json), and [selected weights](brute_force/results/variant-study.selected-policies.json) document how the players are chosen. Indexed outcomes, source hashes, and executable hashes document provenance. Different C++ standard-library shuffles can produce different deals; exact replay requires matching the build.

Build the native player from the repository root, then run a selected policy in Python:

```bash
python3 scripts/build_native.py
cd original
python3 -m solitaire.play_variant draw3_unlimited --policy full --seed 7
```

Python's seeded deal is not an indexed native replay. Use `--policy simple_eight` for the playable scorecard, or `vegas --policy profit` for the selected Vegas earnings player. Other variants are `draw1_limited`, `draw1_unlimited`, and `draw3_limited`. The [study runner](brute_force/variant_study.py) supplies the experimental protocol; [this report generator](../scripts/update_strategy_guide.py) derives tables from completed records and assembles the [explanatory sections](guide-sections/players-and-training.md).

<!-- END GENERATED VARIANT STUDY -->
