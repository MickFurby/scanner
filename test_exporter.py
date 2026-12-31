# SPDX-License-Identifier: GPL-3.0-or-later
"""Integration checks using synthetic private pages and real OCR."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

try:
    from PIL import Image, ImageDraw, ImageFont
    from pypdf import PdfReader
except ImportError:
    raise unittest.SkipTest('Export tests require Pillow and pypdf')

import exporter


class ExportTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.folder = self.root / 'output folder'
        self.folder.mkdir()

    def page(self, text, rotation=0):
        path = self.root / f'{text}.png'
        image = Image.new('RGB', (1200, 720), 'white')
        draw = ImageDraw.Draw(image)
        for y in range(100, 600, 160):
            draw.text((130, y), text, font=ImageFont.load_default(size=80), fill=(0, 25, 80))
        image.rotate(rotation, expand=True).save(path)
        return SimpleNamespace(path=path, rotation=rotation)

    def test_sorted_split_rotated_odd(self):
        one = self.page('ALPHA', 90)
        original = one.path.read_bytes()
        groups = [[self.page('BETA'), one], [self.page('GAMMA', 180)]]
        messages = []
        paths = exporter.export(groups, self.folder, 'My test', grey=True,
                                balance=True, deskew=True, progress=messages.append)
        self.assertTrue(messages)
        self.assertEqual([p.name for p in paths], ['My test-01.pdf', 'My test-02.pdf'])
        self.assertEqual(set(self.folder.iterdir()), set(paths))
        self.assertEqual(one.path.read_bytes(), original)
        for path, labels in zip(paths, [['BETA', 'ALPHA'], ['GAMMA']]):
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            pdf = PdfReader(path, strict=True)
            self.assertEqual(len(pdf.pages), len(labels))
            for page, expected in zip(pdf.pages, labels):
                self.assertIn(expected, page.extract_text().replace(' ', ''))
                image = page.images[0].image
                self.assertEqual(image.size, (1200, 720))
                self.assertEqual(image.mode, 'RGB')
                self.assertEqual(image.getchannel('R').tobytes(), image.getchannel('B').tobytes())

    def test_single_and_collision(self):
        groups = [[self.page('TEST')]]
        path, = exporter.export(groups, self.folder, 'Example')
        self.assertEqual(path.name, 'Example.pdf')
        original = path.read_bytes()
        with self.assertRaises(FileExistsError):
            exporter.export(groups, self.folder, 'Example')
        self.assertEqual(path.read_bytes(), original)

    def test_invalid_inputs(self):
        group = [self.page('DELTA')]
        for stem in ('', '../escape', '.hidden', 'a:b', 'name.pdf', 'x'*256):
            with self.subTest(stem=stem), self.assertRaises(ValueError):
                exporter.export([group], self.folder, stem)
        for groups in ([], [group, []]):
            with self.assertRaises(ValueError):
                exporter.export(groups, self.folder, 'Example')
        with patch.object(exporter, 'available_languages', return_value={'eng'}):
            with self.assertRaisesRegex(ValueError, 'nld'):
                exporter.export([group], self.folder, 'Example', language='eng+nld')
        self.assertFalse(list(self.folder.iterdir()))

    def test_late_collision_rolls_back(self):
        def collide(message):
            if message == 'Compressing images':
                (self.folder / 'Test-02.pdf').write_bytes(b'existing')

        page = self.page('TEST')
        with self.assertRaises(FileExistsError):
            exporter.export([[page], [page]], self.folder, 'Test', progress=collide)
        existing, = self.folder.iterdir()
        self.assertEqual(existing.read_bytes(), b'existing')


if __name__ == '__main__':
    unittest.main()
