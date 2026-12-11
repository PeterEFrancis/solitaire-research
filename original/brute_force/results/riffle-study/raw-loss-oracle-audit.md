# Raw no-rollback loss oracle audit

Completed `SearchResult::Unsolvable` from the approved raw fork is sound evidence that the physical deal cannot be won under the rules below. This is a manually reviewed forward-simulation proof supported by exhaustive subchecks and mechanical projection tests; it is not machine-checked formal verification.

Scope: 52 cards, seven tableau columns, draw three, unlimited redeals, Kings into empty columns, all legal partial packed tableau suffixes, and no foundation-to-tableau moves. Budget termination, errors, panics, and conversion failures remain unresolved. Winning traces are independently replayed separately.

The baseline fork disables move dominance, uses `NoPruner`, and disables foundation rollback. This approval does not cover the original optimized solver or later variants. Exact approved engine file hashes, bridge/binary hashes, and full provenance are in `raw-loss-oracle-audit.json`.

## Forward simulation

**Visible tableau abstraction overapproximates all physical progress moves.** For each encoded rank/color pair, m visible parents and k nonlocked visible children satisfy 0 <= k <= m <= 2 in a physical position. The exact get_bottom_mask bit formula marks the pair iff m > k. Thus any physically uncovered parent and any physically playable tableau foundation card pass the raw masks. Marking both same-color parent identities when only one is uncovered is optimistic, which is sufficient for sound losses.

**Every physical tableau move is represented or null.** A packed suffix move above a locked frontier changes only ignored face-up attachments and is null. Moving the locked bottom face-up frontier maps to Reveal, exposing the preceding hidden card or emptying that locked prefix. Moving an entire first-layer King pile into an empty column is a column relocation and is null. A tableau-to-foundation move maps to PileStack and updates the same foundation and hidden frontier.

**Empty column condition cannot exclude a physical King placement.** Every occupied physical column is rooted at either a visible locked anchor or a visible King. get_extended_top_mask counts their union, counting a locked King once. Therefore a physical empty column implies the raw free_pile condition.

**All physical waste plays and draw-three phases are represented.** With DOMINANCE=false, get_deck_mask calls Deck.compute_mask(false) without filtering. Its mask is the union of all waste tops reached by zero or more actual draw-three/recycle steps, including an initial transient tail. A chosen card at deck position p is removed with residual offset p, exactly the physical post-play state. Pure offsets (multiples of three and the final offset) lie on the same deterministic cycle; normalizing them to deck length preserves all enabled macro removals and their successor offsets. A physical draw prefix can therefore be represented by choosing the corresponding raw deck macro; isolated draws require no search edge.

**Encoded transposition keys do not lose relevant distinctions.** Foundation heights use four independent four-bit fields. Hidden prefix lengths use an injective mixed-radix encoding with 40,320 values. Deck card-presence bits occupy 24 bits and normalized offset at most 24 occupies five more. These are packed into disjoint 16/16/29-bit blocks in u64. Original tableau/deck templates are fixed within each search. The visible and locked masks are determined by these fields and those templates. The only intentional stock phase alias is the cycle equivalence proved above. HashSet compares full u64 values, not hashes alone.

**Search exhausts the raw graph without unsafe pruning.** The approved fork changes exactly the returned stack_pile mask to zero, FullPruner to NoPruner, and traverse generation from DOMINANCE=true to false. Remaining first-layer King reveal omission is the null relocation above. Every raw move increases a foundation, removes a stock card, or decreases a hidden prefix; no foundation rollback exists. Thus forward paths have at most 52+24+28=104 progress steps, below the 1,024-entry history capacity. A fresh transposition set is used per deal. Only SearchResult::Unsolvable after exhaustive traversal is accepted as loss; budget termination, errors, panics, conversion failures, and other outcomes stay unresolved.

## Concrete checks

- All **325** possible stock length/offset cases (length 0–24) matched literal Rust draw/recycle traversal, including transient tails. Pure-phase encoding aliases had identical enabled macro removals.
- All **40,320** valid hidden-length vectors encoded uniquely into values 0–40,319.
- All **11** valid local parent/child bit patterns matched the condition `visible parents > attached children`.
- Across **100,000** legal physical midgames from **500** deals, all **220,011** available non-draw physical moves projected correctly: **42,629** abstract progress moves and **177,382** null rearrangements. There were **zero** missing moves or projection mismatches.

The concrete Rust audit source is retained as `raw_projection_audit.rs`. Its only addition to the raw fork was a separate audit binary; the approved engine source files were unchanged.

Approved classifier binary SHA-256: `e287447e158facc730ad084b3340151a607318e28510094a77d86ad14707b750`.
