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

Our original no-return unlimited players win about **{{draw1_unlimited_win_rate}} in draw one** and **{{draw3_unlimited_win_rate}} in draw three** on the primary sample. They can inspect hidden cards, so lack of hidden-card access does not explain their gap from the published thoughtful estimates. They follow one greedy trajectory, with cycle avoidance and a 1,000-move cap; the published solvers search for solutions. The no-return rows match our original unlimited rules, and the return-allowed rows match the new unlimited versions. Those published solvers have not classified our greedy-policy test deals, and failed policy attempts remain unclassified. The separate [fresh-deck experiment](#riffle-solvability) classifies its own sampled cohort with audited solvers. The unlimited estimates do not describe our four-pass or Vegas games.

**The optimal success rate with genuinely hidden information remains open.** A winning line may require an irreversible choice before the relevant card is observed. Thoughtful winnability gives an upper bound on what a player could achieve under matching rules; it does not supply an optimal observable strategy. [Blake and Gent, §10](https://arxiv.org/html/1906.12314v6#S10)

### References for the solver results

- Charlie Blake and Ian Gent, [*The Winnability of Klondike Solitaire and Many Other Patience Games*](https://doi.org/10.1613/jair.1.17167), *Journal of Artificial Intelligence Research*, 85, Article 21 (2026). [Open full text](https://arxiv.org/html/1906.12314v6). Earlier preprints circulated before the journal publication.
- Nguyen Dang, Ian P. Gent, Peter Nightingale, Felix Ulrich-Oltean and Jack Waller, [*Constraint Models for Klondike*](https://doi.org/10.4230/LIPIcs.CP.2025.9), *CP 2025*, LIPIcs 340, Article 9 (2025). [Open full text](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html). This paper refines results available in the earlier Solvitaire preprint.
