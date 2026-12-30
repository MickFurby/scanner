# SPDX-License-Identifier: GPL-3.0-or-later
"""Conservative blank-side filtering for the two observed iX2500 A4 widths."""
import subprocess


def looks_blank(jpg):
    # Examine all channels including margins at about 75 dpi. Keep pages with
    # dark marks, narrow strokes or coloured ink. Unknown layouts stay visible.
    ppm = subprocess.check_output(['djpeg', '-scale', '1/4', '-pnm', jpg])
    magic, size, depth, rgb = ppm.split(b'\n', 3)
    width, height = map(int, size.split())
    if (magic != b'P6' or depth != b'255' or len(rgb) != width*height*3
            or (width, height) not in ((616, 877), (620, 877))):
        return False
    if min(rgb) < 160 or sum(rgb) < 235 * len(rgb):
        return False

    # Compare with neighbours on both sides. Small local changes can indicate
    # pencil strokes, while broad low-contrast shadows can still be omitted.
    for channel in range(3):
        data = rgb[channel::3]
        for gap in (2, 2*width, 4, 4*width):
            strokes = 0
            for i in range(gap, len(data)-gap):
                if data[i] > 243 or (gap < width and not gap <= i % width < width-gap):
                    continue
                if min(data[i-gap], data[i+gap]) - data[i] >= 12:
                    strokes += 1
                    if strokes >= 12:
                        return False
    return True
