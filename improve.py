# SPDX-License-Identifier: GPL-3.0-or-later
"""Make an optional corrected PNG copy offline. Requires Pillow."""
import argparse
from pathlib import Path
import os

from PIL import Image, ImageOps


def neutralise(image):
    """Estimate the paper white on a light, neutral sheet."""
    lut = []
    for channel in image.split():
        bright = 0
        for white, count in reversed(list(enumerate(channel.histogram()))):
            bright += count
            if bright * 10 >= image.width * image.height:
                break
        if white < 180:
            raise ValueError('No reliable paper white. Omit --balance.')
        lut.extend(min(255, round(v * 245 / white)) for v in range(256))
    return image.point(lut)


def correction(image):
    """Find the rotation concentrating the most ink on horizontal lines."""
    preview = ImageOps.grayscale(image)
    preview.thumbnail((720, 960))
    mask = preview.point(lambda x: 255 if x < 145 else 0)

    def score(tenths):
        tilted = mask.rotate(tenths / 10, expand=True)
        rows = tilted.resize((1, tilted.height), Image.Resampling.BOX)
        return sum(n * n for n in rows.tobytes())

    base = score(0)
    if not base:
        return 0
    best = max(range(-40, 41, 5), key=score)
    fine = max(range(best-4, best+5), key=score)
    return fine / 10 if abs(fine) <= 40 and score(fine) > base * 1.05 else 0


def convert(source, target, *, balance=False, deskew=False, grey=False):
    with Image.open(source, formats=['PNG']) as original:
        image = original.convert('RGB')
        dpi = original.info.get('dpi')
    if balance:
        image = neutralise(image)
    angle = correction(image) if deskew else 0
    if angle:
        image = image.rotate(angle, Image.Resampling.BICUBIC, expand=True, fillcolor='white')
    if grey:
        image = ImageOps.grayscale(image)
    image.info.clear()
    with open(target, 'xb', opener=lambda path, flags: os.open(path, flags, 0o600)) as output:
        image.save(output, format='PNG', **({'dpi': dpi} if dpi else {}))
    return angle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path)
    parser.add_argument('--balance', action='store_true', help='Assume light neutral paper')
    parser.add_argument('--deskew', action='store_true', help='Straighten near-horizontal text')
    parser.add_argument('--grey', action='store_true', help='Convert in software to 8-bit greyscale')
    args = parser.parse_args()
    try:
        angle = convert(**vars(args))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f'Rotation applied: {angle:.1f} degrees')


if __name__ == '__main__':
    main()
