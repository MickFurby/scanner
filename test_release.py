# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic snapshots. No local documents or credentials are needed."""
import unittest
from check_release import check


class Release(unittest.TestCase):
    def setUp(self):
        self.index = {'.gitignore': ('100644', 'rules'), 'scan': ('100755', 'source')}
        self.blobs = {'rules': b'/*\n!/.gitignore\n!/scan\n', 'source': b'print(1)'}

    def test_clean(self):
        check(self.index, self.blobs.__getitem__)

    def test_forced_paths(self):
        for path in ('scans/page.png', 'ocr.txt', '.env', 'build.log', 'unexpected.py'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                check({**self.index, path: ('100644', 'source')}, self.blobs.__getitem__)

    def test_symlink(self):
        self.index['scan'] = ('120000', 'source')
        with self.assertRaises(ValueError):
            check(self.index, self.blobs.__getitem__)

    def test_broad_exception(self):
        self.blobs['rules'] += b'!/*.py\n'
        with self.assertRaises(ValueError):
            check(self.index, self.blobs.__getitem__)

    def test_sensitive_payloads(self):
        for data in (b'ghp_' + b'x' * 32, b'/Users' + b'/example/path',
                     b'password=' + b'x' * 24, b'code\x00data'):
            self.blobs['source'] = data
            with self.assertRaises(ValueError):
                check(self.index, self.blobs.__getitem__)


if __name__ == '__main__':
    unittest.main()
