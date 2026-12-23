import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from headroom_press.core import compress_json, compress_text, count_tokens, main


def big_json(n=400):
    return json.dumps(
        [{"id": i, "title": "post number %d" % i, "body": "lorem ipsum " * 20}
         for i in range(n)]
    )


def big_text(n=600):
    lines = ["# Daily report"]
    for i in range(n):
        lines.append("worker %d finished task %d with status ok and no errors" % (i % 8, i))
    lines.append("ERROR final line with id 987654 must survive")
    return "\n".join(lines)


class JsonMode(unittest.TestCase):
    def test_saves_tokens_and_keeps_first(self):
        src = big_json()
        out = compress_json(src, 0.4)
        self.assertLess(count_tokens(out), count_tokens(src) * 0.6)
        self.assertIn('"id":0', out)
        self.assertIn("items: 400 total", out)

    def test_duplicates_counted(self):
        src = json.dumps([{"a": 1}] * 50 + [{"a": 2}])
        out = compress_json(src, 0.4)
        self.assertIn("duplicate", out)

    def test_long_strings_truncated_with_marker(self):
        src = json.dumps([{"body": "x" * 500}])
        out = compress_json(src, 0.4)
        self.assertIn("chars]", out)


class TextMode(unittest.TestCase):
    def test_saves_tokens_keeps_heading_and_tail(self):
        src = big_text()
        out = compress_text(src, 0.4)
        self.assertLess(count_tokens(out), count_tokens(src) * 0.6)
        self.assertIn("# Daily report", out)
        self.assertIn("987654", out)

    def test_duplicate_lines_marked(self):
        src = "\n".join(["same line here"] * 100 + ["unique tail line"])
        out = compress_text(src, 0.9)
        self.assertIn("[x100]", out)


class Cli(unittest.TestCase):
    def test_small_file_passthrough(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in.txt")
            dst = os.path.join(d, "out.txt")
            with open(src, "w") as f:
                f.write("hello world\n")
            sys.argv = ["headroom-press", src, dst]
            self.assertEqual(main(), 0)
            with open(dst) as f:
                self.assertEqual(f.read(), "hello world\n")

    def test_big_file_pressed(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in.json")
            dst = os.path.join(d, "out.txt")
            with open(src, "w") as f:
                f.write(big_json())
            sys.argv = ["headroom-press", src, dst, "--ratio", "0.25"]
            self.assertEqual(main(), 0)
            with open(dst) as f:
                out = f.read()
            self.assertIn("headroom JSON press", out)


if __name__ == "__main__":
    unittest.main()
