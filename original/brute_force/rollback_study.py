"""Train and independently confirm all four foundation-return rule variants.

Uses the original full/visible/eight-feature search and validation procedure,
with new indexed splits and separate immutable output artifacts. No Vegas
variant is created. Defaults are5k training,50k validation,250k test deals.
"""
from __future__ import annotations

import sys

from . import variant_study


PREFIX = "rollback-study"
SEEDS = {"train": 2026121001, "validation": 2026121002, "test": 2026121099}


def main(argv=None):
    supplied = sys.argv[1:] if argv is None else argv
    defaults = ["--binary", "/private/tmp/solitaire-rollback-native",
                "--output-prefix", PREFIX, "--profiles", *variant_study.ROLLBACK_PROFILES,
                "--train-seed", str(SEEDS["train"]),
                "--validation-seed", str(SEEDS["validation"]),
                "--test-seed", str(SEEDS["test"])]
    variant_study.main(defaults + list(supplied))


if __name__ == "__main__":
    main()
