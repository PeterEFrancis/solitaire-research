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
