//! Streaming candidate-classifier bridge for the separately pinned Lonelybot.
//!
//! Input JSONL: {"id": ..., "deal": [52 canonical card IDs]}.
//! Canonical cards are suit * 13 + rank (zero based), suits [C,D,S,H].
//! Deal order is bottom-to-top per tableau pile, then stock in draw order.
//! Output retains each ID and distinguishes replayable wins, unproved engine
//! loss predictions, and unresolved searches. Every win is converted from the
//! original concrete deal and replayed explicitly before being emitted.
//!
//! Compact moves are [source, destination, card], with 0=waste,
//! 1..4=canonical foundations, 5..11=tableau. [0,0,0] draws/recycles once.
//! The caller must independently replay emitted wins; native replay is only
//! an additional consistency check, not independent verification.

use clap::Parser;
use lonelybot::card::Card;
use lonelybot::convert::convert_moves;
use lonelybot::shuffler::CardDeck;
use lonelybot::solver::{solve_with_tracking, SearchResult};
use lonelybot::standard::{Pos, StandardSolitaire};
use lonelybot::state::Solitaire;
use lonelybot::tracking::{SearchStatistics, TerminateSignal};
use serde_json::{json, Value};
use std::cell::Cell;
use std::fs::File;
use std::io::{self, BufRead, BufReader, BufWriter, Write};
use std::num::NonZeroU8;
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::path::PathBuf;
use std::sync::{mpsc, Arc, Mutex};
use std::thread;
use std::time::Instant;

const LOGICAL_TO_CANONICAL: [u8; 4] = [3, 1, 0, 2];
const CANONICAL_TO_LOGICAL: [u8; 4] = [2, 1, 3, 0];

#[derive(Parser)]
struct Args {
    /// Input file; omit to read a streaming JSONL standard input.
    #[arg(long)]
    input: Option<PathBuf>,
    #[arg(long, default_value_t = 1)]
    workers: usize,
    #[arg(long, default_value_t = 30_000)]
    time_limit_ms: u64,
    #[arg(long, default_value_t = 50_000_000)]
    max_visits: u64,
}

#[derive(Default)]
struct Stats {
    visits: Cell<u64>,
    unique: Cell<u64>,
    depth: Cell<usize>,
}

impl SearchStatistics for Stats {
    fn hit_a_state(&self, depth: usize) {
        self.visits.set(self.visits.get() + 1);
        self.depth.set(self.depth.get().max(depth));
    }
    fn hit_unique_state(&self, _: usize, _: u32) {
        self.unique.set(self.unique.get() + 1);
    }
    fn finish_move(&self, _: usize) {}
}

struct Limits<'a> {
    stats: &'a Stats,
    started: Instant,
    milliseconds: u64,
    visits: u64,
}

impl TerminateSignal for Limits<'_> {
    fn is_terminated(&self) -> bool {
        let visited = self.stats.visits.get();
        (self.visits != 0 && visited >= self.visits)
            || (self.milliseconds != 0
                && visited & 1023 == 0
                && self.started.elapsed().as_millis() >= self.milliseconds as u128)
    }
}

struct Job {
    id: Value,
    cards: CardDeck,
}

fn parse_job(value: Value) -> Result<Job, String> {
    let id = value.get("id").ok_or("missing id")?.clone();
    let deal = value.get("deal").and_then(Value::as_array).ok_or("missing deal array")?;
    if deal.len() != 52 {
        return Err("deal must contain 52 canonical cards".into());
    }
    let mut present = [false; 52];
    let mut cards = [Card::DEFAULT; 52];
    for (index, value) in deal.iter().enumerate() {
        let canonical = value.as_u64().ok_or("card must be an integer")?;
        if canonical >= 52 || present[canonical as usize] {
            return Err("deal must be a permutation of 0 through 51".into());
        }
        present[canonical as usize] = true;
        cards[index] = Card::new(
            (canonical % 13) as u8,
            CANONICAL_TO_LOGICAL[(canonical / 13) as usize],
        );
    }
    Ok(Job { id, cards })
}

fn position(position: Pos) -> u8 {
    match position {
        Pos::Deck => 0,
        Pos::Stack(suit) => LOGICAL_TO_CANONICAL[suit as usize] + 1,
        Pos::Pile(pile) => pile + 5,
    }
}

fn classify(job: Job, args: &Args) -> Value {
    let started = Instant::now();
    let stats = Stats::default();
    let limits = Limits {
        stats: &stats,
        started,
        milliseconds: args.time_limit_ms,
        visits: args.max_visits,
    };
    let outcome = catch_unwind(AssertUnwindSafe(|| {
        let draw = NonZeroU8::new(3).unwrap();
        let mut abstract_game = Solitaire::new(&job.cards, draw);
        let (result, history) = solve_with_tracking(&mut abstract_game, &stats, &limits);
        match result {
            SearchResult::Solved => {
                let history = history.ok_or("missing_history")?;
                let mut conversion = StandardSolitaire::new(&job.cards, draw);
                let moves = convert_moves(&mut conversion, history.as_slice())
                    .map_err(|_| "conversion_error")?;
                let mut replay = StandardSolitaire::new(&job.cards, draw);
                let mut primitive = Vec::<[u8; 3]>::with_capacity(moves.len());
                for movement in &moves {
                    replay.do_move(movement).map_err(|_| "native_replay_error")?;
                    let from = position(movement.from);
                    let to = position(movement.to);
                    let card = if from == 0 && to == 0 {
                        0
                    } else {
                        LOGICAL_TO_CANONICAL[movement.card.suit() as usize] * 13
                            + movement.card.rank()
                    };
                    primitive.push([from, to, card]);
                }
                if !replay.is_win() {
                    return Err("native_replay_not_won");
                }
                if primitive.iter().any(|movement| (1..=4).contains(&movement[0])) {
                    return Ok(("unknown", "witness_uses_foundation_rollback", Vec::new()));
                }
                Ok(("win", "concrete_no_rollback_witness", primitive))
            }
            SearchResult::Unsolvable => Ok(("unknown", "raw_abstract_graph_exhausted_unproved", Vec::new())),
            SearchResult::Terminated => Ok(("unknown", "search_budget", Vec::new())),
            SearchResult::Crashed => Ok(("unknown", "engine_crashed", Vec::new())),
        }
    }));
    let (verdict, reason, primitive_moves) = match outcome {
        Ok(Ok(result)) => result,
        Ok(Err(reason)) => ("unknown", reason, Vec::new()),
        Err(_) => ("unknown", "engine_or_conversion_panic", Vec::new()),
    };
    json!({
        "id": job.id,
        "canonical_deal": job.cards.iter().map(|card| LOGICAL_TO_CANONICAL[card.suit() as usize] * 13 + card.rank()).collect::<Vec<_>>(),
        "exhausted_abstract_graph": reason == "raw_abstract_graph_exhausted_unproved",
        "verdict": verdict,
        "reason": reason,
        "elapsed_seconds": started.elapsed().as_secs_f64(),
        "visited_states": stats.visits.get(),
        "expanded_states": stats.unique.get(),
        "maximum_depth": stats.depth.get(),
        "native_replay_verified": verdict == "win",
        "allow_foundation_to_tableau": false,
        "search_allows_foundation_rollback": false,
        "acceptance_rule": "only concrete winning traces with no foundation-source moves",
        "abstract_move_dominance": false,
        "search_pruner": "NoPruner",
        "tableau_safety": "two-level: opposite >= rank-2; other same-color >= rank-3 (rank one-based)",
        "primitive_moves": primitive_moves,
    })
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args = Arc::new(Args::parse());
    if args.workers == 0 || args.workers > 64 {
        return Err("workers must be between 1 and 64".into());
    }
    let started = Instant::now();
    let (jobs_send, jobs_receive) = mpsc::sync_channel::<Job>(2 * args.workers);
    let jobs_receive = Arc::new(Mutex::new(jobs_receive));
    let (results_send, results_receive) = mpsc::sync_channel::<Value>(2 * args.workers);
    let writer = thread::spawn(move || -> Result<(), String> {
        let stdout = io::stdout();
        let mut output = BufWriter::new(stdout.lock());
        let mut counts = [0usize; 3];
        for result in results_receive {
            let index = match result["verdict"].as_str() {
                Some("win") => 0,
                Some("predicted_loss") => 1,
                _ => 2,
            };
            counts[index] += 1;
            serde_json::to_writer(&mut output, &result).map_err(|error| error.to_string())?;
            output.write_all(b"\n").map_err(|error| error.to_string())?;
            output.flush().map_err(|error| error.to_string())?;
        }
        eprintln!("{}", json!({"completed":counts.iter().sum::<usize>(),"wins":counts[0],"predicted_losses":counts[1],"unknown":counts[2],"elapsed_seconds":started.elapsed().as_secs_f64()}));
        Ok(())
    });
    let mut workers = Vec::new();
    for _ in 0..args.workers {
        let receiver = Arc::clone(&jobs_receive);
        let sender = results_send.clone();
        let arguments = Arc::clone(&args);
        workers.push(thread::Builder::new().stack_size(8 * 1024 * 1024).spawn(move || {
            loop {
                let job = match receiver.lock().unwrap().recv() {
                    Ok(job) => job,
                    Err(_) => break,
                };
                if sender.send(classify(job, &arguments)).is_err() {
                    break;
                }
            }
        })?);
    }
    drop(results_send);
    let input: Box<dyn BufRead> = match &args.input {
        Some(path) => Box::new(BufReader::new(File::open(path)?)),
        None => Box::new(BufReader::new(io::stdin())),
    };
    for (index, line) in input.lines().enumerate() {
        let line = line?;
        if line.trim().is_empty() {
            continue;
        }
        let parsed = serde_json::from_str(&line)?;
        let job = parse_job(parsed).map_err(|error| format!("input line {}: {error}", index + 1))?;
        jobs_send.send(job)?;
    }
    drop(jobs_send);
    for worker in workers {
        worker.join().map_err(|_| "worker thread crashed")?;
    }
    writer.join().map_err(|_| "writer thread crashed")?.map_err(|error| error.into())
}
