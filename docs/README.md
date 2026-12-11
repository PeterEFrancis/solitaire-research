# GitHub Pages

The published front page is generated from [`original/strategy-guide.md`](../original/strategy-guide.md).
The canonical guide combines numerical results from frozen study records with
the editorial Markdown in [`original/guide-sections/`](../original/guide-sections/).
Edit those explanatory sections or the report generator, then regenerate both
files from the repository root:

```sh
python3 scripts/update_strategy_guide.py
python3 scripts/build_pages.py
python3 scripts/update_strategy_guide.py --check
python3 scripts/build_pages.py --check
```

Do not edit the generated study text or `docs/index.md` separately. Editorial
links are relative to the assembled `original/strategy-guide.md`. The front page
shows one selected single-attempt computer player per variant, with the Vegas
player selected for earnings; compact playable scorecards have their own section.
Older results remain in the research data and Git history.

The four non-Vegas foundation-return variants are an additive study. The report
generator auto-detects `rollback-study.protocol.json` and requires all training,
selection, confirmation, enlarged primary/replication, and milestone evidence to
be complete before including them. It also accepts `--rollback-prefix` and
`--rollback-large-report` for an explicitly selected extension. New progress
graphs use recorded maximum foundation counts, because terminal counts can fall
after returns, and keep separate image names. The original five-rule evidence
and Vegas payout data are retained.

The page-building script preserves the guide's content, gives section headings stable IDs,
and resolves repository-relative evidence links to GitHub. It validates local
link targets and requires no third-party Python packages. `docs/index.md` is
generated.

GitHub Pages uses the `main` branch, `/docs` folder, and its native Jekyll build.
The repository URL and project-site base path are in `_config.yml`. The page
layout, stylesheet, and optional navigation/table enhancement script are local
assets with no external font, analytics, or JavaScript dependencies. Content and
anchor navigation remain available without JavaScript.
