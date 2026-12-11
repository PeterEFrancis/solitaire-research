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
3. **Evaluate the fixed players on {{primary_deals}} primary deals and {{replication_deals}} separate replication deals.** The headline player and eight-feature scorecard face the same indexed deals for each variant. The two samples are reported separately, and neither is used to choose weights or features.

Most selections prioritize complete wins, breaking ties by foundation cards and then fewer moves. The separate Vegas payout policy prioritizes foundation cards, because each earns $5. The search was limited to the candidates tried; it does not establish the best possible weights or best possible player. The [computation section](#search-confirmation-and-computation-limits) records the seeds, candidate counts, and stopping rules.

“Independent test” means deals held out from training and selection. It does not mean an outside group replicated the result or that a separately written engine verified every game. The saved-outcome checks verify consistency of the reported evidence.

### Why these eight features?

The eight features are observable measurements chosen using the fitted model and feature-removal experiments. All scorecards, including the foundation-return versions, use these same eight features, with weights optimized separately for each variant. They are not the result of an exhaustive subset search or simply the eight largest coefficients. Feature scales differ, and their effects interact, so a large weight alone is not a measure of importance.

The eight terms reward foundation support, revealing cards, and productive transfers; they also distinguish waste play, drawing, and recycling. Their precise meanings and weights are in the [scorecards](#a-scorecard-for-each-rule). The [complete feature reference](#feature-catalog) explains all 42 measurements, including the features that require hidden information.
