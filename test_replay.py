# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline smoke test using only synthetic white A4 sides."""
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
import zlib


def chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data)))


def white_page(width):
    header = struct.pack(">IIBBBBB", width, 3508, 8, 2, 0, 0, 0)
    rows = (b"\0" + b"\xff" * (3 * width)) * 3508
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class Replay(unittest.TestCase):
    def test_blank_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            scan = shutil.copy(Path(__file__).with_name("scan"), root)
            for module in ('validation.py', 'blank.py', 'documents.py', 'reliability.py'):
                shutil.copy(Path(__file__).with_name(module), root)
            raw = root / "raw"
            raw.mkdir()
            originals = {raw / "side-0001.png": white_page(2480),
                         raw / "side-0002.png": white_page(2464)}
            for path, data in originals.items():
                path.write_bytes(data)
            command = [scan, "--from-batch", raw]
            subprocess.run(command, check=True)
            output, = root.glob("scans/*/output")
            self.assertIn("All sides classified as blank", (output / "index.txt").read_text())
            self.assertFalse((output / "batch.pdf").exists())
            subprocess.run(command + ["--keep-blanks"], check=True)
            pdf, = root.glob("scans/*/output/batch.pdf")
            self.assertNotEqual(output, pdf.parent)
            self.assertIn(b"/Count 2", pdf.read_bytes())
            self.assertEqual(originals, {p: p.read_bytes() for p in raw.iterdir()})


if __name__ == "__main__":
    unittest.main()
