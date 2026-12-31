# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic tests for preview rendering with no display or scanner."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

try:
    from PIL import Image
    from preview import Preview, badges, render, side_label, viewport
except ImportError as exc:
    raise unittest.SkipTest(f'Optional preview dependencies unavailable: {exc}')


class PreviewTests(unittest.TestCase):
    def test_rotation_fit_and_original(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'sample.png'
            sheet = Image.new('RGB', (100, 200), 'white')
            sheet.paste('red', (0, 0, 50, 100))
            sheet.save(path)
            original = path.read_bytes()
            for angle, corner in [(0, (1, 1)), (90, (98, 1)),
                                  (180, (48, 98)), (270, (1, 48))]:
                page = render(path, angle, (100, 100))
                self.assertEqual(page.size, (100, 50) if angle % 180 else (50, 100))
                self.assertEqual(page.getpixel(corner), (255, 0, 0))
            self.assertEqual(render(path, 90, (80, 40)).size, (80, 40))
            self.assertEqual(path.read_bytes(), original)

    def test_visible_only(self):
        self.assertEqual(list(viewport(125, 128, 3000)), [0, 1, 2])
        self.assertEqual(list(viewport(0, 126, 3000)), [0])
        self.assertEqual(list(viewport(125, 128, 2)), [0, 1])
        self.assertEqual(list(viewport(0, 128, 0)), [])

    def test_labels_and_badges(self):
        self.assertEqual(side_label(2), 'Sheet 2 · Front')
        self.assertEqual(side_label(3), 'Sheet 2 · Back')
        page = SimpleNamespace(excluded=True, blank=True, split=True)
        self.assertEqual([b[0] for b in badges(page)], ['Excluded', 'Blank', 'New document'])

    def test_keyboard_boundaries(self):
        events = []
        state = SimpleNamespace(selected=0, pages=[1, 2], on_select=events.append)
        Preview._step(state, -1)
        Preview._step(state, 1)
        self.assertEqual(events, [1])
