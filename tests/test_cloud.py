import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

engine = Path(__file__).resolve().parents[1] / "Sources/GengStudio/Engine"
sys.path.insert(0, str(engine))
import cloud


class CloudTests(unittest.TestCase):
    def test_references(self):
        req = dict(seconds=4, idea="参考图片1的场景和图片2的人物",
                   references=[str(engine / "yard.jpg"), "asset://asset-abc"])
        data = cloud.payload(req)
        self.assertEqual(data["duration"], 4)
        self.assertEqual(data["content"][0]["text"], req["idea"])
        self.assertTrue(data["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(data["content"][2]["image_url"]["url"], "asset://asset-abc")
        self.assertEqual(data["content"][2]["role"], "reference_image")

    def test_invalid_inputs_not_sent(self):
        with patch.object(cloud, "api") as api:
            for args in (dict(seconds=3),dict(seconds=16),dict(references=["asset://abc"]*10),
                         dict(references=["asset://"]),dict(references=["/notfound.png"])):
                with self.assertRaises(ValueError):
                    cloud.create(dict(idea="demo", **args), "testing")
            api.assert_not_called()

    def test_download(self):
        replies = [{"id":"abc"}, {"status":"running"}, {"status":"succeeded",
                   "content":{"video_url":"https://example.invalid/result.mp4"}}]
        with tempfile.TemporaryDirectory() as tmp, patch.object(cloud, "api", side_effect=replies) as api, \
                patch.object(cloud.time, "sleep"), patch.object(cloud, "urlopen", return_value=io.BytesIO(b"test")):
            output = Path(tmp)/"video.mp4"
            cloud.create(dict(idea="demo",output=str(output)), "testing")
            self.assertEqual(output.read_bytes(), b"test")
            self.assertEqual(output.with_suffix(".ark-task.txt").read_text(), "abc")
            self.assertEqual(api.call_count, 3)
