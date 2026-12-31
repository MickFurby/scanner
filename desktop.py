# SPDX-License-Identifier: GPL-3.0-or-later
"""Local batch acquisition and review. Never change earlier runs."""
from datetime import datetime
from pathlib import Path
import subprocess
import tempfile

from blank import looks_blank
from editor import Editor
from reliability import Result, inspect_log
from validation import validate_batch

ROOT = Path(__file__).resolve().parent


def history():
    scans = ROOT / 'scans'
    if not scans.is_dir() or scans.is_symlink():
        return []
    return sorted((p / 'raw' for p in scans.iterdir()
                   if not p.is_symlink() and (p / 'raw').is_dir()
                   and not (p / 'raw').is_symlink()), reverse=True)


def capture(progress):
    base = ROOT / 'scans'
    if base.is_symlink():
        raise ValueError('Choose a local scans directory.')
    if not (ROOT / 'ix2500-prefix').is_file():
        raise ValueError('Build the USB backend first. See INSTALL.md.')
    base.mkdir(exist_ok=True, mode=0o700)
    raw = Path(tempfile.mkdtemp(prefix=datetime.now().strftime('%Y%m%d-%H%M%S-'),
                                dir=base)) / 'raw'
    progress('Connecting to the scanner…')
    with subprocess.Popen(['sh', ROOT / 'duplex-batch.sh', raw], cwd=ROOT,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        while True:
            try:
                code = proc.wait(timeout=0.3)
                break
            except subprocess.TimeoutExpired:
                progress(f'Scanning  ·  {sum(1 for _ in raw.glob("side-*.png"))} sides captured')
    if code:
        raise ValueError('Scan interrupted. Check USB and the feeder. Inspect the new raw folder before retrying.')
    return load_batch(raw, progress)


def load_batch(raw, progress):
    progress('Verifying page order and completeness…')
    raw = Path(raw).resolve(strict=True)
    paths = validate_batch(raw)
    log = raw / 'scan.log'
    if log.is_symlink():
        raise ValueError('Refusing a redirected scan log.')
    if log.exists():
        result = Result()
        inspect_log(log, result)
        if result.pages != len(paths):
            raise ValueError('The scan log and side count disagree. Check the originals.')
    blanks = []
    with tempfile.TemporaryDirectory() as tmp:
        jpeg = Path(tmp) / 'side.jpg'
        for i, path in enumerate(paths):
            progress(f'Checking blank sides  ·  {i+1} of {len(paths)}')
            subprocess.run(['cjpeg', '-quality', '55', '-outfile', jpeg, path],
                           capture_output=True, check=True)
            if looks_blank(jpeg):
                blanks.append(i)
    return Editor(paths, blanks)
