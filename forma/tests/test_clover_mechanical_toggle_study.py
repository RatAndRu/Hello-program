"""Test the *ideal* eccentric drawing, not a functioning push mechanism."""
from pathlib import Path
import math
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from render_clover_mechanical_toggle_study import (  # noqa: E402
    draw_study, ideal_index_angle, ideal_pin,
)


class IdealMechanicalToggleStudyTests(unittest.TestCase):
    def test_assumed_half_turns_alternate_the_yoke_endpoints(self):
        # The 0.5 is an arbitrary unit for this abstract test, not a measured
        # battery-switch stroke. An actual indexing drive is not implemented.
        radius = 0.5
        samples = [ideal_pin(ideal_index_angle(n), radius) for n in range(4)]
        for n, (x, y) in enumerate(samples):
            with self.subTest(presses=n):
                self.assertAlmostEqual(x, -radius if n % 2 == 0 else radius)
                self.assertAlmostEqual(y, 0.0, places=12)
        self.assertAlmostEqual(samples[1][0] - samples[0][0], 2 * radius)

    def test_each_half_turn_has_one_monotonic_direction(self):
        radius = 3.0  # unitless demonstration only
        for turn in (0, 1):
            x = [ideal_pin(ideal_index_angle(turn) + math.pi * i / 100, radius)[0]
                 for i in range(101)]
            for a, b in zip(x, x[1:]):
                if turn == 0:
                    self.assertGreaterEqual(b, a)
                else:
                    self.assertLessEqual(b, a)
            self.assertAlmostEqual(abs(x[-1] - x[0]), 2 * radius)

    def test_transverse_slot_must_accommodate_the_pin_path(self):
        radius = 1.0
        for i in range(361):
            _, y = ideal_pin(math.radians(i), radius)
            self.assertLessEqual(abs(y), radius + 1e-12)
        # This is centerline travel only; real pin radius, clearance, assembly
        # and loads must be added when designing an actual slot.

    def test_invalid_ideal_inputs_rejected(self):
        for bad in (0, -1, math.inf, math.nan):
            with self.subTest(radius=bad), self.assertRaises(ValueError):
                ideal_pin(0, bad)
        for bad in (-1, 1.5, True):
            with self.subTest(presses=bad), self.assertRaises(ValueError):
                ideal_index_angle(bad)

    def test_illustration_renders(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "study.png"
            draw_study(output)
            with Image.open(output) as image:
                self.assertEqual(image.size, (1920, 1370))
                self.assertEqual(image.format, "PNG")
        # A render proves neither assembly nor automatic switching.


if __name__ == "__main__":
    unittest.main()
