"""Generate a fixed uniform cohort and checkpoint independently checked wins.

Every accepted 226-bit rank is uniform below 52!, by rejection sampling from
OS-provided random bytes. Ascending Fisher--Yates factoradic swaps are a
bijection between these ranks and all 52-card permutations. The accepted ranks
are retained so the actual experiment is reproducible without regenerating
randomness. This controller never interprets a candidate loss as a proof.
"""

from __future__ import annotations

import argparse
from array import array
from collections import Counter
from datetime import datetime, timezone
import fcntl
import gzip
import hashlib
import json
import math
import mmap
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

from .matched_klondike import InvalidMove, verify_win


DEAL_SPACE = math.factorial(52)
RANK_BITS = DEAL_SPACE.bit_length()
RANK_BYTES = (RANK_BITS + 7) // 8
MASK = (1 << RANK_BITS) - 1
BLOCK_SIZE = 1000


class EntropyIntegers:
    """Buffered OS bytes with unbiased integer rejection sampling."""

    def __init__(self):
        self.buffer = b""
        self.offset = 0

    def below(self, bound: int) -> int:
        if type(bound) is not int or bound < 1:
            raise ValueError("positive integer bound required")
        bits = (bound - 1).bit_length()
        size = max(1, (bits + 7) // 8)
        mask = (1 << bits) - 1
        while True:
            if self.offset + size > len(self.buffer):
                self.buffer = os.urandom(1024 * 1024)
                self.offset = 0
            value = int.from_bytes(self.buffer[self.offset:self.offset + size], "little") & mask
            self.offset += size
            if value < bound:
                return value


def generate_audit_priorities(count: int, path: Path) -> None:
    """Store each deal's rank in an independent uniform random permutation."""
    if count >= 2**32:
        raise ValueError("priority file uses unsigned 32-bit positions")
    entropy = EntropyIntegers()
    order = array("I", range(count))
    for end in range(count - 1, 0, -1):
        selected = entropy.below(end + 1)
        order[end], order[selected] = order[selected], order[end]
    priorities = array("I", [0]) * count
    for priority, identity in enumerate(order):
        priorities[identity] = priority
    if sys.byteorder != "little":
        priorities.byteswap()
    temporary = path.with_suffix(path.suffix + ".partial")
    with temporary.open("xb") as output:
        priorities.tofile(output)
        output.flush()
        os.fsync(output.fileno())
    temporary.replace(path)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def atomic_json(path: Path, value) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
    temporary.replace(path)


def unrank(rank: int) -> list[int]:
    if type(rank) is not int or not 0 <= rank < DEAL_SPACE:
        raise ValueError("rank must be an integer below 52!")
    cards = list(range(52))
    for end in range(1, 52):
        rank, selected = divmod(rank, end + 1)
        cards[end], cards[selected] = cards[selected], cards[end]
    return cards


def rank_deal(deal) -> int:
    if len(deal) != 52 or any(type(card) is not int for card in deal) or set(deal) != set(range(52)):
        raise ValueError("invalid permutation")
    cards = list(deal)
    rank = 0
    for end in range(51, 0, -1):
        selected = cards.index(end, 0, end + 1)
        rank = rank * (end + 1) + selected
        cards[end], cards[selected] = cards[selected], cards[end]
    return rank


def load_protocol(directory: Path) -> dict:
    path = directory / "protocol.json"
    expected = (directory / "protocol.sha256").read_text().strip()
    if digest(path) != expected:
        raise RuntimeError("the frozen protocol changed")
    protocol = json.loads(path.read_text())
    if protocol["status"] != "frozen_before_new_study_data":
        raise RuntimeError("protocol is not frozen")
    return protocol


def generate(directory: Path) -> dict:
    protocol = load_protocol(directory)
    count = protocol["fresh_cohort_deals"]
    target = directory / "cohort.ranks.bin"
    metadata = directory / "cohort.json"
    if target.exists() or metadata.exists():
        if target.exists() and metadata.exists():
            saved = json.loads(metadata.read_text())
            priority_path = directory / "audit-priority.u32"
            if (saved.get("status") == "complete" and target.stat().st_size == count * RANK_BYTES
                    and digest(target) == saved["ranks_sha256"] and priority_path.exists()
                    and priority_path.stat().st_size == count * 4
                    and digest(priority_path) == saved["audit_priorities_sha256"]):
                return saved
        raise RuntimeError("partial or inconsistent cohort exists; do not silently replace the sample")
    started = time.perf_counter()
    value = {"status": "generating", "started_at_utc": utc_now(), "deals": count,
             "rank_bytes": RANK_BYTES, "rank_bits": RANK_BITS,
             "protocol_sha256": digest(directory / "protocol.json")}
    atomic_json(metadata, value)
    temporary = target.with_suffix(".bin.partial")
    if temporary.exists():
        raise RuntimeError("a partial entropy cohort exists; explicit recovery is required")
    accepted = attempted = 0
    with temporary.open("xb") as output:
        while accepted < count:
            size = min(16384, max(1024, count - accepted))
            entropy = os.urandom(size * RANK_BYTES)
            for offset in range(0, len(entropy), RANK_BYTES):
                attempted += 1
                rank = int.from_bytes(entropy[offset:offset + RANK_BYTES], "little") & MASK
                if rank < DEAL_SPACE:
                    output.write(rank.to_bytes(RANK_BYTES, "little"))
                    accepted += 1
                    if accepted == count:
                        break
        output.flush()
        os.fsync(output.fileno())
    temporary.replace(target)
    priority_path = directory / "audit-priority.u32"
    generate_audit_priorities(count, priority_path)
    value.update(status="complete", completed_at_utc=utc_now(), ranks_sha256=digest(target),
                 audit_priorities_sha256=digest(priority_path),
                 attempted_ranks=attempted, elapsed_seconds=time.perf_counter() - started,
                 generator="os.urandom bytes, low 226 bits, reject ranks >=52!; retained accepted ranks")
    atomic_json(metadata, value)
    return value


def _record_code(record: dict) -> int:
    if record["verdict"] == "win":
        return 1 if record.get("independent_check", {}).get("independently_verified") else 4
    return 2 if record["verdict"] == "predicted_loss" else 3


def classify(directory: Path, binary: Path, workers: int) -> dict:
    protocol = load_protocol(directory)
    if not 1 <= workers <= 64:
        raise ValueError("invalid worker count")
    expected_binary = protocol["candidate_binary_sha256"]
    if digest(binary) != expected_binary:
        raise RuntimeError("candidate binary differs from the frozen protocol")
    here = Path(__file__).resolve().parent
    for name, wanted in protocol["phase_one_source_sha256"].items():
        if digest(here / name) != wanted:
            raise RuntimeError(f"phase-one source changed: {name}")
    cohort = json.loads((directory / "cohort.json").read_text())
    count = protocol["fresh_cohort_deals"]
    rank_file = directory / "cohort.ranks.bin"
    if cohort["status"] != "complete" or rank_file.stat().st_size != count * RANK_BYTES or digest(rank_file) != cohort["ranks_sha256"]:
        raise RuntimeError("cohort data failed verification")
    blocks = directory / "phase1-records"
    blocks.mkdir(exist_ok=True)
    checkpoint = directory / "phase1.json"
    started = time.perf_counter()
    statuses = bytearray(count)
    with (directory / "phase1.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        lock.write(str(os.getpid()))
        lock.flush()
        for path in sorted(blocks.glob("block-*.jsonl.gz")):
            with gzip.open(path, "rt") as source:
                for line in source:
                    record = json.loads(line)
                    identity = record["id"]
                    if type(identity) is not int or not 0 <= identity < count or statuses[identity]:
                        raise RuntimeError("duplicate or invalid sealed result ID")
                    statuses[identity] = _record_code(record)
        counters = Counter(statuses)
        completed = count - counters[0]
        next_block = len(tuple(blocks.glob("block-*.jsonl.gz")))
        output = None
        partial = None
        block_records = 0
        producer_errors = []

        def save(status: str) -> dict:
            value = {
                "status": status, "deals": count, "completed": completed,
                "verified_wins": counters[1], "predicted_losses": counters[2],
                "unknown": counters[3], "invalid_win_witnesses": counters[4],
                "sealed_blocks": next_block, "updated_at_utc": utc_now(),
                "current_session_elapsed_seconds": time.perf_counter() - started,
                "protocol_sha256": digest(directory / "protocol.json"),
                "ranks_sha256": cohort["ranks_sha256"],
                "interpretation": "Candidate labels; only independently replayed wins are proven. No loss prediction is a loss proof.",
            }
            temporary = directory / "phase1-status.u8.tmp"
            temporary.write_bytes(statuses)
            temporary.replace(directory / "phase1-status.u8")
            atomic_json(checkpoint, value)
            print(json.dumps(value, separators=(",", ":")), flush=True)
            return value

        if completed == count:
            return save("complete")
        save("running")
        with rank_file.open("rb") as source, mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ) as ranks:
            def deal_for(identity: int) -> list[int]:
                offset = identity * RANK_BYTES
                return unrank(int.from_bytes(ranks[offset:offset + RANK_BYTES], "little"))

            with (directory / "phase1-stderr.log").open("a") as errors:
                process = subprocess.Popen([
                    str(binary), "--workers", str(workers),
                    "--time-limit-ms", str(protocol["candidate_time_limit_ms"]),
                    "--max-visits", str(protocol["candidate_max_visits"]),
                ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors, text=True, bufsize=1)

                def produce() -> None:
                    try:
                        for identity in range(count):
                            if statuses[identity] == 0:
                                process.stdin.write(json.dumps({"id": identity, "deal": deal_for(identity)}, separators=(",", ":")) + "\n")
                        process.stdin.close()
                    except Exception as error:
                        producer_errors.append(str(error))
                        try:
                            process.stdin.close()
                        except Exception:
                            pass

                producer = threading.Thread(target=produce, daemon=True)
                producer.start()
                try:
                    for line in process.stdout:
                        record = json.loads(line)
                        identity = record["id"]
                        if type(identity) is not int or not 0 <= identity < count or statuses[identity]:
                            raise RuntimeError("candidate returned a duplicate or invalid ID")
                        if record.get("verdict") not in {"win", "predicted_loss", "unknown"}:
                            raise RuntimeError("candidate returned an invalid verdict")
                        if record["verdict"] == "win":
                            try:
                                record["independent_check"] = verify_win(deal_for(identity), record["primitive_moves"])
                            except (InvalidMove, ValueError) as error:
                                record["independent_check"] = {"independently_verified": False, "error": str(error)}
                                print(f"INVALID WIN WITNESS for deal {identity}: {error}", flush=True)
                        code = _record_code(record)
                        if output is None:
                            partial = blocks / f"block-{next_block:06d}.jsonl.gz.partial"
                            output = gzip.open(partial, "wt", compresslevel=3)
                        output.write(json.dumps(record, separators=(",", ":")) + "\n")
                        block_records += 1
                        statuses[identity] = code
                        counters[0] -= 1
                        counters[code] += 1
                        completed += 1
                        if block_records >= BLOCK_SIZE:
                            output.close()
                            partial.replace(blocks / f"block-{next_block:06d}.jsonl.gz")
                            next_block += 1
                            output = partial = None
                            block_records = 0
                            save("running")
                except BaseException:
                    process.terminate()
                    raise
                finally:
                    producer.join(timeout=2)
                    if output is not None:
                        output.close()
                        partial.replace(blocks / f"block-{next_block:06d}.jsonl.gz")
                        next_block += 1
                        save("running")
                return_code = process.wait()
                if return_code or producer_errors:
                    save("interrupted")
                    raise RuntimeError(f"candidate exited {return_code}; producer errors {producer_errors}")
        if completed != count:
            save("interrupted")
            raise RuntimeError("candidate did not return every cohort ID")
        return save("complete")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("generate", "classify"))
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--binary", type=Path, default=Path("/tmp/solitaire-matched/lonelybot/target/release/lonelybot_batch"))
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.action == "generate":
        print(json.dumps(generate(args.directory), indent=2))
    else:
        classify(args.directory, args.binary, args.workers)


if __name__ == "__main__":
    main()
