"""Proof-checked UNSAT oracle from the published CP2025 stock relaxation.

The model is unmodified ``unblocked_artifact_full_stock_v1.2.eprime`` from
https://github.com/turingfan/CP2025-Klondike at the pinned commit below.
It relaxes full draw-three/unlimited-redeal Klondike, including worrying back.
UNSAT therefore certifies a full-game loss; SAT is only an inconclusive result.
Every counted UNSAT is independently checked by drat-trim against its DIMACS
encoding. This checks the SAT proof, conditional on the published relaxation
and Savile Row translation being sound; it is not a proof of either compiler.

Input cards use canonical C,D,S,H suit-major IDs. The CP model requires only
alternating suit colors and consistent suit identity. Tableau is bottom-to-top;
stock is DRAW order. Its first accessible stock index is 3 (one-based), also
confirmed by the author's GameBoard.stock_index_on=2 in the Python checker.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

from .published_klondike import solvitaire_deal, unknown_seeds


CP_COMMIT = "48b02f12f34d372ac9ea69d777ab70a37b36efdf"
KISSAT_COMMIT = "8af8e56f174b778aef3aa45af9f739b2a5f492c2"
DRAT_COMMIT = "2e3b2dc0ecf938addbd779d42877b6ed69d9a985"
MODEL_NAME = "unblocked_artifact_full_stock_v1.2.eprime"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize_dimacs(source: Path, destination: Path) -> dict:
    """Remove comments, preserving clauses and checking the DIMACS count.

    The pinned drat-trim binary-proof reader does not correctly skip comments
    in the original CNF. Kissat and drat-trim therefore both receive this exact
    comment-free formula, rather than treating a verifier's warning as success.
    """
    header = None
    zeros = 0
    with source.open("rb") as src, destination.open("wb") as dst:
        for line in src:
            tokens = line.split()
            if not tokens or tokens[0] == b"c":
                continue
            if tokens[0] == b"p":
                if header is not None or len(tokens) != 4 or tokens[1] != b"cnf":
                    raise ValueError("invalid DIMACS header")
                header = int(tokens[2]), int(tokens[3])
                dst.write(f"p cnf {header[0]} {header[1]}\n".encode())
                continue
            else:
                if header is None:
                    raise ValueError("DIMACS clause precedes header")
                zeros += tokens.count(b"0")
            dst.write(line)
    if header is None or zeros != header[1]:
        raise ValueError("DIMACS clause count does not match header")
    return {"variables": header[0], "clauses": header[1], "comments_removed": True}


def parameter_text(deal) -> str:
    """Write all givens for the original ragged-matrix Essence Prime model."""
    if len(deal) != 52 or any(type(card) is not int for card in deal) or set(deal) != set(range(52)):
        raise ValueError("deal must contain each canonical card exactly once")
    tableau = []
    offset = 0
    for height in range(1, 8):
        tableau.append(list(deal[offset:offset + height]))
        offset += height
    # The published model references max_stock_index without a given declaration;
    # Savile Row accepts this additional parameter letting as a named constant.
    return (
        "language ESSENCE' 1.0\n"
        "letting numRanks = 13\nletting numPiles = 7\nletting max_stock_index = 24\n"
        + "letting tableau = " + json.dumps(tableau) + "\n"
        + "letting firstFaceUpCards = [1, 2, 3, 4, 5, 6, 7]\n"
        + "letting stock = " + json.dumps(list(deal[28:])) + "\n"
        + "letting dealN = 3\n"
    )


@dataclass(frozen=True)
class Toolchain:
    checkout: Path
    jar: Path
    kissat: Path
    drat_trim: Path

    @property
    def model(self) -> Path:
        return self.checkout / "Models" / MODEL_NAME

    def provenance(self) -> dict:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.checkout, text=True).strip()
        if commit != CP_COMMIT:
            raise ValueError(f"CP2025 source must be pinned to {CP_COMMIT}")
        if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=self.checkout, text=True).strip():
            raise ValueError("published CP2025 checkout must remain unmodified")
        for binary, expected in ((self.kissat, KISSAT_COMMIT), (self.drat_trim, DRAT_COMMIT)):
            actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=binary.parent, text=True).strip()
            if actual != expected:
                raise ValueError(f"source checkout for {binary} is not pinned to {expected}")
            if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=binary.parent, text=True).strip():
                raise ValueError(f"source checkout for {binary} has tracked modifications")
        return {
            "cp_repository": "https://github.com/turingfan/CP2025-Klondike",
            "cp_commit": commit,
            "model": MODEL_NAME,
            "model_sha256": digest(self.model),
            "savilerow_jar_sha256": digest(self.jar),
            "kissat_repository": "https://github.com/arminbiere/kissat",
            "kissat_commit": KISSAT_COMMIT,
            "kissat_binary_sha256": digest(self.kissat),
            "drat_trim_repository": "https://github.com/marijnheule/drat-trim",
            "drat_trim_commit": DRAT_COMMIT,
            "drat_trim_binary_sha256": digest(self.drat_trim),
            "adapter_sha256": digest(Path(__file__)),
            "canonical_encoding": "13*suit+rank_index; suits C,D,S,H; tableau bottom-to-top; stock DRAW order",
            "draw_count": 3,
            "stock_recycles": "unlimited",
            "relaxation_sat_is_a_win_certificate": False,
        }


def run_case(deal, case_id: str, output: Path, tools: Toolchain, *, translate_seconds: int = 180, solve_seconds: int = 300, verify_seconds: int = 300, provenance: dict | None = None) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", case_id):
        raise ValueError("case ID must be a safe filename")
    text = parameter_text(deal)
    folder = output / case_id
    folder.mkdir(parents=True, exist_ok=True)
    parameter = folder / "input.param"
    parameter.write_text(text)
    raw_cnf, cnf, proof = folder / "translation.cnf", folder / "model.cnf", folder / "proof.drat"
    for path in (raw_cnf, cnf, proof):
        if path.exists():
            path.unlink()
    started = time.monotonic()
    result = {
        "id": case_id,
        "deal": list(deal),
        "status": "unknown",
        "parameter_sha256": digest(parameter),
        "provenance": provenance if provenance is not None else tools.provenance(),
    }

    def finish() -> dict:
        # Proof-bearing losses remain independently reproducible without keeping
        # roughly 200 MB of raw, mostly repetitive translation output per deal.
        artifacts = {}
        if result["status"] == "loss":
            for name, path in (("cnf", cnf), ("drat", proof)):
                packed = path.with_suffix(path.suffix + ".gz")
                with path.open("rb") as src, gzip.open(packed, "wb", compresslevel=3) as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)
                artifacts[name] = {"path": str(packed), "sha256": digest(packed), "compressed_size": packed.stat().st_size}
        for path in (raw_cnf, cnf, proof):
            if path.exists():
                path.unlink()
        result["artifacts"] = artifacts
        result["elapsed_seconds"] = time.monotonic() - started
        (folder / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        return result

    translation = [
        "java", "-ea", "-XX:ParallelGCThreads=1", "-Xmx2G", "-jar", str(tools.jar),
        str(tools.model), str(parameter), "-O1", "-sat", "-out-sat", str(raw_cnf),
        "-out-info", str(folder / "translation.info"), "-out-aux", str(folder / "translation.aux"),
    ]
    result["translate_command"] = translation
    stage = time.monotonic()
    try:
        with (folder / "translation.log").open("w") as log:
            translated = subprocess.run(translation, stdout=log, stderr=subprocess.STDOUT, timeout=translate_seconds)
    except subprocess.TimeoutExpired:
        result["reason"] = "translation-timeout"
        return finish()
    result["translate_seconds"] = time.monotonic() - stage
    result["translate_returncode"] = translated.returncode
    if translated.returncode or not raw_cnf.exists():
        result["reason"] = "translation-error"
        return finish()
    result["raw_cnf_sha256"] = digest(raw_cnf)
    try:
        result["dimacs"] = normalize_dimacs(raw_cnf, cnf)
    except ValueError as error:
        result["reason"] = "invalid-DIMACS"
        result["error"] = str(error)
        return finish()
    result["cnf_sha256"] = digest(cnf)
    solver = [str(tools.kissat), "-n", "-q", "--strict", f"--time={solve_seconds}", str(cnf), str(proof)]
    result["solve_command"] = solver
    stage = time.monotonic()
    try:
        with (folder / "solver.log").open("w") as log:
            solved = subprocess.run(solver, stdout=log, stderr=subprocess.STDOUT, timeout=solve_seconds + 15)
    except subprocess.TimeoutExpired:
        result["reason"] = "solver-hard-timeout"
        return finish()
    result["solve_seconds"] = time.monotonic() - stage
    result["solve_returncode"] = solved.returncode
    solver_log = (folder / "solver.log").read_text()
    if solved.returncode == 10 and re.search(r"^s SATISFIABLE\s*$", solver_log, re.M):
        result["relaxation"] = "sat"
        result["reason"] = "relaxed-solution-does-not-classify-full-game"
    elif solved.returncode == 20 and re.search(r"^s UNSATISFIABLE\s*$", solver_log, re.M) and proof.exists():
        result["relaxation"] = "unsat"
        result["proof_sha256"] = digest(proof)
        checker = [str(tools.drat_trim), str(cnf), str(proof), "-i", "-w", "-t", str(verify_seconds)]
        result["verify_command"] = checker
        stage = time.monotonic()
        try:
            with (folder / "verification.log").open("w") as log:
                verified = subprocess.run(checker, stdout=log, stderr=subprocess.STDOUT, timeout=verify_seconds + 15)
            result["verify_returncode"] = verified.returncode
            result["verify_seconds"] = time.monotonic() - stage
            verification = (folder / "verification.log").read_text()
            result["drat_verified"] = verified.returncode == 0 and bool(re.search(r"^s VERIFIED\s*$", verification, re.M))
            if result["drat_verified"]:
                result["status"] = "loss"
            else:
                result["reason"] = "UNSAT-proof-not-verified"
        except subprocess.TimeoutExpired:
            result["reason"] = "proof-verification-timeout"
    else:
        result["reason"] = "solver-timeout-or-error"
    return finish()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path("/tmp/solitaire-matched")
    parser.add_argument("--checkout", type=Path, default=root / "cp2025-data")
    parser.add_argument("--jar", type=Path, default=root / "cp2025-runtime/savilerow-1.10.1-patience-linux/savilerow.jar")
    parser.add_argument("--kissat", type=Path, default=root / "cp-kissat/build/kissat")
    parser.add_argument("--drat-trim", type=Path, default=root / "cp-drat-trim/drat-trim")
    parser.add_argument("--seed", type=int, action="append")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--solve-seconds", type=int, default=300)
    parser.add_argument("--output", type=Path, default=root / "cp-proof-cases")
    parser.add_argument("--results", type=Path, default=root / "cp-klondike-results.jsonl")
    args = parser.parse_args()
    if args.workers < 1 or args.solve_seconds < 1:
        parser.error("workers and solving limit must be positive")
    tools = Toolchain(args.checkout.resolve(), args.jar.resolve(), args.kissat.resolve(), args.drat_trim.resolve())
    provenance = tools.provenance()
    seeds = args.seed if args.seed is not None else unknown_seeds()
    args.output = args.output.resolve()
    args.results.parent.mkdir(parents=True, exist_ok=True)
    with args.results.open("a") as log, ThreadPoolExecutor(max_workers=args.workers) as pool:
        jobs = {pool.submit(run_case, solvitaire_deal(seed), f"seed-{seed}", args.output, tools,
                            solve_seconds=args.solve_seconds, provenance=provenance): seed for seed in seeds}
        for future in as_completed(jobs):
            record = future.result()
            record["seed"] = jobs[future]
            log.write(json.dumps(record, separators=(",", ":")) + "\n")
            log.flush()
            print(json.dumps({key: record.get(key) for key in ("seed", "status", "relaxation", "drat_verified", "elapsed_seconds", "reason")}), flush=True)


if __name__ == "__main__":
    main()
