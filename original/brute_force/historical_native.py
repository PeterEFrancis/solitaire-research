"""Strict source selection for immutable historical no-rollback experiments.

New rules can change current engines/builders without invalidating archived
evidence. Verification still recomputes EVERY recorded source/generated-source
hash: it may select current files or the exact independently pinned 2026-11-20
archive. No provenance field is ignored or replaced with a recorded hash.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace


HERE = Path(__file__).resolve().parent
ARCHIVE = HERE / "legacy_sources" / "no_rollback_20261120"
ARCHIVE_HASHES = {
    "cycle_native.py": "bd86b8f322eda576dae205017a64e5f43f051d2265b6896c51ef8375a693a322",
    "large_sample_native.py": "6765730ae177f385ba10210c2c94fd5dcf9ce63fa77cf38cfd4ed7f927183fdc",
    "native_solver.cpp": "56a9340f784397f425ee024d34ceff8a8bc879f0d1e6d76573b16d012025383a",
    "progress_native.py": "380907fb34736f39db69c3f2533b57fe7ad754320731c249e847e4459aaf00cc",
    "variant_study.py": "55811ce26e7bd8ecf5a3e3398673d156bfd09e5c940a74729371fd39eba6b4a6",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_archive(archive: Path = ARCHIVE) -> Path:
    """Refuse missing, altered, incomplete, or substituted historical sources."""
    archive = Path(archive)
    try:
        manifest = json.loads((archive / "manifest.json").read_text())
        if manifest.get("files_sha256") != ARCHIVE_HASHES:
            raise ValueError("historical source manifest differs from the pinned archive")
        for name, expected in ARCHIVE_HASHES.items():
            if digest(archive / name) != expected:
                raise ValueError(f"historical source checksum mismatch: {name}")
    except OSError as error:
        raise ValueError("required historical source archive is unavailable") from error
    return archive


def matching_source(name: str, expected: str, *, current: Path | None = None,
                    archive: Path = ARCHIVE) -> Path:
    """Return a real source with the requested hash, never a recorded substitute."""
    current = HERE / name if current is None else Path(current)
    if current.is_file() and digest(current) == expected:
        return current
    if ARCHIVE_HASHES.get(name) != expected:
        raise ValueError(f"no current or pinned historical source matches {name} SHA-256")
    return checked_archive(archive) / name


def _load_builder(path: Path, label: str):
    # A private name preserves .relative imports while leaving current modules
    # untouched. Actual __file__ stays the archived file for builder hashing.
    spec = importlib.util.spec_from_file_location(f"brute_force._historical_{label}", path)
    if spec is None or spec.loader is None:
        raise ValueError(f"cannot load checked historical builder: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def archived_builders(archive: Path = ARCHIVE):
    """Load exact old transformers and explicitly bind all old dependencies."""
    archive = checked_archive(archive)
    progress = _load_builder(archive / "progress_native.py", "progress_native")
    progress.SOURCE = archive / "native_solver.cpp"
    cycle = _load_builder(archive / "cycle_native.py", "cycle_native")
    cycle.SOURCE = progress.SOURCE
    cycle.compiler_spec = progress.compiler_spec
    cycle.replace_once = progress.replace_once
    large = _load_builder(archive / "large_sample_native.py", "large_sample_native")
    large.SOURCE = progress.SOURCE
    large.progress_native, large.cycle_native = progress, cycle
    large.compiler_spec, large.replace_once = progress.compiler_spec, progress.replace_once
    large.digest = lambda data: hashlib.sha256(data).hexdigest()
    return SimpleNamespace(progress=progress, cycle=cycle, large=large)


def builder_hashes(kind: str, module) -> dict[str, str]:
    if kind == "large":
        return module.source_hashes()
    if kind not in ("progress", "cycle"):
        raise ValueError(f"unknown telemetry builder {kind!r}")
    result = {"source": digest(module.SOURCE),
              "generated_source": hashlib.sha256(module.generate_source(module.SOURCE.read_text()).encode()).hexdigest(),
              "builder": digest(Path(module.__file__))}
    if kind == "cycle":
        result["compiler_helper"] = digest(Path(module.__file__).with_name("progress_native.py"))
    return result


def matching_builder(kind: str, current, expected: dict[str, str], *, archive: Path = ARCHIVE):
    """Select a builder only after its complete recomputed hash map matches."""
    try:
        if builder_hashes(kind, current) == expected:
            return current
    except (OSError, ValueError):
        pass  # The only fallback below is the independently pinned full archive.
    historical = getattr(archived_builders(archive), kind)
    if builder_hashes(kind, historical) != expected:
        raise ValueError(f"{kind} build provenance matches neither current nor pinned historical sources")
    return historical
