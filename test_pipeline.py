# SPDX-License-Identifier: GPL-3.0-or-later
"""Optional end-to-end checks using generated pages and an independent reader."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

try:
    from PIL import Image, ImageDraw, ImageFont
    from pypdf import PdfReader
except ImportError:
    PdfReader = None


@unittest.skipUnless(PdfReader, 'Install Pillow and pypdf for independent PDF tests')
class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        repo = self.root / 'checkout'
        repo.mkdir()
        for module in ('scan', 'blank.py', 'validation.py', 'documents.py'):
            shutil.copy(Path(__file__).with_name(module), repo)
        self.raw = self.root / 'raw'
        self.raw.mkdir()
        self.command = [repo / 'scan', '--from-batch', self.raw, '--expected-sheets', '2']
        self.manifest = self.root / 'manifest'
        digests = []
        for i, label in enumerate(('Alpha', 'Bravo', 'Charlie', 'Delta'), 1):
            image = Image.new('RGB', (1600, 900), 'white')
            draw = ImageDraw.Draw(image)
            font = ImageFont.load_default(size=54)
            for line, text in enumerate((label, 'Welcome to the library',
                                         'Welkom in de bibliotheek')):
                draw.text((80, 100 + line * 100), text, font=font, fill='black')
            path = self.raw / f'side-{i:04d}.png'
            image.save(path)
            digests.append(hashlib.sha256(path.read_bytes()).hexdigest())
        self.manifest.write_text('\n'.join(digests))

    def replay(self, *options):
        run = subprocess.run(self.command + list(options), capture_output=True,
                             check=True, text=True)
        return Path(run.stdout.splitlines()[0].removeprefix('Batch directory ')) / 'output'

    def test_split_merge_and_order(self):
        names = self.root / 'names.json'
        names.write_text('{"1":"One","2":"Two"}')
        split = self.replay('--manifest', self.manifest, '--start-sheets', '1,2',
                            '--names-file', names)
        merged = self.replay('--start-sheets', '1')
        self.assertEqual(len(list((merged / 'documents').glob('*.pdf'))), 1)
        self.assertEqual(json.loads((split / 'timings.json').read_text())['retained'], 4)

        def contents(path):
            return [(page.extract_text(), page.images[0].data)
                    for page in PdfReader(path, strict=True).pages]

        batch = contents(split / 'batch.pdf')
        self.assertEqual(len(batch), 4)
        for (text, _), label in zip(batch, ('Alpha', 'Bravo', 'Charlie', 'Delta')):
            self.assertIn(label, text)
        self.assertEqual(batch, contents(split / 'documents/One.pdf') +
                         contents(split / 'documents/Two.pdf'))
        self.assertEqual(batch, contents(merged / 'batch.pdf'))

    def test_dutch(self):
        if 'nld' not in subprocess.check_output(['tesseract', '--list-langs'], text=True).splitlines():
            self.skipTest('Dutch model not installed')
        for lang in ('nld', 'eng+nld'):
            output = self.replay('--language', lang)
            text = (output / 'batch.txt').read_text().lower()
            self.assertIn('bibliotheek', text)
            if lang == 'eng+nld':
                self.assertIn('library', text)
