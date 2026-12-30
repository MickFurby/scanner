# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the launcher without Tk, hardware or Finder."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import scanner_gui as gui


class Launcher(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name).resolve()
        self.output = root / 'scans' / 'batch one' / 'output'
        self.output.mkdir(parents=True)
        change_root = patch.object(gui, 'ROOT', root)
        change_root.start()
        self.addCleanup(change_root.stop)

    @patch('scanner_gui.subprocess.run')
    def test_success(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, f'Summary\nSaved {self.output}\n')
        self.assertEqual(gui.run_scan(True), self.output)
        self.assertEqual(run.call_args.args[0], [sys.executable, str(gui.ROOT / 'scan'), '--keep-blanks'])
        gui.open_output(self.output)
        run.assert_called_with(['/usr/bin/open', str(self.output)], check=True)

    @patch('scanner_gui.subprocess.run')
    def test_failed_scan(self, run):
        run.return_value = subprocess.CompletedProcess([], 1, '', 'private details')
        with self.assertRaises(RuntimeError) as error:
            gui.run_scan(False)
        self.assertNotIn('private details', str(error.exception))

    @patch('scanner_gui.subprocess.run')
    def test_refuses_redirect(self, run):
        link = self.output.parent.parent / 'link'
        link.symlink_to(self.output.parent)
        for target in (link / 'output', gui.ROOT / 'output', self.output.parent):
            with self.assertRaises(ValueError):
                gui.open_output(target)
        run.assert_not_called()

    @patch('scanner_gui.subprocess.run')
    def test_missing_summary(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, 'Done')
        with self.assertRaises(ValueError):
            gui.run_scan(False)


if __name__ == '__main__':
    unittest.main()
