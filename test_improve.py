# SPDX-License-Identifier: GPL-3.0-or-later
"""Optional offline synthetic chart tests."""
from pathlib import Path
import tempfile
import unittest

try:
    from PIL import Image, ImageDraw
except ImportError:
    raise unittest.SkipTest('Offline image experiments require Pillow')

from improve import convert, correction, neutralise


def chart(paper=(245, 245, 245)):
    image = Image.new('RGB', (720, 960), paper)
    pen = ImageDraw.Draw(image)
    for y in range(100, 860, 40):
        for x in range(70, 660, 70):
            pen.rectangle((x, y, x+45, y+6), fill='black')
    for x, y in ((5, 5), (714, 5), (5, 954), (714, 954)):
        pen.rectangle((x-3, y-3, x+3, y+3), fill='red')
    return image


class ImageTests(unittest.TestCase):
    def test_balance(self):
        front, back = chart((249, 244, 211)), chart((214, 243, 246))
        for image in (front, back):
            self.assertEqual(neutralise(image).getpixel((10, 20)), (245, 245, 245))
        with self.assertRaises(ValueError):
            neutralise(chart((100, 100, 100)))

    def test_deskew(self):
        for tilt in (-2.5, 0, 1.7):
            image = chart().rotate(tilt, expand=True, fillcolor='white')
            self.assertAlmostEqual(correction(image), -tilt, delta=0.15)
        self.assertEqual(correction(Image.new('RGB', (180, 200), 'white')), 0)

    def test_private_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'chart.png'
            target = Path(folder) / 'copy.png'
            chart().rotate(2, expand=True, fillcolor='white').save(source, dpi=(300, 300))
            original = source.read_bytes()
            convert(source, target, balance=True, deskew=True)
            with Image.open(target) as image:
                self.assertEqual(correction(image), 0)
                self.assertAlmostEqual(image.info['dpi'][0], 300, delta=0.1)
                for x in (0, image.width - 100):
                    for y in (0, image.height - 100):
                        corner = image.crop((x, y, x+100, y+100))
                        self.assertTrue(any(r > 200 and g < 50 for r, g, b in corner.get_flattened_data()))
            with self.assertRaises(FileExistsError):
                convert(source, source)
            grey = Path(folder) / 'grey.png'
            convert(source, grey, grey=True)
            with Image.open(grey) as image:
                self.assertEqual(image.mode, 'L')
                with Image.open(source) as before:
                    self.assertEqual(image.tobytes(), before.convert('L').tobytes())
            self.assertEqual(source.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
