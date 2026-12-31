# SPDX-License-Identifier: GPL-3.0-or-later
"""Export reviewed pages in their chosen order, preserving original scans."""
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import unicodedata

from PIL import Image, ImageOps

from improve import correction, neutralise


# Reuse the CLI pipeline without invoking its acquisition or blank filtering.
_SCAN = runpy.run_path(str(Path(__file__).with_name('scan')))


def available_languages():
    """Return installed language codes, excluding the Tesseract banner."""
    output = subprocess.check_output(['tesseract', '--list-langs'], text=True)
    return {line.strip() for line in output.splitlines() if re.fullmatch(r'[\w/-]+', line.strip())}


def _prepare(page, output, grey, deskew, balance):
    if page.rotation % 90:
        raise ValueError('Choose a multiple of 90 degrees.')
    with Image.open(page.path, formats=['PNG']) as original:
        image = original.convert('RGB')
    if page.rotation % 360:
        image = image.rotate(-page.rotation, expand=True)
    if balance:
        image = neutralise(image)
    if deskew:
        angle = correction(image)
        if angle:
            image = image.rotate(angle, Image.Resampling.BICUBIC, expand=True, fillcolor='white')
    if grey:
        # The PDF writer declares /DeviceRGB, even for monochrome content.
        image = ImageOps.grayscale(image).convert('RGB')
    image.info.clear()
    image.save(output, dpi=(300, 300))


def _destinations(folder, stem, count):
    if (not isinstance(stem, str) or not re.fullmatch(r'[\w][\w .()-]*', stem)
            or stem.endswith((' ', '.')) or stem.casefold().endswith('.pdf')
            or len(unicodedata.normalize('NFD', stem).encode()) > 180):
        raise ValueError('Choose a short filename without a path or PDF extension.')
    folder = Path(folder).resolve(strict=True)
    if not folder.is_dir():
        raise NotADirectoryError('Choose an existing destination folder.')
    names = [stem] if count == 1 else [f'{stem}-{i:02d}' for i in range(1, count+1)]
    paths = [folder / f'{name}.pdf' for name in names]
    for path in paths:
        if os.path.lexists(path):
            raise FileExistsError(f'{path.name} already exists. Choose a different name.')
    return paths


def _publish(staged, paths):
    # Linking a completed file is atomic and fails on a late name collision.
    linked = []
    try:
        for source, target in zip(staged, paths):
            os.link(source, target)
            linked.append((source, target))
    except BaseException:
        for source, target in linked:
            try:
                if source.samefile(target):
                    target.unlink()
            except FileNotFoundError:
                pass
        raise


def export(groups, folder, stem, language='eng', grey=False, deskew=False, balance=False, progress=None):
    """Save one PDF per nonempty group. An existing name aborts the export."""
    if not groups or not all(groups):
        raise ValueError('Select at least one page for each document.')
    paths = _destinations(folder, stem, len(groups))
    if language not in ('eng', 'nld', 'eng+nld'):
        raise ValueError('Choose English, Dutch or both.')
    missing = set(language.split('+')) - available_languages()
    if missing:
        raise ValueError('Missing OCR data: ' + ', '.join(sorted(missing)))
    report = progress or (lambda message: None)
    # Keep temporary images, OCR and text out of potentially synced destinations.
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        files = []
        ranges = []
        total = sum(map(len, groups))
        for group in groups:
            start = len(files)
            for page in group:
                report(f'Preparing page {len(files)+1} of {total}')
                image = work / f'page-{len(files)}.png'
                _prepare(page, image, grey, deskew, balance)
                files.append(image)
            ranges.append(range(start, len(files)))
        report(f'Recognising text on {total} pages')
        _, _, objects, _ = _SCAN['recognise'](files, work, language)
        report('Compressing images')
        images, _ = _SCAN['encode'](files, work, 55)
        with tempfile.TemporaryDirectory(dir=paths[0].parent) as stage:
            staged = []
            for i, indices in enumerate(ranges, 1):
                report(f'Building PDF {i} of {len(paths)}')
                pdf = Path(stage) / f'{i}.pdf'
                _SCAN['write_pdf'](pdf, objects, images, indices)
                pdf.chmod(0o600)
                staged.append(pdf)
            _publish(staged, paths)
    return paths
