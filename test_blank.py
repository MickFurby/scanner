# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the real JPEG compression and blank filter on synthetic A4 pages."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from blank import looks_blank


class BlankTests(unittest.TestCase):
    def is_blank(self, rectangles, width=2480):
        with tempfile.TemporaryDirectory() as folder:
            jpg = Path(folder) / 'page.jpg'
            with (Path(folder) / 'page.ppm').open('wb') as image:
                image.write(f'P6\n{width} 3508\n255\n'.encode())
                white = b'\xff' * width * 3
                for y in range(3508):
                    row = white
                    for left, top, w, h, colour in rectangles:
                        if top <= y < top + h:
                            row = row[:left*3] + bytes(colour)*w + row[(left+w)*3:]
                    image.write(row)
            subprocess.run(['cjpeg', '-quality', '55', '-optimize', '-outfile', jpg,
                            image.name], check=True)
            return looks_blank(jpg)

    def test_blank_and_unknown_size(self):
        self.assertTrue(self.is_blank([], width=2464))
        self.assertFalse(self.is_blank([], width=2304))

    def test_faint_pencil(self):
        # Thin, light capital H in the margin.
        ink = (230, 230, 230)
        self.assertFalse(self.is_blank([(20, 24, 4, 88, ink), (60, 24, 4, 88, ink),
                                        (20, 64, 44, 4, ink)]))

    def test_stamp(self):
        ink = (255, 192, 192)
        self.assertFalse(self.is_blank([(160, 200, 180, 16, ink), (160, 320, 180, 16, ink),
                                        (160, 200, 16, 120, ink), (332, 200, 16, 120, ink)]))

    def test_diffuse_bleed_through(self):
        self.assertTrue(self.is_blank([(420, y, 1080, 36, (238, 238, 238))
                                       for y in range(200, 1600, 120)]))


if __name__ == '__main__':
    unittest.main()
