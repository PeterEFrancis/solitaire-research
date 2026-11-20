"""Guarded isolated observation telemetry and opt-in native parity tests."""

import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from brute_force.progress_native import SOURCE, build_binary, generate_source, replace_once
from solitaire.player import PARAMETER_NAMES


class ProgressBuilderTests(unittest.TestCase):
    def test_transformation_is_guarded_and_preserves_frozen_source(self):
        original = SOURCE.read_bytes()
        generated = generate_source(original.decode())
        self.assertEqual(SOURCE.read_bytes(), original)
        self.assertIn("observe_exposed_cards(state)", generated)
        self.assertIn("--benchmark-observed", generated)
        with self.assertRaisesRegex(ValueError, "already contains"):
            generate_source(generated)
        with self.assertRaisesRegex(ValueError, "found 0"):
            generate_source(original.decode().replace("uint8_t last_model_foundation_cards = 0;", "uint8_t last_model_foundation_cards = 1;"))
        with self.assertRaisesRegex(ValueError, "found 2"):
            replace_once("xx", "x", "y")

    def test_build_refuses_overwriting_frozen_source(self):
        with self.assertRaisesRegex(ValueError, "distinct paths"):
            build_binary(SOURCE)


@unittest.skipUnless(os.environ.get("PROGRESS_NATIVE_TESTS") or os.environ.get("NATIVE_SOLVER_TEST_BINARY"),
                     "set PROGRESS_NATIVE_TESTS=1 to compile and test observation telemetry")
class ProgressNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(prefix="progress-native-tests-")
        cls.addClassCleanup(cls.directory.cleanup)
        directory = Path(cls.directory.name)
        cls.binary = directory / "observed"
        cls.original_digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        cls.manifest = build_binary(cls.binary)
        compiler, flags = cls.manifest["compiler"]["command"], cls.manifest["flags"]
        cls.baseline = directory / "baseline"
        subprocess.run([*compiler, *flags, str(SOURCE), "-o", str(cls.baseline)],
                       check=True, capture_output=True, text=True, timeout=180)
        generated = Path(cls.manifest["generated_source"]["path"]).read_text()
        generated = replace_once(generated, "private:\n", "public:\n")
        generated = replace_once(generated, "int main(int argc, char** argv)", "int native_cli_main(int argc, char** argv)")
        harness_source = directory / "harness.cpp"
        harness_source.write_text(generated + r'''
int main() {
    std::array<double, kModelFeatureCount> weights{};
    Solver solver(3, 3, true, true, 1, weights, 0, 0, false, 1, false);
    State state{};
    state.foundations = {1, 0, 1, 0};
    state.stock_size = 4;
    state.stock[0] = 1; state.stock[1] = 2;
    state.stock[2] = 3; state.stock[3] = 4;
    state.waste_size = 2;
    state.waste[0] = make_face_up(7); state.waste[1] = make_face_up(8);
    state.tableau[0].size = 2;
    state.tableau[0].cards[0] = 5; state.tableau[0].cards[1] = make_face_up(9);
    state.tableau[1].size = 2;
    state.tableau[1].cards[0] = 10; state.tableau[1].cards[1] = make_face_up(11);
    auto count = [](const Solver& s) { return __builtin_popcountll(s.observed_cards_mask_); };
    // A custom initial state's buried waste is not assumed known.
    solver.observe_exposed_cards(state);
    std::cout << count(solver) << "\n";
    // Seeing that buried card previously preserves its identity in memory.
    State earlier = state; earlier.waste_size = 1;
    solver.observe_exposed_cards(earlier);
    solver.observe_exposed_cards(state);
    std::cout << count(solver) << "\n";
    uint64_t remembered = solver.observed_cards_mask_;
    std::vector<Candidate> moves;
    solver.generate_successors(state, moves, false);
    solver.observe_exposed_cards(moves[0].state);
    std::cout << count(solver) << "\n";
    bool reveal_verified = false, relocation_verified = false;
    for (const Candidate& move : moves) {
        solver.observed_cards_mask_ = remembered;
        solver.observe_exposed_cards(move.state);
        if (move.state.foundations[3] == 1) reveal_verified = count(solver) == 7;
        if (move.state.waste_size == 1 && move.state.tableau[2].size == 1) {
            relocation_verified = count(solver) == 6;
        }
    }
    std::cout << reveal_verified << " " << relocation_verified << "\n";
    // model_solves resets memory: only initial top waste plus the new draw.
    solver.is_solvable(state);
    std::cout << int(solver.last_model_observed_cards) << " " << solver.model_cutoffs << "\n";
    State won{}; won.foundations = {3, 3, 3, 3};
    solver.is_solvable(won);
    std::cout << int(solver.last_model_observed_cards) << "\n";
    solver.is_solvable(state);
    std::cout << int(solver.last_model_observed_cards) << "\n";

    // Draw three observes just the exposed packet top. Playing it reveals
    // the previously unseen card directly underneath it in waste.
    Solver packet(3, 1, true, true, 1, weights, -1, 0, false, 3, true);
    State packet_state{};
    packet_state.tableau[0].size = 1;
    packet_state.tableau[0].cards[0] = make_face_up(11);
    packet_state.stock_size = 11;
    const uint8_t stock[] = {1, 2, 3, 4, 5, 6, 7, 8, 0, 9, 10};
    std::copy(std::begin(stock), std::end(stock), packet_state.stock.begin());
    packet.observe_exposed_cards(packet_state);
    std::cout << count(packet);
    moves.clear(); packet.generate_successors(packet_state, moves, false);
    packet_state = moves[0].state;
    packet.observe_exposed_cards(packet_state);
    std::cout << " " << count(packet);
    moves.clear(); packet.generate_successors(packet_state, moves, false);
    bool found = false;
    for (const Candidate& move : moves) {
        if (move.state.foundations[0] == 1) {
            packet_state = move.state; found = true; break;
        }
    }
    if (!found) return 2;
    packet.observe_exposed_cards(packet_state);
    std::cout << " " << count(packet) << "\n";

    // A fixed packet drawn, recycled, and drawn again exposes no new card.
    State cycle{};
    cycle.tableau[0].size = 1; cycle.tableau[0].cards[0] = make_face_up(11);
    cycle.stock_size = 3; cycle.stock[0] = 0; cycle.stock[1] = 1; cycle.stock[2] = 2;
    packet.observed_cards_mask_ = 0;
    packet.observe_exposed_cards(cycle);
    for (int step = 0; step < 3; ++step) {
        moves.clear(); packet.generate_successors(cycle, moves, false);
        cycle = moves[0].state;
        packet.observe_exposed_cards(cycle);
        std::cout << count(packet) << (step == 2 ? "\n" : " ");
    }
}
''', encoding="utf-8")
        cls.harness = directory / "harness"
        subprocess.run([*compiler, *flags, str(harness_source), "-o", str(cls.harness)],
                       check=True, capture_output=True, text=True, timeout=180)

    def test_observed_count_includes_memory_and_foundations_and_reveals_once(self):
        result = subprocess.run([str(self.harness)], check=True, capture_output=True, text=True)
        self.assertEqual(result.stdout.splitlines(), ["5", "6", "7", "1 1", "6 1", "12", "6", "1 2 3", "2 2 2"])

    def test_manifest_fingerprints_frozen_generated_and_builder_sources(self):
        self.assertEqual(hashlib.sha256(SOURCE.read_bytes()).hexdigest(), self.original_digest)
        for field in ("source", "generated_source", "binary", "builder"):
            record = self.manifest[field]
            self.assertEqual(hashlib.sha256(Path(record["path"]).read_bytes()).hexdigest(), record["sha256"])

    def benchmark(self, directory, options=(), threads=1, binary=None, steps=120):
        binary = self.binary if binary is None else binary
        output = Path(directory) / "wins.u8"
        foundations = Path(directory) / "foundations.u8"
        command = [str(Path(binary).resolve()), "--n", "4", "--model-only",
                   "--benchmark-deals", "64", "--benchmark-seed", "20260925",
                   "--model-max-steps", str(steps), "--threads", str(threads),
                   "--benchmark-outcomes", str(output),
                   "--benchmark-foundations", str(foundations), *options]
        result = subprocess.run(command, check=True, capture_output=True, text=True)
        fields = dict(line.split(" ", 1) for line in result.stdout.splitlines())
        return fields, output.read_bytes(), foundations.read_bytes()

    def test_observed_output_preserves_play_and_indexed_thread_order_for_all_rules(self):
        profiles = ((1, 3, True), (1, -1, True), (3, 3, True), (3, -1, True), (1, 0, False))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observed.u8"
            for draw, recycles, split in profiles:
                options = ["--draw-count", str(draw), "--max-recycles", str(recycles)]
                if not split:
                    options.append("--no-tableau-splitting")
                with self.subTest(draw=draw, recycles=recycles, splitting=split):
                    baseline = self.benchmark(directory, options, binary=self.baseline)
                    plain = self.benchmark(directory, options)
                    self.assertEqual(baseline[1:], plain[1:])
                    recorded = self.benchmark(directory, [*options, "--benchmark-observed", str(path)])
                    observed = path.read_bytes()
                    parallel = self.benchmark(directory, [*options, "--benchmark-observed", str(path)], threads=3)
                    self.assertEqual(plain[1:], recorded[1:])
                    self.assertEqual(recorded[1:], parallel[1:])
                    self.assertEqual(observed, path.read_bytes())
                    self.assertEqual(len(observed), 64)
                    self.assertTrue(all(4 <= count <= 16 for count in observed))
                    for count, foundation, win in zip(observed, recorded[2], recorded[1]):
                        self.assertGreaterEqual(count, foundation)
                        if win:
                            self.assertEqual(count, 16)
                    for name in ("model_wins", "model_steps", "model_foundation_cards", "model_cutoffs"):
                        self.assertEqual(plain[0][name], recorded[0][name])
                        self.assertEqual(baseline[0][name], recorded[0][name])
                    self.assertEqual(recorded[0]["benchmark_observed_bytes"], "64")
                    # Four initially face-up cards and one exposed waste top:
                    # drawing three must not incorrectly add all three cards.
                    weights = ["0"] * len(PARAMETER_NAMES)
                    weights[PARAMETER_NAMES.index("stock_action")] = "1000000"
                    self.benchmark(directory, [*options, "--benchmark-observed", str(path),
                                              "--model-weights", ",".join(weights)], steps=1)
                    self.assertEqual(path.read_bytes(), bytes([5]) * 64)

    def test_observed_output_rejects_incompatible_modes_and_colliding_paths(self):
        base = [str(self.binary), "--n", "4", "--benchmark-observed", "unused"]
        valid_mode = ["--model-only", "--benchmark-deals", "1", "--max-recycles", "0"]
        invalid = [
            [], ["--benchmark-deals", "1", "--max-recycles", "0"],
            ["--model-only", "--max-recycles", "0"],
            [*valid_mode, "--disable-model"],
            [*valid_mode, "--draw-count", "2"],
            [*valid_mode, "--max-recycles", "-2"],
            [*valid_mode, "--stock-as-reserve"],
            [*valid_mode, "--collapse-stock-order"],
            [*valid_mode, "--check-stock-orders", "1"],
            [*valid_mode, "--verify-stock-order", "unused"],
            [*valid_mode, "--benchmark-outcomes", "unused"],
            [*valid_mode, "--benchmark-foundations", "unused"],
            [*valid_mode, "--benchmark-observed", ""],
        ]
        for options in invalid:
            with self.subTest(options=options):
                result = subprocess.run(base + options, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
