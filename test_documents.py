# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic OCR and sheet indices for document review."""
import argparse
import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from documents import add_document_options, document_groups


class Documents(unittest.TestCase):
    def setUp(self):
        self.parser = argparse.ArgumentParser()
        add_document_options(self.parser)
        self.pages = ['Page 1 of 2', 'Page 2 of 2', 'Page 1 of 3', '',
                      'Continuation', 'Page 1 of 1', '', '', 'Unmarked', '']
        self.kept = [0, 1, 2, 4, 5, 8]

    def groups(self, *args):
        return document_groups(len(self.pages), self.kept, self.pages,
                               self.parser.parse_args(args))

    def test_default_preserves_single_document(self):
        self.assertEqual(self.groups(), [('Review - pages 0001-0006.pdf', self.kept)])

    def test_auto_split_never_separates_sheet(self):
        groups = self.groups('--auto-split')
        self.assertEqual(groups, [('Review - pages 0001-0002.pdf', [0, 1]),
                                  ('Review - pages 0003-0005.pdf', [2, 4, 5]),
                                  ('Review - pages 0006-0006.pdf', [8])])
        self.assertEqual(sum([indices for _, indices in groups], []), self.kept)

    def test_dutch_and_ambiguous_references(self):
        self.pages[2] = 'See page 1 of 2 for details'
        self.pages[4] = 'Some text\nPagina 1 van 3'
        self.assertEqual(self.groups('--auto-split')[0][1], [0, 1, 2])

    def test_manual_correction(self):
        self.assertEqual(self.groups('--start-sheets', '1'), self.groups())
        self.assertEqual(self.groups('--start-sheets', '1,3')[1][1], [4, 5, 8])
        with self.assertRaises(ValueError):
            self.groups('--start-sheets', '1,6')
        for invalid in ('0', '1,1', '1,3,2', '2'):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                self.groups('--start-sheets', invalid)

    def test_private_names(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'names.json'
            path.write_text('{"1":"First","2":"Second"}')
            groups = self.groups('--start-sheets', '1,2', '--names-file', str(path))
            self.assertEqual(groups[0], ('First.pdf', [0, 1]))
            self.assertEqual(self.groups('--auto-split', '--names-file', str(path))[1][0],
                             'Review - Second.pdf')
            with self.assertRaises(ValueError):
                self.groups('--names-file', str(path))
            path.write_text('{"1":"First","2":"first"}')
            with self.assertRaises(ValueError):
                self.groups('--start-sheets', '1,2', '--names-file', str(path))
            for invalid in ('{"1":"../escape"}', '{"1":"/absolute"}', '{"1":"a:b"}',
                            '{"1":"file.pdf"}', '{"1":"A","1":"B"}', '[]'):
                path.write_text(invalid)
                with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                    self.groups('--names-file', str(path))

    def test_no_retained_pages(self):
        self.kept = []
        self.assertEqual(self.groups('--auto-split'), [])


if __name__ == '__main__':
    unittest.main()
