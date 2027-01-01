import json
import tempfile
import unittest
from pathlib import Path

from subtitle_studio import Cue, Word, export_files, group_words, parse_srt_vtt


class SubtitleStudioTests(unittest.TestCase):
    def test_groups_by_punctuation_and_max_chars(self):
        words = [
            Word("Hello", 0.0, 0.3), Word("world.", 0.31, 0.7),
            Word("This", 0.8, 1.0), Word("is", 1.01, 1.1), Word("long", 1.2, 1.5),
        ]
        cues = group_words(words, max_chars=42, pause_gap=0.65)
        self.assertEqual([c.en for c in cues], ["Hello world.", "This is long"])
        self.assertAlmostEqual(cues[0].start, 0.0)
        self.assertAlmostEqual(cues[0].end, 0.7)

    def test_groups_on_pause(self):
        cues = group_words([Word("One", 0, .2), Word("Two", 1.2, 1.5)], pause_gap=.5)
        self.assertEqual(len(cues), 2)

    def test_parse_srt(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.srt"
            path.write_text("1\n00:00:01,000 --> 00:00:02,500\nHello world.\n", encoding="utf-8")
            cues = parse_srt_vtt(path)
            self.assertEqual(cues[0].en, "Hello world.")
            self.assertEqual(cues[0].start, 1.0)
            self.assertEqual(cues[0].end, 2.5)

    def test_parse_webvtt_short_timestamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.vtt"
            path.write_text("WEBVTT\\n\\n00:01.000 --> 00:02.500\\nHello from VTT.\\n", encoding="utf-8")
            cues = parse_srt_vtt(path)
            self.assertEqual(cues[0].start, 1.0)
            self.assertEqual(cues[0].end, 2.5)

    def test_plain_text_does_not_invent_timestamps(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.txt"
            path.write_text("First sentence. Second sentence.", encoding="utf-8")
            cues = parse_srt_vtt(path)
            self.assertTrue(all(c.start is None and c.end is None for c in cues))
            srt, json_path = export_files(cues, Path(tmp) / "out")
            self.assertEqual(srt.read_text(encoding="utf-8"), "")
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertIsNone(payload["cues"][0]["start"])

    def test_export_bilingual_srt_and_word_json(self):
        cue = Cue(1.0, 2.0, "Good morning.", "Chào buổi sáng.",
                  [Word("Good", 1.0, 1.3), Word("morning.", 1.3, 2.0)])
        with tempfile.TemporaryDirectory() as tmp:
            srt, js = export_files([cue], Path(tmp))
            self.assertIn("Good morning. | Chào buổi sáng.", srt.read_text(encoding="utf-8"))
            data = json.loads(js.read_text(encoding="utf-8"))
            self.assertEqual(len(data["cues"][0]["words"]), 2)


if __name__ == "__main__":
    unittest.main()
