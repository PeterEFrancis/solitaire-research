"""Build an unmodified, pinned Solvitaire checkout locally with Apple Clang.

Dependencies remain in the specified external directory.  This deliberately
does not run upstream's GCC-specific CMake flags or install system packages.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import time


PINNED_COMMIT = "23983059f1d3d67632d5a4f731c803c6b0c8c236"
BOOST_ARCHIVE_SHA256 = "5721818253e6a0989583192f96782c4a98eb6204965316df9f5ad75819225ca9"
HERE = Path(__file__).resolve().parent


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command_output(command: list[str], **kwargs) -> str:
    return subprocess.check_output(command, text=True, **kwargs).strip()


def build(checkout: Path, dependencies: Path, output: Path, jobs: int = 2, tests: bool = True) -> dict:
    started = time.perf_counter()
    checkout = checkout.resolve()
    dependencies = dependencies.resolve()
    output = output.resolve()
    commit = command_output(["git", "rev-parse", "HEAD"], cwd=checkout)
    if commit != PINNED_COMMIT:
        raise ValueError(f"expected pinned Solvitaire commit {PINNED_COMMIT}, got {commit}")
    tracked_changes = command_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=checkout)
    if tracked_changes:
        raise ValueError("Solvitaire tracked source files must be unmodified")
    compiler = shutil.which("clang++") or shutil.which("c++")
    if compiler is None:
        raise RuntimeError("a C++ compiler is required")
    boost = dependencies / "boost_1_66_0"
    google = dependencies / "googletest" / "googletest"
    if not (boost / "boost/optional.hpp").exists() or not (google / "src/gtest-all.cc").exists():
        raise FileNotFoundError("expected Boost 1.66.0 and GoogleTest source in dependency directory")
    if digest(dependencies / "boost_1_66_0.tar.bz2") != BOOST_ARCHIVE_SHA256:
        raise ValueError("Boost archive does not match the official release checksum")
    output.mkdir(parents=True, exist_ok=True)
    objects = output / "objects"
    objects.mkdir(exist_ok=True)
    flags = ["-std=c++14", "-O3", "-DNDEBUG", "-pthread", "-Wno-deprecated-register"]
    if platform.system() == "Darwin":
        sdk = Path(command_output(["xcrun", "--show-sdk-path"]))
        flags += ["-isysroot", str(sdk), "-isystem", str(sdk / "usr/include/c++/v1")]
        # Linux's <malloc.h> maps to the SDK's native malloc header directory.
        flags += ["-I", str(sdk / "usr/include/malloc")]
    for include in [boost, checkout / "lib/rapidjson", checkout / "src/main", google / "include", google]:
        flags += ["-I", str(include)]
    # Upstream includes omp.h but does not call the OpenMP API.
    for omp in [Path("/usr/local/opt/libomp/include"), Path("/opt/homebrew/opt/libomp/include")]:
        if (omp / "omp.h").exists():
            flags += ["-I", str(omp)]
            break

    engine = sorted((checkout / "src/main").rglob("*.cpp"))
    main = checkout / "src/main/main.cpp"
    core = [source for source in engine if source != main]
    boost_sources = sorted((boost / "libs/program_options/src").glob("*.cpp"))
    test_sources = sorted((checkout / "src/test").rglob("*.cpp")) if tests else []
    google_sources = [google / "src/gtest-all.cc", google / "src/gtest_main.cc"] if tests else []
    bridge = HERE / "solvitaire_bridge.cpp"
    sources = engine + boost_sources + test_sources + google_sources + [bridge]
    commands: list[list[str]] = []
    object_paths: dict[Path, Path] = {}
    for source in sources:
        name = hashlib.sha256(json.dumps([compiler, flags, str(source)]).encode()).hexdigest()[:16]
        target = objects / f"{source.stem}-{name}.o"
        object_paths[source] = target
        commands.append([compiler, *flags, "-c", str(source), "-o", str(target)])

    def compile_one(command: list[str]) -> None:
        source = Path(command[command.index("-c") + 1])
        target = Path(command[-1])
        if target.exists() and target.stat().st_mtime >= source.stat().st_mtime:
            return
        result = subprocess.run(command, text=True, capture_output=True)
        if result.returncode:
            log = target.with_suffix(".compile.log")
            log.write_text(result.stdout + result.stderr)
            lines = result.stderr.splitlines()
            errors = [index for index, line in enumerate(lines) if "error:" in line]
            selected = sorted({index for error in errors for index in range(max(0, error - 2), min(len(lines), error + 8))})
            detail = "\n".join(lines[index] for index in selected) if selected else "\n".join(lines[-40:])
            raise RuntimeError(f"compile failed for {source}:\n{detail}\nFull log: {log}")

    with ThreadPoolExecutor(max_workers=jobs) as workers:
        list(workers.map(compile_one, commands))
    targets = {
        "solvitaire": core + boost_sources + [main],
        "solvitaire_bridge": core + boost_sources + [bridge],
    }
    if tests:
        targets["unit_tests"] = core + boost_sources + test_sources + google_sources
    link_commands = []
    for name, target_sources in targets.items():
        command = [compiler, "-pthread", *(str(object_paths[source]) for source in target_sources), "-o", str(output / name)]
        subprocess.run(command, check=True)
        link_commands.append(command)
    result = {
        "solvitaire_url": "https://github.com/thecharlieblake/Solvitaire",
        "solvitaire_commit": commit,
        "tracked_source_unmodified": True,
        "tests_built": tests,
        "license": "GPL version 2 or later (upstream source headers; LICENSE contains GPLv2)",
        "compiler": command_output([compiler, "--version"]),
        "platform": platform.platform(),
        "boost_version": "1.66.0",
        "boost_archive_sha256": digest(dependencies / "boost_1_66_0.tar.bz2"),
        "boost_checksum_source": "https://archives.boost.io/release/1.66.0/source/boost_1_66_0.tar.bz2.json",
        "googletest_commit": command_output(["git", "rev-parse", "HEAD"], cwd=google.parent),
        "compile_flags": flags,
        "compile_commands": commands,
        "link_commands": link_commands,
        "source_sha256": {str(source): digest(source) for source in sources},
        "binary_sha256": {name: digest(output / name) for name in targets},
        "bridge_source_sha256": digest(bridge),
        "elapsed_seconds": time.perf_counter() - started,
    }
    (output / "build-provenance.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=Path("/tmp/solitaire-matched/solvitaire"))
    parser.add_argument("--dependencies", type=Path, default=Path("/tmp/solitaire-matched/solvitaire-deps"))
    parser.add_argument("--output", type=Path, default=Path("/tmp/solitaire-matched/solvitaire-build"))
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--skip-tests", action="store_true")
    args = parser.parse_args()
    result = build(args.checkout, args.dependencies, args.output, args.jobs, not args.skip_tests)
    print(json.dumps({"commit": result["solvitaire_commit"], "elapsed_seconds": result["elapsed_seconds"], "output": str(args.output)}))


if __name__ == "__main__":
    main()
