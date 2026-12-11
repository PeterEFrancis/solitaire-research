# Conservative tableau-only forcing audit

Completed exhaustive losses from this frozen raw+tableau-only-forcing variant are sound under the baseline fixed rules. No waste forcing, foundation rollback, or other dominance/pruner rule is approved.

For a visible pile_stack candidate of zero-based rank r, both opposite-color foundation heights >= r mean both possible immediate child cards (rank r-1, if any) are permanently in foundations. With no rollback, the card therefore cannot have a tableau child in any physical representative and cannot be required as a future tableau support. It is physically exposed and legally foundation-ready. Promoting it changes no stock/waste cards or phase, frees its former location, and may reveal a hidden card sooner. Any winning play can perform this promotion first and omit the later identical promotion; intervening moves never need the promoted card as support. Thus forcing one qualifying tableau promotion preserves solvability. The raw forward-simulation and exhaustive-search argument otherwise remains exactly the baseline audit.

Only `src/state.rs` differs from the approved raw baseline; the other 21 engine source files are byte-identical. Exact source, bridge, and binary hashes are in `raw-safe-tableau-oracle-audit.json`. The baseline proof and mechanical checks remain in `raw-loss-oracle-audit.json`.
