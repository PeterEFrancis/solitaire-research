"""Build isolated observed-card telemetry without changing the frozen native engine.

From original/::

    python3 -m brute_force.progress_native --output /private/tmp/solitaire-progress

Adds --benchmark-observed PATH for model-only benchmarks across rule variants.
The output stores one observed-card count per indexed deal. Decisions, scoring,
legal moves, and stopping rules are unchanged. Terminal observed counts equal
maximum observed counts. Draw-three packet interiors are not observed merely
because they enter the waste; only its exposed top is added to memory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import subprocess
import tempfile
from typing import Any, Sequence


SOURCE = Path(__file__).with_name("native_solver.cpp")


def replace_once(source: str, anchor: str, replacement: str) -> str:
    count = source.count(anchor)
    if count != 1:
        raise ValueError(f"native source anchor must occur once, found {count}: {anchor[:90]!r}")
    return source.replace(anchor, replacement, 1)


def generate_source(source: str) -> str:
    if "benchmark_observed" in source or "observed_cards_mask_" in source:
        raise ValueError("source already contains observed-card telemetry")
    source = replace_once(source, r'''    uint64_t model_foundation_cards_squared = 0;
    uint64_t model_cutoffs = 0;
    uint8_t last_model_foundation_cards = 0;
    uint64_t exact_fallbacks = 0;
    uint64_t exact_budget_exhaustions = 0;

''', r'''    uint64_t model_foundation_cards_squared = 0;
    uint64_t model_cutoffs = 0;
    uint8_t last_model_foundation_cards = 0;
    uint8_t last_model_observed_cards = 0;
    uint64_t exact_fallbacks = 0;
    uint64_t exact_budget_exhaustions = 0;

''')
    source = replace_once(source, r'''        model_foundation_cards += cards;
        model_foundation_cards_squared += cards * cards;
        model_cutoffs += cutoff;
    }

    bool model_solves(const State& initial) {
        State state = initial;
        if (max_recycles_ < 0) {
            state.recycles = 0;
        }
''', r'''        model_foundation_cards += cards;
        model_foundation_cards_squared += cards * cards;
        model_cutoffs += cutoff;
        last_model_observed_cards = static_cast<uint8_t>(__builtin_popcountll(observed_cards_mask_));
    }

    uint64_t observed_cards_mask_ = 0;

    void observe_exposed_cards(const State& state) {
        // Observation memory is separate from policy state, scoring, and keys.
        // Only the waste TOP is exposed: draw-three packet interiors do not
        // become known until a later move or draw makes one the top card.
        if (state.waste_size > 0) {
            observed_cards_mask_ |= uint64_t{1} << card_id(state.waste[state.waste_size - 1]);
        }
        for (int suit = 0; suit < kSuits; ++suit) {
            observed_cards_mask_ |= ((uint64_t{1} << state.foundations[suit]) - 1) << (suit * n_);
        }
        for (int column = 0; column < tableau_count_; ++column) {
            const Pile& pile = state.tableau[column];
            for (int i = 0; i < pile.size; ++i) {
                if (face_up(pile.cards[i])) {
                    observed_cards_mask_ |= uint64_t{1} << card_id(pile.cards[i]);
                }
            }
        }
    }

    bool model_solves(const State& initial) {
        State state = initial;
        observed_cards_mask_ = 0;
        observe_exposed_cards(state);
        if (max_recycles_ < 0) {
            state.recycles = 0;
        }
''')
    source = replace_once(source, r'''                return false;
            }
            state = choice->state;
            seen.insert(choice_key);
            ++model_steps;
        }
''', r'''                return false;
            }
            state = choice->state;
            observe_exposed_cards(state);
            seen.insert(choice_key);
            ++model_steps;
        }
''')
    source = replace_once(source, r'''    std::string verify_stock_order;
    std::string benchmark_outcomes;
    std::string benchmark_foundations;
};

uint64_t factorial(int value) {
''', r'''    std::string verify_stock_order;
    std::string benchmark_outcomes;
    std::string benchmark_foundations;
    std::string benchmark_observed;
};

uint64_t factorial(int value) {
''')
    source = replace_once(source, r'''                throw std::runtime_error("--benchmark-foundations requires a path");
            }
            options.benchmark_foundations = value;
        } else if (argument == "--exact-node-limit") {
            options.exact_node_limit = std::stoull(value);
        } else if (argument == "--check-stock-orders") {
''', r'''                throw std::runtime_error("--benchmark-foundations requires a path");
            }
            options.benchmark_foundations = value;
        } else if (argument == "--benchmark-observed") {
            if (value.empty()) {
                throw std::runtime_error("--benchmark-observed requires a path");
            }
            options.benchmark_observed = value;
        } else if (argument == "--exact-node-limit") {
            options.exact_node_limit = std::stoull(value);
        } else if (argument == "--check-stock-orders") {
''')
    source = replace_once(source, r'''    }
    if (options.max_recycles < -1 || options.max_recycles > UINT8_MAX) {
        throw std::runtime_error("--max-recycles must be -1 (unlimited) or 0 through 255");
    }
    bool variant = options.draw_count != 1 || options.max_recycles != 3 ||
        !options.allow_tableau_stack_splitting;
''', r'''    }
    if (options.max_recycles < -1 || options.max_recycles > UINT8_MAX) {
        throw std::runtime_error("--max-recycles must be -1 (unlimited) or 0 through 255");
    }
    if (!options.benchmark_observed.empty() &&
        (options.benchmark_deals == 0 || !options.model_enabled ||
         !options.model_only ||
         options.stock_order_tableaus != 0 || !options.verify_stock_order.empty() ||
         options.collapse_stock_order || options.stock_as_reserve)) {
        throw std::runtime_error(
            "--benchmark-observed requires a model-only benchmark without stock-order/reserve modes"
        );
    }
    if (!options.benchmark_observed.empty() &&
        (options.benchmark_observed == options.benchmark_outcomes ||
         options.benchmark_observed == options.benchmark_foundations)) {
        throw std::runtime_error("benchmark observed, foundations, and outcomes need different paths");
    }
    bool variant = options.draw_count != 1 || options.max_recycles != 3 ||
        !options.allow_tableau_stack_splitting;
''')
    source = replace_once(source, r'''    if (!options.benchmark_foundations.empty()) {
        foundations.resize(options.benchmark_deals);
    }
    std::atomic<uint64_t> next_deal{0};
    std::atomic<uint64_t> solvable{0};
    std::atomic<uint64_t> model_attempts{0};
''', r'''    if (!options.benchmark_foundations.empty()) {
        foundations.resize(options.benchmark_deals);
    }
    std::vector<uint8_t> observed;
    if (!options.benchmark_observed.empty()) {
        observed.resize(options.benchmark_deals);
    }
    std::atomic<uint64_t> next_deal{0};
    std::atomic<uint64_t> solvable{0};
    std::atomic<uint64_t> model_attempts{0};
''')
    source = replace_once(source, r'''            }
            if (!foundations.empty()) {
                foundations[index] = solver.last_model_foundation_cards;
            }
        }
        model_attempts.fetch_add(solver.model_attempts);
''', r'''            }
            if (!foundations.empty()) {
                foundations[index] = solver.last_model_foundation_cards;
            }
            if (!observed.empty()) {
                observed[index] = solver.last_model_observed_cards;
            }
        }
        model_attempts.fetch_add(solver.model_attempts);
''')
    source = replace_once(source, r'''        }
        std::cout << "benchmark_foundations " << options.benchmark_foundations << "\n";
        std::cout << "benchmark_foundations_bytes " << foundations.size() << "\n";
    }
    std::cout << "benchmark_deals " << options.benchmark_deals << "\n";
    std::cout << "draw_count " << options.draw_count << "\n";
''', r'''        }
        std::cout << "benchmark_foundations " << options.benchmark_foundations << "\n";
        std::cout << "benchmark_foundations_bytes " << foundations.size() << "\n";
    }
    if (!options.benchmark_observed.empty()) {
        int file = open(
            options.benchmark_observed.c_str(),
            O_WRONLY | O_CREAT | O_TRUNC,
            0644
        );
        if (file < 0) {
            throw std::runtime_error("could not open benchmark observed file");
        }
        bool written = write_exact(file, observed.data(), observed.size(), 0);
        int close_result = close(file);
        if (!written || close_result != 0) {
            throw std::runtime_error("could not write benchmark observed file");
        }
        std::cout << "benchmark_observed " << options.benchmark_observed << "\n";
        std::cout << "benchmark_observed_bytes " << observed.size() << "\n";
    }
    std::cout << "benchmark_deals " << options.benchmark_deals << "\n";
    std::cout << "draw_count " << options.draw_count << "\n";
''')
    return source



def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compiler_spec(cxx: str | None = None, cxxflags: str | None = None) -> tuple[list[str], list[str]]:
    compiler = shlex.split(cxx or os.environ.get("CXX", "clang++"))
    if not compiler or not shutil.which(compiler[0]):
        raise ValueError("C++ compiler unavailable; specify --cxx or CXX")
    # Keep the clang++/g++ launcher name: resolving its symlink can change
    # the driver's automatic C++ standard-library linkage.
    compiler[0] = str(Path(shutil.which(compiler[0])).absolute())
    supplied = cxxflags if cxxflags is not None else os.environ.get("PROGRESS_CXXFLAGS", "")
    flags = ["-std=c++17", "-O3", "-DNDEBUG", "-pthread", *shlex.split(supplied)]
    if not supplied and platform.system() == "Darwin":
        sdk = Path(subprocess.check_output(["xcrun", "--show-sdk-path"], text=True).strip())
        flags.extend(["-isysroot", str(sdk)])
        headers = sdk / "usr/include/c++/v1"
        if headers.is_dir():
            flags.extend(["-isystem", str(headers)])
    return compiler, flags


def build_binary(
    output: Path,
    *,
    manifest_path: Path | None = None,
    source_path: Path = SOURCE,
    cxx: str | None = None,
    cxxflags: str | None = None,
) -> dict[str, Any]:
    output, source_path = Path(output).resolve(), Path(source_path).resolve()
    generated_path = Path(str(output) + ".cpp")
    manifest_path = Path(manifest_path).resolve() if manifest_path is not None else Path(str(output) + ".build.json")
    if len({output, generated_path, manifest_path, source_path}) != 4:
        raise ValueError("binary, generated source, manifest, and original source must have distinct paths")
    original = source_path.read_bytes()
    generated = generate_source(original.decode("utf-8"))
    compiler, flags = compiler_spec(cxx, cxxflags)
    version = subprocess.run([*compiler, "--version"], check=True, capture_output=True, text=True, timeout=10).stdout.strip()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="solitaire-progress-build-", dir=output.parent) as directory:
        temporary_source = Path(directory) / "native_solver.progress.cpp"
        temporary_binary = Path(directory) / "native_solver.progress"
        temporary_source.write_text(generated, encoding="utf-8")
        command = [*compiler, *flags, str(temporary_source), "-o", str(temporary_binary)]
        subprocess.run(command, check=True, capture_output=True, text=True, timeout=180)
        if source_path.read_bytes() != original:
            raise ValueError("original native source changed during the build")
        temporary_binary.replace(output)
        temporary_source.replace(generated_path)
    manifest = {
        "schema_version": 1,
        "experiment": "Cumulative observed-card telemetry",
        "measurement": "cumulative distinct identities observed in face-up tableau, foundations, or waste top; terminal count equals maximum observed count",
        "restriction": "Observed output requires model-only benchmarks without stock-order/reserve modes; no change to play.",
        "source": {"path": str(source_path), "sha256": hashlib.sha256(original).hexdigest()},
        "generated_source": {"path": str(generated_path), "sha256": sha256(generated_path)},
        "binary": {"path": str(output), "sha256": sha256(output)},
        "builder": {"path": str(Path(__file__).resolve()), "sha256": sha256(Path(__file__))},
        "compiler": {"command": compiler, "version": version,
                     "executable_sha256": sha256(Path(compiler[0])),
                     "version_sha256": hashlib.sha256(version.encode("utf-8")).hexdigest()},
        "flags": flags,
        "compile_command": [*compiler, *flags, str(generated_path), "-o", str(output)],
        "platform": platform.platform(),
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_manifest = Path(str(manifest_path) + ".tmp")
    temporary_manifest.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary_manifest.replace(manifest_path)
    return manifest



def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(tempfile.gettempdir()) / "solitaire-progress")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--cxx")
    parser.add_argument("--cxxflags")
    args = parser.parse_args(argv)
    manifest = build_binary(args.output, manifest_path=args.manifest, cxx=args.cxx, cxxflags=args.cxxflags)
    print(f"Built isolated progress executable: {manifest['binary']['path']}")
    print(f"Binary SHA-256: {manifest['binary']['sha256']}")
    print(f"Manifest: {args.manifest or str(args.output) + '.build.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
