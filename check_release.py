# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the staged Git snapshot without reading ignored local files."""
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
SOURCE = re.compile(r'(?:[\w-]+\.(?:md|sh|py|patch)|Editing\.swift|Imaging\.swift|NativeTests\.swift|USB\.swift|Native\.swift|scan|LICENSE|COPYING\.sane|\.gitignore|\.github/workflows/check\.yml)')
SENSITIVE = re.compile(
    r'/(?:Users|home)/[^/\s]+/|/opt/' r'homebrew/|fujitsu:ScanSnap iX2500:\d+'
    r'|-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:gh[pousr]_|github_pat_)[\w-]{20,}'
    r'|https?://[^/\s]+:[^/\s]+@|\bAKIA[A-Z0-9]{16}\b'
    r'|(?i:\b(?:password|secret|token|azure_devops_ext_pat)\s*[:=]\s*["\']?[\w+/.-]{12,})'
)


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def index():
    records = {}
    for entry in git('ls-files', '--stage', '-z').split(b'\0'):
        if not entry:
            continue
        meta, path = entry.split(b'\t', 1)
        mode, sha, stage = meta.decode('ascii').split()
        if stage != '0':
            raise ValueError('Unmerged paths in index')
        records[path.decode('utf-8')] = mode, sha
    return records


def check(records, read):
    rules = read(records['.gitignore'][1]).decode('utf-8').splitlines()
    if '/*' not in rules:
        raise ValueError('Missing default ignore rule')
    allowed = set()
    for line in rules:
        if line.startswith('!'):
            if line in ('!/.github/', '!/.github/workflows/'):
                continue
            if not line.startswith('!/') or not SOURCE.fullmatch(line[2:]):
                raise ValueError('Unsafe exception in .gitignore')
            allowed.add(line[2:])
    for path, (mode, sha) in records.items():
        if path not in allowed:
            raise ValueError('Unexpected tracked path. Inspect git diff --cached locally.')
        if mode not in ('100644', '100755'):
            raise ValueError(f'Non-regular file at {path}')
        data = read(sha)
        if b'\0' in data or len(data) > 1_000_000:
            raise ValueError(f'Binary or oversized source at {path}')
        if SENSITIVE.search(data.decode('utf-8')):
            raise ValueError(f'Possible private data in {path}. Inspect the index locally.')


if __name__ == '__main__':
    try:
        check(index(), lambda sha: git('cat-file', 'blob', sha))
    except (KeyError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f'Release check failed. {error}')
    print('Staged source checks passed.')
