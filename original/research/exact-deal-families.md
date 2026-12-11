# Exact family counting for thoughtful Klondike

Research note, 20 November 2026. Supporting code and recorded results accompany
the proofs below. The main result is an exact count of a restricted winning
family; the second result is a deterministic bound from known losing patterns.

## Abstract

We evaluate the standard-deck foundation-only family formulated in
[de Ruiter (2012), Chapter 5](https://theses.liacs.nl/pdf/2012-09JohandeRuiter.pdf).
With the stock treated as an unrestricted reserve, exactly

\[
N=794676606645357285368646657171926845962199167361584463872000000
\]

of the \(52!\) ordered deals can be won using foundation moves alone. Its exact
probability is

\[
q=\frac{709961063716360322914679311}
        {72059707512365831404134912000000}
 =9.852400019727075\times10^{-6}.
\]

An inclusion-exclusion recurrence counts distinct final configurations rather
than move sequences. Eliminating 25 singleton source piles reduces the
standard-deck computation to 102 destination shapes and 60,542 memoized states.
A separate positive matching recursion independently reproduces every
coefficient and the complete weighted count.
A classical Catalan argument transfers the result to a constructive lower
bound of \(2.0483011336702697\times10^{-17}\) for draw-one games, even without
recycles. Separately, exact first and second intersection sums for 88 known
deadlock events prove that at least 1.8468773984742656% of standard deals lose,
independently of stock rules.

The winning family is counted exactly; the losing family receives a rigorous
bound from exact intersection counts. These results do not
determine the full winnability probability or improve Blake and Gent's sampled
confidence interval for a different rule set. The combinatorial identities,
stack-sorting count, and deadlock patterns have precedents; the proposed
contribution is their explicit evaluation and reproducible application here.

## 1. Deals, rules, and the quantities being counted

A deal is a permutation of 52 distinct cards. Its first 28 cards fill seven
tableau piles of lengths 1 through 7, in bottom-to-top order within each pile.
Only the top card of each pile is initially face up. The remaining 24 cards
specify the stock's draw order. Every permutation has probability \(1/52!\).
Thoughtful play knows all card locations but still obeys the exposure rules.

The foundation-only family permits a card to move directly from its tableau
pile or the reserve to the foundation of its suit, ascending from Ace to King.
It permits no tableau transfers. Cards below a tableau card remain inaccessible
until that card has left. Every reserve card is freely selectable.

For draw one with unlimited recycles, a winning reserve sequence can be
replayed with any stock order: draw until its next required stock card is on
top of the waste, play it, and recycle as needed. Waiting waste cards do not
change foundation or tableau legality. Thus unrestricted reserve access and
unlimited draw-one stock have the same foundation-only winning deals. This
equivalence does not automatically hold for draw three or a fixed number of
recycles.

The probability \(q\) counts this family exactly. It is a lower bound for the
full game under these unlimited draw-one rules, because the full game permits
every foundation-only solution. Allowing foundation rollback does not invalidate
the solution. For the repository's draw-one, three-recycle rules, Section 5
supplies a separate, weaker lower bound.

Foundation-only simulation can greedily make any available foundation move:
each such move removes a source constraint, exposes at least as many cards,
and advances a foundation. It cannot obstruct another foundation-only move,
so a fixed point short of completion proves that this restricted game loses.

The losing-family bound in Section 6 assumes alternating-color tableau
building, ascending same-suit foundations, and King-only empty spaces. It
continues to hold with unrestricted reserve access, unlimited recycles, movable
partial built groups, and foundation rollback.

## 2. Counting compatible source and destination chains

Let \(a=(a_1,\ldots,a_r)\) and \(b=(b_1,\ldots,b_s)\) be nonnegative pile
heights with the same total \(n\). Fix \(n\) distinct labeled cards in the
source piles, with their within-pile order fixed. A transfer removes the top
card of one source pile and appends it to one destination pile. Define
\(B(a,b)\) to be the number of distinct completed destination configurations
obtainable by such transfers, with destination heights \(b\).

Source cards are read in removal order and destination cards in arrival order.
For a proposed final assignment, form a directed graph on the cards, adding
edges between consecutive cards of each source removal chain and each
destination arrival chain. The assignment is obtainable if and only if this
graph is acyclic. Necessity follows because a transfer sequence respects every
edge. Conversely, any topological ordering is a legal transfer sequence.

Several topological orderings can give the same assignment. Counting them as
different games would overcount. Our recurrence counts assignments directly.

### Theorem 1: first-transfer inclusion-exclusion

Discard empty piles. For nonempty states,

\[
B(a,b)=
\sum_{k=1}^{\min(r,s)}(-1)^{k+1}k!
\sum_{\substack{I\subseteq[r],\ J\subseteq[s]\\|I|=|J|=k}}
B(a-\mathbf 1_I,\ b-\mathbf 1_J).
\tag{1}
\]

The empty-to-empty value is 1; states of unequal total size have value 0.

**Proof.** Within the set of obtainable assignments, let \(A_{ij}\) mean that
the top card of source \(i\) occupies the first-arrival slot of destination
\(j\). Every obtainable assignment belongs to at least one \(A_{ij}\): take
the first card of any legal transfer sequence.

Two selected pairs sharing a source or destination cannot both occur. Any
nonempty compatible selection is therefore a matching: it selects \(k\)
distinct sources, \(k\) distinct destinations, and a bijection between them.
The selected cards have no incoming precedence edges. Deleting them gives
exactly an obtainable assignment for
\((a-\mathbf 1_I,b-\mathbf 1_J)\). Conversely, prepend these selected cards
to the reduced assignment; they are initially available and introduce no
cycle. This is a bijection for every selected matching. Apply
inclusion-exclusion to the union of the \(A_{ij}\). There are \(k!\)
matchings for fixed \(I,J\), giving (1). \(\square\)

Useful terminal values are

\[
B((1^n),b)=n!,\qquad
B((n),b)=\frac{n!}{\prod_j b_j!}.
\]

In the first case all source cards are immediately available; every permutation
of labels among destination slots works. In the second case the single source
chain is fixed, so one chooses which cards go to each destination, preserving
their source order there.

### Relation to established trace counting

Record each transfer as a letter \((i,j)\). Two transfers can commute when
their source and destination coordinates both differ. Such swaps preserve the
final assignment. Conversely, the topological orderings of one assignment are
connected by adjacent swaps of incomparable cards, which share neither chain.
Thus a reachable assignment corresponds to one trace under these commutations.

The Cartier-Foata trace identity, as used in
[Bevan (2014), Section 2 and Lemma 7](https://oro.open.ac.uk/41466/1/GeometricGRFinal.pdf),
therefore gives the equivalent weighted generating function

\[
B(a,b)=[x^a y^b]\left(
\sum_{k\ge0}(-1)^k k!e_k(x)e_k(y)
\right)^{-1}.
\tag{2}
\]

Here \(e_k\) is an elementary symmetric polynomial. An independent set of
\(k\) letters is a nonattacking rook placement: choose \(k\) rows,
\(k\) columns, and a bijection. Equation (1) is also obtained by coefficient
extraction from (2), but its direct proof does not require the generating
function as a premise. Neither trace inversion nor the rook-matching factor
is claimed as a new identity.

## 3. Eliminating the singleton source piles

For foundation-only solitaire, each tableau pile is a source chain. Every
reserve position is a separate singleton chain. The four foundation chains
have height 13. Consequently the desired count is

\[
B((1^{25},2,3,4,5,6,7),(13,13,13,13)),
\]

the standard-deck quantity formulated by de Ruiter. The 25 singleton chains
come from the one-card tableau pile and 24 labeled stock positions. Keeping
those stock positions labeled preserves the count over all \(52!\) deals.

Give each source position its own abstract card label. Assigning those labels
to the 52 destination slots, labeled by actual suit and rank, is a bijection
with ordered initial deals: the card naming a destination slot was dealt to
the source position whose label occupies that slot. The source labels do not
have suits fixed in advance. Thus counting compatible final assignments
counts initial deals once each.

Let \(a'=(2,3,4,5,6,7)\), whose total is 27. If \(q_j\) nonsingleton-source
cards go to foundation \(j\), choose their slots in \(\binom{13}{q_j}\)
ways. Their relative destination configuration is counted by \(B(a',q)\).
Assign the 25 singleton labels to the remaining slots in \(25!\) ways.

Removing singleton-source cards from an obtainable configuration preserves
acyclicity. Reinserting them into chosen destination slots cannot introduce a
cycle: a singleton has no source precedence edges, and its destination edges
only subdivide a destination chain. This establishes the bijection behind

\[
N=25!\sum_{\substack{q_1+q_2+q_3+q_4=27\\0\le q_j\le13}}
\left(\prod_{j=1}^{4}\binom{13}{q_j}\right)B(a',q).
\tag{3}
\]

The implementation sums nondecreasing destination shapes. If a value occurs
\(m_v\) times in the four-tuple, its labeled-destination multiplicity is
\(4!/\prod_v m_v!\). This factor is necessary even though equivalent height
shapes share a memo entry.

Pile permutations give bijections, so both arguments of \(B\) may be sorted
and zero heights removed for caching. Equation (1) is symmetric in its two
arguments, allowing a further cache normalization. When several chosen subsets
produce the same reduced shape, their multiplicities are added; equal-height
piles remain labeled in the count.

The same argument applies to \(s\) suits of \(n\) ranks and any fixed tableau.
If \(a'\) lists its nonsingleton piles, \(H=\sum_i a'_i\), and \(u\)
counts the stock positions together with one-card tableau piles, then

\[
N=u!\sum_{\substack{q_1+\cdots+q_s=H\\0\le q_j\le n}}
\left(\prod_{j=1}^{s}\binom n{q_j}\right)B(a',q).
\]

Appendix A evaluates this parameterized consequence for the project's
reduced-deck family.

## 4. Exact standard-deck evaluation

[foundation_counting.py](../brute_force/foundation_counting.py) implements
(1) and (3) using Python integers. No floating-point calculation enters the
count. Fractions are reduced by their integer greatest common divisor;
decimal values are for display.

The result is

\[
\begin{aligned}
N&=794676606645357285368646657171926845962199167361584463872000000,\\
q=\frac{N}{52!}
 &=\frac{709961063716360322914679311}
         {72059707512365831404134912000000}.
\end{aligned}
\]

This is approximately **0.0009852400019727075%** of ordered deals. The
[recorded study](../brute_force/results/deal-family-study.json) used 102
destination shapes and 60,542 memoized braid states. Its execution time is
4.457 seconds in the final recorded study. Such timings describe the particular
implementation and machine, rather than an asymptotic complexity claim.

The computation evaluates this restricted family without scanning its
individual deals. It does not imply that the remaining deals are unwinnable:
most full-game wins require tableau transfers and lie outside the family.

## 5. Transfer to a finite number of draw-one stock passes

### Theorem 2: a constructive one-pass lower bound

Let \(p_1\) be the full game's winnability probability with draw one and any
nonnegative number of permitted recycles. Then

\[
p_1\ge q\frac{C_{24}}{24!}
=\frac{709961063716360322914679311}
       {34660971087010492979175136878919680000000000}
\approx2.0483011336702697\times10^{-17},
\tag{4}
\]

where \(C_m=\binom{2m}{m}/(m+1)\) is a Catalan number.

**Proof.** Fix an ordered tableau and its unordered set of 24 remaining cards.
If this reserve game is successful, choose one winning foundation-only
sequence by a deterministic rule independent of stock positions or stock
order. It prescribes one order for those 24 cards. Exactly \(C_{24}\) input
permutations can emit that prescribed order through one LIFO waste stack,
allowing draws and legal pops.
This is the classical stack-permutation/Dyck-path count; see the introductory
discussion in
[Albert and Bousquet-Mélou (2013/2015)](https://arxiv.org/abs/1312.4487).

For each such input order, replay the selected solution, drawing and popping
stock cards as prescribed. Extra cards waiting in the waste do not obstruct
the intervening tableau-to-foundation moves. Thus every successful reserve
tableau has at least \(C_{24}\) winning stock orders among its \(24!\) orders.
Reserve-family membership is independent of stock order, and every tableau
has the same number of stock orders, so averaging gives (4). \(\square\)

Here \(C_{24}=1,289,904,147,324\). Other reserve solutions may admit additional
stock orders, so (4) is a lower bound, not the exact one-pass foundation-only
probability. It applies to the repository's three-recycle game because its
constructed solutions use no recycle at all.

The earlier deterministic constructive bound in
[math.md](../math.md) was
\(1/77811258016843059832113070080000000\), approximately
\(1.2851610749996352\times10^{-35}\). Equation (4) improves that particular
bound by a factor of approximately \(1.59\times10^{18}\). Both remain far
below useful sampled lower confidence bounds. This is an improvement in a
deterministic combinatorial certificate, not an improvement in statistical
precision near the actual winnability rate.

## 6. An exact Bonferroni bound from known deadlock families

The following events are special cases of the single-card and collective
locks studied in de Ruiter's Chapter 3. Their use here is not a claim that the
deadlock motifs are new.

For each of the 44 cards of ranks Two through Queen, define a single-card
event: both opposite-color cards one rank higher, and at least one lower card
of the target's own suit, lie beneath it in its original tableau pile.

For each of the 22 same-color, equal-rank pairs in those ranks, define a twin
event. The targets must lie in different tableau piles and each must have at
least one card originally beneath it. Their combined buried regions must
contain both opposite-color cards one rank higher, and at least one lower card
of each target suit. These are deliberately restricted collective locks.

**Lock proof.** Suppose a target is the first target in its event to leave its
original pile. Every card originally beneath either target remains
inaccessible. The departing target cannot move to foundation because a lower
same-suit card is inaccessible. Both possible tableau supports are
inaccessible, and the target is not a King. A built-group move cannot help:
an original card beneath the target is still face down, so the target cannot
depart as its follower. This contradicts the supposed first departure.
Consequently every satisfied event certifies a loss, even with rollback and
unrestricted stock access.

Let \(M\) be the number of satisfied events among these 66 events. The
pointwise inequality

\[
\mathbf 1_{\{M>0\}}\ge M-\binom M2
\]

gives the second-order Bonferroni bound. The code counts card-labeled
assignments to labeled positions for every single event and all 2,145 pairs.
For \(m\) observed positions, each injection has probability
\(1/(52)_m\), where \((52)_m=52!/(52-m)!\).

For intersections, target positions are grouped by membership in the two
buried regions. Required support cards are placed in permitted regions;
inclusion-exclusion enforces the presence of a lower card for each target
suit. Fixed target cards that are themselves required supports are handled
explicitly. Geometry classes and repeated constraints share cached counts.
The resulting sums, evaluated with integer arithmetic and exact fractions, are

\[
\begin{aligned}
S_1=\mathbb E[M]
 &=\frac{29211535168}{1547845551525},\\
S_2=\mathbb E\!\left[\binom M2\right]
 &=\frac{17249893385606285418011}{8125203572295206493096000}.
\end{aligned}
\]

Therefore

\[
\Pr(\text{loss})\ge S_1-S_2
=\frac{6396327108137414005139723}{381884567897874705175512000}
\approx0.016749373098124114,
\tag{5}
\]

and

\[
\Pr(\text{win})\le
\frac{375488240789737291170372277}{381884567897874705175512000}
\approx0.9832506269018759.
\]

This is a rigorous bound on the full game, not an exact count of the union of
the 66 events. It improves the repository's earlier single-card Bonferroni
upper bound of approximately 98.8189535% to **98.3250627%**. Other exact counts
and stronger sampled or relaxed-model results already exist in the literature;
this comparison is specifically with the repository's earlier bound.

### 6.1. Adding the known shared-support resource lock

We additionally count a restricted version of the same-pile resource conflict
in [Bjarnason, Tadepalli, and Fern (2007), Section 4.1, Figure 8(b)](https://web.engr.oregonstate.edu/~tadepall/papers/solitaire.pdf).
There is one event for each of the 22 same-color, equal-rank pairs from Two
through Queen. Both twins must lie in the same original tableau pile. Beneath
the lower twin, require a lower card of each twin's suit and exactly one of
their two shared tableau supports. The other support must lie outside the
upper twin's buried prefix.

**Resource-lock proof.** The upper twin must leave first. It cannot reach its
foundation because a lower same-suit card remains below the lower twin. Its
only possible tableau destination is the external shared support; it covers
that support when it moves. It cannot leave that support before the lower
twin departs: its foundation prerequisite and other support remain buried.
Moving a larger built group carries the upper twin along and leaves it
covering the same support. The lower twin therefore has no available support
and still lacks a foundation prerequisite. It can never depart. Foundation
rollback does not free a support that remains covered by the upper twin.

This restriction excludes the single-card events for those two targets and
the different-column twin event for that same pair. It does not exclude
unrelated old locks elsewhere in the deal. Their global intersections must
still be subtracted.

[resource_blockers.py](../brute_force/resource_blockers.py) counts the 22 new
event marginals, their 1,452 intersections with old events, and their 231
mutual pairs. Let \(T_1\), \(T_{\mathrm{old}}\), and \(T_2\) denote these
three sums. The exact values are

\[
\begin{aligned}
T_1&=\frac{1529396}{877961175},\\
T_{\mathrm{old}}&=\frac{3393356512690063}{154784400367944847500},\\
T_2&=\frac{25818289531}{39005707898430000}.
\end{aligned}
\]

Applying the same second-order inequality to all 88 events gives

\[
\begin{aligned}
\Pr(\text{loss})
&\ge (S_1-S_2)+T_1-T_{\mathrm{old}}-T_2\\
&=\frac{2350979924255652855817237}{127294855965958235058504000}\\
&\approx0.018468773984742656.
\end{aligned}
\tag{6}
\]

Equivalently,

\[
\Pr(\text{win})\le
\frac{124943876041702582202686763}{127294855965958235058504000}
\approx0.9815312260152573.
\]

Thus the strongest deterministic full-game upper bound established in this
note is **98.1531226%**. The added resource events improve the loss bound by
approximately 0.1719401 percentage points. They are established motifs; the
calculation supplies their exact marginal and overlap corrections for this
restricted event family. The result and source hashes are recorded separately
in [standard-resource-blocker-bound.json](../brute_force/results/standard-resource-blocker-bound.json).

## 7. Verification and reproducibility

The proof and exact arithmetic establish the proposed counts. Independent
implementations test the correspondence between those proofs and the code:

- The Python tests check all 120 unordered source/destination partition pairs
  through six cards, enumerate proposed final assignments, and check their
  precedence graphs directly for cycles. Symmetry supplies the reversed pairs.
- Separate exhaustive Python foundation-only simulations check several small
  deck configurations without the braid recurrence. Published braid values,
  including \(2,16,128,1156,10952,107584\) for two equal source and destination
  piles, provide additional arithmetic checks.
- An independent C++ foundation-only simulator classifies all 40,320 deals of
  an eight-card, four-suit game and all 362,880 deals of a nine-card, three-suit
  game. Its 28,800 and 193,536 wins respectively equal the recurrence's counts.
- The same C++ simulator tests 100 million standard deals using
  rejection-sampled Fisher-Yates shuffles with SplitMix64-derived worker seeds.
  It finds 950 foundation-only wins; the exact count predicts a mean of
  985.2400, a difference of approximately 1.12 binomial standard deviations.
  This is a consistency check, and does not prove the exact count or supply
  its digits.
- Deadlock tests compare individual event counts with separate closed forms,
  reproduce the earlier single-card bound, compare a joint single-card count
  with the earlier position-by-position code, and enumerate restricted
  intersection cases with known answers. A small cross-column witness is also
  checked against the exact game solver.
- Resource-lock tests check an independent marginal formula and direct
  specific-card counts for resource/resource, resource/single, and
  resource/twin intersections. They also verify the claimed same-target
  exclusions and a 16-card losing witness with the exact state-graph solver.

The final full study took 79.035 seconds: 4.457 seconds for the foundation
count, 23.723 seconds for all 88 deadlock events and their pair intersections,
17.442 seconds for the 100-million-deal standard simulation, and 26.505 seconds
for a second complete exact count using the positive native reference. Build
overhead and small audits account for the rest. The
[JSON record](../brute_force/results/deal-family-study.json) contains exact
integer strings, platform and compiler details, source hashes, build command,
sample seed, and the worktree's Git HEAD. Source hashes identify the actual
files used even when those files were not yet committed at that HEAD.

Run from `original/` with Python 3.10 or newer and GCC or Clang supporting
C++17 and `unsigned __int128`:

```sh
python3 -m unittest brute_force.test_foundation_counting brute_force.test_blocker_counting brute_force.test_foundation_reference
python3 -m brute_force.foundation_counting
python3 -m brute_force.blocker_counting --output brute_force/results/standard-twin-blocker-bound.json
python3 -m unittest brute_force.test_resource_blockers
python3 -m brute_force.resource_blockers --output brute_force/results/standard-resource-blocker-bound.json
python3 -m brute_force.deal_family_study --audit-games 100000000 --seed 2026112007 --threads 8 --output brute_force/results/deal-family-study.json
```

The unit tests need no C++ compiler. The study script compiles its independent
simulator and positive counter in a temporary directory. Decimal rounding and machine-dependent
timings may differ; the exact integer and rational results must agree.

### Additional positive-recursion reference

[foundation_reference.py](../brute_force/foundation_reference.py) implements
a separate positive matching/exclusion recursion following de Ruiter's
forbidden-pair method. It branches on an available source-card/destination-slot
pair, then excludes that pair from later branches until one endpoint changes.
This gives a second way to avoid counting equivalent transfer schedules.
Its small-case comparisons provide additional validation. The reference is
resource-guarded; no unfinished or interrupted large-state run is an
independent confirmation of the standard-deck result.

Both destination-normalization modes agree with the main recurrence on all
210 ordered source/destination partition pairs through six cards (420
comparisons in total), as well as six published equal-pile terms per mode.
The independent positive
reference also reproduces three 27-card coefficients for source
\((2,3,4,5,6,7)\):

| Destination heights | Exact coefficient |
|:--|--:|
| \((1,13,13)\) | 449900860933474030080 |
| \((2,12,13)\) | 1059218031165953218560 |
| \((6,7,7,7)\) | 136315721432957827461120 |

These earlier Python checks test substantial coefficients used by (3),
including its most balanced shape. The guarded Python reference runs and
their source hashes are preserved in
[foundation-reference-audit.json](../brute_force/results/foundation-reference-audit.json).

The C++ port,
[foundation_reference_native.cpp](../brute_force/foundation_reference_native.cpp),
then independently evaluates **all 102 destination coefficients** using this
positive forbidden-matching recursion, without the alternating-sign recurrence
(1). Every coefficient agrees. Its exact weighted sum is

\[
\frac{N}{25!}=51232405752059744520224075893207339008.
\]

Multiplication by \(25!\) reproduces the complete standard-deck count \(N\).
The native counter uses checked unsigned 128-bit arithmetic for the 27-card
coefficients and their weighted sum; the final factorial multiplication is
checked separately with Python integers. Its standalone audit completed in
42.037 seconds with 8,299,617 memo states and approximately 665.5 MiB peak
resident memory. Source and binary hashes, build details, every coefficient,
and successful resource-guard tests are preserved in
[foundation-reference-native-audit.json](../brute_force/results/foundation-reference-native-audit.json).

```sh
python3 -m brute_force.foundation_reference --verify-small
```

### Exploratory accessibility classifier

[deadlock_closure.py](../brute_force/deadlock_closure.py) also implements a
sound, incomplete accessibility relaxation. It allows supports and empty
spaces to persist once reachable, while tracking whether stock cards can
actually enter the tableau. A failed relaxed game certifies loss. Such
reachability methods have substantial prior work; the implementation is not
presented as a new deadlock principle.

It certified 41,258 losses in one million standard random deals, compared with
11,822 for the earlier single-pile predicate. These are empirical classifier
coverage rates, not exact family weights. The first 10,000 deals were a
development pilot; the remaining 990,000 yielded 40,850 losses. Small-deck
saved exact labels and independent certificates were used for validation.
The separate
[closure study record](../brute_force/results/deadlock-closure-study.json)
preserves those qualifications and reproduction commands.

## 8. Relation to published winnability estimates and contribution limits

[Blake and Gent (2026), Sections 5 and 8](https://arxiv.org/html/1906.12314v6)
sample initial deals and use exact search, state caching, symmetry,
dominances, and streamliners within each deal. Their headline thoughtful
Klondike estimate, 81.945% ± 0.084 percentage points, concerns draw three with
unlimited redeals and foundation rollback. They do not enumerate a complete
partition of all \(52!\) initial deals.

[Dang et al. (CP 2025), Section 5](https://drops.dagstuhl.de/storage/00lipics/lipics-vol340-cp2025/html/LIPIcs.CP.2025.9/LIPIcs.CP.2025.9.html)
build on earlier Solvitaire results, resolve previously unknown deals, and tighten the
matched draw-three estimate to **81.942% ± 0.080 percentage points** using the
same interval calculation. Blake and Gent's headline value is therefore a
historical comparison, not a claim to the narrowest published interval.

Our count concerns an exact restricted win family under unrestricted reserve
access. The finite-pass consequence is a small deterministic lower bound for
draw one; the deadlock result is a stock-independent deterministic upper
bound. Neither constitutes a tighter matched-rule statistical estimate than
Blake and Gent's result. An empirical classifier coverage rate also cannot be
subtracted from a win rate unless the remaining categories and uncertainty are
handled correctly.

De Ruiter already posed the standard-deck foundation-only braid evaluation and
studied the relevant losing motifs. Cartier-Foata inversion and the Catalan
stack count are established mathematics. A
[prior-work audit](deal-family-prior-work.md) found no later published numerical
evaluation matching the full standard-deck value above, including searches of
the exact numerator and related braid sequences. Search absence does not prove
priority. The defensible claim is that this repository now provides the
explicit exact evaluation, a proof of its counting method, a complete second
evaluation using an independent positive recurrence, checked small cases, and
reproducible source and provenance. A publication
claim of novelty requires continued literature review and external scrutiny.

## Appendix A. Exact counts across reduced decks

The four-suit family uses \(n\) ranks per suit and the project's default
triangular tableau: \(t\) is the smallest integer with
\(t(t+1)/2\ge2n\). Every stock card is freely selectable. The percentages
below give the foundation-only family, not full-game solvability.

| Ranks per suit | Tableau piles | Stock cards | Foundation-only deals |
|---:|---:|---:|---:|
| 1 | 2 | 1 | 100% |
| 2 | 3 | 2 | 71.428571% |
| 3 | 3 | 6 | 65.151515% |
| 4 | 4 | 6 | 24.869020% |
| 5 | 4 | 10 | 23.530097% |
| 6 | 5 | 9 | 3.325280% |
| 7 | 5 | 13 | 3.186606% |
| 8 | 6 | 11 | 0.12537244% |
| 9 | 6 | 15 | 0.12096339% |
| 10 | 6 | 19 | 0.11763493% |
| 11 | 7 | 16 | 0.001032764% |
| 12 | 7 | 20 | 0.001006529% |
| 13 | 7 | 24 | 0.000985240% |

These are rounded displays of exact fractions. For example, the two-rank
family has probability \(5/7\), and the three-rank family has probability
\(43/66\). The changes in tableau size introduce a different source-chain
geometry, so the table is not a fixed-layout scaling experiment.

[foundation_sweep.py](../brute_force/foundation_sweep.py) computes all 13
cases in one shared cache. The recorded run took 2.578 seconds and used
60,542 braid states. The
[sweep record](../brute_force/results/foundation-family-sweep.json) contains
the full integer counts, reduced fractions, source hashes, and deck layouts.
No novelty claim is made for individual reduced-deck values.

```sh
python3 -m brute_force.foundation_sweep
```
