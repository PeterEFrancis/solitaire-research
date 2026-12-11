"""Reproducible forward-riffle / thoughtful Klondike experiment.

Run from original/: python3 -m brute_force.riffle_study --binary PATH
Each (shuffle count, sample index) has its own SHA256-derived PRNG seed.
Search timeouts remain unknown, never losses or removed from denominators.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import csv
import hashlib
import json
import math
from pathlib import Path
import random
import select
import subprocess
import threading
import time

from .deadlock_closure import DeadlockClosure
from .solvitaire_adapter import verify_trace
from solitaire.game import DeckConfig

HERE = Path(__file__).resolve().parent
RULES = "klondike: draw3, unlimited redeals, no foundation rollback"
REFERENCE = "https://www.stat.berkeley.edu/~aldous/157/Papers/bayer_diaconis.pdf"


def new_deck(order: str = "mirrored") -> tuple[int, ...]:
    if order == "mirrored":
        return tuple(range(26)) + tuple(range(51, 38, -1)) + tuple(range(38, 25, -1))
    if order == "suit-major":
        return tuple(range(52))
    raise ValueError("unknown new-deck order")


def riffle_from_bits(deck, bits: int) -> tuple[int, ...]:
    """A forward GSR riffle; bit i=1 consumes the next left-packet card."""
    if type(bits) is not int or not 0 <= bits < 1 << len(deck):
        raise ValueError("bits must be a nonnegative len(deck)-bit integer")
    left, right = 0, bits.bit_count()
    result = []
    for position in range(len(deck)):
        if bits >> position & 1:
            result.append(deck[left])
            left += 1
        else:
            result.append(deck[right])
            right += 1
    return tuple(result)


def riffle(deck, rng: random.Random) -> tuple[int, ...]:
    return riffle_from_bits(deck, rng.getrandbits(len(deck)))


def physical_deal(deck) -> tuple[int, ...]:
    """Deal top-to-bottom across shrinking rows, then preserve stock draw order."""
    if len(deck) != 52 or set(deck) != set(range(52)):
        raise ValueError("expected a permutation of all 52 cards")
    piles = [[] for _ in range(7)]
    cursor = 0
    for row in range(7):
        for column in range(row, 7):
            piles[column].append(deck[cursor])
            cursor += 1
    return tuple(card for pile in piles for card in pile) + tuple(deck[28:])


def sample_deck(n: int, index: int, seed: int, order: str) -> tuple[int, ...]:
    if not 0 <= n <= 10 or index < 0 or (n == 0 and index != 0):
        raise ValueError("invalid sample identity")
    material = f"solitaire-forward-gsr-v1:{seed}:{n}:{index}".encode()
    rng = random.Random(int.from_bytes(hashlib.sha256(material).digest(), "big"))
    deck = new_deck(order)
    for _ in range(n):
        deck = riffle(deck, rng)
    return deck


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_json(path: Path, value) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def summarize(records: dict, target: int) -> list[dict]:
    rows = []
    for n in range(11):
        counts = Counter(row["verdict"] for (shuffles, _), row in records.items() if shuffles == n)
        total = sum(counts.values())
        wins, losses, unknown = (counts[key] for key in ("win", "loss", "unknown"))
        low = wins / total if total else None
        high = (wins + unknown) / total if total else None
        exact = n == 0 and total == 1 and unknown == 0
        estimate = low if total and not unknown else None
        sigma = (0.0 if exact else math.sqrt(estimate * (1-estimate) / total)) if estimate is not None else None
        # For unresolved labels, the true sample rate lies in [low,high].
        # The largest possible binomial SE over that interval is also retained.
        q = min(high, max(low, .5)) if total else None
        rows.append({"shuffles": n, "sample_size": total, "target_sample_size": 1 if n == 0 else target,
                     "wins": wins, "losses": losses, "unresolved": unknown,
                     "solvability_estimate": estimate, "one_sigma": sigma,
                     "sample_lower_bound": low, "sample_upper_bound": high,
                     "maximum_one_sigma": 0.0 if n == 0 else math.sqrt(q*(1-q)/total) if total else None,
                     "exact_single_deck": exact})
    return rows


def save_summary(output: Path, protocol: dict, records: dict) -> list[dict]:
    rows = summarize(records, protocol["samples_per_positive_n"])
    atomic_json(output / "summary.json", {"protocol": protocol, "updated_utc": datetime.now(timezone.utc).isoformat(), "rows": rows})
    temporary = output / "data.csv.tmp"
    with temporary.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(output / "data.csv")
    return rows


def plot(output: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter
    report = json.loads((output / "summary.json").read_text())
    rows = [row for row in report["rows"] if row["sample_size"]]
    fig, ax = plt.subplots(figsize=(10.5, 6.7), constrained_layout=True)
    fig.patch.set_facecolor("#fbfaf7")
    ax.set_facecolor("#fbfaf7")
    settled = [row for row in rows if row["solvability_estimate"] is not None]
    ax.errorbar([r["shuffles"] for r in settled], [r["solvability_estimate"] for r in settled],
                yerr=[r["one_sigma"] for r in settled], fmt="o", capsize=5,
                color="#196989", markersize=6, label="Solvability ±1 SD of estimate")
    if len(settled) == 11:
        ax.plot([r["shuffles"] for r in settled], [r["solvability_estimate"] for r in settled],
                color="#196989", linewidth=1.3, alpha=.5)
    pending = [row for row in rows if row["unresolved"]]
    if pending:
        for row in pending:
            x, lo, hi = row["shuffles"], row["sample_lower_bound"], row["sample_upper_bound"]
            sigma = row["maximum_one_sigma"]
            ax.errorbar(x, (lo+hi)/2, yerr=[[(hi-lo)/2+sigma]], fmt="none",
                        capsize=5, color="#196989", linewidth=1.2)
            ax.vlines(x, lo, hi, color="#d0922f", linewidth=7, alpha=.55)
            ax.plot(x, lo, "_", color="#925809", markersize=10)
            ax.plot(x, hi, "_", color="#925809", markersize=10)
        ax.plot([], [], color="#d0922f", linewidth=7, alpha=.55, label="Range from unresolved searches")
        ax.plot([], [], color="#196989", linewidth=1.2, label="Range extended by maximum ±1 sampling SD")
    for row in rows:
        y = row["sample_upper_bound"]
        label = "exact, 1 deck" if row["exact_single_deck"] else f'N={row["sample_size"]:,}'
        ax.annotate(label, (row["shuffles"], y), xytext=(0, 11), textcoords="offset points", ha="center", fontsize=8, color="#47535c")
    ax.set(xlim=(-.45, 10.45), ylim=(-.035, 1.10), xticks=range(11),
           xlabel="Number of forward riffle shuffles before dealing", ylabel="Fraction of deals solvable")
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(axis="y", alpha=.2)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("Thoughtful Klondike: solvability after riffle shuffles", loc="left", fontsize=16, pad=35)
    ax.text(0, 1.045, "Draw three · unlimited redeals · no foundation rollback", transform=ax.transAxes, fontsize=11, color="#47535c")
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    fig.text(.02, -.035, "New deck (top→bottom): A♣–K♣, A♦–K♦, K♥–A♥, K♠–A♠. Standard row-by-row deal.\n"
             "GSR binomial cut + order-preserving interleave. Error bars: binomial standard error √[p̂(1−p̂)/N]; n=0 is exact.", fontsize=9, color="#47535c")
    for suffix in ("png", "svg"):
        fig.savefig(output / f"solvability-vs-riffles.{suffix}", dpi=190, bbox_inches="tight")
    plt.close(fig)


class Oracle:
    def __init__(self, binary: Path, timeout_ms: int, cache_capacity: int):
        self.binary, self.timeout_ms, self.cache_capacity = binary, timeout_ms, cache_capacity
        self.process = None
        self.closure = DeadlockClosure(DeckConfig(draw_count=3, max_recycles=None))

    def close(self):
        if self.process:
            if self.process.poll() is None:
                self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self.process = None

    def solve(self, n, index, deck):
        deal = physical_deal(deck)
        record = {"shuffles": n, "index": index, "deck": deck, "deal": deal, "verdict": "unknown"}
        started = time.monotonic()
        closure = self.closure.analyze(deal)
        if closure.certifies_loss:
            if not self.closure.verify_certificate(deal, closure):
                raise RuntimeError("invalid deadlock certificate")
            record.update(verdict="loss", method="verified-deadlock-certificate", certificate={
                "hidden_cards": closure.hidden_cards, "frontier_cards": closure.frontier_cards,
                "space_possible": closure.space_possible})
        else:
            if self.process is None or self.process.poll() is not None:
                self.close()
                self.process = subprocess.Popen([str(self.binary)], stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
            request = {"id": [n,index], "deal": deal, "timeout_ms": self.timeout_ms * 12,
                       "cpu_timeout_ms": self.timeout_ms, "cache_capacity": self.cache_capacity, "trace": True}
            self.process.stdin.write(json.dumps(request) + "\n")
            self.process.stdin.flush()
            ready, _, _ = select.select([self.process.stdout], [], [], self.timeout_ms * .012 + 20)
            if not ready:
                self.close()
                record["reason"] = "transport-timeout"
            else:
                line = self.process.stdout.readline()
                if not line:
                    self.close()
                    record["reason"] = "oracle-process-exit"
                else:
                    raw = json.loads(line)
                    record["raw"] = raw
                    if (raw.get("canonical_deal") != list(deal) or raw.get("id") != [n,index]
                            or raw.get("rules") != RULES or raw.get("streamliners") != "none"
                            or raw.get("allow_foundation_to_tableau") is not False
                            or raw.get("move_built_group") != "all partial groups"):
                        raise RuntimeError("oracle deal/rules mismatch")
                    if raw["status"] == "solved":
                        if any(move["from"] < 4 for move in raw["moves"]):
                            raise RuntimeError("foundation rollback in winning trace")
                        record["certificate"] = verify_trace(deal, raw)
                        record.update(verdict="win", method="independently-replayed-winning-trace")
                    elif raw["status"] == "unsolvable":
                        record.update(verdict="loss", method="complete-solvitaire-search")
                    else:
                        record["reason"] = raw["status"]
        record["elapsed_seconds"] = time.monotonic() - started
        record["cpu_budget_ms"] = self.timeout_ms
        return record


def load_records(path: Path, *, include_details: bool = True) -> dict:
    records = {}
    if path.exists():
        with path.open() as stream:
            for line in stream:
                # Metadata precedes the large raw oracle response in this
                # JSONL schema. Cohort scheduling needs only that metadata;
                # validation always reads the complete retained response.
                if not include_details and ',"raw":' in line:
                    line = line.split(',"raw":', 1)[0] + "}"
                row = json.loads(line)
                identity = (row["shuffles"], row["index"])
                previous = records.get(identity)
                if previous and previous["verdict"] != "unknown" and previous["verdict"] != row["verdict"]:
                    raise ValueError("contradictory definitive outcomes")
                records[identity] = row
    return records


def check(output: Path) -> None:
    protocol = json.loads((output / "protocol.json").read_text())
    records = load_records(output / "outcomes.jsonl")
    closure = DeadlockClosure(DeckConfig(draw_count=3, max_recycles=None))
    for (n, index), row in records.items():
        deck = sample_deck(n, index, protocol["independent_sample_seed"], protocol["new_deck_order"])
        deal = physical_deal(deck)
        if list(deck) != row["deck"] or list(deal) != row["deal"]:
            raise ValueError("sample identity/deal mismatch")
        if index >= (1 if n == 0 else protocol["samples_per_positive_n"]):
            raise ValueError("out-of-protocol sample identity")
        if row.get("method") == "verified-deadlock-certificate":
            proposed = closure.analyze(deal)
            if not proposed.certifies_loss or not closure.verify_certificate(deal, proposed):
                raise ValueError("unverifiable loss certificate")
        elif row["verdict"] in ("win", "loss"):
            raw = row["raw"]
            if raw["rules"] != RULES or raw["streamliners"] != "none" or raw["canonical_deal"] != list(deal):
                raise ValueError("wrong oracle rules/deal")
            if row["verdict"] == "win":
                if any(move["from"] < 4 for move in raw["moves"]):
                    raise ValueError("rollback in winning trace")
                verify_trace(deal, raw)
            elif raw["status"] != "unsolvable":
                raise ValueError("incomplete search called a loss")
    report = json.loads((output / "summary.json").read_text())
    if report["rows"] != summarize(records, protocol["samples_per_positive_n"]):
        raise ValueError("summary disagrees with retained outcomes")
    print(json.dumps({"checked_unique_deals": len(records), "counts": dict(Counter(r["verdict"] for r in records.values()))}), flush=True)


def run(args):
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    binary = args.binary.resolve()
    protocol = {"schema_version": 1, "rules": RULES, "new_deck_order": args.order,
        "top_to_bottom_new_deck": new_deck(args.order), "canonical_suits": "CDSH", "deal_method": "standard shrinking rows left-to-right; remaining stock in draw order",
        "shuffle_model": "forward Gilbert-Shannon-Reeds; N independent fair bits, cut at popcount, interleave by bits",
        "shuffle_reference": REFERENCE, "independent_sample_seed": args.seed,
        "seed_method": "SHA256(solitaire-forward-gsr-v1:seed:n:index), Python random.Random seeded with full integer digest",
        "samples_per_positive_n": args.samples, "zero_shuffle_sample_size": 1,
        "binary_sha256": digest(binary), "binary": str(binary),
        "sampling_error": "one binomial standard error sqrt(p_hat*(1-p_hat)/N); zero for exact n=0",
        "unknown_policy": "retain in original denominator, report [wins/N,(wins+unknown)/N], retry same samples",
        "tableau_group_moves": "all legal partial groups; no partial-if-card-above-buildable restriction",
        "source_sha256": {name: digest(HERE / name) for name in ("riffle_study.py", "solvitaire_adapter.py", "deadlock_closure.py")}}
    protocol = json.loads(json.dumps(protocol))
    protocol_path = output / "protocol.json"
    if protocol_path.exists() and json.loads(protocol_path.read_text()) != protocol:
        raise RuntimeError("frozen protocol differs; use another output directory")
    atomic_json(protocol_path, protocol)
    records_path = output / "outcomes.jsonl"
    records = load_records(records_path)
    workers = []
    local = threading.local()
    lock = threading.Lock()

    def solve(identity):
        if not hasattr(local, "oracle"):
            local.oracle = Oracle(binary, args.timeout_ms, args.cache_capacity)
            with lock:
                workers.append(local.oracle)
        n, index = identity
        return local.oracle.solve(n, index, sample_deck(n, index, args.seed, args.order))

    def report():
        rows = save_summary(output, protocol, records)
        print(json.dumps({"event": "checkpoint", "rows": rows}), flush=True)
        if args.plot:
            plot(output)

    report()
    try:
        with records_path.open("a", buffering=1) as stream, ThreadPoolExecutor(max_workers=args.workers) as pool:
            for n in range(11):
                target = 1 if n == 0 else args.samples
                jobs = [(n, i) for i in range(target) if (n,i) not in records
                        or (args.retry_unknown and records[(n,i)]["verdict"] == "unknown")]
                print(json.dumps({"event": "starting", "shuffles": n, "jobs": len(jobs), "cpu_budget_ms": args.timeout_ms}), flush=True)
                for start in range(0, len(jobs), args.batch_size):
                    futures = [pool.submit(solve, identity) for identity in jobs[start:start+args.batch_size]]
                    for future in as_completed(futures):
                        row = future.result()
                        stream.write(json.dumps(row, separators=(",", ":")) + "\n")
                        records[(row["shuffles"],row["index"])] = row
                    stream.flush()
                    report()
    finally:
        for worker in workers:
            worker.close()
        report()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--output", type=Path, default=HERE / "results/riffle-study")
    parser.add_argument("--samples", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=2026121001)
    parser.add_argument("--order", choices=("mirrored", "suit-major"), default="mirrored")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--timeout-ms", type=int, default=1000)
    parser.add_argument("--cache-capacity", type=int, default=500_000)
    parser.add_argument("--batch-size", type=int, default=250)
    parser.add_argument("--retry-unknown", action="store_true")
    parser.add_argument("--plot", action="store_true")
    parser.add_argument("--plot-only", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.plot_only:
        plot(args.output)
        return
    if args.check:
        check(args.output)
        return
    if args.binary is None or min(args.samples, args.workers, args.timeout_ms, args.batch_size, args.cache_capacity) < 1:
        parser.error("binary and positive sizes/budgets required")
    run(args)


if __name__ == "__main__":
    main()
