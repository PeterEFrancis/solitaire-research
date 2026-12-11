"""Build isolated stock-pass telemetry without modifying the frozen engine.

Each attempt starts on pass one. Only a chosen recycle begins another pass;
the counter is independent of State.recycles, which unlimited rules normalize.
--benchmark-cycles writes explicit unsigned 16-bit little-endian counts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import tempfile

from .progress_native import SOURCE, compiler_spec, replace_once


def generate_source(source):
    if "benchmark_cycles" in source or "last_model_cycles" in source:
        raise ValueError("source already contains stock-cycle telemetry")
    source = replace_once(source, "    uint8_t last_model_foundation_cards = 0;\n",
                          "    uint8_t last_model_foundation_cards = 0;\n    uint16_t last_model_cycles = 1;\n")
    source = replace_once(source, "    bool model_solves(const State& initial) {\n        State state = initial;\n",
                          "    bool model_solves(const State& initial) {\n        State state = initial;\n"
                          "        last_model_cycles = 1;\n")
    source = replace_once(source, "            state = choice->state;\n            seen.insert(choice_key);\n",
                          "            // In ordinary stock/waste play only recycling increases an empty stock.\n"
                          "            // Count the chosen transition, never candidate moves or State.recycles.\n"
                          "            record_cycle_transition(state, choice->state);\n"
                          "            state = choice->state;\n            seen.insert(choice_key);\n")
    source = replace_once(source, "    bool model_solves(const State& initial) {\n",
                          "    void record_cycle_transition(const State& before, const State& after) {\n"
                          "        if (before.stock_size == 0 && after.stock_size > 0) {\n"
                          "            if (last_model_cycles == UINT16_MAX) throw std::runtime_error(\n"
                          "                \"stock-cycle telemetry overflow\");\n"
                          "            ++last_model_cycles;\n"
                          "        }\n"
                          "    }\n\n    bool model_solves(const State& initial) {\n")
    source = replace_once(source, "    std::string benchmark_foundations;\n",
                          "    std::string benchmark_foundations;\n    std::string benchmark_cycles;\n")
    source = replace_once(source, '        } else if (argument == "--exact-node-limit") {\n',
                          '        } else if (argument == "--benchmark-cycles") {\n'
                          '            if (value.empty()) throw std::runtime_error("--benchmark-cycles requires a path");\n'
                          '            options.benchmark_cycles = value;\n'
                          '        } else if (argument == "--exact-node-limit") {\n')
    source = replace_once(source, "    bool variant = options.draw_count != 1 || options.max_recycles != 3 ||\n",
                          "    if (!options.benchmark_cycles.empty() &&\n"
                          "        (options.benchmark_deals == 0 || !options.model_enabled || !options.model_only ||\n"
                          "         options.stock_order_tableaus != 0 || !options.verify_stock_order.empty() ||\n"
                          "         options.collapse_stock_order || options.stock_as_reserve ||\n"
                          "         options.model_max_steps > 65534)) {\n"
                          "        throw std::runtime_error(\"--benchmark-cycles requires a model-only ordinary-stock benchmark with at most 65534 moves\");\n"
                          "    }\n"
                          "    if (!options.benchmark_cycles.empty() &&\n"
                          "        (options.benchmark_cycles == options.benchmark_outcomes ||\n"
                          "         options.benchmark_cycles == options.benchmark_foundations)) {\n"
                          "        throw std::runtime_error(\"benchmark cycles, foundations, and outcomes need different paths\");\n"
                          "    }\n"
                          "    bool variant = options.draw_count != 1 || options.max_recycles != 3 ||\n")
    source = replace_once(source, "    std::atomic<uint64_t> next_deal{0};\n",
                          "    std::vector<uint8_t> cycles;\n"
                          "    if (!options.benchmark_cycles.empty()) cycles.resize(options.benchmark_deals * 2);\n"
                          "    std::atomic<uint64_t> next_deal{0};\n")
    source = replace_once(source,
                          "                foundations[index] = solver.last_model_foundation_cards;\n            }\n",
                          "                foundations[index] = solver.last_model_foundation_cards;\n            }\n"
                          "            if (!cycles.empty()) {\n"
                          "                uint16_t count = solver.last_model_cycles;\n"
                          "                cycles[2 * index] = static_cast<uint8_t>(count & 255);\n"
                          "                cycles[2 * index + 1] = static_cast<uint8_t>(count >> 8);\n"
                          "            }\n")
    source = replace_once(source,
                          '    std::cout << "benchmark_deals " << options.benchmark_deals << "\\n";\n',
                          '    if (!options.benchmark_cycles.empty()) {\n'
                          '        int file = open(options.benchmark_cycles.c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0644);\n'
                          '        if (file < 0) throw std::runtime_error("could not open benchmark cycles file");\n'
                          '        bool written = write_exact(file, cycles.data(), cycles.size(), 0);\n'
                          '        int close_result = close(file);\n'
                          '        if (!written || close_result != 0) throw std::runtime_error("could not write benchmark cycles file");\n'
                          '        std::cout << "benchmark_cycles " << options.benchmark_cycles << "\\n";\n'
                          '        std::cout << "benchmark_cycles_bytes " << cycles.size() << "\\n";\n'
                          '    }\n'
                          '    std::cout << "benchmark_deals " << options.benchmark_deals << "\\n";\n')
    return source


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build_binary(output, *, manifest_path=None):
    output = Path(output).resolve()
    generated_path = Path(str(output) + ".cpp")
    manifest_path = Path(manifest_path).resolve() if manifest_path else Path(str(output) + ".build.json")
    if len({output, generated_path, manifest_path, SOURCE.resolve()}) != 4:
        raise ValueError("binary, generated source, manifest, and frozen source need distinct paths")
    original = SOURCE.read_bytes()
    generated = generate_source(original.decode())
    compiler, flags = compiler_spec()
    version = subprocess.run([*compiler, "--version"], check=True, capture_output=True, text=True).stdout.strip()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="solitaire-cycles-build-", dir=output.parent) as directory:
        temporary_source = Path(directory) / "native_solver.cycles.cpp"
        temporary_binary = Path(directory) / "native_solver.cycles"
        temporary_source.write_text(generated)
        subprocess.run([*compiler, *flags, str(temporary_source), "-o", str(temporary_binary)],
                       check=True, capture_output=True, text=True, timeout=180)
        if SOURCE.read_bytes() != original:
            raise ValueError("frozen source changed during compilation")
        temporary_binary.replace(output)
        temporary_source.replace(generated_path)
    manifest = {
        "schema_version": 1, "experiment": "Stock passes begun per attempt",
        "source": {"path": str(SOURCE), "sha256": sha256(SOURCE)},
        "generated_source": {"path": str(generated_path), "sha256": sha256(generated_path)},
        "binary": {"path": str(output), "sha256": sha256(output)},
        "builder": {"path": str(Path(__file__).resolve()), "sha256": sha256(__file__)},
        "compiler_helper": {"path": str(Path(__file__).with_name("progress_native.py")),
                            "sha256": sha256(Path(__file__).with_name("progress_native.py"))},
        "compiler": {"command": compiler, "version": version, "executable_sha256": sha256(compiler[0])},
        "flags": flags, "platform": platform.platform(),
        "compile_command": [*compiler, *flags, str(generated_path), "-o", str(output)],
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("/private/tmp/solitaire-cycles-native"))
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    manifest = build_binary(args.output, manifest_path=args.manifest)
    print("Built", manifest["binary"]["path"])
    print("Binary SHA-256:", manifest["binary"]["sha256"])


if __name__ == "__main__":
    main()
