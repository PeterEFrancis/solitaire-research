"""Present the nine frozen rule variants in one common study format.

The caller reconstructs each collection separately before supplying its records.
This module changes presentation only; it never pools or refits the two cohorts.
"""
import re

ORDER = ('draw1_limited', 'draw1_limited_rollback', 'draw1_unlimited', 'draw1_unlimited_rollback',
         'draw3_limited', 'draw3_limited_rollback', 'draw3_unlimited', 'draw3_unlimited_rollback', 'vegas')


def aliases(*names):
    return '\n'.join(f'<a id="{name}"></a>' for name in names) + '\n\n'


def section(report, anchor):
    chunks = re.split(r'(?=^## )', report, flags=re.MULTILINE)
    matches = [chunk.strip() for chunk in chunks if '{#' + anchor + '}' in chunk.split('\n', 1)[0]]
    if len(matches) != 1:
        raise ValueError('Missing shared report section: ' + anchor)
    return matches[0]


def games_from_records(old, returns, old_large, return_large, g):
    g.require(set(old_large['primary']['variants']) == set(g.PROFILES), 'Incomplete return-disabled cohort')
    g.require(set(return_large['primary']['variants']) == set(g.ROLLBACK_PROFILES), 'Incomplete return-enabled cohort')
    games = []
    for profile in ORDER:
        on = profile.endswith('_rollback')
        records, large = (returns, return_large) if on else (old, old_large)
        spec = (g.ROLLBACK_PROFILES if on else g.PROFILES)[profile]
        label = (g.PROFILES[profile.removesuffix('_rollback')][0] if on else spec[0]) + (' / returns on' if on else ' / returns off')
        primary, replication = (large[split]['variants'][profile] for split in ('primary', 'replication'))
        for row in (primary, primary['scorecard'], replication, replication['scorecard']):
            g.require(row['config'].get('allow_foundation_to_tableau', False) is on, 'Incorrect foundation-return rule')
            g.require(row['config']['draw_count'] == spec[1] and row['config']['max_recycles'] == spec[2], 'Incorrect draw/pass rules')
            g.close(row['win_probability'], row['wins'] / row['sample_size'], 'unified win rate')
        games.append(dict(profile=profile, label=label, on=on, spec=spec, primary=primary, replication=replication,
                          selected=records['selected-policies']['variants'][profile],
                          evaluations=records['confirmation']['variants'][profile]['evaluations'],
                          training=records['training']['variants'][profile]))
    g.require(all(game['primary']['sample_size'] == game['primary']['scorecard']['sample_size'] == 2500000
                  and game['replication']['sample_size'] == game['replication']['scorecard']['sample_size'] == 500000 for game in games),
              'Unified tables require the complete primary and replication samples')
    return games


def rules_and_results(games, g):
    rules, overview, results, scorecards, cutoffs, usage = [], [], [], [], [], []
    for game in games:
        label, p, r = game['label'], game['primary'], game['replication']
        config = p['config']
        passes = 'Unlimited' if config['max_recycles'] is None else config['max_recycles'] + 1
        permission = 'Allowed' if game['on'] else 'Not allowed'
        rules.append((label, config['draw_count'], passes, 'Allowed' if config['allow_tableau_stack_splitting'] else 'Whole visible run', permission))
        overview.append((label, config['draw_count'], passes, permission, g.pct(p['win_probability'], 2), g.pct(p['scorecard']['win_probability'], 2)))
        objective = 'Earnings / foundation cards' if game['profile'] == 'vegas' else 'Complete wins'
        headline = game['selected']['policies']['profit' if game['profile'] == 'vegas' else 'full']
        results.append((label, objective, f"{p['wins']:,}", g.pct(p['win_probability']), g.ci(p['win_wilson_95_ci'], percent=True),
                        g.pct(r['win_probability']), g.active(headline)))
        scorecards.append((label, f"{p['scorecard']['wins']:,}", g.pct(p['scorecard']['win_probability']),
                           g.ci(p['scorecard']['win_wilson_95_ci'], percent=True), g.pct(r['scorecard']['win_probability'])))
        cutoffs.append((label, f"{p['cutoffs']:,}", f"{p['scorecard']['cutoffs']:,}", f"{p['sample_size']:,}"))
        usage.append((label, g.pct(p['foundation_return_attempts'] / p['sample_size']) if game['on'] else 'Not allowed',
                      f"{p['foundation_return_moves'] / p['sample_size']:.4f}" if game['on'] else 'Not allowed',
                      g.pct(p['peak_exceeds_final_attempts'] / p['sample_size']) if game['on'] else '0.0000%'))
    opening = (
        'This guide studies **nine Klondike games**, with the same reporting format for every rule set. '
        'Draw count, stock-pass limits, tableau-transfer rules, and permission to return foundation cards define the game. '
        'Corresponding return-disabled and return-enabled rules appear next to one another throughout, with Vegas last.\n\n'
        'Start with [all nine games at a glance](#all-nine-games), read [how the player works](#how-the-player-works), inspect the [headline results](#what-the-independent-test-found) '
        'or [playable scorecards](#a-scorecard-for-each-rule), and use the [feature reference](#feature-catalog) for definitions.\n\n'
        + aliases('foundation-returns', 'the-original-five-games', 'the-five-games')
        + '## All nine games at a glance {#all-nine-games}\n\n'
        + g.table(('Game', 'Cards per draw', 'Maximum stock passes', 'Foundation → tableau', 'Headline primary win rate', 'Eight-feature primary win rate'), overview)
        + '\n\nEach percentage uses **2,500,000 primary deals** for that game’s frozen player and **one attempt per deal**. '
        'These are policy win rates, not exact winnability or measured human performance. The headline uses full information; '
        'the eight-feature scorecard uses visible information. The Vegas headline was selected for payout rather than wins.\n\n'
        '### Rules shared and varied\n\n'
        + g.table(('Game', 'Cards per draw', 'Maximum stock passes', 'Splitting face-up runs', 'Foundation → tableau'), rules)
        + '\n\nAll games use 52 cards and seven tableau columns. The **tableau** builds downward in alternating colours, with Kings in empty columns. '
        'The **stock** supplies the draw; only the top of the **waste** can be played. The four **foundations** build upward by suit from Ace to King. '
        'Four passes means the initial stock pass plus three recycles. Draw three turns up at most three remaining cards; the other cards in the packet become playable only when exposed. '
        'Splitting means moving the end of a face-up run. Vegas moves the whole visible run between columns, while an individual top card can still move to a foundation.\n\n'
        'Where foundation returns are allowed, only the top card of a nonempty foundation may move back. It must build on an exposed opposite-colour card one rank higher, '
        'or be a King placed into an empty column. Its foundation height decreases by one. A foundation cannot supply an entire run or place a card in the stock or waste. '
        'This move is also called *worrying back* or *rollback*. It is a rule permission, not a requirement to return a card.\n\n'
        '**Unlimited stock passes do not mean unlimited computation.** Each greedy trajectory has a 1,000-move cap and repeated-position avoidance. '
        'Allowing another legal move cannot reduce optimal winnability, but it can worsen a greedy player’s choices. These separately selected policies do not isolate a causal rule effect.'
    )
    primary = (aliases('foundation-return-results') + '## Results on held-out deals {#what-the-independent-test-found}\n\n'
        'Each row reports one frozen, selected single-attempt player on **2,500,000 primary deals**. “Selected” means chosen on validation deals among the candidates searched, '
        'not proven optimal. The **separate check** is the win rate on **500,000 replication deals**; the samples are not pooled.\n\n'
        + g.table(('Game', 'Selection objective', 'Complete wins', 'Primary win rate', '95% interval', 'Separate check', 'Nonzero weights'), results)
        + '\n\nThe 95% Wilson intervals describe marginal sampling uncertainty under the seeded-shuffle IID-uniform Monte Carlo interpretation. '
        'They are not simultaneous intervals and do not cover uncertainty in implementation, model design, or policy selection. Failed attempts remain unclassified for solvability. '
        'The two rule cohorts use distinct seed sets and protocols, described in [methods](#search-confirmation-and-computation-limits); adjacent rows do not imply paired cross-cohort deals. '
        'Changing a rule also changes its selected weights. These are computer-policy results, not established human win rates. '
        'The [published winnability estimates](#published-results) and [earlier-research comparison](#earlier-research) require matching rules and methods.\n\n'
        + '### Computer-executed eight-feature scorecards\n\n'
        'Each compact scorecard uses the same primary and replication indexed deals as its game’s headline player. Exact bookkeeping, cycle avoidance, and tie-breaking are part of the experiment. '
        'The Vegas compact scorecard was selected for complete wins; its payout has not been separately optimized.\n\n'
        + g.table(('Game', 'Complete wins', 'Eight-feature primary win rate', '95% interval', 'Separate check'), scorecards)
    )
    limits = ('### Runs stopped by the move limit\n\n'
        'All nine games use a **1,000-move cap**. The following counts are unsuccessful primary attempts stopped by that cap. '
        'Zero means no trajectory was cut short by the move budget; it is not a count of wins, losses, or unsolvable deals. '
        'An attempt can also end when pruning and repeated-position avoidance leave no eligible move. Raising the cap does not extend a trajectory that has already ended that way.\n\n'
        + g.table(('Game', 'Headline cutoffs', 'Eight-feature cutoffs', 'Primary deals'), cutoffs)
        + '\n\n### How the headline players use foundation returns\n\n'
        'The counts below record actual selected return moves, including unsuccessful attempts. Mean returns includes zero-return attempts and can exceed one. '
        'Ending below an earlier maximum explains why return-enabled progress uses recorded peaks rather than final occupancy.\n\n'
        + g.table(('Game', 'Attempts using ≥1 return', 'Mean returns per attempt', 'Ending below maximum foundation count'), usage)
    )
    return opening, primary, limits


def scorecards_section(games, g):
    coefficients, routine, transfer = [], [], []
    for game in games:
        w=game['selected']['policies']['simple_eight']; label=game['label']
        s,r,b,d,ww,h,c,p=(w[name] for name in g.SIMPLE.values())
        coefficients.append((label, *(g.coefficient(w[name]) for name in g.SIMPLE.values())))
        routine.append((label, g.coefficient(d), 'Unavailable' if game['spec'][2] == 0 else g.coefficient(d+c),
                        g.coefficient(b+ww), g.coefficient(s), g.coefficient(b) if game['on'] else 'Unavailable'))
        transfer.append((label, g.move_expression(r,b+p,h), g.move_expression(length=b+p),
                         g.move_expression(length=b), g.move_expression(r,depth=h)))
    definitions = (
        ('[S: Foundation support](#feature-safe-foundation)', '1 only for a promotion to a foundation passing the support test; 0 for returns and other moves.'),
        ('[R: Reveal](#feature-reveal-hidden)', '1 if the move uncovers a face-down tableau card.'),
        ('[B: Tableau cards](#feature-tableau-build)', 'Cards placed onto the tableau: 1 from waste or an allowed foundation return, or L in a tableau transfer.'),
        ('[D: Stock action](#feature-stock-action)', '1 for drawing or recycling; a draw-three action still counts as 1.'),
        ('[W: Waste play](#feature-waste-to-tableau)', '1 when the waste top moves onto the tableau.'),
        ('[H: Reveal depth](#feature-reveal-depth)', 'h hidden cards in the source before a revealing move; 0 if nothing is revealed.'),
        ('[C: Recycle](#feature-recycle)', '1 for recycling, in addition to D.'),
        ('[P: Productive transfer](#feature-productive-stack-length)', 'L for a tableau transfer revealing a card or emptying its source; otherwise 0.'),
    )
    return (aliases('foundation-return-scorecards') + '## A scorecard for each game {#a-scorecard-for-each-rule}\n\n'
        'Score every eligible legal move and choose the highest total. Each game has its own frozen **eight-feature weights**, using currently visible information '
        'without hidden identities or buried-waste memory. The features were chosen for observability and simplicity, informed by fitted weights and feature-removal experiments; they are not a proven best subset. '
        '**L** is the transferred stack’s length and **h** is its source’s face-down-card count before a reveal.\n\n'
        'The foundation-support test passes for an Ace promoted to its foundation, or a promotion whose opposite-colour foundations have both reached at least one rank below the moving card. '
        'It tests tableau support, not whether immediately removing a waste card is best under draw-three packet timing. The player does not force these moves, and failing the test does not make a promotion illegal.\n\n'
        + g.table(('Term','Meaning and feature value'), definitions) + '\n\n'
        + g.table(('Game', *g.SIMPLE), coefficients) + '\n\n'
        'The following totals are computed separately from each row’s weights. In particular, **H need not equal 1**: a reveal contributes R + H × h. '
        'A legal foundation return has B = 1 and S = R = D = W = H = C = P = 0, so the compact score is its B coefficient.\n\n'
        + g.table(('Game','Draw','Recycle','Waste → tableau','Supported promotion, no reveal','Foundation → tableau'),routine) + '\n\n'
        + g.table(('Game','Transfer revealing a card','Transfer emptying source, no reveal','Other tableau transfer','Extra score when a promotion reveals a card'),transfer)
        + '\n\nFor example, with draw one, unlimited passes and returns enabled, R = 4 and H = 1.5. Revealing a card above four hidden cards contributes **4 + 1.5 × 4 = 10**, '
        'in addition to any tableau-placement or productive-transfer terms. The player adds every applicable contribution before comparing moves. '
        'A foundation promotion failing the support test still receives any reveal bonus.\n\n'
        'The full and visible-only models retain 42 available feature slots. Their [signed foundation progress](#feature-foundation-move) feature is +1 for promotion, −1 for a return and 0 otherwise; '
        'a positive weight discourages returns without banning them. Other destination and successor features can outweigh it. This signed feature is absent from the compact eight-feature scorecard.\n\n'
        'The program excludes repeated positions and redundant whole-column relocations to empty columns. Fixed ties favour stock actions, then waste moves, then tableau-source moves left to right, then foundation returns. '
        'Within each tableau source, promotions precede transfers, which are generated longest first. Equivalent empty destinations use the first column. A return immediately followed by a promotion may revisit a position and be rejected.'
    )


def training_section(games, old, returns, g):
    model_rows, confirmations, baselines, gains, cohorts = [], [], [], [], []
    for label, records in (('Returns off, including Vegas',old),('Returns on',returns)):
        options,seeds=records['protocol']['options'],records['protocol']['seeds']
        cohorts.append((label, f"{options['train_deals']:,}", seeds['train'], f"{options['validation_deals']:,}", seeds['validation'],
                        f"{options['test_deals']:,}",seeds['test']))
    for game in games:
        label,policies,e=game['label'],game['selected']['policies'],game['evaluations']
        headline='profit' if game['profile']=='vegas' else 'full'
        model_rows.append((label, game['training']['training_evaluations'],g.active(policies[headline]),g.active(policies['visible']),g.active(policies['simple_eight']),len(game['selected']['portfolio'])))
        baselines.append((label,g.pct(e['stage8_baseline']['win_rate']),g.ci(e['stage8_baseline']['win_rate_wilson_95_ci'], percent=True),
                          g.pct(e['simple_eight_baseline']['win_rate']),g.ci(e['simple_eight_baseline']['win_rate_wilson_95_ci'], percent=True)))
        for family in ('full','visible','simple_eight','portfolio') + (('profit',) if game['profile']=='vegas' else ()):
            row=e[family]
            confirmations.append((label,family,row.get('attempts_per_deal',1),g.pct(row['win_rate']),g.ci(row['win_rate_wilson_95_ci'], percent=True)))
            key='paired_vs_selected_full' if family=='portfolio' else 'paired_vs_simple_baseline' if family=='simple_eight' else 'paired_vs_stage8'
            baseline='Selected full' if family=='portfolio' else 'Starting eight-feature' if family=='simple_eight' else 'Stage 8 vector'
            pair=row[key]
            gains.append((label,f'{family} vs {baseline}',f"{pair['net_wins']:+,}",g.signed(pair['delta_percentage_points']),
                          ' to '.join(g.signed(v) for v in pair['paired_normal_95_ci_percentage_points'])))
    return (aliases('foundation-return-training') + '## Training, confirmation, and computation limits {#search-confirmation-and-computation-limits}\n\n'
        'The nine games use the same coordinate-search workflow. Each policy family starts from rule-sensitive weights, tries individual weight changes and **24 sparse mutation proposals**, '
        'then evaluates up to four leading candidates plus the starting policy on validation deals. Each mutation changes three weights. The search is limited to candidates actually tried, '
        'not exhaustive or a proof of best weights. Unlimited-pass models fix consumed-pass-pressure coefficients to zero.\n\n'
        'The evidence comes from **two separately frozen collection cohorts**, with the seeds below. Foundation-return permission identifies the cohort; the order of presentation does not imply common deals across cohorts. '
        'Each cohort keeps training, validation, confirmation, enlarged primary, and replication samples separate. No confirmation or enlarged result selects weights or features.\n\n'
        + g.table(('Collection cohort','Training deals','Training seed','Validation deals','Validation seed','Confirmation deals','Confirmation seed'),cohorts)
        + '\n\nBoth enlarged studies use **2,500,000 primary deals and 500,000 separate replication deals per game**. Headline and compact players share indexed deals within a game and sample. '
        'The protocols retain their distinct enlarged seeds and indexed ranges; rates are not pooled across samples or cohorts. Complete wins are the objective except for the Vegas payout policy.\n\n'
        + g.table(('Game','Training candidate evaluations','Headline nonzero weights','Visible nonzero weights','Eight-feature nonzero weights','Portfolio policies'),model_rows)
        + '\n\n### Confirmation comparisons\n\n'
        'The following uses **250,000 held-out confirmation deals per game**, before the enlarged evaluation. `full` and `visible` are win-focused single-attempt policies; '
        '`simple_eight` is the compact scorecard. `portfolio` tries several frozen policies on a deal and succeeds if any wins, spending multiple attempts. '
        'Vegas also has a separately selected `profit` policy, which supplies its enlarged headline. Visible-only excludes hidden identity features; full and profit may peek.\n\n'
        + g.table(('Game','Confirmation policy','Attempts per deal','Win rate','95% interval'),confirmations)
        + '\n\n### Baselines and paired gains\n\n'
        'The **Stage 8 vector** and **starting eight-feature vector** are reapplied under each game’s own rules on its confirmation deals. These are common-game baselines, '
        'not rates transplanted from another rule or cohort.\n\n'
        + g.table(('Game','Stage 8 baseline','95% interval','Starting eight-feature baseline','95% interval'),baselines)
        + '\n\nPaired gains compare policies on the **same indexed deals within one game**. Net wins equal candidate-only wins minus baseline-only wins; dividing by the confirmation count gives the gain. '
        'Intervals use the recorded paired normal approximation, are marginal rather than simultaneous, and do not identify a causal rule effect. Portfolio gains spend multiple attempts.\n\n'
        + g.table(('Game','Paired comparison','Net wins','Gain (percentage points)','95% paired interval (points)'),gains)
        + '\n\nAll enlarged attempts use the frozen model alone, without exact-search fallback. “Held out” does not mean an external replication or an independently implemented solver audit of every policy trajectory.'
    )


def evidence_section(g):
    rows=[]
    for label,prefix,large in [('Returns off, including Vegas','variant-study','large-sample'),('Returns on','rollback-study','rollback-large-sample')]:
        rows.append((label,f'[Protocol](brute_force/results/{prefix}.protocol.json)',f'[Training](brute_force/results/{prefix}.training.json)',
                     f'[Selected policies](brute_force/results/{prefix}.selected-policies.json)',f'[Confirmation](brute_force/results/{prefix}.confirmation.json)',
                     f'[Enlarged results](brute_force/results/{large}-study.json)',f'[Enlarged protocol](brute_force/results/{large}.protocol.json)',f'[Milestones](brute_force/results/{large}-milestones.json)'))
    return (aliases('foundation-return-reproduction')+'## Evidence and reproduction\n\n'
        'The presentation is unified; the two frozen evidence cohorts remain distinct. Their records retain every policy, denominator, seed, indexed deal range, source hash, executable hash and outcome hash.\n\n'
        + g.table(('Collection cohort','Protocol','Training and validation','Frozen weights','Confirmation','Enlarged results','Enlarged protocol','Progress milestones'),rows)
        + '\n\nDescriptive logistic fits are retained for [returns off](brute_force/results/progress-logistic.json) and [returns on](brute_force/results/rollback-progress-logistic.json). '
        'They do not select policies or determine the public whole-card milestones. Empirical counts and Wilson intervals supply the displayed progress graphs.\n\n'
        'The study runners for [returns off](brute_force/variant_study.py) and [returns on](brute_force/rollback_study.py), and the enlarged collectors for '
        '[returns off](brute_force/large_sample_study.py) and [returns on](brute_force/rollback_large_sample_study.py), document the workflow. '
        'The [executed-build manifest](brute_force/results/rollback-executed-build/manifest.json) retains the exact macOS executable, generated source and build sidecar used for the return-enabled cohort, '
        'with hashes and pinned-checkpoint recovery instructions. The no-return cohort’s historical sources and required build hashes remain pinned by its protocol. '
        'Use a fresh prefix or results directory for a new experiment; preserve the published records. Rebuilding with another C++ library or platform can change shuffled deals, so exact native replay requires the recorded build.\n\n'
        'From `original/`, verify each cohort separately:\n\n'
        '```bash\npython3 -m brute_force.verify_variant_study --prefix brute_force/results/variant-study\n'
        'python3 -m brute_force.verify_variant_study --prefix brute_force/results/rollback-study\n'
        'python3 -m brute_force.large_sample_study --check\npython3 -m brute_force.rollback_large_sample_study --check\n'
        'python3 -m brute_force.large_sample_milestones --check\npython3 -m brute_force.rollback_large_sample_milestones --check\n```\n\n'
        'Build and play a selected policy from the repository root:\n\n'
        '```bash\npython3 scripts/build_native.py\ncd original\n'
        'python3 -m solitaire.play_variant draw3_unlimited --policy full --seed 7\n'
        'python3 -m solitaire.play_variant draw3_unlimited_rollback --policy full --seed 7\n```\n\n'
        'Use `--policy simple_eight` for the compact scorecard, or `vegas --policy profit` for the payout player. Python’s seeded deal is not an indexed native replay. '
        'Other game identifiers are `draw1_limited`, `draw1_limited_rollback`, `draw1_unlimited`, `draw1_unlimited_rollback`, `draw3_limited`, and `draw3_limited_rollback`.\n\n'
        'From the repository root, regenerate figures using the relevant report:\n\n'
        '```bash\npython3 scripts/plot_progress.py --report original/brute_force/results/large-sample-study.json\n'
        'python3 scripts/plot_progress.py --report original/brute_force/results/rollback-large-sample-study.json\n'
        'python3 scripts/plot_cycles.py --report original/brute_force/results/large-sample-study.json\n'
        'python3 scripts/plot_cycles.py --report original/brute_force/results/rollback-large-sample-study.json\n'
        'python3 scripts/fit_progress.py --report original/brute_force/results/large-sample-study.json --check\n'
        'python3 scripts/fit_progress.py --report original/brute_force/results/rollback-large-sample-study.json --check\n```\n\n'
        'Empirical and frozen-fit arithmetic checks use the standard library. Regenerating figures requires Matplotlib; refitting the descriptive logistic curves additionally requires SciPy. '
        'The [guide generator](../scripts/update_strategy_guide.py) derives the tables and assembles the [explanatory sections](guide-sections/players-and-training.md).'
    )


def unified_report(base, old, returns, old_large, return_large, old_milestones, return_milestones, *, g):
    from nine_game_progress import progress_section
    games=games_from_records(old,returns,old_large,return_large,g)
    opening,results,limits=rules_and_results(games,g)
    players=g.explanation('players-and-training.md',{'primary_deals':'2,500,000','replication_deals':'500,000'})
    players=players.replace('For the draw-one/draw-three variants, including their foundation-return versions,','For the eight non-Vegas games,')
    players=players.replace('All scorecards, including the foundation-return versions, use','All nine scorecards use')
    published=section(base,'published-results')
    published=published.replace('Allowed, as in our return-enabled version','Allowed').replace('Forbidden, as in our original version','Forbidden')
    benchmark_rows=[line for line in published.splitlines() if line.startswith('| Draw')]
    if len(benchmark_rows) == 4:
        published=published.replace('\n'.join(benchmark_rows), '\n'.join(benchmark_rows[i] for i in (2,0,3,1)), 1)
    rate={game['profile']:g.pct(game['primary']['win_probability'],2) for game in games}
    comparison=(f"The selected unlimited draw-one policies win **{rate['draw1_unlimited']} with returns off** and **{rate['draw1_unlimited_rollback']} with returns on**; "
                f"the unlimited draw-three policies win **{rate['draw3_unlimited']} with returns off** and **{rate['draw3_unlimited_rollback']} with returns on**, on their primary samples. "
                'All four can inspect hidden identities. Their greedy trajectories, cycle avoidance and 1,000-move cap differ from the published solvers’ solution search. '
                'Each published row must be matched to the corresponding return permission. ')
    published=re.sub(r'Our original no-return unlimited players.*?(?=Those published solvers)',comparison,published,flags=re.DOTALL)
    earlier=section(base,'earlier-research').replace('Our original five variants forbid it, while the four new foundation-return versions allow it.',
        'Our nine-game study reports both return permissions, but matching that permission alone does not align the experiments.')
    features=g.explanation('features.md').replace('In the original five games, returns are forbidden','When foundation returns are forbidden')
    turning=next(chunk.strip() for chunk in re.split(r'(?=^## )',base,flags=re.MULTILINE) if chunk.startswith('## Turning the scores into play'))
    turning=turning.replace('Unlimited draw-one allows returning later, changing waste urgency compared with a last pass, without guaranteeing progress.',
        'Unlimited stock passes let the player revisit stock cards later, changing waste urgency compared with a last pass, without guaranteeing progress.')
    pieces=[opening,players,results,scorecards_section(games,g),turning,training_section(games,old,returns,g),limits,
            progress_section(old_large,return_large,old_milestones,return_milestones,g.table),published,
            section(base,'riffle-solvability'),earlier,section(base,'vegas-earnings'),features,evidence_section(g)]
    return '\n\n'.join(pieces)
