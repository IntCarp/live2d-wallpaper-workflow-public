"""Synthetic cases only. Run with python -B -m unittest discover -s tests."""
import json
from pathlib import Path
import tempfile
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" /
                       "live2d-wallpaper-workflow" / "scripts"))
from check_workshop import review


class Cases(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.p = {"type": "scene", "file": "scene.json", "preview": "frame.gif",
                  "general": {"properties": {
                      "show": {"type": "bool", "value": False},
                      "amount": {"type": "slider", "min": 0, "max": 5, "step": 1,
                                 "value": 0, "condition": "!show.value"}}}}
        self.js = {"objects": []}
        self.art = self.folder / "frame.gif"
        self.art.write_bytes(bytes.fromhex("47494638396101000100800000000000ffffff"
                                           "2c00000000010001000002024401003b"))

    def check(self, mode="new", target=None, refs=()):
        (self.folder / "project.json").write_text(json.dumps(self.p), encoding="utf8")
        (self.folder / "scene.json").write_text(json.dumps(self.js), encoding="utf8")
        self.result = review(self.folder, mode, target, refs)
        return {finding[1] for finding in self.result["findings"]}

    def test_clean_zero_and_false(self):
        self.assertFalse(self.check())
        self.assertEqual(self.result["exit"], 0)

    def test_platform_flag(self):
        self.p["Approved"] = True
        self.assertIn("check-platform-marker-approved", self.check())
        self.assertEqual(self.result["exit"], 2)

    def test_targets(self):
        self.p["workshopid"] = "12345"
        self.assertIn("existing-publishing-identity", self.check())
        self.assertIn("update-target-mismatch", self.check("update", "12346"))
        self.assertFalse(self.check("update", "12345"))
        self.p["approved"] = True
        self.check("update", "12345")
        self.assertEqual(self.result["exit"], 1)
        self.assertTrue(json.loads((self.folder / "project.json").read_text())["approved"])

    def test_classification_needs_review(self):
        self.p["tags"] = ["A", "B"]
        self.assertIn("unusual-tags", self.check())
        self.assertEqual(self.result["exit"], 1)

    def test_pasted_code_and_genre(self):
        self.p["tags"] = ["Unspecified"]
        self.p["general"]["properties"]["note"] = {
            "type": "text", "text": "```html\n<p>Example</p>\n```"}
        self.assertTrue({"select-genre-in-editor", "check-pasted-code-block"} <= self.check())

    def test_rating_request_needs_context(self):
        self.p["description"] = "rate for rate"
        self.assertIn("check-rating-request", self.check())
        self.assertEqual(self.result["exit"], 1)

    def test_nested_duplicate(self):
        (self.folder / "project.json").write_text('{"x":{"foo":1,"Foo":2}}')
        self.assertEqual(review(self.folder)["exit"], 2)

    def test_missing_or_escaping(self):
        self.p["file"] = "../other.json"
        self.assertIn("unsafe-reference", self.check())
        self.p["file"] = "unknown.json"
        self.assertIn("missing-reference", self.check())

    def test_bad_range_and_condition(self):
        props = self.p["general"]["properties"]
        props["show"]["value"] = 1
        props["amount"].update(step=0, condition="lost.value")
        self.assertTrue({"bool-default", "slider-range", "check-condition"} <= self.check())

    def test_gif_shape_and_size(self):
        original = self.art.read_bytes()
        self.art.write_bytes(original[:6] + b"\x02" + original[7:])
        self.assertIn("gif-dimensions-or-trailer", self.check())
        self.art.write_bytes(original[:-1] + b"\x00" * 1_000_000 + b";")
        self.assertIn("preview-size", self.check())

    def test_disguised_binary(self):
        (self.folder / "texture.tex").write_bytes(b"MZ" + bytes(50))
        self.assertIn("executable-or-launcher", self.check())

    def test_secret_redacted(self):
        self.p["description"] = "password=placeholder-only"
        self.assertIn("possible-secret", self.check())
        self.assertNotIn("placeholder-only", json.dumps(self.result))

    def test_module_and_web_listener(self):
        self.js["script"] = "import * as demo from 'example'; window.wallpaperPropertyListener = {}"
        self.assertTrue({"confirm-built-in", "check-web-api-in-scene"} <= self.check())

    def test_web_only_navigation_and_external_route(self):
        (self.folder / "index.html").write_text("<iframe></iframe>")
        (self.folder / "notes.txt").write_text("SteamCMD")
        self.assertTrue({"web-navigation", "external-upload"} <= self.check())
        (self.folder / "index.html").write_text("window.location.replace('example')")
        self.assertIn("web-navigation", self.check())

    def test_comparison_redacts(self):
        with tempfile.TemporaryDirectory() as directory:
            ref = Path(directory) / "project.json"
            ref.write_text('{"title":"example-hidden","approved":true}')
            self.assertFalse(self.check(refs=[ref]))
            self.assertNotIn("example-hidden", json.dumps(self.result))
            self.assertNotIn("approved", json.dumps(self.result))

    def test_no_follow(self):
        with tempfile.TemporaryDirectory() as directory:
            other = Path(directory) / "other.txt"
            other.write_text("normal")
            link = self.folder / "note.txt"
            try:
                link.symlink_to(other)
            except OSError:
                # Some Windows environments deny real symlinks. Exercise the guard
                # separately, using a real file and a simulated link status.
                from unittest.mock import patch
                link.write_text("normal")
                with patch("check_workshop.linked", side_effect=lambda path: path == link):
                    self.assertIn("linked-path", self.check())
                return
            self.assertIn("linked-path", self.check())


if __name__ == "__main__":
    unittest.main()
