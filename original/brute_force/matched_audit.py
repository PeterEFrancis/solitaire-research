"""Eager, resumable trusted audits of a frozen Klondike nonwin stratum.

Audit identities depend only on the sealed phase-one status and the independent
priority permutation created before phase one. Oracle outcomes never change
the phase-one labels or replace an unresolved selected case. Extra eager
results are retained but excluded from a stage unless its fixed prefix selects
them. This module computes labels and checkpoints, not statistical intervals.
"""

from __future__ import annotations

import argparse
from array import array
from collections import Counter, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import math
import mmap
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import threading
import time

from .matched_cohort import RANK_BYTES, atomic_json, digest, load_protocol, unrank
from .matched_klondike import MatchedKlondike, verify_win
from .deadlock_closure import DeadlockClosure
from solitaire.game import DeckConfig
from .solvitaire_adapter import FOUNDATION_SUITS, _stock_path, verify_trace
from .solvitaire_build import PINNED_COMMIT


FROZEN_PROTOCOL_SHA256 = "7eb5c79d977ac78b849d216715d659d09f97538bd4adc8fe9385b62d5cce6d53"
NONWIN_CODES = frozenset((2, 3, 4))
HERE = Path(__file__).resolve().parent
DEFAULT_ORACLE = Path("/tmp/solitaire-matched/solvitaire-build-audit-v4/solvitaire_bridge")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def selected_ids(statuses, priorities, *, priority_prefix: int | None = None, maximum: int | None = None) -> list[int]:
    """The selected set does not inspect any trusted audit outcome."""
    if len(statuses) != len(priorities):
        raise ValueError("status/priority size mismatch")
    result = [identity for identity, code in enumerate(statuses)
              if code in NONWIN_CODES and (priority_prefix is None or priorities[identity] < priority_prefix)]
    result.sort(key=priorities.__getitem__)
    return result if maximum is None else result[:maximum]


def stage_summary(statuses, priorities, outcomes: dict, maximum: int) -> dict:
    """Freeze the complete stratum before interpreting its fixed audit prefix."""
    if 0 in statuses:
        raise ValueError("final audit population is not yet complete")
    selected = selected_ids(statuses, priorities, maximum=maximum)
    selected_set = set(selected)
    labels = Counter(outcomes[identity]["trusted_label"] if identity in outcomes else "unknown" for identity in selected)
    return {"population_deals": len(statuses), "phase_one_verified_wins": statuses.count(1),
            "nonwin_population": sum(code in NONWIN_CODES for code in statuses),
            "sample_size": len(selected), "selected_ids": selected,
            "audit_wins": labels["win"], "audit_losses": labels["loss"], "audit_unknown": labels["unknown"],
            "selected_cases_without_completed_outcome": sum(identity not in outcomes for identity in selected),
            "extra_eager_results_excluded": sum(identity not in selected_set for identity in outcomes),
            "interpretation": "Fixed priority-prefix sample; unresolved and unattempted selected cases remain unknown. Extra eager labels do not replace them."}


def pending_ids(eligible, outcomes: dict, attempted_this_run: set[int], *, retry_unknown: bool = False,
                only_retry_unknown: bool = False) -> list[int]:
    """Prioritize effort inside an unchanged selected set, never substitute IDs."""
    result = []
    for identity in eligible:
        if identity in attempted_this_run:
            continue
        outcome = outcomes.get(identity)
        if only_retry_unknown and (outcome is None or outcome["trusted_label"] != "unknown"):
            continue
        if outcome is not None and (outcome["trusted_label"] != "unknown" or not (retry_unknown or only_retry_unknown)):
            continue
        result.append(identity)
    return result


def exhausted_cpu_ids(events, binary_sha256: str, budget_ms: int, cache_capacity: int) -> set[int]:
    """Avoid repeating already spent CPU budgets on restart; labels stay unknown.

    This is effort prioritization, not a claim that a repeated run could never
    help. Operators can explicitly force equal-budget retries, for example
    after a hardware change. A transport failure or a wall guard that fired
    before the CPU budget was spent does not suppress a retry.
    """
    result = set()
    for event in events:
        cpu = event.get("solver_cpu_ms")
        if (event.get("trusted_label") == "unknown" and event.get("solver_status") == "timed-out"
                and event.get("budget_clock") == "cpu" and event.get("native_invoked")
                and event.get("oracle_binary_sha256") == binary_sha256
                and event.get("cache_capacity") == cache_capacity
                and type(cpu) in (int, float) and math.isfinite(cpu) and cpu >= .99 * budget_ms):
            result.add(event["id"])
    return result


def primitive_certificate(deal: list[int], response: dict) -> dict:
    """Validate SV macros, then expand and replay with the frozen root checker."""
    independent = verify_trace(deal, response)
    state = MatchedKlondike(deal)
    moves = []

    def position(reference: int) -> int:
        if 0 <= reference < 4:
            return FOUNDATION_SUITS[reference] + 1
        if reference == 5:
            return 0
        if 6 <= reference < 13:
            return reference - 1
        raise ValueError("invalid primitive pile reference")

    def apply(move) -> None:
        state.apply(move)
        moves.append(list(move))

    for macro in response["moves"]:
        source, destination, count = macro["from"], macro["to"], macro["count"]
        if macro["type"] == 2:
            stock = [card + 1 for card in reversed(state.stock)]
            waste = [card + 1 for card in state.waste]
            wanted_stock, wanted_waste = list(stock), list(waste)
            if count >= 0:
                for _ in range(count):
                    wanted_waste.append(wanted_stock.pop())
            else:
                for _ in range(-count):
                    wanted_stock.append(wanted_waste.pop())
            for _action in _stock_path(stock, waste, wanted_stock, wanted_waste):
                apply((0, 0, 0))
            if not state.waste:
                raise ValueError("stock macro has no playable waste card")
            apply((0, position(destination), state.waste[-1]))
            if macro["flip_waste"] and state.waste:
                apply((0, 0, 0))
        else:
            encoded_source = position(source)
            if encoded_source == 0:
                card = state.waste[-1]
            elif encoded_source <= 4:
                suit = encoded_source - 1
                card = 13 * suit + state.foundations[suit] - 1
            else:
                card = state.tableau[encoded_source - 5][-count]
            apply((encoded_source, position(destination), card))
    root_check = verify_win(deal, moves)
    return {"sv_macro_checker": independent, "root_primitive_checker": root_check, "primitive_moves": moves}


def normalize_result(identity: int, deal: list[int], raw: dict) -> dict:
    """Only complete SV losses or independently replayed wins become labels."""
    result = {"trusted_label": "unknown", "solver_status": raw.get("status", "malformed"), "raw": raw}
    if raw.get("id") != identity or raw.get("canonical_deal") != deal:
        result["reason"] = "oracle-id-or-explicit-deal-mismatch"
        return result
    if raw.get("streamliners") != "none" or raw.get("rules") != "klondike: draw3, unlimited redeals, foundation rollback":
        result["reason"] = "oracle-rule-or-streamliner-mismatch"
        return result
    if raw.get("status") == "unsolvable":
        result["trusted_label"] = "loss"
    elif raw.get("status") == "solved":
        try:
            result["certificate"] = primitive_certificate(deal, raw)
            result["trusted_label"] = "win"
        except Exception as error:
            result["reason"] = "invalid-winning-certificate"
            result["certificate_error"] = f"{type(error).__name__}: {error}"
    else:
        result["reason"] = "incomplete-or-failed-oracle-result"
    return result


class BridgeWorker:
    """One persistent, single-request-at-a-time native oracle process."""

    def __init__(self, binary: Path, binary_sha256: str, stderr_path: Path, timeout_ms: int = 5000,
                 cache_capacity: int = 1_000_000, *, budget_clock: str = "wall", wall_cap_multiple: int = 10,
                 use_closure: bool = False, closure_only: bool = False):
        self.binary = binary
        self.binary_sha256 = binary_sha256
        self.stderr_path = stderr_path
        self.timeout_ms = timeout_ms
        self.cache_capacity = cache_capacity
        if budget_clock not in ("wall", "cpu") or wall_cap_multiple < 1:
            raise ValueError("invalid oracle budget clock or wall safety multiplier")
        self.budget_clock = budget_clock
        self.wall_cap_multiple = wall_cap_multiple
        self.closure_only = closure_only
        self.closure = DeadlockClosure(DeckConfig(n=13, k=2, t=7, draw_count=3, max_recycles=None)) if use_closure or closure_only else None
        self.process = None
        self.errors = None
        self.buffer = b""

    def _start(self) -> None:
        if self.process is not None and self.process.poll() is None:
            return
        self.close()
        if digest(self.binary) != self.binary_sha256:
            raise RuntimeError("oracle binary changed before worker restart")
        self.errors = self.stderr_path.open("ab", buffering=0)
        self.process = subprocess.Popen([str(self.binary)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=self.errors, bufsize=0)
        os.set_blocking(self.process.stdout.fileno(), False)
        self.buffer = b""

    def query(self, identity: int, deal: list[int]) -> dict:
        began = time.monotonic()
        if self.closure is not None:
            cpu_started = time.thread_time()
            try:
                certificate = self.closure.analyze(deal)
                if certificate.certifies_loss:
                    verified = self.closure.verify_certificate(deal, certificate)
                    return {"trusted_label": "loss" if verified else "unknown",
                            "solver_status": "closure-unsat" if verified else "invalid-closure-certificate",
                            "oracle_kind": "optimistic-deadlock-closure", "native_invoked": False,
                            "closure_cpu_ms": 1000 * (time.thread_time() - cpu_started),
                            "solver_cpu_ms": None, "solver_wall_ms": None,
                            "states_searched": 0, "unique_states_searched": 0,
                            "states_removed_from_cache": None, "final_cache_size": None,
                            "transport_wall_seconds": time.monotonic() - began,
                            "certificate": {"hidden_cards": list(certificate.hidden_cards),
                                            "frontier_cards": list(certificate.frontier_cards),
                                            "space_possible": certificate.space_possible,
                                            "independently_verified": verified},
                            "raw": {"id": identity, "canonical_deal": deal,
                                    "rules_scope": "proved optimistic relaxation of full draw-three/unlimited/rollback Klondike"}}
                if self.closure_only:
                    return {"trusted_label": "unknown", "solver_status": "relaxation-not-refuted",
                            "oracle_kind": "optimistic-deadlock-closure", "native_invoked": False,
                            "closure_cpu_ms": 1000 * (time.thread_time() - cpu_started),
                            "solver_cpu_ms": None, "solver_wall_ms": None,
                            "transport_wall_seconds": time.monotonic() - began,
                            "raw": {"id": identity, "canonical_deal": deal}}
            except Exception as error:
                return {"trusted_label": "unknown", "solver_status": "closure-error",
                        "oracle_kind": "optimistic-deadlock-closure", "native_invoked": False,
                        "reason": f"{type(error).__name__}: {error}", "raw": {},
                        "transport_wall_seconds": time.monotonic() - began}
        try:
            self._start()
            wall_guard_ms = self.timeout_ms * self.wall_cap_multiple if self.budget_clock == "cpu" else self.timeout_ms
            request = {"id": identity, "deal": deal, "timeout_ms": wall_guard_ms,
                       "cache_capacity": self.cache_capacity, "trace": True}
            if self.budget_clock == "cpu":
                request["cpu_timeout_ms"] = self.timeout_ms
            self.process.stdin.write(json.dumps(request, separators=(",", ":")).encode() + b"\n")
            deadline = began + wall_guard_ms / 1000 + 20
            with selectors.DefaultSelector() as selector:
                selector.register(self.process.stdout, selectors.EVENT_READ)
                while b"\n" not in self.buffer:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        raise TimeoutError("oracle transport exceeded solver budget plus 20s grace")
                    chunk = os.read(self.process.stdout.fileno(), 65536)
                    if not chunk:
                        raise RuntimeError(f"oracle EOF, return code {self.process.poll()}")
                    self.buffer += chunk
                    if len(self.buffer) > 64 * 1024 * 1024:
                        raise RuntimeError("oracle response exceeds 64 MiB")
            line, self.buffer = self.buffer.split(b"\n", 1)
            raw = json.loads(line)
            if not isinstance(raw, dict):
                raise ValueError("oracle response is not an object")
            result = normalize_result(identity, deal, raw)
            if raw.get("budget_clock") != self.budget_clock:
                result["trusted_label"] = "unknown"
                result["reason"] = "oracle-budget-mode-mismatch"
        except Exception as error:
            self.close(force=True)
            result = {"trusted_label": "unknown", "solver_status": "transport-error",
                      "reason": f"{type(error).__name__}: {error}", "raw": {}}
        result["transport_wall_seconds"] = time.monotonic() - began
        result["oracle_kind"] = "complete-solvitaire"
        result["native_invoked"] = True
        raw = result["raw"]
        for name in ("solver_cpu_ms", "solver_wall_ms", "states_searched", "unique_states_searched",
                     "states_removed_from_cache", "final_cache_size"):
            result[name] = raw.get(name)
        return result

    def close(self, force: bool = False) -> None:
        if self.process is not None:
            try:
                if force and self.process.poll() is None:
                    self.process.kill()
                if self.process.stdin:
                    self.process.stdin.close()
                self.process.wait(timeout=2)
            except Exception:
                if self.process.poll() is None:
                    self.process.kill()
                    self.process.wait()
            if self.process.stdout:
                self.process.stdout.close()
            self.process = None
        if self.errors is not None:
            self.errors.close()
            self.errors = None


class AuditJournal:
    """Durable selected-case ledger; interrupted selections become unknown."""

    def __init__(self, path: Path):
        self.path = path
        self.scheduled = {}
        self.completed = {}
        self.best = {}
        path.parent.mkdir(parents=True, exist_ok=True)
        data = path.read_bytes() if path.exists() else b""
        if data and not data.endswith(b"\n"):
            boundary = data.rfind(b"\n") + 1
            backup = path.with_name(path.name + f".partial-recovery-{time.time_ns()}")
            backup.write_bytes(data[boundary:])
            data = data[:boundary]
            path.write_bytes(data)
        for line in data.splitlines():
            event = json.loads(line)
            if event.get("event") not in ("scheduled", "completed"):
                raise RuntimeError("invalid audit journal event")
            target = self.scheduled if event["event"] == "scheduled" else self.completed
            attempt = event["attempt"]
            if attempt in target:
                raise RuntimeError("duplicate audit journal attempt event")
            target[attempt] = event
        if set(self.completed) - set(self.scheduled):
            raise RuntimeError("audit outcome without a scheduled selection")
        for _attempt, event in sorted(self.completed.items()):
            selected = self.scheduled[_attempt]
            if any(event.get(key) != selected.get(key) for key in ("id", "priority", "phase1_code")):
                raise RuntimeError("completed outcome changed its selected case")
            if event.get("trusted_label") not in ("win", "loss", "unknown"):
                raise RuntimeError("invalid trusted audit label")
            self._merge_outcome(event)
        self.next_attempt = max(self.scheduled, default=-1) + 1
        self.output = path.open("a", buffering=1)
        for attempt in sorted(set(self.scheduled) - set(self.completed)):
            self.finish(attempt, {"trusted_label": "unknown", "solver_status": "controller-interrupted",
                                  "reason": "scheduled case had no completed durable outcome after restart"})

    def _append(self, event: dict) -> None:
        self.output.write(json.dumps(event, separators=(",", ":"), allow_nan=False) + "\n")
        self.output.flush()
        os.fsync(self.output.fileno())

    def schedule(self, value: dict) -> int:
        attempt = self.next_attempt
        self.next_attempt += 1
        event = {**value, "event": "scheduled", "attempt": attempt, "scheduled_at_utc": utc_now()}
        self._append(event)
        self.scheduled[attempt] = event
        return attempt

    def finish(self, attempt: int, value: dict) -> dict:
        if attempt in self.completed:
            raise RuntimeError("audit attempt already has a durable outcome")
        selected = self.scheduled[attempt]
        event = {**selected, **value, "event": "completed", "completed_at_utc": utc_now()}
        self._append(event)
        self.completed[attempt] = event
        self._merge_outcome(event)
        return event

    def _merge_outcome(self, event: dict) -> None:
        identity = event["id"]
        previous = self.best.get(identity)
        if previous and previous["trusted_label"] != "unknown":
            if event["trusted_label"] not in ("unknown", previous["trusted_label"]):
                raise RuntimeError(f"conflicting trusted labels for case {identity}; all outcomes retained")
            return
        self.best[identity] = event

    def outcomes(self) -> dict[int, dict]:
        return self.best

    def close(self) -> None:
        self.output.close()


class StudyView:
    def __init__(self, directory: Path, expected_protocol: str = FROZEN_PROTOCOL_SHA256):
        self.directory = directory
        self.protocol = load_protocol(directory)
        if digest(directory / "protocol.json") != expected_protocol:
            raise RuntimeError("protocol differs from the explicitly pinned protocol hash")
        self.cohort = json.loads((directory / "cohort.json").read_text())
        self.count = self.protocol["fresh_cohort_deals"]
        if self.protocol["candidate_time_limit_ms"] != 0 or self.protocol["candidate_max_visits"] != 50_000_000:
            raise RuntimeError("phase one must use the frozen deterministic visit cap with no time limit")
        for name, expected in self.protocol["phase_one_source_sha256"].items():
            if digest(HERE / name) != expected:
                raise RuntimeError(f"frozen phase-one source changed: {name}")
        priority_file = directory / "audit-priority.u32"
        rank_file = directory / "cohort.ranks.bin"
        if (self.cohort["status"] != "complete" or self.cohort["rank_bytes"] != RANK_BYTES
                or rank_file.stat().st_size != self.count * RANK_BYTES
                or digest(rank_file) != self.cohort["ranks_sha256"]
                or priority_file.stat().st_size != self.count * 4
                or digest(priority_file) != self.cohort["audit_priorities_sha256"]):
            raise RuntimeError("retained cohort/independent-priority verification failed")
        self.priorities = array("I")
        self.priorities.frombytes(priority_file.read_bytes())
        if sys.byteorder != "little":
            self.priorities.byteswap()
        seen = bytearray(self.count)
        for value in self.priorities:
            if value >= self.count or seen[value]:
                raise RuntimeError("priority file is not a permutation")
            seen[value] = 1
        self.source = rank_file.open("rb")
        self.ranks = mmap.mmap(self.source.fileno(), 0, access=mmap.ACCESS_READ)
        self.previous_statuses = None

    def snapshot(self) -> bytes:
        statuses = (self.directory / "phase1-status.u8").read_bytes()
        if len(statuses) != self.count or any(code > 4 for code in statuses):
            raise RuntimeError("invalid sealed phase-one status snapshot")
        if self.previous_statuses is not None:
            if any(before and after != before for before, after in zip(self.previous_statuses, statuses)):
                raise RuntimeError("a sealed phase-one label changed; audit will not rewrite the stratum")
        self.previous_statuses = statuses
        return statuses

    def deal(self, identity: int) -> tuple[list[int], str]:
        offset = identity * RANK_BYTES
        encoded = self.ranks[offset:offset + RANK_BYTES]
        return unrank(int.from_bytes(encoded, "little")), encoded.hex()

    def close(self) -> None:
        self.ranks.close()
        self.source.close()


def oracle_provenance(binary: Path) -> dict:
    saved = json.loads((binary.parent / "build-provenance.json").read_text())
    binary_hash = digest(binary)
    if saved["solvitaire_commit"] != PINNED_COMMIT or not saved["tracked_source_unmodified"]:
        raise RuntimeError("oracle must use the pinned unmodified upstream engine")
    if binary_hash != saved["binary_sha256"]["solvitaire_bridge"]:
        raise RuntimeError("trusted oracle binary hash differs from its build provenance")
    return {"binary": str(binary), "binary_sha256": binary_hash, "upstream_commit": PINNED_COMMIT,
            "build_provenance_sha256": digest(binary.parent / "build-provenance.json"),
            "bridge_source_sha256": saved["bridge_source_sha256"]}


def pilot_path(output: Path, binary_sha256: str, budget_clock: str, controller_sha256: str) -> Path:
    return output / f"pilot-{binary_sha256[:16]}-{budget_clock}-{controller_sha256[:16]}.json"


def export_stage(directory: Path, stage: int = 0) -> dict:
    """Export a final fixed selection, retaining missing selected cases as unknown.

    This is a read-only snapshot of the journal: it does not recover or close
    attempts belonging to a live controller. A partial final line is ignored
    and its selected case consequently remains unknown in this report.
    """
    view = StudyView(directory)
    try:
        statuses = view.snapshot()
        if 0 in statuses:
            raise RuntimeError("cannot freeze final audit selection before all phase-one labels are sealed")
        if not 0 <= stage < len(view.protocol["audit_stages"]):
            raise ValueError("invalid predeclared stage")
        path = directory / "audit-sv" / "attempts.jsonl"
        data = path.read_bytes() if path.exists() else b""
        boundary = data.rfind(b"\n") + 1
        complete_prefix = data[:boundary]
        outcomes = {}
        for line in complete_prefix.splitlines():
            event = json.loads(line)
            if event["event"] != "completed":
                continue
            identity = event["id"]
            if (not 0 <= identity < view.count or event["priority"] != view.priorities[identity]
                    or event["phase1_code"] != statuses[identity] or statuses[identity] not in NONWIN_CODES):
                raise RuntimeError("audit journal case differs from its frozen stratum/priority")
            label = event["trusted_label"]
            if label not in ("win", "loss", "unknown"):
                raise RuntimeError("invalid journal label")
            previous = outcomes.get(identity)
            if previous and previous["trusted_label"] != "unknown":
                if label not in ("unknown", previous["trusted_label"]):
                    raise RuntimeError("conflicting trusted labels in stage export")
            else:
                outcomes[identity] = event
        record = stage_summary(statuses, view.priorities, outcomes, view.protocol["audit_stages"][stage]["maximum_sample"])
        record.update(stage=stage, stage_alpha=view.protocol["audit_stages"][stage]["alpha"],
                      alpha_sampling=view.protocol["alpha_sampling"], exported_at_utc=utc_now(),
                      protocol_sha256=digest(directory / "protocol.json"),
                      priorities_sha256=view.cohort["audit_priorities_sha256"], ranks_sha256=view.cohort["ranks_sha256"],
                      phase1_status_sha256=hashlib.sha256(statuses).hexdigest(),
                      journal_completed_prefix_sha256=hashlib.sha256(complete_prefix).hexdigest(),
                      audit_controller_sha256=digest(Path(__file__)))
        atomic_json(directory / "audit-sv" / f"stage-{stage}.json", record)
        return record
    finally:
        view.close()


def validate_pilot(binary: Path, output: Path, cases: int = 20, workers: int = 4,
                   *, budget_clock: str = "wall", timeout_ms: int = 5000, wall_cap_multiple: int = 10) -> dict:
    from .published_klondike import load_status_sets, solvitaire_deal
    if cases < 20:
        raise ValueError("at least 20 compatibility pilot cases are required")
    output.mkdir(parents=True, exist_ok=True)
    oracle = oracle_provenance(binary)
    known = load_status_sets()
    engines = [BridgeWorker(binary, oracle["binary_sha256"], output / f"pilot-stderr-{i}.log", timeout_ms,
                            budget_clock=budget_clock, wall_cap_multiple=wall_cap_multiple) for i in range(workers)]

    def run_lane(lane: int) -> list[dict]:
        rows = []
        for seed in range(lane + 1, cases + 1, workers):
            deal = list(solvitaire_deal(seed))
            result = engines[lane].query(seed, deal)
            expected = "win" if seed in known["solved"] else "loss" if seed in known["unsolvable"] else "unknown"
            if result["trusted_label"] != "unknown" and result["trusted_label"] != expected:
                raise RuntimeError(f"pilot disagrees with the published outcome for seed {seed}")
            cpu = result.get("solver_cpu_ms")
            if type(cpu) not in (int, float) or not math.isfinite(cpu) or cpu < 0:
                raise RuntimeError("pilot oracle must expose actual per-search CPU metrics")
            rows.append({"seed": seed, "published_label": expected, **result})
        return rows

    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            records = sorted((row for lane in pool.map(run_lane, range(workers)) for row in lane), key=lambda row: row["seed"])
    finally:
        for engine in engines:
            engine.close()
    verified = sum(row["trusted_label"] == "win" for row in records)
    if len(records) < 20 or verified < 1:
        raise RuntimeError("compatibility pilot did not check enough cases and winning certificates")
    result = {"status": "validated", "cases": len(records), "verified_wins_both_independent_checkers": verified,
              "all_decided_labels_match_published": True, "oracle": oracle, "records": records,
              "budget_clock": budget_clock, "timeout_ms": timeout_ms,
              "audit_controller_sha256": digest(Path(__file__)), "completed_at_utc": utc_now(),
              "excluded_from_fresh_cohort_inference": True}
    atomic_json(pilot_path(output, oracle["binary_sha256"], budget_clock, result["audit_controller_sha256"]), result)
    atomic_json(output / "pilot.json", result)
    return result


def run_audit(directory: Path, binary: Path, *, workers: int = 4, timeout_ms: int = 5000,
              cache_capacity: int = 1_000_000, stage: int = 0, poll_seconds: float = 10,
              retry_unknown: bool = False, maximum_runtime: float | None = None,
              budget_clock: str = "wall", wall_cap_multiple: int = 10,
              use_closure: bool = True, only_retry_unknown: bool = False, closure_only: bool = False,
              force_repeat_budget: bool = False) -> dict:
    if not 1 <= workers <= 4 or not 0 < poll_seconds <= 30:
        raise ValueError("use 1..4 workers and polling waits in (0,30] seconds")
    view = StudyView(directory)
    output = directory / "audit-sv"
    output.mkdir(exist_ok=True)
    oracle = oracle_provenance(binary)
    pilot = json.loads(pilot_path(output, oracle["binary_sha256"], budget_clock, digest(Path(__file__))).read_text())
    if (pilot.get("status") != "validated" or pilot.get("cases", 0) < 20
            or pilot["oracle"]["binary_sha256"] != oracle["binary_sha256"]
            or pilot.get("budget_clock") != budget_clock
            or pilot["audit_controller_sha256"] != digest(Path(__file__))):
        raise RuntimeError("validate at least 20 compatibility pilot cases with this exact controller and oracle before auditing")
    if not 0 <= stage < len(view.protocol["audit_stages"]):
        raise ValueError("invalid predeclared audit stage")
    stage_maximum = view.protocol["audit_stages"][stage]["maximum_sample"]
    if only_retry_unknown:
        retry_unknown = True
    eager_prefix = view.protocol["eager_audit_priority_prefix"]
    stop = threading.Event()
    previous_handlers = {}
    for number in (signal.SIGINT, signal.SIGTERM):
        previous_handlers[number] = signal.signal(number, lambda _s, _f: stop.set())
    started = time.monotonic()
    run_id = f"{time.time_ns()}-{os.getpid()}"
    provenance = {"run_id": run_id, "started_at_utc": utc_now(), "oracle": oracle,
                  "controller_sha256": digest(Path(__file__)), "protocol_sha256": digest(directory / "protocol.json"),
                  "ranks_sha256": view.cohort["ranks_sha256"], "priorities_sha256": view.cohort["audit_priorities_sha256"],
                  "sources_sha256": {name: digest(HERE / name) for name in ("matched_audit.py", "matched_cohort.py", "matched_klondike.py", "solvitaire_adapter.py", "deadlock_closure.py")},
                  "workers": workers, "timeout_ms": timeout_ms, "cache_capacity": cache_capacity,
                  "budget_clock": budget_clock, "wall_cap_multiple": wall_cap_multiple,
                  "cheap_closure_enabled": use_closure, "only_retry_unknown": only_retry_unknown,
                  "closure_only": closure_only,
                  "retry_unknown": retry_unknown,
                  "force_repeat_budget": force_repeat_budget,
                  "stage": stage, "stage_maximum": stage_maximum, "eager_priority_prefix": eager_prefix,
                  "selection_review": "preassigned independent priority; sealed nonwins only; candidate uses deterministic visit cap and no clock limit; audit labels never alter phase1"}
    snapshots = output / "source-snapshots"
    snapshots.mkdir(exist_ok=True)
    for name, source_hash in provenance["sources_sha256"].items():
        original = HERE / name
        target = snapshots / f"{original.stem}-{source_hash}{original.suffix}"
        if not target.exists():
            target.write_bytes(original.read_bytes())
    atomic_json(output / f"run-{run_id}.json", provenance)
    result = {}
    with (output / "controller.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        lock.write(str(os.getpid()))
        lock.flush()
        journal = AuditJournal(output / "attempts.jsonl")
        engines = [BridgeWorker(binary, oracle["binary_sha256"], output / f"oracle-stderr-{i}.log", timeout_ms, cache_capacity,
                                budget_clock=budget_clock, wall_cap_multiple=wall_cap_multiple,
                                use_closure=use_closure, closure_only=closure_only) for i in range(workers)]
        pending = {}
        available = list(range(workers))
        attempted_this_run = set()
        if budget_clock == "cpu" and retry_unknown and not closure_only and not force_repeat_budget:
            attempted_this_run.update(exhausted_cpu_ids(journal.completed.values(), oracle["binary_sha256"], timeout_ms, cache_capacity))
        skipped_cpu_cases = len(attempted_this_run)
        last_report = 0.0
        next_snapshot = 0.0
        statuses = None
        population_final = False
        eligible = []
        queue = deque()

        def checkpoint(statuses: bytes, status: str) -> dict:
            outcomes = journal.outcomes()
            population_final = 0 not in statuses
            fixed = selected_ids(statuses, view.priorities, maximum=stage_maximum) if population_final else []
            observed = [outcomes[identity]["trusted_label"] for identity in fixed if identity in outcomes]
            value = {"status": status, "run_id": run_id, "updated_at_utc": utc_now(),
                     "phase1_completed": len(statuses) - statuses.count(0), "phase1_population_final": population_final,
                     "current_phase1_nonwins": sum(code in NONWIN_CODES for code in statuses),
                     "eager_attempted_distinct_cases": len(outcomes), "eager_labels": dict(Counter(row["trusted_label"] for row in outcomes.values())),
                     "final_stage_sample_size": len(fixed) if population_final else None,
                     "final_stage_attempted": len(observed) if population_final else None,
                     "final_stage_labels": dict(Counter(observed)) if population_final else None,
                     "inflight": len(pending), "session_elapsed_seconds": time.monotonic() - started,
                     "previously_exhausted_cpu_budgets_skipped": skipped_cpu_cases,
                     "interpretation": "No inference from the eager pool; final stage uses only its fixed priority prefix and retains every unknown."}
            atomic_json(output / "checkpoint.json", value)
            print(json.dumps(value, separators=(",", ":")), flush=True)
            return value

        try:
            with ThreadPoolExecutor(max_workers=workers) as executor:
                while True:
                    now = time.monotonic()
                    if statuses is None or now >= next_snapshot:
                        statuses = view.snapshot()
                        outcomes = journal.outcomes()
                        for event in journal.scheduled.values():
                            if statuses[event["id"]] != event["phase1_code"]:
                                raise RuntimeError("an audited phase-one stratum label changed")
                        population_final = 0 not in statuses
                        eligible = selected_ids(statuses, view.priorities, maximum=stage_maximum) if population_final else selected_ids(statuses, view.priorities, priority_prefix=eager_prefix)
                        queue = deque(pending_ids(eligible, outcomes, attempted_this_run,
                                                  retry_unknown=retry_unknown, only_retry_unknown=only_retry_unknown))
                        next_snapshot = time.monotonic() + poll_seconds
                    while available and queue and not stop.is_set():
                        identity = queue.popleft()
                        worker = available.pop()
                        deal, rank_hex = view.deal(identity)
                        attempt = journal.schedule({"id": identity, "priority": view.priorities[identity],
                                                    "phase1_code": statuses[identity], "rank_little_endian_hex": rank_hex,
                                                    "deal_sha256": hashlib.sha256(bytes(deal)).hexdigest(),
                                                    "run_id": run_id, "oracle_binary_sha256": oracle["binary_sha256"],
                                                    "timeout_ms": timeout_ms, "cache_capacity": cache_capacity,
                                                    "budget_clock": budget_clock, "wall_cap_multiple": wall_cap_multiple,
                                                    "cheap_closure_enabled": use_closure, "closure_only": closure_only})
                        attempted_this_run.add(identity)
                        future = executor.submit(engines[worker].query, identity, deal)
                        pending[future] = worker, attempt
                    now = time.monotonic()
                    if now - last_report >= 30:
                        result = checkpoint(statuses, "running" if pending else "watching-phase1")
                        last_report = now
                    if not queue and not pending and (only_retry_unknown or (population_final and all(identity in journal.outcomes() for identity in eligible))):
                        result = checkpoint(statuses, "retry-pass-complete" if only_retry_unknown else "stage-attempts-complete")
                        break
                    if maximum_runtime is not None and now - started >= maximum_runtime:
                        stop.set()
                    if stop.is_set() and not pending:
                        result = checkpoint(statuses, "stopped")
                        break
                    if pending:
                        completed, _ = wait(pending, timeout=max(0, min(next_snapshot - time.monotonic(), poll_seconds, 30)), return_when=FIRST_COMPLETED)
                        for future in completed:
                            worker, attempt = pending.pop(future)
                            journal.finish(attempt, future.result())
                            available.append(worker)
                    else:
                        stop.wait(max(0, min(next_snapshot - time.monotonic(), poll_seconds, 30)))
        finally:
            for engine in engines:
                engine.close()
            journal.close()
            view.close()
            for number, previous in previous_handlers.items():
                signal.signal(number, previous)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("pilot", "run", "stage-report"))
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--oracle-binary", type=Path, default=DEFAULT_ORACLE)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--timeout-ms", type=int, default=5000)
    parser.add_argument("--cache-capacity", type=int, default=1_000_000)
    parser.add_argument("--stage", type=int, default=0)
    parser.add_argument("--poll-seconds", type=float, default=10)
    parser.add_argument("--retry-unknown", action="store_true")
    parser.add_argument("--only-retry-unknown", action="store_true")
    parser.add_argument("--budget-clock", choices=("wall", "cpu"), default="wall")
    parser.add_argument("--wall-cap-multiple", type=int, default=10)
    parser.add_argument("--no-cheap-closure", action="store_true")
    parser.add_argument("--closure-only", action="store_true")
    parser.add_argument("--force-repeat-budget", action="store_true")
    parser.add_argument("--maximum-runtime-seconds", type=float)
    args = parser.parse_args()
    if args.action == "pilot":
        view = StudyView(args.directory)
        view.close()
        result = validate_pilot(args.oracle_binary, args.directory / "audit-sv", workers=args.workers,
                                budget_clock=args.budget_clock, timeout_ms=args.timeout_ms,
                                wall_cap_multiple=args.wall_cap_multiple)
        print(json.dumps({key: result[key] for key in ("status", "cases", "verified_wins_both_independent_checkers")}))
    elif args.action == "stage-report":
        result = export_stage(args.directory, args.stage)
        print(json.dumps({key: value for key, value in result.items() if key != "selected_ids"}, indent=2))
    else:
        run_audit(args.directory, args.oracle_binary, workers=args.workers, timeout_ms=args.timeout_ms,
                  cache_capacity=args.cache_capacity, stage=args.stage, poll_seconds=args.poll_seconds,
                  retry_unknown=args.retry_unknown, maximum_runtime=args.maximum_runtime_seconds,
                  budget_clock=args.budget_clock, wall_cap_multiple=args.wall_cap_multiple,
                  use_closure=not args.no_cheap_closure, only_retry_unknown=args.only_retry_unknown,
                  closure_only=args.closure_only, force_repeat_budget=args.force_repeat_budget)


if __name__ == "__main__":
    main()
