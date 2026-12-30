# SPDX-License-Identifier: GPL-3.0-or-later
"""Check live duplex completion or summarise local scan logs without printing data."""
import argparse
from dataclasses import dataclass
from pathlib import Path
import filecmp
import re
import sys


@dataclass
class Result:
    pages: int = 0
    distinct: int = 0
    cancellations: int = 0
    empty: bool = False
    finished: bool = False


def inspect_log(path, result):
    """Check scanimage 1.4.0 events. The final rejected cancel is diagnostic."""
    with path.open(encoding='utf-8', errors='replace') as log:
        for line in log:
            if 'check_for_cancel: ERROR: cannot cancel' in line:
                result.cancellations += 1
            if 'iX2500: duplex pixels' in line:
                if not line.rstrip().endswith('duplex pixels distinct'):
                    raise ValueError('Identical or unverified front and back.')
                if result.pages != 2 * result.distinct + 1 or result.empty:
                    raise ValueError('Unexpected duplex comparison order.')
                result.distinct += 1
            elif line.startswith('Scanned page '):
                expected = f'Scanned page {result.pages + 1}. (scanner status = 5)'
                if result.empty or line.rstrip() != expected:
                    raise ValueError('Missing, out-of-order or incomplete side.')
                result.pages += 1
            elif line.startswith('scanimage: sane_start:'):
                if result.empty or line.rstrip() != 'scanimage: sane_start: Document feeder out of documents':
                    raise ValueError('Scanner did not finish normally.')
                result.empty = True
            elif line.startswith('Batch terminated'):
                match = re.fullmatch(r'Batch terminated, (\d+) pages scanned', line.rstrip())
                if not result.empty or result.finished or not match or int(match[1]) != result.pages:
                    raise ValueError('Missing feeder exhaustion or inconsistent final count.')
                result.finished = True
    if not result.finished or not result.pages or result.pages != result.distinct * 2:
        raise ValueError('Incomplete batch or missing duplex comparisons.')


def check_files(raw, pages):
    if any(raw.glob('side-*.part')) or len(list(raw.glob('side-*.png'))) != pages:
        raise ValueError('Partial file or unexpected number of sides.')
    for n in range(1, pages + 1, 2):
        front, back = (raw / f'side-{i:04d}.png' for i in (n, n + 1))
        if any(not p.is_file() or not p.stat().st_size for p in (front, back)):
            raise ValueError('Missing or empty side.')
        if filecmp.cmp(front, back, shallow=False):
            raise ValueError('Duplicate front and back.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check raw directories including files instead of logs alone')
    parser.add_argument('paths', type=Path, nargs='+')
    args = parser.parse_args()
    complete = pages = warnings = 0
    for path in args.paths:
        result = Result()
        try:
            inspect_log(path / 'scan.log' if args.check else path, result)
            if args.check:
                check_files(path, result.pages)
        except (OSError, ValueError) as exc:
            print('Cannot read batch.' if isinstance(exc, OSError) else str(exc), file=sys.stderr)
        else:
            complete += 1
            pages += result.pages
        warnings += result.cancellations
    print(f'Complete batches: {complete}/{len(args.paths)}, confirmed sides: {pages}, '
          f'rejected cancellations observed: {warnings}')
    return int(complete != len(args.paths))


if __name__ == '__main__':
    sys.exit(main())
