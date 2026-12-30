# SPDX-License-Identifier: GPL-3.0-or-later
"""Conservative grouping by physical sheet. No OCR-derived filenames."""
import argparse
import json
from pathlib import Path
import re
import unicodedata


_FIRST_PAGE = re.compile(
    r'^(?:page|pagina)[ \t]+1[ \t]*(?:of|van|/)[ \t]*[1-9][0-9]*$',
    re.IGNORECASE,
)


def _starts(value):
    if not re.fullmatch(r'1(?:,[1-9][0-9]*)*', value):
        raise argparse.ArgumentTypeError('Use increasing first sheet numbers, e.g. 1,3,5')
    numbers = [int(n) for n in value.split(',')]
    if numbers != sorted(set(numbers)):
        raise argparse.ArgumentTypeError('Start sheets must be strictly increasing')
    return numbers


def _names(value):
    path = Path(value).expanduser().resolve()
    if Path(__file__).resolve().parent in path.parents or not path.is_file():
        raise argparse.ArgumentTypeError('Choose a naming file outside this checkout')

    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError('Duplicate key')
        return result

    try:
        mapping = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique)
    except (OSError, ValueError) as error:
        raise argparse.ArgumentTypeError('Cannot read unique JSON naming rules') from error
    if not isinstance(mapping, dict):
        raise argparse.ArgumentTypeError('Use a JSON object mapping first sheets to stems')
    names = {}
    for key, stem in mapping.items():
        if not re.fullmatch('[1-9][0-9]*', key):
            raise argparse.ArgumentTypeError('Naming keys must be positive sheet numbers')
        if (not isinstance(stem, str) or not re.fullmatch(r'[\w][\w .()-]*', stem)
                or stem.endswith((' ', '.')) or stem.casefold().endswith('.pdf')
                or len(unicodedata.normalize('NFD', stem).encode()) > 180):
            raise argparse.ArgumentTypeError('Use short filename stems without paths or extensions')
        names[int(key)] = stem
    return names


def add_document_options(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--auto-split', action='store_true',
                       help='Suggest splits after omitted sheets and at first-page headers')
    group.add_argument('--start-sheets', type=_starts, metavar='1,3,5',
                       help='Set all document starts by physical sheet. Use 1 to merge.')
    parser.add_argument('--names-file', type=_names, metavar='FILE',
                        help='Private JSON mapping first sheet numbers to PDF stems')


def document_groups(files_count, kept, pages, options):
    """Return (PDF name, original side indices) pairs in batch order."""
    sheets = files_count // 2
    if files_count % 2 or len(pages) != files_count:
        raise ValueError('Expected complete sheets and one OCR result per side')
    starts = set(options.start_sheets or [1])
    if max(starts) > sheets:
        raise ValueError('Document start exceeds the number of physical sheets')
    if options.auto_split:
        occupied = {i // 2 + 1 for i in kept}
        for sheet in sorted(occupied):
            front = pages[2 * (sheet - 1)]
            if sheet - 1 not in occupied or any(_FIRST_PAGE.fullmatch(line.strip())
                                                for line in front.splitlines()):
                starts.add(sheet)

    names = options.names_file or {}
    if names.keys() - starts:
        raise ValueError('Each named sheet must be a document start')
    groups = []
    seen = set()
    cursor = 0
    boundaries = sorted(starts) + [sheets + 1]
    for start, end in zip(boundaries, boundaries[1:]):
        first = cursor
        while cursor < len(kept) and kept[cursor] < 2 * (end - 1):
            cursor += 1
        if cursor == first:
            if start in names:
                raise ValueError('Named document has no retained pages. Check --keep-blanks.')
            continue
        stem = names.get(start)
        if stem is None:
            stem = f'Review - pages {first+1:04d}-{cursor:04d}'
        elif options.auto_split:
            stem = 'Review - ' + stem
        key = unicodedata.normalize('NFD', stem).casefold()
        if key in seen:
            raise ValueError('Document names must be unique')
        seen.add(key)
        groups.append((stem + '.pdf', kept[first:cursor]))
    return groups
