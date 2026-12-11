"""Fast constructive screen of frozen riffle samples, with physical replay.

Candidate loss predictions and solutions containing rollback remain unknown.
This phase never relies on the candidate's completeness or loss reductions.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

from .matched_klondike import verify_win
from .riffle_study import HERE, digest, load_records, plot, save_summary


def run(args):
    output = args.output.resolve()
    protocol = json.loads((output / "protocol.json").read_text())
    records = load_records(output / "outcomes.jsonl", include_details=False)
    jobs = {key: row for key,row in records.items() if row["verdict"] == "unknown"}
    permutation = tuple(map(int, args.suit_permutation))
    if sorted(permutation) != list(range(4)) or len({permutation[i] % 2 for i in (0,2)}) != 1:
        raise ValueError("expected a suit permutation preserving color classes (possibly exchanging them)")
    inverse = tuple(permutation.index(i) for i in range(4))
    binary_sha256 = digest(args.binary)
    accept_raw_losses = args.audited_raw_losses_sha256 is not None
    if accept_raw_losses and args.audited_raw_losses_sha256 != binary_sha256:
        raise ValueError("raw loss-oracle binary differs from audited hash")
    phase_name = f"candidate-{binary_sha256[:8]}-{args.suit_permutation}-{args.max_visits}-{args.time_limit_ms}"
    phase = {"started_utc": datetime.now(timezone.utc).isoformat(), "kind": "constructive-candidate-only",
             "binary": str(args.binary.resolve()), "binary_sha256": binary_sha256,
             "source_sha256": digest(Path(__file__)), "checker_sha256": digest(HERE / "matched_klondike.py"),
             "max_visits": args.max_visits, "time_limit_ms": args.time_limit_ms, "selected_jobs": len(jobs),
             "loss_predictions_accepted": False, "solutions_with_any_rollback_accepted": False,
             "suit_permutation": permutation, "completed_raw_losses_accepted": accept_raw_losses}
    with (output / "phases.jsonl").open("a") as stream:
        stream.write(json.dumps(phase) + "\n")
    input_path = output / (phase_name + ".input.jsonl")
    with input_path.open("w") as stream:
        for (n,index), row in jobs.items():
            transformed = [13*permutation[c//13]+c%13 for c in row["deal"]]
            stream.write(json.dumps({"id": [n,index], "deal": transformed}, separators=(",", ":")) + "\n")
    counts = {"attempted": 0, "verified_wins": 0, "proved_losses": 0, "rollback_rejections": 0, "remaining_unknown": 0}

    def report():
        save_summary(output, protocol, records)
        print(json.dumps(counts), flush=True)
        if args.plot:
            plot(output)

    command = [str(args.binary.resolve()), "--input", str(input_path), "--workers", str(args.workers),
               "--max-visits", str(args.max_visits), "--time-limit-ms", str(args.time_limit_ms)]
    with (output / (phase_name + ".stderr.log")).open("w") as errors, \
         (output / (phase_name + ".raw.jsonl")).open("w", buffering=1) as raw_stream, \
         (output / "outcomes.jsonl").open("a", buffering=1) as stream:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors, text=True, bufsize=1)
        try:
            for line in process.stdout:
                raw = json.loads(line)
                raw_stream.write(line)
                key = tuple(raw["id"])
                if key not in jobs:
                    raise RuntimeError("unexpected candidate identity")
                previous = jobs[key]
                transformed_deal = [13*permutation[c//13]+c%13 for c in previous["deal"]]
                if "canonical_deal" in raw and raw["canonical_deal"] != transformed_deal:
                    raise RuntimeError("candidate imported the wrong explicit deal")
                raw["suit_permutation"] = permutation
                if raw["verdict"] == "win" and permutation != (0,1,2,3):
                    original_moves = []
                    for source,destination,card in raw["primitive_moves"]:
                        if source == destination == 0:
                            original_moves.append([0,0,0])
                        else:
                            original_moves.append([inverse[source-1]+1 if 1<=source<=4 else source,
                                inverse[destination-1]+1 if 1<=destination<=4 else destination,
                                13*inverse[card//13]+card%13])
                    raw["primitive_moves"] = original_moves
                row = {"shuffles": key[0], "index": key[1], "deck": previous["deck"], "deal": previous["deal"],
                       "verdict": "unknown", "method": "constructive-candidate-search", "raw": raw,
                       "phase_binary_sha256": phase["binary_sha256"]}
                if raw["verdict"] == "win":
                    if any(1 <= move[0] <= 4 for move in raw["primitive_moves"]):
                        counts["rollback_rejections"] += 1
                        row["reason"] = "candidate-solution-uses-foundation-rollback"
                    else:
                        row["certificate"] = verify_win(row["deal"], raw["primitive_moves"])
                        row.update(verdict="win", method="independently-replayed-candidate-witness")
                        counts["verified_wins"] += 1
                elif accept_raw_losses and raw.get("exhausted_abstract_graph") is True:
                    if (raw.get("abstract_move_dominance") is not False or raw.get("search_pruner") != "NoPruner"
                            or raw.get("search_allows_foundation_rollback") is not False):
                        raise RuntimeError("raw oracle pruning/rules differ from audited configuration")
                    row.update(verdict="loss", method="complete-raw-abstract-search")
                    counts["proved_losses"] += 1
                else:
                    row["reason"] = "candidate-nonwin-not-a-loss-certificate"
                counts["attempted"] += 1
                counts["remaining_unknown"] += row["verdict"] == "unknown"
                stream.write(json.dumps(row, separators=(",", ":")) + "\n")
                records[key] = row
                if counts["attempted"] % args.batch_size == 0:
                    report()
            code = process.wait()
            if code or counts["attempted"] != len(jobs):
                raise RuntimeError(f"incomplete candidate run: code={code}, counts={counts}")
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait()
            report()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=HERE / "results/riffle-study")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--max-visits", type=int, default=100_000)
    parser.add_argument("--time-limit-ms", type=int, default=100)
    parser.add_argument("--batch-size", type=int, default=5000)
    parser.add_argument("--plot", action="store_true")
    parser.add_argument("--suit-permutation", default="0123")
    parser.add_argument("--audited-raw-losses-sha256")
    args = parser.parse_args()
    run(args)


if __name__ == "__main__":
    main()
