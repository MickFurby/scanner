# SPDX-License-Identifier: GPL-3.0-or-later
"""ScanSnap Local desktop. Acquisition and export run off the window thread."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import os
from pathlib import Path
from queue import SimpleQueue
import subprocess

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from preview import Preview, INK, TEAL
    from exporter import available_languages, export
except ImportError as exc:
    raise SystemExit('The desktop needs Python Tk and Pillow. See INSTALL.md.') from exc

import desktop

LANGUAGES = {'English': 'eng', 'Dutch': 'nld', 'English + Dutch': 'eng+nld'}


class Studio:
    def __init__(self, root):
        self.root = root
        root.title('ScanSnap Local   /   Review')
        root.geometry('1160x750')
        root.minsize(1000, 640)
        root.configure(bg='#f4f6f8')
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.messages = SimpleQueue()
        self.editor = self.saved = None
        self.selected = 0
        self.busy = self.dirty = False
        self.controls = []
        self.tools = {}
        self.status = tk.StringVar(value='Load the feeder or open a raw batch to begin.')
        self.summary = tk.StringVar(value='No batch selected')
        self.stem = tk.StringVar()
        self.language = tk.StringVar(value='English')
        self.folder = desktop.ROOT / 'exports'
        self.options = {k: tk.BooleanVar() for k in ('balance', 'deskew', 'grey')}
        bar = tk.Frame(root, bg=INK, padx=18, pady=12)
        bar.pack(fill='x')
        tk.Label(bar, text='ScanSnap Local', bg=INK, fg='white',
                 font=('Helvetica', 19, 'bold')).pack(side='left')
        tk.Label(bar, text='iX2500   /   A4 duplex   /   300 dpi', bg=INK,
                 fg='#c0d5df').pack(side='left', padx=20)
        for label, command in [('Scan batch', self.capture), ('Open raw folder', self.browse),
                               ('History', self.history)]:
            self.button(bar, label, command).pack(side='right', padx=3)
        footer = tk.Frame(root, bg='white', padx=16, pady=10)
        footer.pack(side='bottom', fill='x')
        self.spinner = ttk.Progressbar(footer, mode='indeterminate', length=100)
        tk.Label(footer, textvariable=self.status, anchor='w', bg='white',
                 fg=INK, wraplength=820, justify='left').pack(side='left')
        right = tk.Frame(root, bg='white', width=250, padx=16, pady=14)
        right.pack(side='right', fill='y', padx=(0, 12), pady=12)
        def title(text):
            tk.Label(right, text=text, bg='white', fg=INK,
                     font=('Helvetica', 13, 'bold')).pack(anchor='w', pady=(12, 5))
        title('Searchable PDFs')
        tk.Label(right, textvariable=self.summary, fg=TEAL, bg='white',
                 wraplength=220, justify='left').pack(anchor='w')
        title('Filename')
        entry = ttk.Entry(right, textvariable=self.stem, width=24)
        entry.pack(fill='x')
        self.controls.append(entry)
        tk.Label(right, text='Splits add -01, -02, …', fg='#506375', bg='white').pack(anchor='w')
        title('Save to')
        self.destination = tk.Label(right, text='Local exports', bg='white', fg=INK,
                                    anchor='w', justify='left', wraplength=215)
        self.destination.pack(fill='x')
        self.button(right, 'Choose folder…', self.choose).pack(fill='x', pady=4)
        title('Text recognition')
        self.combo = ttk.Combobox(right, values=list(LANGUAGES), state='readonly',
                                 textvariable=self.language, width=20)
        self.combo.pack(fill='x')
        title('Apply on export')
        for key, label in [('balance', 'Balance paper colour'), ('deskew', 'Straighten text'),
                           ('grey', 'Greyscale')]:
            option = ttk.Checkbutton(right, text=label, variable=self.options[key])
            option.pack(anchor='w', pady=3)
            self.controls.append(option)
        self.save = self.button(right, 'Export PDFs', self.save_as)
        self.save.pack(fill='x', pady=(18, 5))
        self.show = self.button(right, 'Show in Finder', self.reveal)
        self.show.pack(fill='x')
        body = tk.Frame(root, bg='#f4f6f8')
        body.pack(fill='both', expand=True, padx=12, pady=12)
        toolbar = tk.Frame(body, bg='#f4f6f8')
        toolbar.pack(side='bottom', fill='x', pady=(10, 0))
        for key, label in [('rotate','Rotate 90°'), ('up','Move up'), ('down','Move down'),
                           ('toggle','Exclude'), ('split','Split before'), ('undo','Undo')]:
            btn = self.button(toolbar, label, lambda k=key: self.change(k))
            btn.pack(side='left', padx=2, expand=True, fill='x')
            self.tools[key] = btn
        self.preview = Preview(body, self.select)
        self.preview.pack(fill='both', expand=True)
        self.empty = tk.Label(self.preview, text='Review before saving\n\nScan a batch or open a folder of numbered sides.',
                              bg='#f4f6f8', fg=INK, font=('Helvetica', 16))
        self.empty.place(relwidth=1, relheight=1)
        root.protocol('WM_DELETE_WINDOW', self.close)
        root.bind('<Command-z>', lambda e: self.change('undo') if e.widget is not entry else None)
        self.refresh()

    def button(self, parent, label, command):
        b = ttk.Button(parent, text=label, command=command)
        self.controls.append(b)
        return b

    def refresh(self):
        for control in self.controls:
            control.configure(state='disabled' if self.busy else 'normal')
        self.combo.configure(state='disabled' if self.busy else 'readonly')
        if not self.saved:
            self.show.configure(state='disabled')
        if not self.editor:
            for control in [*self.tools.values(), self.save]:
                control.configure(state='disabled')
            return
        sides = self.editor.pages
        page = sides[self.selected]
        self.tools['toggle'].configure(text='Restore' if page.excluded else 'Exclude')
        self.tools['split'].configure(text='Merge back' if page.split else 'Split before')
        if self.selected == 0:
            self.tools['up'].configure(state='disabled')
            if not page.split:
                self.tools['split'].configure(state='disabled')
        if self.selected == len(sides)-1:
            self.tools['down'].configure(state='disabled')
        kept = sum(not p.excluded for p in sides)
        count = len(self.editor.groups()) if kept else 0
        self.summary.set(f'{kept} of {len(sides)} sides  ·  {count} PDF' + ('s' if count != 1 else ''))
        if not kept:
            self.save.configure(state='disabled')

    def select(self, index):
        if self.editor and not self.busy:
            self.selected = index
            self.preview.display(self.editor.pages, index)
            self.refresh()

    def change(self, action):
        if self.busy or not self.editor:
            return
        i = self.selected
        if action == 'undo':
            original = self.editor.pages[i].original
            if not self.editor.undo():
                return
            i = next(j for j,p in enumerate(self.editor.pages) if p.original == original)
        elif action in ('up', 'down'):
            i = self.editor.move(i, -1 if action == 'up' else 1)
        else:
            getattr(self.editor, action)(i)
        self.saved = None
        self.dirty = True
        self.status.set('Edits affect PDF export only. Originals stay unchanged.')
        self.select(i)

    def submit(self, work, done):
        if self.busy:
            return
        self.busy = True
        self.refresh()
        self.spinner.pack(side='right')
        self.spinner.start()
        job = self.pool.submit(work)
        def poll():
            while not self.messages.empty():
                self.status.set(self.messages.get())
            if not job.done():
                self.root.after(100, poll)
                return
            self.busy = False
            self.spinner.stop()
            self.spinner.pack_forget()
            try:
                done(job.result())
            except (ValueError, FileExistsError) as exc:
                self.status.set(str(exc))
            except (OSError, subprocess.SubprocessError):
                self.status.set('Operation failed. Check the files, OCR tools and local folder permissions.')
            except Exception:
                self.status.set('Processing stopped. Your original sides are retained.')
            self.refresh()
        self.root.after(100, poll)

    def discard(self):
        return not self.dirty or messagebox.askyesno('Discard edits?',
                'Unsaved edits will be lost. Your original pages are retained.', parent=self.root)

    def capture(self):
        if self.discard():
            self.submit(lambda: desktop.capture(self.messages.put), self.loaded)

    def browse(self):
        path = filedialog.askdirectory(title='Choose a raw folder with side-0001.png and its pair')
        if path:
            self.load(Path(path))

    def load(self, path):
        if self.discard():
            self.submit(lambda: desktop.load_batch(path, self.messages.put), self.loaded)

    def loaded(self, editor):
        self.editor = editor
        self.saved = None
        self.dirty = False
        self.empty.place_forget()
        self.preview.zoom = 0
        self.stem.set(datetime.now().strftime('Scan %Y-%m-%d %H%M%S'))
        self.select(0)
        blanks = sum(p.blank for p in editor.pages)
        self.status.set(f'Suspected blank sides excluded: {blanks}. Select a side and click Restore to include it.'
                        if blanks else 'Review sides and split documents before exporting.')

    def history(self):
        batches = desktop.history()
        if not batches:
            self.status.set('No local raw batches yet. Use Open raw folder for earlier installations.')
            return
        box = tk.Toplevel(self.root)
        box.title('Local scans')
        box.transient(self.root)
        box.grab_set()
        tk.Label(box, text='Reopen originals without previous edits').pack(padx=18,pady=10)
        rows = tk.Listbox(box, width=40, height=12, exportselection=False)
        rows.pack(padx=18)
        for path in batches:
            rows.insert('end', path.parent.name)
        rows.selection_set(0)
        def reopen(event=None):
            if rows.curselection():
                path = batches[rows.curselection()[0]]
                box.destroy()
                self.load(path)
        rows.bind('<Double-Button-1>', reopen)
        ttk.Button(box, text='Open batch', command=reopen).pack(pady=10)

    def choose(self):
        folder = filedialog.askdirectory(initialdir=self.folder if self.folder.is_dir() else Path.home(), mustexist=True)
        if folder:
            self.folder = Path(folder)
            self.destination.configure(text=str(self.folder)[-48:])

    def save_as(self):
        groups = self.editor.groups()
        language = LANGUAGES[self.language.get()]
        options = {k:v.get() for k,v in self.options.items()}
        folder, stem = self.folder, self.stem.get()
        def work():
            if folder == desktop.ROOT / 'exports':
                if folder.is_symlink():
                    raise ValueError('Choose a local output folder without redirection.')
                folder.mkdir(mode=0o700, exist_ok=True)
            if set(language.split('+')) - available_languages():
                raise ValueError('OCR model missing. Install tesseract-lang or select English.')
            return export(groups, folder, stem, language, progress=self.messages.put, **options)
        def done(paths):
            self.saved = paths
            self.dirty = False
            self.status.set(f'Saved {len(paths)} PDF(s) to {folder}')
        self.submit(work, done)

    def reveal(self):
        try:
            subprocess.run(['/usr/bin/open', '-R', str(self.saved[0])], check=True)
        except (OSError, subprocess.CalledProcessError):
            self.status.set('Cannot reveal the PDF. Check the destination folder.')

    def close(self):
        if self.busy:
            self.status.set('Please wait for the current operation to finish.')
        elif self.discard():
            self.pool.shutdown(wait=False)
            self.root.destroy()


if __name__ == '__main__':
    os.umask(0o077)
    Studio(tk.Tk()).root.mainloop()
