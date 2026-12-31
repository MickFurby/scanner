# SPDX-License-Identifier: GPL-3.0-or-later
"""The window test runs only when explicitly requested on a Mac with a display."""
from pathlib import Path
import os
import tempfile
import time
import unittest
from unittest.mock import patch

import desktop
from test_replay import white_page


class LocalBatches(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        mock = patch.object(desktop, 'ROOT', self.base)
        mock.start()
        self.addCleanup(mock.stop)
        self.raw = self.base / 'scans/batch/raw'
        self.raw.mkdir(parents=True)

    def test_history(self):
        (self.base / 'scans/link').symlink_to(self.raw.parent)
        self.assertEqual(desktop.history(), [self.raw])
        with self.assertRaises(ValueError):
            desktop.load_batch(self.raw, lambda _: None)

    def test_capture(self):
        (self.base / 'ix2500-prefix').touch()
        (self.base / 'duplex-batch.sh').write_text(
            'mkdir "$1"\nsleep 0.5\ncp scans/batch/raw/*.png "$1/"\n')
        for n,w in enumerate((2464,2480),1):
            (self.raw / f'side-{n:04d}.png').write_bytes(white_page(w))
        messages = []
        editor = desktop.capture(messages.append)
        self.assertTrue(any('captured' in m for m in messages))
        self.assertTrue(all(p.blank and p.excluded for p in editor.pages))
        editor.toggle(1)
        self.assertEqual(len(editor.groups()[0]),1)
        self.assertEqual(len(desktop.history()),2)

    def test_interrupted(self):
        (self.base / 'ix2500-prefix').touch()
        (self.base / 'duplex-batch.sh').write_text('mkdir "$1"\nexit 1\n')
        with self.assertRaisesRegex(ValueError, 'interrupted'):
            desktop.capture(lambda _: None)
        self.assertTrue(self.raw.exists())

    @unittest.skipUnless(os.environ.get('SCANNER_WINDOW_TEST')=='1', 'Requires a desktop')
    def test_window(self):
        import tkinter as tk
        from PIL import Image, ImageDraw, ImageFont
        from pypdf import PdfReader
        from scanner_gui import Studio
        for i,word in enumerate(('First','Second','Third'),1):
            image = Image.new('RGB',(900,600),'white')
            ImageDraw.Draw(image).text((80,150),word,fill='black',font=ImageFont.load_default(size=72))
            image.save(self.raw / f'side-{i:04d}.png')
        (self.raw / 'side-0004.png').write_bytes(white_page(2480))
        before = [p.read_bytes() for p in sorted(self.raw.iterdir())]
        root = tk.Tk()
        self.addCleanup(root.destroy)
        app = Studio(root)
        self.addCleanup(app.pool.shutdown)
        errors = []
        root.report_callback_exception = lambda *args: errors.append(str(args[1]))
        def wait():
            limit = time.monotonic()+30
            while True:
                root.update()
                self.assertFalse(errors, errors)
                if not app.busy and not app.preview.loading and app.preview.timer is None:
                    break
                self.assertLess(time.monotonic(),limit)
                time.sleep(0.03)
        app.load(self.raw)
        wait()
        self.assertEqual(len(app.editor.pages),4,app.status.get())
        self.assertTrue(app.preview.cache[app.preview.target])
        self.assertTrue(app.editor.pages[3].excluded)
        app.select(3)
        app.tools['toggle'].invoke()
        app.tools['rotate'].invoke()
        app.tools['undo'].invoke()
        self.assertEqual(app.editor.pages[3].rotation,0)
        app.select(0)
        app.tools['down'].invoke()
        app.select(2)
        app.tools['split'].invoke()
        app.stem.set('Split')
        app.folder = self.base
        app.save.invoke()
        self.assertTrue(app.save.instate(['disabled']))
        wait()
        self.assertEqual(len(app.saved or []),2,app.status.get())
        pages = [p for pdf in app.saved for p in PdfReader(pdf).pages]
        self.assertEqual(len(pages),4)
        for page,label in zip(pages,['Second','First','Third']):
            self.assertIn(label,page.extract_text())
        app.save.invoke()
        wait()
        self.assertIn('exists',app.status.get())
        app.tools['split'].invoke()
        app.stem.set('Combined')
        app.save.invoke()
        wait()
        self.assertEqual(len(PdfReader(self.base/'Combined.pdf').pages),4)
        self.assertEqual(before,[p.read_bytes() for p in sorted(self.raw.iterdir())])
