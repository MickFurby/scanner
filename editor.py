# SPDX-License-Identifier: GPL-3.0-or-later
"""Edit page metadata in memory without reading or changing the source files."""
from dataclasses import dataclass, replace
from operator import index
from pathlib import Path


@dataclass(frozen=True)
class Page:
    path: Path
    original: int
    rotation: int = 0
    excluded: bool = False
    blank: bool = False
    split: bool = False


class Editor:
    """Indices refer to the current list, including excluded pages."""

    def __init__(self, paths, blanks=()):
        flagged = set(blanks)
        self.pages = [
            Page(Path(path), i, blank=i in flagged, excluded=i in flagged)
            for i, path in enumerate(paths)
        ]
        if flagged.difference(range(len(self.pages))):
            raise ValueError('Blank page index outside this batch')
        self._history = []

    def _page(self, i):
        if not 0 <= i < len(self.pages):
            raise IndexError('Select a page in this batch')
        return self.pages[i]

    def _change(self, i, **changes):
        page = replace(self._page(i), **changes)
        # Immutable pages let each undo snapshot share unchanged metadata.
        self._history.append(self.pages.copy())
        self.pages[i] = page

    def rotate(self, i):
        """Rotate the preview and export a quarter turn clockwise."""
        self._change(i, rotation=(self._page(i).rotation + 90) % 360)

    def move(self, i, delta):
        """Move a page and its split marker, returning the new selection."""
        self._page(i)
        target = max(0, min(i + index(delta), len(self.pages) - 1))
        if target != i:
            self._history.append(self.pages.copy())
            self.pages.insert(target, self.pages.pop(i))
        return target

    def toggle(self, i):
        """Restore or exclude a page without changing its blank classification."""
        self._change(i, excluded=not self._page(i).excluded)

    def split(self, i):
        """Toggle a document boundary immediately before the selected page."""
        page = self._page(i)
        if i or page.split:
            self._change(i, split=not page.split)

    def undo(self):
        if not self._history:
            return False
        self.pages[:] = self._history.pop()
        return True

    def groups(self):
        """Keep boundaries even when a document's first page is excluded."""
        documents = []
        current = []
        for page in self.pages:
            if page.split and current:
                documents.append(current)
                current = []
            if not page.excluded:
                current.append(page)
        if current:
            documents.append(current)
        if not documents:
            raise ValueError('Include at least one page before exporting')
        return documents
