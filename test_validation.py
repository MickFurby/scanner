# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic duplex fixtures. No scanner, Tesseract or private scans required."""
from contextlib import redirect_stderr
import hashlib
import io
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

from validation import validate_batch


def page(number):
    """One grayscale pixel identifying a known side."""
    def chunk(kind, data):
        return (struct.pack('>I', len(data)) + kind + data
                + struct.pack('>I', zlib.crc32(kind + data)))

    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(bytes([0, number])))
            + chunk(b'IEND', b''))


class Validation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raw = Path(tmp.name)
        self.files = [self.raw / f'side-{i:04d}.png' for i in range(1, 5)]
        for i, path in enumerate(self.files, 1):
            path.write_bytes(page(i))
        self.manifest = self.raw / 'expected.sha256'
        self.manifest.write_text(''.join(hashlib.sha256(page(i)).hexdigest() + '\n'
                                         for i in range(1, 5)))

    def test_ordered_pairs(self):
        self.assertEqual(validate_batch(self.raw, 2, self.manifest), self.files)

    def test_reversed_sheet(self):
        self.files[0].write_bytes(page(2))
        self.files[1].write_bytes(page(1))
        with self.assertRaisesRegex(ValueError, 'order'):
            validate_batch(self.raw, manifest=self.manifest)

    def test_duplicate_across_sheets(self):
        self.files[3].write_bytes(page(1))
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            validate_batch(self.raw, manifest=self.manifest)

    def test_repeat_blanks_recoverable(self):
        for path in self.files:
            path.write_bytes(page(255))
        warnings = io.StringIO()
        with redirect_stderr(warnings):
            self.assertEqual(validate_batch(self.raw), self.files)
        self.assertIn('Duplicate', warnings.getvalue())

    def test_missing_last_pair(self):
        self.files[-1].unlink()
        with self.assertRaisesRegex(ValueError, 'pairs'):
            validate_batch(self.raw)
        self.files[-2].unlink()
        with self.assertRaisesRegex(ValueError, 'sheets'):
            validate_batch(self.raw, expected_sheets=2)
        with self.assertRaisesRegex(ValueError, 'Manifest'):
            validate_batch(self.raw, manifest=self.manifest)

    def test_gap_with_even_count(self):
        self.files[1].rename(self.raw / 'side-0005.png')
        with self.assertRaisesRegex(ValueError, 'side-0002'):
            validate_batch(self.raw)

    def test_interrupted_then_retry(self):
        partial = self.raw / 'side-0005.png.part'
        partial.write_bytes(b'partial')
        before = {p: p.read_bytes() for p in self.raw.iterdir()}
        with self.assertRaisesRegex(ValueError, 'Unfinished'):
            validate_batch(self.raw)
        with tempfile.TemporaryDirectory() as new:
            for path in self.files:
                (Path(new) / path.name).write_bytes(path.read_bytes())
            self.assertEqual(len(validate_batch(new, manifest=self.manifest)), 4)
        self.assertEqual(before, {p: p.read_bytes() for p in self.raw.iterdir()})

    def test_corruption(self):
        data = page(1)
        for damaged in (b'', data[:-1], data + b'x', data[:16] + b'X' + data[17:]):
            self.files[0].write_bytes(damaged)
            with self.assertRaisesRegex(ValueError, 'corrupt'):
                validate_batch(self.raw)

    def test_invalid_manifest(self):
        for content in ('', 'malformed', ('0' * 64 + '\n') * 4):
            self.manifest.write_text(content)
            with self.assertRaises(ValueError):
                validate_batch(self.raw, manifest=self.manifest)


if __name__ == '__main__':
    unittest.main()
