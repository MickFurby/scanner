#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Make a corrected copy of an original, pre-944 iX2500 duplex batch."""
import argparse
import os
from pathlib import Path
import shutil
import tempfile

from PIL import Image
from reliability import Result, inspect_log
from validation import validate_batch


def legacy_fronts(log, count):
    """Require positive per-page evidence from the uncorrected backend."""
    if log.is_symlink() or not log.is_file():
        raise ValueError('An original iX2500 scan log is required.')
    result = Result()
    inspect_log(log, result)
    if result.pages != count:
        raise ValueError('Side count does not match scan log.')
    fronts = []
    window = layout = None
    index = 0
    with log.open(errors='replace') as lines:
        for line in lines:
            if 'iX2500: converted packed front' in line:
                raise ValueError('Driver already corrected this batch.')
            if 'iX2500: sequential duplex, reading ' in line:
                if window is not None:
                    raise ValueError('Ambiguous scanner window.')
                window = line.strip().split()[-2]
            elif 'iX2500: retaining original RGB layout' in line or 'iX2500: decoded planar RGB' in line:
                if layout is not None or not window:
                    raise ValueError('Ambiguous colour layout.')
                layout = 'packed' if 'retaining original' in line else 'planar'
            elif line.startswith('Scanned page '):
                if not layout or window != ('back' if index % 2 else 'front'):
                    raise ValueError('Missing or inconsistent iX2500 frame information.')
                if window == 'front' and layout == 'packed':
                    fronts.append(index)
                index += 1
                window = layout = None
    if not fronts:
        raise ValueError('No legacy packed fronts found.')
    return set(fronts)


def recover(raw, destination):
    raw = Path(raw).resolve(strict=True)
    destination = Path(destination).resolve()
    if destination == raw or raw in destination.parents:
        raise ValueError('Choose a new folder outside the original batch.')
    paths = validate_batch(raw)
    fronts = legacy_fronts(raw / 'scan.log', len(paths))
    destination.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        staging = Path(tmp) / 'raw'
        staging.mkdir(mode=0o700)
        for i, path in enumerate(paths):
            target = staging / path.name
            if i not in fronts:
                shutil.copyfile(path, target)
                continue
            with Image.open(path) as image:
                if image.mode != 'RGB' or image.size != (2480, 3508):
                    raise ValueError('Unexpected packed frame. No batch saved.')
                b,g,r = image.split()
                Image.merge('RGB', (r,g,b)).save(target, dpi=image.info.get('dpi',(300,300)))
        validate_batch(staging)
        # Never copy the original log. Its legacy format marker no longer applies.
        staging.rename(destination / 'raw')
    return sorted(i+1 for i in fronts)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw', type=Path)
    parser.add_argument('new_batch', type=Path)
    args = parser.parse_args()
    try:
        print('Corrected sides', recover(args.raw, args.new_batch))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
