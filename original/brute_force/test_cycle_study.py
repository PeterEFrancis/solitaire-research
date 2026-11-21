"""Stock-pass counting, conditional numerators, and opt-in native semantics."""
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from brute_force.cycle_native import SOURCE, compiler_spec, generate_source, replace_once
from brute_force.cycle_study import cycle_curve, decode_cycles
from solitaire.player import PARAMETER_NAMES


class CycleStudyTests(unittest.TestCase):
    def test_later_passes_exclude_earlier_winners(self):
        rows, histogram = cycle_curve([1, 1, 2, 3], bytes([1, 0, 0, 1]))
        self.assertEqual([(r["deals_reaching"], r["wins"]) for r in rows], [(4, 2), (2, 1), (1, 1)])
        self.assertEqual([r["win_probability"] for r in rows], [0.5, 0.5, 1.0])
        self.assertEqual(sum(r["deals"] for r in histogram), 4)
        # Conditional success can fall when early winners leave the sample.
        falling, _ = cycle_curve([1, 2], bytes([1, 0]))
        self.assertEqual([r["win_probability"] for r in falling], [0.5, 0.0])

    def test_little_endian_and_move_budget_bound(self):
        raw = b"\x01\x00\xff\x00\x00\x01\xe9\x03"
        self.assertEqual(decode_cycles(raw, 4, 1000), [1, 255, 256, 1001])
        for bad, size in ((raw[:-1], 4), (raw, 3), (b"\x00\x00", 1), (struct.pack("<H", 1002), 1)):
            with self.subTest(raw=bad, sample_size=size), self.assertRaises(ValueError):
                decode_cycles(bad, size, 1000)

    def test_source_transformation_is_guarded_and_preserves_frozen_files(self):
        raw = SOURCE.read_bytes()
        source = raw.decode()
        generated = generate_source(source)
        self.assertEqual(SOURCE.read_bytes(), raw)
        self.assertIn("record_cycle_transition(state, choice->state)", generated)
        self.assertIn("cycles[2 * index + 1] = static_cast<uint8_t>(count >> 8)", generated)
        with self.assertRaisesRegex(ValueError, "already contains"):
            generate_source(generated)
        with self.assertRaisesRegex(ValueError, "found 0"):
            generate_source(source.replace("uint8_t last_model_foundation_cards = 0;", "uint8_t different = 0;"))


@unittest.skipUnless(os.environ.get("CYCLE_NATIVE_TESTS"), "set CYCLE_NATIVE_TESTS=1 for native cycle semantics")
class NativeCycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(prefix="cycle-native-tests-")
        cls.addClassCleanup(cls.directory.cleanup)
        directory = Path(cls.directory.name)
        generated = generate_source(SOURCE.read_text())
        generated = replace_once(generated, "private:\n", "public:\n")
        generated = replace_once(generated, "int main(int argc, char** argv)", "int native_cli_main(int argc, char** argv)")
        harness = r'''
int main() {
    std::array<double, kModelFeatureCount> weights{};
    weights[SAFE_FOUNDATION_INDEX] = 100;
    Solver solver(3, 1, true, true, 1, weights, -1, 0, false, 1, true);
    State recycle{};
    recycle.waste_size = 1;
    recycle.waste[0] = make_face_up(1); // A two cannot be played on an empty tableau.
    std::vector<Candidate> moves;
    solver.generate_successors(recycle, moves, false);
    std::cout << moves.size() << " " << int(moves[0].state.recycles) << " "
              << solver.last_model_cycles << "\n";
    solver.model_solves(recycle); // Only actual selected recycling increments.
    std::cout << solver.last_model_cycles << "\n";
    State draw{};
    draw.stock_size = 1; draw.stock[0] = 1;
    solver.model_solves(draw); // Reset each attempt, and drawing is not a new pass.
    std::cout << solver.last_model_cycles << "\n";
    State ace = recycle;
    ace.waste[0] = make_face_up(0);
    moves.clear(); solver.generate_successors(ace, moves, false);
    bool available_recycle = false;
    for (const Candidate& move : moves) {
        if (move.state.stock_size == 1 && move.state.waste_size == 0) available_recycle = true;
    }
    std::cout << available_recycle << " " << solver.last_model_cycles << "\n";
    solver.model_solves(ace); // Foundation move chosen despite legal recycle.
    std::cout << solver.last_model_cycles << " " << int(solver.last_model_foundation_cards) << "\n";
    Solver zero(3, 1, true, true, 0, weights, -1, 0, false, 1, true);
    zero.model_solves(recycle);
    std::cout << zero.last_model_cycles << "\n";
    State after = recycle;
    after.stock_size = 1; after.stock[0] = 1; after.waste_size = 0;
    solver.last_model_cycles = 255;
    solver.record_cycle_transition(recycle, after);
    std::cout << solver.last_model_cycles << "\n";
}
'''.replace("SAFE_FOUNDATION_INDEX", str(PARAMETER_NAMES.index("safe_foundation")))
        source = directory / "harness.cpp"
        source.write_text(generated + harness)
        cls.binary = directory / "harness"
        compiler, flags = compiler_spec()
        subprocess.run([*compiler, *flags, str(source), "-o", str(cls.binary)], check=True,
                       capture_output=True, text=True, timeout=180)

    def test_only_selected_recycles_count_and_counter_resets(self):
        result = subprocess.run([str(self.binary)], capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.splitlines(), ["1 0 1", "2", "1", "1 1", "1 1", "1", "256"])


if __name__ == "__main__":
    unittest.main()
