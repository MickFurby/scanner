# SPDX-License-Identifier: GPL-3.0-or-later
"""Metadata-only editing tests using synthetic paths."""
from pathlib import Path
import unittest

from editor import Editor


class Editing(unittest.TestCase):
    def setUp(self):
        self.editor = Editor(['one.png', 'two.png', 'three.png', 'four.png'], blanks=[1])

    def order(self):
        return [[p.original for p in group] for group in self.editor.groups()]

    def test_restore_blank_after_move(self):
        e = self.editor
        self.assertEqual(self.order(), [[0, 2, 3]])
        selected = e.move(1, 2)
        self.assertEqual(selected, 3)
        e.toggle(selected)
        self.assertTrue(e.pages[selected].blank)
        self.assertEqual(e.pages[selected].path, Path('two.png'))
        self.assertEqual(self.order(), [[0, 2, 3, 1]])
        e.toggle(0)
        self.assertFalse(e.pages[0].blank)
        e.toggle(0)
        self.assertEqual(self.order(), [[0, 2, 3, 1]])

    def test_rotation_and_undo(self):
        e = self.editor
        for angle in (90, 180, 270, 0):
            e.rotate(2)
            self.assertEqual(e.groups()[0][1].rotation, angle)
        e.undo()
        self.assertEqual(e.pages[2].rotation, 270)

    def test_split_merge_and_excluded_document_starts(self):
        e = self.editor
        e.split(2)
        self.assertEqual(self.order(), [[0], [2, 3]])
        e.toggle(2)
        self.assertEqual(self.order(), [[0], [3]])
        e.split(3)
        self.assertEqual(self.order(), [[0], [3]])
        e.split(3)
        e.split(2)
        self.assertEqual(self.order(), [[0, 3]])

    def test_mixed_operations_undo_and_no_ops(self):
        e = self.editor
        snapshots = []
        for edit in (lambda: e.rotate(3), lambda: e.toggle(1),
                     lambda: e.split(3), lambda: e.move(3, -2)):
            snapshots.append(e.pages.copy())
            edit()
        self.assertEqual(self.order(), [[0], [3, 1, 2]])
        e.split(0)
        self.assertEqual(e.move(0, -1), 0)
        self.assertEqual(e.move(3, 1), 3)
        for previous in reversed(snapshots):
            self.assertTrue(e.undo())
            self.assertEqual(e.pages, previous)
        self.assertFalse(e.undo())

    def test_marker_moved_to_first_page_can_be_cleared(self):
        e = self.editor
        e.split(3)
        self.assertEqual(e.move(3, -9), 0)
        self.assertTrue(e.pages[0].split)
        e.split(0)
        self.assertFalse(e.pages[0].split)
        self.assertEqual(e.move(0, 8), 3)
        self.assertEqual(self.order(), [[0, 2, 3]])

    def test_empty_export_rejected_but_restorable(self):
        for e in (Editor([]), Editor(['blank.png'], blanks=[0])):
            with self.assertRaises(ValueError):
                e.groups()
        e.toggle(0)
        self.assertEqual(e.groups(), [e.pages])

    def test_invalid_selection_cannot_change_last_page(self):
        e = self.editor
        for i in (-1, len(e.pages)):
            for edit in (e.rotate, e.toggle, e.split, lambda j: e.move(j, -1)):
                with self.assertRaises(IndexError):
                    edit(i)
        with self.assertRaises(TypeError):
            e.move(0, 0.5)
        self.assertEqual(len(e.pages), 4)
        self.assertFalse(e.undo())
        with self.assertRaises(ValueError):
            Editor(['only.png'], blanks=[1])


if __name__ == '__main__':
    unittest.main()
