"""Checks that can also run from an extracted source ZIP."""

import collections
import json
import math
import re
import struct
import unittest
from pathlib import Path
from urllib.parse import unquote

from tools.check_release import check_member

ROOT = Path(__file__).resolve().parents[1]


class EnclosureTests(unittest.TestCase):
    def test_mesh_topology_and_dimensions(self):
        bounds = {
            "Base": (130.6, 78.8, 18.0),
            "Cover": (130.6, 78.8, 21.5),
            "CornerBase": (18.2, 24.4, 18.0),
            "CornerCover": (18.2, 24.4, 21.5),
            "SampleBase": (18.4, 18.4, 18.0),
            "SampleCover": (18.4, 18.4, 21.5),
            "PortCheck": (77.4, 63.4, 21.5),
        }
        folder = ROOT / "enclosure/print"
        self.assertEqual({p.stem for p in folder.glob("*.stl")}, set(bounds))
        for name, expected in bounds.items():
            with self.subTest(part=name):
                path = folder / (name + ".stl")
                data = path.read_bytes()
                check_member(path.relative_to(ROOT).as_posix(), data)
                edges = collections.Counter()
                vertices = set()
                for face in struct.iter_unpack("<12fH", data[84:]):
                    a, b, c = face[3:6], face[6:9], face[9:12]
                    self.assertEqual(len({a, b, c}), 3)
                    vertices.update((a, b, c))
                    edges.update(((a, b), (b, c), (c, a)))
                for (a, b), count in edges.items():
                    self.assertEqual(count, 1)
                    self.assertEqual(edges[(b, a)], 1)
                for values, size in zip(zip(*vertices), expected):
                    self.assertTrue(all(map(math.isfinite, values)))
                    self.assertAlmostEqual(max(values) - min(values), size, delta=0.01)
                    self.assertAlmostEqual(min(values), 0, delta=0.01)

    def test_cad_metadata_and_renderings(self):
        cad = ROOT / "enclosure/cad/Galileo_Gen2_V6_1_3010.FCStd"
        images = list((ROOT / "enclosure/images").glob("*.png"))
        self.assertEqual(len(images), 5)
        for path in [cad, *images, ROOT / "samples/performance/fan.png"]:
            check_member(path.relative_to(ROOT).as_posix(), path.read_bytes())


class PublicationTests(unittest.TestCase):
    def test_public_file_filter(self):
        for bad in (".local/notes.md", "my.img.gz", "build/Blink.elf", "known_hosts",
                    "notes.log", "id_ed25519", "personal.key", "card-backup.img.sha256",
                    "inventory.txt", "out.zip", "other.csv", "cache/temp.exe"):
            with self.subTest(name=bad), self.assertRaises(ValueError):
                check_member(bad, b"private")
        private_address = ".".join(["192", "168", "0", "5"])
        for value in (private_address, "ghp_" + "x" * 40, "password" + " = 'demo'",
                      "ssh-ed25519 " + "A" * 40, "D:" + "/Users/example/file"):
            with self.assertRaises(ValueError):
                check_member("file.py", value.encode("ascii"))

    def test_vscode_tasks(self):
        cfg = json.loads((ROOT / ".vscode/tasks.json").read_text(encoding="utf-8"))
        inputs = {option["id"] for option in cfg["inputs"]}
        labels = set()
        for task in cfg["tasks"]:
            self.assertNotIn(task["label"], labels)
            labels.add(task["label"])
            args = task["args"]
            path = args[args.index("-File") + 1].replace("${workspaceFolder}/", "")
            self.assertTrue((ROOT / path).is_file(), path)
            if "-Upload" in args:
                self.assertIn("replaces", task["label"])
            if task.get("group", {}).get("isDefault"):
                self.assertNotIn("-Upload", args)
                self.assertNotIn("-EnableConsole", args)
            for arg in args:
                for ref in re.findall(r"\$\{input:(\w+)\}", arg):
                    self.assertIn(ref, inputs)

    def test_markdown_links_and_images(self):
        pages = list(ROOT.glob("*.md"))
        for folder in ("docs", "enclosure", "tools", ".github"):
            pages.extend((ROOT / folder).rglob("*.md"))
        for path in ("README.md", "README.en.md", "CONTRIBUTING.md", "enclosure/README.md"):
            self.assertIn(ROOT / path, pages)
        for page in pages:
            text = page.read_text(encoding="utf-8")
            paths = re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'<img [^>]*src="([^"]+)"', text)
            for url in paths:
                if url.startswith("https://"):
                    continue
                with self.subTest(page=page.name, url=url):
                    raw, _, anchor = unquote(url).partition("#")
                    target = (page.parent / raw).resolve() if raw else page
                    self.assertTrue(target.is_relative_to(ROOT), url)
                    self.assertTrue(target.exists(), url)
                    for p in [target, *target.parents]:
                        if p == ROOT:
                            break
                        self.assertIn(p.name, {item.name for item in p.parent.iterdir()}, url)
                    if anchor:
                        titles = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.M)
                        slugs = {re.sub(r"[^\w -]", "", t.lower()).replace(" ", "-") for t in titles}
                        self.assertIn(anchor, slugs)


if __name__ == "__main__":
    unittest.main()
