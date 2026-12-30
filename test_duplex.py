# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline integration tests. Only a fake scanner runs in a temporary checkout."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
DEVICE = 'fujitsu:ScanSnap iX2500:synthetic'
FAKE = r'''
set -eu
if [ "$1" = -f ]; then
    printf '%s\n' "$DEVICES"
    exit 0
fi
[ "$1" = -d ] && [ "$IX2500_SEQUENTIAL_DUPLEX" = 1 ] || exit 2
echo "$2" > selected
for arg in "$@"; do
    case "$arg" in --batch=*) raw=${arg%/*}; raw=${raw#--batch=};; esac
done
for n in 1 2 3 4 5 6; do
    echo "$n" > "$raw/side-000$n.png"
    if [ $((n % 2)) = 0 ]; then
        echo "iX2500: duplex pixels distinct" >&2
    fi
    echo "Scanned page $n. (scanner status = 5)" >&2
    if [ "$n" = 3 ] && [ "$FAIL" = jam ]; then
        echo 'Private device diagnostic' >&2
        exit 1
    fi
done
echo "check_for_cancel: ERROR: cannot cancel" >&2
echo "scanimage: sane_start: Document feeder out of documents" >&2
echo "Batch terminated, 6 pages scanned" >&2
'''


class DuplexTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ('duplex-batch.sh', 'reliability.py'):
            shutil.copy(ROOT / name, self.root)
        (self.root / 'ix2500.sh').write_text(FAKE)

    def acquire(self, name, devices=DEVICE, override='', fail=''):
        return subprocess.run(['sh', 'duplex-batch.sh', name], cwd=self.root,
                              env=dict(os.environ, DEVICES=devices, IX2500_DEVICE=override, FAIL=fail),
                              capture_output=True, text=True)

    def test_selection(self):
        for devices in ('', 'other', DEVICE + '\n' + DEVICE + '2'):
            self.assertNotEqual(self.acquire('run' + str(len(devices)), devices).returncode, 0)
            self.assertFalse((self.root / 'selected').exists())
        self.assertEqual(self.acquire('manual', '', DEVICE + '2').returncode, 0)
        self.assertEqual((self.root / 'selected').read_text().strip(), DEVICE + '2')

    def test_ten_simulated_batches(self):
        for n in range(10):
            result = self.acquire(f'batch {n}', 'other\n' + DEVICE)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('confirmed sides: 6', result.stdout)
            self.assertIn('rejected cancellations observed: 1', result.stdout)
            self.assertEqual((self.root / 'selected').read_text().strip(), DEVICE)

    def test_interruption_preserves_inputs(self):
        result = self.acquire('raw', fail='jam')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('new run', result.stderr)
        self.assertNotIn('Private device diagnostic', result.stderr)
        self.assertNotEqual(self.acquire('raw').returncode, 0)
        self.assertEqual(len(list((self.root / 'raw').glob('*.png'))), 3)
        self.assertEqual(self.acquire('retry').returncode, 0)

    def test_inconsistent_log(self):
        from reliability import Result, inspect_log
        self.assertEqual(self.acquire('raw').returncode, 0)
        log = self.root / 'raw/scan.log'
        text = log.read_text()
        for old, new in [('pixels distinct', 'pixels IDENTICAL'), ('6 pages', '4 pages'),
                         ('Scanned page 1', 'Scanned page 2'), ('duplex pixels', 'other'),
                         ('Document feeder out of documents', 'I/O error'), ('Batch terminated', 'missing')]:
            log.write_text(text.replace(old, new, 1))
            with self.subTest(old=old), self.assertRaises(ValueError):
                inspect_log(log, Result())

    def test_inconsistent_files(self):
        from reliability import check_files
        self.assertEqual(self.acquire('raw').returncode, 0)
        raw = self.root / 'raw'
        for side in (b'1\n', b''):
            (raw / 'side-0002.png').write_bytes(side)
            with self.assertRaises(ValueError):
                check_files(raw, 6)
        (raw / 'side-0002.png').write_text('2\n')
        (raw / 'side-0007.png.part').touch()
        with self.assertRaises(ValueError):
            check_files(raw, 6)


if __name__ == '__main__':
    unittest.main()
