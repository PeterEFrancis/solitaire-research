# Prior-work audit for counting families of thoughtful Klondike deals

Checked 2026-11-20. These are research notes, not a claim of a new result or a
complete literature review. Numerical comparisons require identical rules and
must distinguish an exact combinatorial count from a sampled classification
rate.

## Blake and Gent: what their result measures

[Blake and Gent, JAIR 2026, arXiv v6](https://arxiv.org/html/1906.12314v6)
use Monte Carlo initial deals and exact search within each deal. Their headline
Klondike rules are draw three, unlimited redeals, and foundation rollback allowed
(Section 2). Appendix D reports one million deals: 819,371 wins, 180,472 losses,
157 unresolved, giving 81.945% +/- 0.084 percentage points.

Sections 5.2-5.5 describe caching, canonicalizing interchangeable locations,
proven move dominances, and incomplete streamliners followed by complete search
when necessary. These reduce search within deals. Section 6 also transfers
certificates between more restrictive and more permissive rule variants.
Sections 8.1-8.2 retain unresolved samples and take conservative Wilson endpoints
under both possible assignments of those outcomes. They do not count a complete
partition of all initial deals. Section 9 explicitly says fixed redeal limits
cannot be expressed by their rules language.

This repository's draw-one, three-recycle, no-rollback rules therefore need a
separate benchmark. A loss under more permissive rules remains a valid loss
here; a win must be replayed under the actual restrictions.

## Earlier combinatorial counting is directly relevant

[de Ruiter, 2012, Counting Classes of Klondike Solitaire Configurations](https://theses.liacs.nl/pdf/2012-09JohandeRuiter.pdf),
Sections 3.1-3.5, already counts exactly the single-pile blocker family used by
this repository: a non-King above a lower same-suit card and both opposite-color
supports. Inclusion-exclusion, suit symmetry, and dynamic programming give loss
probability

\[
\frac{21649537217724514188460974601}
     {1833045925909798584842457600000}
\approx 0.01181069.
\]

Section 3.6 extends blocking to mutually dependent locks across piles; its
reported Monte Carlo result is 217,328 of ten million deals. Exact counting of
that broader family was unfinished.

Chapter 5 defines foundation-only wins with unrestricted stock access using
braid numbers. Section 5.7 reduces the standard-deck count to

\[
B((1^{25},2,3,4,5,6,7)\to(13,13,13,13)),
\]

but leaves its evaluation computationally unfinished. It also warns that stock
extraction counts cannot simply be multiplied into this answer for draw three.
An exact evaluation of this family would address a specific question left open
there, subject to checking later work.

## Accessibility and relaxed-game classifiers are established methods

[Bjarnason, Tadepalli, and Fern, 2007, Searching Solitaire in Real Time](https://web.engr.oregonstate.edu/~tadepall/papers/solitaire.pdf),
Section 4.1, removes delete effects: availability persists. A failed relaxed
game proves a genuine loss. With an additional same-rank, same-color blocker
pattern, they detect 855,741 dead ends in ten million sampled draw-three deals.
Their 8.56% is empirical, not an exact count of the whole deal space. Giving
every stock card immediate availability further relaxes this test, so coverage
under that change is not directly comparable.

[Waller, 2023, Klondike Solitaire with Quantum Safety](https://jack.waller.systems/Dissertation.pdf),
Sections 6.1-6.5, develops a static constraint model with dependency tracing and
King-space analysis. It detects 41,541 losses in one million deals. Its Table 2
footnote 2 constructs a 3.335% comparison for de Ruiter by adding single-pile and
multi-pile rates while assuming they are disjoint. Verify that assumption
before reusing that comparison; the original Type II discussion appears to
include Type I.

[Reijtenbach, 2021, Determining the Success Rate for the Game of Solitaire](https://theses.liacs.nl/pdf/2020-2021-ReitenbachR.pdf)
studies exhaustive small games with unrestricted stock access, using stock
order and eight-way suit/color reductions. Section 6 categorizes losses using
cards that remain inaccessible across the entire search. This is further prior
work for grouping initial deals after proving some positions irrelevant. It
does not provide the standard-deck foundation-only count sought here.

[Dang et al., CP 2025, Constraint Models for Klondike](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html),
Sections 4-6, provides stronger relaxed constraint models and combines them
with exact search. A relaxed-model failure certifies loss; success is not a
certificate. On 10,000 deals, strict-stock and relaxed-stock models prove
1,328 and 1,042 losses respectively. They also resolve previously unknown
Blake-Gent instances and tighten its draw-three interval to
81.942% +/- 0.080 points. For no rollback, combined results classify two million
deals and give 81.536% +/- 0.055 points. A new accessibility classifier alone
must therefore be compared with these predecessors before novelty or stronger
performance is claimed.

## Heaps and the proposed braid generating function

[Bevan, 2014, Growth rates of geometric grid classes of permutations](https://oro.open.ac.uk/41466/1/GeometricGRFinal.pdf),
Section 2, uses a trace monoid whose letters are grid cells; two letters commute
when their rows and columns differ. Lemma 7 invokes Cartier-Foata inversion:
the generating function is the reciprocal of the signed clique polynomial.
Here cliques are nonattacking rook placements, equivalently matchings in the
row-column graph. This underlying inversion is established mathematics.

The proposed research connection is to prove that braid configurations have
exactly these traces, and retain separate row and column weights. With
elementary symmetric functions, the resulting candidate is

\[
B(a\to b)=[x^a y^b]
\frac{1}{\sum_{k\ge0}(-1)^k k!e_k(x)e_k(y)}.
\]

The matching factor follows by choosing k rows, k columns, and a bijection
between them. This weighted formula is a natural refinement of known
inversion; the potential contribution is the explicit solitaire bijection,
efficient coefficient extraction, and a reproducible standard-deck count.

The current implementation in `brute_force/foundation_counting.py` evaluates
that count as

\[
794676606645357285368646657171926845962199167361584463872000000,
\]

or probability

\[
\frac{709961063716360322914679311}
     {72059707512365831404134912000000}
=9.852400019727075\times10^{-6}.
\]

That is about 0.00098524% of ordered deals for unrestricted stock access.
It is an exact count of this particular sufficient win family, not of all
winnable Klondike deals. Independent small-instance checks enumerate final
card-order precedence DAGs and actual foundation-only games. The recurrence
review checks that pile normalization retains labeled multiplicities and
that singleton elimination counts each assignment once. These checks support
the implementation; a second large-instance computation would further
strengthen a publication claim.

### A constructive transfer to finite stock passes

The unrestricted-stock probability above also supplies a deterministic lower
bound for draw-one games with any number of permitted recycles, including zero.
For each tableau in the foundation-only family, select one winning reserve
sequence, and consider the order in which it removes the m stock cards. Exactly
the Catalan number C_m of input permutations can emit that prescribed order
through a single LIFO waste stack. The standard stack/Dyck-path correspondence
is discussed, for example, in
[Albert and Bousquet-Melou, 2013](https://arxiv.org/abs/1312.4487).

Replay the chosen reserve sequence while drawing and popping stock cards in
that order. Waiting waste cards do not change the legality of tableau or
foundation moves. Each successful tableau therefore has at least C_m winning
stock orders among its m! possible orders. If q is the unrestricted-stock
foundation-only probability, this proves p >= q C_m/m! for the full game.
With m=24, the resulting bound is

\[
p\ge
\frac{709961063716360322914679311}
     {34660971087010492979175136878919680000000000}
\approx2.0483011336702697\times10^{-17}.
\]

This improves the repository's earlier constructive combinatorial lower bound
while remaining very small. It does not narrow a sampled confidence interval
near the actual winnability rate. Its proof combines the new family count with
a classical stack-sorting count; the latter is not new.

[OEIS A214623](https://oeis.org/A214623) records braid numbers for two equal
starting and ending piles. Its square/twice-a-square pattern is already recorded;
hypergeometric and generating-function formulas were added in 2018 and 2022.
[OEIS A214624](https://oeis.org/A214624) records the height-two family. Matching
these sequences validates small cases but does not itself establish novelty.

## Complexity and feasibility limits

[Longpre and McKenzie, 2009, The complexity of Solitaire](https://www.sciencedirect.com/science/article/pii/S0304397509006100)
proves NP-completeness for a generalized family with unbounded deck size.
This is not a computational lower bound for a fixed 52-card enumeration or
proof that a useful exact counting theorem cannot exist. A later
[2021 Scorpion/Klondike paper](https://www.sciencedirect.com/science/article/pii/S030439752100476X)
also establishes hardness for a generalized one-red-suit/one-black-suit
Klondike variant.

The [Solvitaire repository](https://github.com/thecharlieblake/Solvitaire)
documents Docker builds and custom JSON rules. Source inspection shows C++14,
CMake, Boost program_options, bundled RapidJSON, and a Googletest download.
Stock redeal is a Boolean, confirming no finite recycle count. The current
computer has clang++; this inspection did not find CMake, Docker, or Boost in
the usual Homebrew include locations. No baseline was installed or run during
this audit. A Linux/container build would be the documented route; a native
modern-Clang build likely needs adaptation of old GCC-specific flags.

## Concrete research targets

1. Reproduce known blocker and relaxed-game certificates before extending them.
2. Prove the braid/trace correspondence and validate coefficients against exact
   small-deck enumeration and published braid sequences.
3. Evaluate the standard-deck foundation-only family exactly, preserving a
   transparent count and independently checkable arithmetic.
4. If that succeeds, extend the counted family to bounded tableau transfers or
   finite stock-pass constraints. Neither follows automatically from the
   unrestricted-stock count.
5. For statistical improvements, freeze rules and classifiers, keep all
   unresolved samples, and compare cost and interval width on matched deals.

Searches during this audit found no later published full standard-deck
foundation-only count. This is a search result, not proof of absence or a claim
that the question remains open.

The adversarial follow-up checked exact numerator and probability-numerator
strings, a decimal prefix, terminology variants, the two associated OEIS
entries, later Leiden theses, the supervisor's publication page, and the
2025/2026 papers. No matching published numerical result was located.
