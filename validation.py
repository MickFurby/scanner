# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only checks for duplex batches before OCR or offline replay."""
import hashlib
from pathlib import Path
import re
import struct
import sys
import zlib


def _png_digest(path):
    # Verify framing and checksums here. The image decoders check pixel data.
    data = memoryview(path.read_bytes())
    error = ValueError(f'Incomplete or corrupt PNG: {path.name}')
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise error
    pos = 8
    has_pixels = False
    while pos + 12 <= len(data):
        size, kind = struct.unpack_from('>I4s', data, pos)
        end = pos + 8 + size
        if end + 4 > len(data):
            raise error
        if zlib.crc32(data[pos + 4:end]) != struct.unpack_from('>I', data, end)[0]:
            raise error
        if pos == 8 and (kind != b'IHDR' or size != 13):
            raise error
        if kind == b'IDAT' and size:
            has_pixels = True
        if kind == b'IEND':
            if size or end + 4 != len(data) or not has_pixels:
                raise error
            return hashlib.sha256(data).hexdigest()
        pos = end + 4
    raise error


def _read_manifest(path):
    hashes = Path(path).read_text(encoding='ascii').lower().splitlines()
    if not hashes or any(not re.fullmatch('[0-9a-f]{64}', h) for h in hashes):
        raise ValueError('Expected one SHA-256 digest per line in the manifest')
    if len(set(hashes)) != len(hashes):
        raise ValueError('Order validation requires distinct sides in the manifest')
    return hashes


def validate_batch(raw, expected_sheets=None, manifest=None):
    """Return ordered paths. A trusted manifest checks exact file order on replay."""
    raw = Path(raw)
    if not raw.is_dir() or '\n' in str(raw) or '\r' in str(raw):
        raise ValueError('Expected a raw directory usable in an OCR file list')
    files = sorted(p for p in raw.iterdir() if p.name.startswith('side-'))
    if any(not p.name.endswith('.png') for p in files):
        raise ValueError('Unfinished or unexpected side file. Preserve the batch and retry in a new directory.')
    if not files or len(files) % 2:
        raise ValueError(f'Expected complete front/back pairs, found {len(files)} sides')
    if expected_sheets is not None and len(files) != 2 * expected_sheets:
        raise ValueError(f'Expected {expected_sheets} sheets, found {len(files) // 2}')
    expected = _read_manifest(manifest) if manifest is not None else None
    if expected is not None and len(expected) != len(files):
        raise ValueError(f'Manifest expects {len(expected)} sides, found {len(files)}')

    seen = {}
    for i, path in enumerate(files, 1):
        if path.name != f'side-{i:04d}.png' or path.is_symlink() or not path.is_file():
            raise ValueError(f'Expected regular file side-{i:04d}.png')
        digest = _png_digest(path)
        if digest in seen:
            message = f'Duplicate images on sides {seen[digest]} and {i}'
            if expected is not None:
                raise ValueError(message)
            # Repeated blanks can be legitimate. Never discard sides based on a hash.
            print(f'Warning: {message}. Check the original sheets.', file=sys.stderr)
        if expected is not None and digest != expected[i - 1]:
            raise ValueError(f'Side {i} differs from the manifest. Check order and contents.')
        seen[digest] = i
    return files
