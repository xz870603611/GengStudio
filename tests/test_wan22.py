import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Sources/GengStudio/Engine"))
import wan22


class ShotTests(unittest.TestCase):
    def parse(self, **overrides):
        shot = {"seconds": 3, "source": "0.jpg", "prompt": " 转身 "}
        shot.update(overrides)
        return wan22.settings({"shots": [shot]})

    def test_packaged_and_absolute(self):
        img, seconds, text = self.parse()
        self.assertTrue(img.is_file())
        self.assertEqual((seconds, text), (3, "转身"))
        self.assertEqual(self.parse(source=str(img))[0], img)

    def test_refuse_missing_or_unsupported_inputs(self):
        for change in ({"seconds": 1}, {"seconds": 6}, {"seconds": 2.5},
                       {"source": ""}, {"source": "missing.png"},
                       {"source": "wan22.py"}, {"prompt": "  "}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.parse(**change)

    def test_all_durations_satisfy_temporal_stride(self):
        for seconds in range(2, 6):
            self.assertEqual(self.parse(seconds=seconds)[1] * wan22.FPS % 4, 0)
