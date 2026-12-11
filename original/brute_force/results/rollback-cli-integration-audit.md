# Frozen-player CLI integration audit

The end-user CLI audit passed for all nine game profiles and all 37 advertised profile/policy combinations. The actual completed selections were loaded from `variant-study.selected-policies.json` for the original five profiles and `rollback-study.selected-policies.json` for the four foundation-return profiles. Explicit policy-file arguments reproduced the corresponding default-source reports exactly for every profile.

The audit made 55 successful playback CLI invocations, covering 104 policy attempts, plus three help invocations and four expected argument-error checks. The profile/policy matrix used Python-shuffled seed `97120261210` and a 24-move attempt budget. Four extended full-policy traces used the same seed with the documented 1,000-move budget. Each selected JSON trace was replayed with legal-move validation, complete-position cycle checks, and conservation of all 52 cards. Frozen named and portfolio weights matched the reported weights exactly.

Standard 52-card fixture checks allowed the top foundation card to return to a legal tableau destination in precisely the four `_rollback` profiles. The original five profiles rejected the same return. Three of the four extended frozen full-policy traces exercised 73 returns in total; all their moves replayed legally. These counts describe functional coverage and have no role in estimating win rates.

Vegas retained draw one, no stock recycle, no splitting of face-up tableau runs, and no foundation returns. Its reported net dollars matched five dollars per final foundation card minus 52 dollars. The unsupported `vegas_rollback` name was rejected.

The README playback examples and the strategy-guide example ran successfully from `original/`. Text output, JSON output to a temporary file, portfolio selection, atomic output completion, and the build, playback, and training help commands worked. Both policy-file families were protected against an attempt to overwrite them with trace output. A zero move budget was rejected.

No CLI correction was required. Hashes of both selected-policy files, the current native source, all three instrumented builders, and the study driver were unchanged across the audit. The QA attempts were excluded from training, validation, confirmation, primary, and replication samples. Python playback uses a different shuffle from native benchmark deals.

The [machine-readable audit](rollback-cli-integration-audit.json) retains commands, policy-source hashes, per-profile checks, documentation outcomes, and frozen-input hashes. The execution log is `/private/tmp/solitaire-cli-integration-audit.log`.
