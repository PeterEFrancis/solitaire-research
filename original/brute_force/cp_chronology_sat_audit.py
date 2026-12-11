"""Retain and independently check SAT witnesses for the two published models.

This proves only satisfiability of a relaxation's translated CNF. It does not
prove that a Klondike deal is winnable. In particular, these controls distinguish
a new chronology UNSAT result from losses classified by the original models.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import gzip
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

from .cp_klondike_oracle import Toolchain, digest, normalize_dimacs, parameter_text
from .published_klondike import solvitaire_deal


MODEL_NAMES = (
    "unblocked_artifact_relaxed_stock_v1.0.eprime",
    "unblocked_artifact_full_stock_v1.2.eprime",
)


def verify_sat_assignment(cnf: Path, witness: Path) -> dict:
    """Check every original clause against a complete, consistent assignment."""
    assignment = {}
    terminated = False
    status_lines = 0
    for line in witness.read_text().splitlines():
        if line == "s SATISFIABLE":
            status_lines += 1
        if not line.startswith("v "):
            continue
        for token in line.split()[1:]:
            value = int(token)
            if value == 0:
                terminated = True
                continue
            if terminated:
                raise ValueError("assignment contains literals after final zero")
            var = abs(value)
            truth = value > 0
            if var in assignment and assignment[var] != truth:
                raise ValueError("inconsistent SAT assignment")
            assignment[var] = truth
    if status_lines != 1 or not terminated:
        raise ValueError("missing unique SAT status or terminated witness")
    header = None
    clauses = 0
    has_literal = False
    satisfied = False
    with cnf.open() as source:
        for line in source:
            tokens = line.split()
            if not tokens or tokens[0] == "c":
                continue
            if tokens[0] == "p":
                if header is not None or len(tokens) != 4 or tokens[1] != "cnf":
                    raise ValueError("invalid DIMACS header")
                header = int(tokens[2]), int(tokens[3])
                if set(assignment) != set(range(1, header[0] + 1)):
                    raise ValueError("SAT witness is not a complete variable assignment")
                continue
            if header is None:
                raise ValueError("DIMACS clause before header")
            for token in tokens:
                literal = int(token)
                if literal == 0:
                    if not satisfied:
                        raise ValueError(f"unsatisfied DIMACS clause {clauses + 1}")
                    clauses += 1
                    has_literal = False
                    satisfied = False
                else:
                    if abs(literal) > header[0]:
                        raise ValueError("out of range DIMACS literal")
                    has_literal = True
                    satisfied |= assignment[abs(literal)] == (literal > 0)
    if header is None or has_literal or clauses != header[1]:
        raise ValueError("incomplete DIMACS formula")
    return {"variables": header[0], "clauses_checked": clauses,
            "complete_assignment": True, "every_clause_satisfied": True}


def run_original_sat(seed: int, model_name: str, output: Path, tools: Toolchain,
                     seconds: int = 600) -> dict:
    if model_name not in MODEL_NAMES:
        raise ValueError("only the original two reviewed models are allowed")
    started = time.monotonic()
    folder = output / model_name.removesuffix(".eprime")
    folder.mkdir(parents=True, exist_ok=True)
    model = tools.checkout / "Models" / model_name
    parameter = folder / "input.param"
    parameter.write_text(parameter_text(solvitaire_deal(seed)))
    raw_cnf, cnf = folder / "translation.cnf", folder / "model.cnf"
    witness = folder / "sat-assignment.log"
    result = {"seed": seed, "model": model_name, "status": "unknown",
              "full_game_winnability_claim": False,
              "provenance": tools.provenance(),
              "model_sha256": digest(model),
              "parameter_sha256": digest(parameter),
              "audit_source_sha256": digest(Path(__file__))}
    command = ["java", "-ea", "-XX:ParallelGCThreads=1", "-Xmx2G", "-jar", str(tools.jar),
               str(model), str(parameter), "-O1", "-sat", "-out-sat", str(raw_cnf),
               "-out-info", str(folder / "translation.info"),
               "-out-aux", str(folder / "translation.aux")]
    result["translation_command"] = command
    with (folder / "translation.log").open("w") as log:
        translated = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=240)
    result["translation_returncode"] = translated.returncode
    if translated.returncode:
        raise RuntimeError("original model translation failed")
    result["dimacs"] = normalize_dimacs(raw_cnf, cnf)
    result["cnf_sha256"] = digest(cnf)
    command = [str(tools.kissat), "-q", "--strict", f"--time={seconds}", str(cnf)]
    result["solver_command"] = command
    with witness.open("w") as log:
        solved = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=seconds + 15)
    result["solver_returncode"] = solved.returncode
    if solved.returncode == 10:
        result["assignment_verification"] = verify_sat_assignment(cnf, witness)
        result["status"] = "independently-clause-checked-relaxation-SAT"
        result["sat_assignment_sha256"] = digest(witness)
    result["artifacts"] = {}
    for label, path in (("cnf", cnf), ("sat_assignment", witness)):
        packed = path.with_suffix(path.suffix + ".gz")
        with path.open("rb") as src, gzip.open(packed, "wb", compresslevel=3) as dst:
            shutil.copyfileobj(src, dst, 1024 * 1024)
        result["artifacts"][label] = {"path": str(packed), "sha256": digest(packed),
                                       "compressed_size": packed.stat().st_size}
    raw_cnf.unlink()
    cnf.unlink()
    result["elapsed_seconds"] = time.monotonic() - started
    (folder / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=36992)
    parser.add_argument("--seconds", type=int, default=600)
    parser.add_argument("--output", type=Path, default=Path("/tmp/solitaire-matched/cp-36992-original-model-sat"))
    args = parser.parse_args()
    root = Path("/tmp/solitaire-matched")
    tools = Toolchain(root / "cp2025-data", root / "cp2025-runtime/savilerow-1.10.1-patience-linux/savilerow.jar",
                      root / "cp-kissat/build/kissat", root / "cp-drat-trim/drat-trim")
    args.output.mkdir(parents=True, exist_ok=True)
    results = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(run_original_sat, args.seed, model, args.output, tools, args.seconds)
                for model in MODEL_NAMES]
        for future in as_completed(jobs):
            result = future.result()
            results.append(result)
            print(json.dumps({key: result[key] for key in ("model", "status", "elapsed_seconds")}), flush=True)
    (args.output / "audit.json").write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
