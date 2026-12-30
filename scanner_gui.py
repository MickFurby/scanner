# SPDX-License-Identifier: GPL-3.0-or-later
"""Optional local macOS controls for the existing duplex scan command."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def validated_output(folder):
    """Allow only the real scans/<run>/output directory under this checkout."""
    if (folder.name != 'output' or folder.parent.parent != ROOT / 'scans'
            or folder.resolve(strict=True) != folder or not folder.is_dir()):
        raise ValueError('Cannot verify the scan output folder.')
    return folder


def run_scan(keep_blanks):
    if (ROOT / 'scans').is_symlink():
        raise ValueError('The scans folder must be local to this checkout.')
    command = [sys.executable, str(ROOT / 'scan')]
    if keep_blanks:
        command.append('--keep-blanks')
    result = subprocess.run(command, cwd=ROOT, capture_output=True,
                            text=True, errors='replace')
    if result.returncode:
        # Keep device names and raw logs out of the window.
        reason = 'Check the feeder and inspect the latest raw folder before retrying.'
        if 'Missing ' in result.stderr or not (ROOT / 'ix2500-prefix').exists():
            reason = 'Check the backend build and OCR dependencies in INSTALL.md.'
        raise RuntimeError(f'Scan stopped (exit {result.returncode}). {reason}')
    _, separator, folder = result.stdout.rstrip('\n').rpartition('\nSaved ')
    if not separator:
        raise ValueError('Missing scan output location.')
    return validated_output(Path(folder))


def open_output(folder):
    subprocess.run(['/usr/bin/open', str(validated_output(folder))], check=True)


def main():
    try:
        import tkinter as tk
        from tkinter import ttk
    except ImportError:
        version = f'{sys.version_info.major}.{sys.version_info.minor}'
        raise SystemExit(f'Tk is missing. Try brew install python-tk@{version}')

    root = tk.Tk()
    root.title('ScanSnap iX2500')
    panel = ttk.Frame(root, padding=20)
    panel.pack(fill='both', expand=True)
    ttk.Label(panel, text='A4 duplex • Colour • 300 dpi').pack(anchor='w')
    status = tk.StringVar(value='Load the feeder, then start the batch.')
    ttk.Label(panel, textvariable=status, wraplength=360, width=44).pack(pady=12)
    keep = tk.BooleanVar()
    option = ttk.Checkbutton(panel, text='Keep blank sides', variable=keep)
    option.pack(anchor='w')
    output = None
    busy = False

    def finish(job):
        nonlocal output, busy
        if not job.done():
            root.after(200, finish, job)
            return
        busy = False
        start.configure(state='normal')
        option.configure(state='normal')
        try:
            output = job.result()
        except (RuntimeError, ValueError) as error:
            status.set(str(error))
        except OSError:
            status.set('Could not start the scan or locate its output. Check installation.')
        else:
            status.set('Batch complete. Review index.txt for omitted or sparse sides.')
            show.configure(state='normal')

    def begin():
        nonlocal busy
        if busy:
            return
        busy = True
        for button in (start, option, show):
            button.configure(state='disabled')
        status.set('Scanning and processing locally. Wait for completion.')
        root.after(200, finish, pool.submit(run_scan, keep.get()))

    def reveal():
        try:
            open_output(output)
        except (OSError, ValueError, subprocess.CalledProcessError):
            status.set('Cannot open the output folder. Check the scans directory.')

    def close():
        if busy:
            status.set('Please wait for the current scan before closing.')
        else:
            root.destroy()

    start = ttk.Button(panel, text='Scan batch', command=begin)
    start.pack(side='left', pady=12)
    show = ttk.Button(panel, text='Open output', command=reveal, state='disabled')
    show.pack(side='right', pady=12)
    root.protocol('WM_DELETE_WINDOW', close)
    with ThreadPoolExecutor(max_workers=1) as pool:
        root.mainloop()


if __name__ == '__main__':
    main()
