"""Fill/retry a frozen riffle cohort using native exact-search witnesses.

Additional phases preserve the original sample IDs and retain all timeouts.
Base protocol remains immutable; each phase records its source/binary hashes.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from pathlib import Path
import select
import subprocess
import time

from .deadlock_closure import DeadlockClosure
from .matched_klondike import verify_win
from .riffle_study import (HERE, RULES, atomic_json, digest, load_records, physical_deal,
                           plot, sample_deck, save_summary, summarize)
from .solvitaire_adapter import verify_trace
from .stock_aware_closure import StockAwareClosure, StockClosureCertificate
from solitaire.game import DeckConfig


class Native:
    def __init__(self, binary, node_limit, trust_losses):
        self.binary, self.node_limit, self.trust_losses = binary, node_limit, trust_losses
        self.process = None
        self.closure = DeadlockClosure(DeckConfig(draw_count=3, max_recycles=None))

    def close(self):
        if self.process:
            self.process.terminate()
            self.process.wait()
            self.process = None

    def query(self, n, index, deck):
        deal = physical_deal(deck)
        row = {"shuffles": n, "index": index, "deck": deck, "deal": deal,
               "verdict": "unknown", "method": "native-search", "node_limit": self.node_limit}
        closure = self.closure.analyze(deal)
        if closure.certifies_loss:
            if not self.closure.verify_certificate(deal, closure):
                raise RuntimeError("invalid deadlock certificate")
            row.update(verdict="loss", method="verified-deadlock-certificate", certificate={
                "hidden_cards": closure.hidden_cards, "frontier_cards": closure.frontier_cards,
                "space_possible": closure.space_possible})
            return row
        if self.process is None:
            self.process = subprocess.Popen([str(self.binary)], stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        request = {"id": [n,index], "deal": deal, "node_limit": self.node_limit}
        self.process.stdin.write(json.dumps(request) + "\n")
        self.process.stdin.flush()
        ready, _, _ = select.select([self.process.stdout], [], [], 600)
        if not ready:
            self.close()
            row["reason"] = "native-wall-guard"
            return row
        line = self.process.stdout.readline()
        if not line:
            self.close()
            row["reason"] = "native-process-exit"
            return row
        raw = json.loads(line)
        if (raw.get("id") != [n,index] or raw.get("canonical_deal") != list(deal)
                or raw.get("rules") != RULES or raw.get("allow_foundation_to_tableau") is not False
                or raw.get("move_built_group") != "all partial groups"):
            raise RuntimeError("native identity/rules mismatch")
        row["raw"] = raw
        if raw["status"] == "solved":
            moves = raw["primitive_moves"]
            if any(1 <= move[0] <= 4 for move in moves):
                raise RuntimeError("foundation rollback in native witness")
            row["certificate"] = verify_win(deal, moves)
            row.update(verdict="win", method="independently-replayed-native-witness")
        elif raw["status"] == "unsolvable" and self.trust_losses:
            row.update(verdict="loss", method="complete-native-search")
        else:
            row["reason"] = raw["status"]
        return row


def initialize_child(binary, node_limit, trust_losses, protocol, binary_sha256):
    global child_oracle, child_protocol, child_binary_sha256
    child_oracle = Native(binary, node_limit, trust_losses)
    child_protocol, child_binary_sha256 = protocol, binary_sha256


def child_query(identity):
    n, index = identity
    row = child_oracle.query(n, index, sample_deck(n, index,
        child_protocol["independent_sample_seed"], child_protocol["new_deck_order"]))
    row["phase_binary_sha256"] = child_binary_sha256
    return row


def audit(output):
    protocol = json.loads((output / "protocol.json").read_text())
    records = load_records(output / "outcomes.jsonl")
    closure = DeadlockClosure(DeckConfig(draw_count=3, max_recycles=None))
    for (n, index), row in records.items():
        deck = sample_deck(n, index, protocol["independent_sample_seed"], protocol["new_deck_order"])
        deal = physical_deal(deck)
        if list(deck) != row["deck"] or list(deal) != row["deal"]:
            raise RuntimeError("incorrect sample/deal")
        if row["verdict"] == "unknown":
            continue
        if row["method"] == "verified-deadlock-certificate":
            result = closure.analyze(deal)
            if not result.certifies_loss or not closure.verify_certificate(deal, result):
                raise RuntimeError("invalid loss certificate")
        elif row["method"] == "verified-stock-aware-closure-certificate":
            stock_closure = StockAwareClosure()
            if not stock_closure.verify_certificate(deal, StockClosureCertificate(**row["certificate"])):
                raise RuntimeError("invalid stock-aware loss certificate")
        elif row["verdict"] == "win":
            raw = row["raw"]
            if "primitive_moves" in raw:
                if any(1 <= move[0] <= 4 for move in raw["primitive_moves"]):
                    raise RuntimeError("foundation rollback")
                verify_win(deal, raw["primitive_moves"])
            else:
                if any(move["from"] < 4 for move in raw["moves"]):
                    raise RuntimeError("foundation rollback")
                verify_trace(deal, raw)
        elif row["method"] == "complete-raw-abstract-search":
            raw = row["raw"]
            if (raw.get("exhausted_abstract_graph") is not True or raw.get("abstract_move_dominance") is not False
                    or raw.get("search_pruner") != "NoPruner" or raw.get("search_allows_foundation_rollback") is not False):
                raise RuntimeError("raw oracle did not exhaust the audited graph")
        elif (row["raw"]["status"] != "unsolvable" or row["raw"]["rules"] != RULES
              or row["raw"].get("move_built_group") != "all partial groups"):
            raise RuntimeError("invalid complete-search loss")
    summary = json.loads((output / "summary.json").read_text())
    if summary["rows"] != summarize(records, protocol["samples_per_positive_n"]):
        raise RuntimeError("summary mismatch")
    result = {"unique_deals": len(records), "counts": dict(Counter(r["verdict"] for r in records.values())),
              "all_winning_witnesses_replayed": True, "all_sample_identities_reconstructed": True}
    atomic_json(output / "verification.json", result)
    print(json.dumps(result), flush=True)


def run(args):
    output = args.output.resolve()
    protocol = json.loads((output / "protocol.json").read_text())
    records = load_records(output / "outcomes.jsonl", include_details=False)
    phase = {"started_utc": datetime.now(timezone.utc).isoformat(), "binary": str(args.binary.resolve()),
             "binary_sha256": digest(args.binary), "source_sha256": digest(Path(__file__)),
             "base_protocol_sha256": digest(output / "protocol.json"), "node_limit": args.node_limit,
             "accept_completed_native_losses": args.trust_losses, "workers": args.workers,
             "only_n": args.only_n, "index_limit": args.index_limit,
             "dependency_source_sha256": {name: digest(HERE / name) for name in
                 ("riffle_study.py", "matched_klondike.py", "deadlock_closure.py")}}
    with (output / "phases.jsonl").open("a") as stream:
        stream.write(json.dumps(phase) + "\n")
    def report():
        rows = save_summary(output, protocol, records)
        print(json.dumps({"event": "checkpoint", "rows": rows}), flush=True)
        if args.plot:
            plot(output)

    try:
        with (output / "outcomes.jsonl").open("a", buffering=1) as stream, ProcessPoolExecutor(
                max_workers=args.workers, initializer=initialize_child,
                initargs=(args.binary, args.node_limit, args.trust_losses, protocol, phase["binary_sha256"])) as pool:
            for n in args.only_n or range(11):
                target = 1 if n == 0 else protocol["samples_per_positive_n"]
                if args.index_limit:
                    target = min(target, args.index_limit)
                jobs = [(n,i) for i in range(target) if (n,i) not in records or records[(n,i)]["verdict"] == "unknown"]
                print(json.dumps({"event": "starting", "n": n, "jobs": len(jobs), "node_limit": args.node_limit}), flush=True)
                for start in range(0, len(jobs), args.batch_size):
                    futures = [pool.submit(child_query, identity) for identity in jobs[start:start+args.batch_size]]
                    for future in as_completed(futures):
                        row = future.result()
                        stream.write(json.dumps(row, separators=(",", ":")) + "\n")
                        records[(row["shuffles"],row["index"])] = row
                    report()
    finally:
        report()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--output", type=Path, default=HERE / "results/riffle-study")
    parser.add_argument("--node-limit", type=int, default=1000)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--batch-size", type=int, default=1000)
    parser.add_argument("--trust-losses", action="store_true")
    parser.add_argument("--plot", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--only-n", type=int, nargs="+", choices=range(11))
    parser.add_argument("--index-limit", type=int)
    args = parser.parse_args()
    if args.check:
        audit(args.output)
    else:
        if args.binary is None or min(args.node_limit, args.workers, args.batch_size) < 1:
            parser.error("binary and positive budgets/sizes required")
        run(args)


if __name__ == "__main__":
    main()
