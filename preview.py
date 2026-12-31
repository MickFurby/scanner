# SPDX-License-Identifier: GPL-3.0-or-later
"""Local, lazy duplex side preview for the macOS batch editor."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

INK, TEAL, BORDER = '#172536', '#086960', '#dce3e8'
ROW = 126
THUMB = (70, 100)
ZOOMS = (1, 1.25, 1.5, 2, 3, 4)


def render(path, rotation, box):
    """Return an independent RGB preview. Never modify the original file."""
    with Image.open(path) as source:
        if rotation % 180:
            box = box[::-1]
        source.thumbnail(box, Image.Resampling.LANCZOS)
        result = source.convert('RGB')
    return result.rotate(-rotation, expand=True) if rotation else result


def viewport(top, height, count):
    return range(max(0, top // ROW), min(count, (top + height + ROW - 1) // ROW))


def side_label(original):
    return f"Sheet {original // 2 + 1} · {'Back' if original % 2 else 'Front'}"


def badges(page):
    if page.excluded:
        yield 'Excluded', '#8c3940', '#fce9eb'
    if page.blank:
        yield 'Blank', '#83530a', '#fff0ca'
    if page.split:
        yield 'New document', TEAL, '#d6f2e9'


class Preview(tk.Frame):
    """Selection belongs to the caller. display() is safe after reordering."""

    def __init__(self, parent, on_select):
        super().__init__(parent, bg='#f4f6f8')
        self.on_select = on_select
        self.pages = []
        self.selected = None
        self.zoom = 0
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.loading = self.timer = self.resize = None
        self.cache = OrderedDict()
        self.visible = {}
        self.target = None
        self.columnconfigure(2, weight=1)
        self.rowconfigure(1, weight=1)
        self.count = tk.Label(self, bg='white', fg=INK, anchor='w',
                              padx=14, text='Sides', font=('Helvetica', 13, 'bold'))
        self.count.grid(row=0, column=0, columnspan=2, sticky='nsew')
        self.rail = tk.Canvas(self, width=220, height=220, bg='white',
                              highlightthickness=0, takefocus=True)
        self.rail.grid(row=1, column=0, sticky='ns')
        scroll = ttk.Scrollbar(self, command=self.rail.yview)
        scroll.grid(row=1, column=1, sticky='ns')
        self.rail.configure(yscrollcommand=lambda a, b: (scroll.set(a, b), self._rows()))
        self.rail.bind('<Button-1>', self._click)
        self.rail.bind('<MouseWheel>', lambda e: self.rail.yview_scroll(-e.delta, 'units'))
        self.rail.bind('<Up>', lambda e: self._step(-1))
        self.rail.bind('<Down>', lambda e: self._step(1))

        bar = tk.Frame(self, bg='white', padx=10, pady=6)
        bar.grid(row=0, column=2, columnspan=2, sticky='ew')
        self.title = tk.Label(bar, bg='white', fg=INK, font=('Helvetica', 13, 'bold'))
        self.title.pack(side='left')
        for label, delta in (('+', 1), ('Fit', 0), ('−', -1)):
            ttk.Button(bar, text=label, width=4,
                       command=lambda d=delta: self._zoom(d)).pack(side='right')
        self.scale = tk.Label(bar, fg=TEAL, bg='white', padx=6)
        self.scale.pack(side='right')
        self.canvas = tk.Canvas(self, bg='#e8edf1', highlightthickness=0,
                                width=300, height=220)
        self.canvas.grid(row=1, column=2, sticky='nsew')
        vertical = ttk.Scrollbar(self, command=self.canvas.yview)
        vertical.grid(row=1, column=3, sticky='ns')
        horizontal = ttk.Scrollbar(self, orient='horizontal', command=self.canvas.xview)
        horizontal.grid(row=2, column=2, sticky='ew')
        self.canvas.configure(xscrollcommand=horizontal.set, yscrollcommand=vertical.set)
        self.canvas.bind('<MouseWheel>', lambda e: self.canvas.yview_scroll(-e.delta, 'units'))
        self.canvas.bind('<ButtonPress-1>', lambda e: self.canvas.scan_mark(e.x, e.y))
        self.canvas.bind('<B1-Motion>', lambda e: self.canvas.scan_dragto(e.x, e.y, gain=1))
        self.canvas.bind('<Configure>', self._resize)

    def _click(self, event):
        self.rail.focus_set()
        index = int(self.rail.canvasy(event.y) // ROW)
        if 0 <= index < len(self.pages):
            self.on_select(index)

    def _step(self, delta):
        if self.selected is not None and 0 <= self.selected + delta < len(self.pages):
            self.on_select(self.selected + delta)

    def _zoom(self, delta):
        self.zoom = min(len(ZOOMS) - 1, max(0, self.zoom + delta)) if delta else 0
        self._large()

    def _resize(self, event):
        if self.resize:
            self.after_cancel(self.resize)
        self.resize = self.after(90, self._large)

    def display(self, pages, selected):
        self.pages = pages
        self.selected = selected if pages and selected is not None and 0 <= selected < len(pages) else None
        self.count.configure(text=f'Sides   {len(pages)}')
        height = len(pages) * ROW
        self.rail.configure(scrollregion=(0, 0, 220, height))
        if self.selected is not None:
            top = self.rail.canvasy(0)
            y = self.selected * ROW
            if y < top or y + ROW > top + self.rail.winfo_height():
                self.rail.yview_moveto(max(0, y - (self.rail.winfo_height() - ROW) / 2) / height)
        self.visible.clear()
        self._large()
        self._rows()

    def _rows(self):
        c = self.rail
        c.delete('all')
        self.visible.clear()
        for i in viewport(int(c.canvasy(0)), c.winfo_height(), len(self.pages)):
            page = self.pages[i]
            y = i * ROW
            active = i == self.selected
            c.create_rectangle(0, y, 220, y + ROW, fill='#e6f4f1' if active else 'white',
                               outline=BORDER)
            if active:
                c.create_rectangle(0, y, 4, y + ROW, fill=TEAL, width=0)
            c.create_rectangle(12, y + 12, 84, y + 114, fill='#f4f6f8', outline=BORDER)
            c.create_text(94, y + 16, anchor='w', text=f'Side {i + 1}', fill=TEAL if active else INK,
                          font=('Helvetica', 13, 'bold'))
            c.create_text(94, y + 35, anchor='w', text=side_label(page.original),
                          fill='#475d70', font=('Helvetica', 11))
            for n, (text, ink, color) in enumerate(badges(page)):
                by = y + 49 + n * 23
                c.create_rectangle(94, by, 204, by + 20, fill=color, width=0)
                c.create_text(149, by + 10, text=text, fill=ink, font=('Helvetica', 11, 'bold'))
            key = page.path, page.rotation, THUMB
            self.visible[key] = y + ROW // 2
            if key in self.cache:
                self._paint(key)
        self._schedule()

    def _large(self):
        c = self.canvas
        w, h = c.winfo_width(), c.winfo_height()
        c.delete('all')
        self.target = None
        self.title.configure(text='')
        self.scale.configure(text='Fit' if not self.zoom else f'{ZOOMS[self.zoom]:g}× fit')
        if self.selected is None:
            c.create_text(w // 2, h // 2, text='No side selected', fill=INK)
            return
        page = self.pages[self.selected]
        self.title.configure(text=side_label(page.original))
        if min(w, h) < 50:
            return
        box = tuple(min(3200, int((d - 36) * ZOOMS[self.zoom])) for d in (w, h))
        self.target = page.path, page.rotation, box
        if self.target in self.cache:
            self._paint(self.target)
        else:
            c.configure(scrollregion=(0, 0, w, h))
            c.create_text(w // 2, h // 2, text='Loading preview…', fill=INK)
            self._schedule()

    def _paint(self, key):
        image = self.cache[key]
        self.cache.move_to_end(key)
        if key == self.target:
            c = self.canvas
            c.delete('all')
            w, h = c.winfo_width(), c.winfo_height()
            if image:
                w, h = max(w, image.width() + 36), max(h, image.height() + 36)
            c.configure(scrollregion=(0, 0, w, h))
            c.xview_moveto((w - c.winfo_width()) / (2 * w))
            c.yview_moveto((h - c.winfo_height()) / (2 * h))
            if image:
                c.create_image(w // 2, h // 2, image=image)
            else:
                c.create_text(w // 2, h // 2, text='Cannot read this image', fill=INK)
        elif key in self.visible:
            y = self.visible[key]
            if image:
                self.rail.create_image(48, y, image=image)
            else:
                self.rail.create_text(48, y, text='Error', fill=INK)

    def _schedule(self):
        if self.timer is None:
            self.timer = self.after(16, self._load)

    def _load(self):
        self.timer = None
        if self.loading:
            key, job = self.loading
            if not job.done():
                self._schedule()
                return
            self.loading = None
            if key == self.target or key in self.visible:
                try:
                    self.cache[key] = ImageTk.PhotoImage(job.result(), master=self)
                except (OSError, ValueError, Image.DecompressionBombError):
                    self.cache[key] = None
                self._paint(key)
                # Retain at most two large previews and 64 thumbnails.
                thumbs = key[2] == THUMB
                group = [k for k in self.cache if (k[2] == THUMB) == thumbs]
                if len(group) > (64 if thumbs else 2):
                    del self.cache[group[0]]
        for key in (self.target, *self.visible):
            if key and key not in self.cache:
                self.loading = key, self.pool.submit(render, *key)
                self._schedule()
                break

    def destroy(self):
        for timer in (self.timer, self.resize):
            if timer:
                self.after_cancel(timer)
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.cache.clear()
        super().destroy()
