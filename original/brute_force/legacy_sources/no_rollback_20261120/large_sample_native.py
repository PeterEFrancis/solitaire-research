"""Combine observation/pass telemetry in an isolated, reproducible executable."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import platform
import subprocess
import tempfile

from . import cycle_native, progress_native
from .progress_native import SOURCE, compiler_spec, replace_once
from .progress_study import digest


def generate_source(source):
    observed = progress_native.generate_source(source)
    # Let the unchanged cycle transformer find the original chosen-state anchor;
    # immediately restore the observation hook in precisely the same location.
    observed = replace_once(observed,
        "            state = choice->state;\n            observe_exposed_cards(state);\n            seen.insert(choice_key);\n",
        "            state = choice->state;\n            seen.insert(choice_key);\n")
    combined = cycle_native.generate_source(observed)
    combined = replace_once(combined,
        "            state = choice->state;\n            seen.insert(choice_key);\n",
        "            state = choice->state;\n            observe_exposed_cards(state);\n            seen.insert(choice_key);\n")
    return replace_once(combined,
        "    bool variant = options.draw_count != 1 || options.max_recycles != 3 ||\n",
        "    if (!options.benchmark_cycles.empty() && options.benchmark_cycles == options.benchmark_observed) {\n"
        "        throw std::runtime_error(\"cycle and observation outputs need distinct paths\");\n"
        "    }\n"
        "    bool variant = options.draw_count != 1 || options.max_recycles != 3 ||\n")


def source_hashes():
    return {"native_source": digest(SOURCE.read_bytes()),
            "generated_source": digest(generate_source(SOURCE.read_text()).encode()),
            "builder": digest(Path(__file__).read_bytes()),
            "observation_builder": digest(Path(progress_native.__file__).read_bytes()),
            "cycle_builder": digest(Path(cycle_native.__file__).read_bytes())}


def build_binary(output, manifest_path=None):
    output = Path(output).resolve()
    generated_path = Path(str(output) + ".cpp")
    manifest_path = Path(manifest_path).resolve() if manifest_path else Path(str(output) + ".build.json")
    if len({output, generated_path, manifest_path, SOURCE.resolve()}) != 4:
        raise ValueError("binary, generated source, manifest, and frozen source need distinct paths")
    hashes = source_hashes()
    compiler, flags = compiler_spec()
    version = subprocess.run([*compiler, "--version"], check=True, capture_output=True, text=True).stdout.strip()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="solitaire-large-build-", dir=output.parent) as directory:
        source = Path(directory) / "native_solver.large.cpp"
        binary = Path(directory) / "native_solver.large"
        source.write_text(generate_source(SOURCE.read_text()))
        subprocess.run([*compiler, *flags, str(source), "-o", str(binary)],
                       check=True, capture_output=True, text=True, timeout=180)
        if source_hashes() != hashes:
            raise ValueError("source changed during compilation")
        binary.replace(output)
        source.replace(generated_path)
    manifest = {"schema_version": 1, "source_hashes": hashes,
                "binary": {"path": str(output), "sha256": digest(output.read_bytes())},
                "generated_source": {"path": str(generated_path), "sha256": digest(generated_path.read_bytes())},
                "compiler": {"command": compiler, "version": version,
                             "executable_sha256": digest(Path(compiler[0]).read_bytes())},
                "flags": flags, "platform": platform.platform(),
                "compile_command": [*compiler, *flags, str(generated_path), "-o", str(output)]}
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("/private/tmp/solitaire-large-native"))
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    result = build_binary(args.output, args.manifest)
    print("Built", result["binary"]["path"])
    print("Binary SHA-256:", result["binary"]["sha256"])


if __name__ == "__main__":
    main()
