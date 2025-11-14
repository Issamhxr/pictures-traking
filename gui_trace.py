"""Improved GUI wrapper for trace_from_images using Tkinter.

Features:
- Multi-file selection with Treeview showing filename, latitude, longitude, timestamp
- Move Up / Move Down for ordering
- Remove / Clear files
- Set output HTML and GPX filenames and output folder
- Option to open map after creation
- Embedded preview using pywebview when available (falls back to default browser)
- On-screen log panel showing progress messages
"""
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
from typing import List, Optional

from trace_from_images import extract_gps_from_files, create_map, get_gps_data

# Optional embedded browser for previewing the generated HTML map
try:
    import webview
    _WEBVIEW_AVAILABLE = True
except Exception:
    webview = None
    _WEBVIEW_AVAILABLE = False


class TraceGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Trace From Images')
        self.geometry('900x520')
        self.minsize(800, 480)

        self._entries: List[dict] = []  # each entry: {'file', 'lat', 'lon', 'timestamp'}
        self._last_output_html: Optional[str] = None

        self._build_ui()

    def _build_ui(self):
        frm = ttk.Frame(self, padding=8)
        frm.pack(fill='both', expand=True)

        top = ttk.Frame(frm)
        top.pack(fill='both', expand=True)

        # Left: Treeview with files
        left = ttk.Frame(top)
        left.pack(side='left', fill='both', expand=True)

        btn_frame = ttk.Frame(left)
        btn_frame.pack(fill='x', pady=(0, 6))
        ttk.Button(btn_frame, text='Add Files', command=self.add_files).pack(side='left')
        ttk.Button(btn_frame, text='Remove Selected', command=self.remove_selected).pack(side='left', padx=6)
        ttk.Button(btn_frame, text='Clear', command=self.clear_files).pack(side='left')
        ttk.Button(btn_frame, text='Move Up', command=self.move_up).pack(side='left', padx=6)
        ttk.Button(btn_frame, text='Move Down', command=self.move_down).pack(side='left')

        cols = ('file', 'lat', 'lon', 'time')
        self.tree = ttk.Treeview(left, columns=cols, show='headings', selectmode='extended')
        self.tree.heading('file', text='File')
        self.tree.heading('lat', text='Latitude')
        self.tree.heading('lon', text='Longitude')
        self.tree.heading('time', text='Timestamp')
        self.tree.column('file', width=380)
        self.tree.column('lat', width=110, anchor='center')
        self.tree.column('lon', width=110, anchor='center')
        self.tree.column('time', width=180, anchor='center')
        self.tree.pack(fill='both', expand=True)

        # Right: options and actions
        right = ttk.Frame(top, width=320)
        right.pack(side='right', fill='y')

        ttk.Label(right, text='Output HTML:').pack(anchor='w')
        self.out_html_var = tk.StringVar(value='route_from_photos.html')
        ttk.Entry(right, textvariable=self.out_html_var).pack(fill='x', pady=(0, 8))

        ttk.Label(right, text='Output GPX (leave empty to skip):').pack(anchor='w')
        self.out_gpx_var = tk.StringVar(value='route_from_photos.gpx')
        ttk.Entry(right, textvariable=self.out_gpx_var).pack(fill='x', pady=(0, 8))

        ttk.Label(right, text='Output folder:').pack(anchor='w')
        folder_frame = ttk.Frame(right)
        folder_frame.pack(fill='x', pady=(0, 8))
        self.out_folder_var = tk.StringVar(value=os.getcwd())
        ttk.Entry(folder_frame, textvariable=self.out_folder_var).pack(side='left', fill='x', expand=True)
        ttk.Button(folder_frame, text='Browse', command=self.choose_folder).pack(side='left', padx=6)

        self.open_after_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(right, text='Open map after create', variable=self.open_after_var).pack(anchor='w', pady=(0, 8))

        self.sort_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(right, text='Sort by EXIF timestamp when available', variable=self.sort_var).pack(anchor='w', pady=(0, 8))

        self.run_btn = ttk.Button(right, text='Run', command=self.on_run)
        self.run_btn.pack(fill='x', pady=(8, 6))

        self.preview_btn = ttk.Button(right, text='Preview Map', command=self.preview_map, state='disabled')
        self.preview_btn.pack(fill='x')

        ttk.Separator(right).pack(fill='x', pady=8)

        self.status_var = tk.StringVar(value='Ready')
        ttk.Label(right, textvariable=self.status_var, foreground='blue').pack(anchor='w')
        self.progress = ttk.Progressbar(right, mode='indeterminate')
        self.progress.pack(fill='x', pady=(8, 0))

        # Bottom: log panel
        bottom = ttk.Frame(frm)
        bottom.pack(fill='both', expand=False, pady=(8, 0))
        ttk.Label(bottom, text='Log:').pack(anchor='w')
        self.log_text = tk.Text(bottom, height=8, wrap='none')
        self.log_text.pack(fill='both', expand=True)
        self.log_text.config(state='disabled')

    # Utilities
    def log(self, msg: str):
        self.log_text.config(state='normal')
        self.log_text.insert('end', msg + '\n')
        self.log_text.see('end')
        self.log_text.config(state='disabled')

    def choose_folder(self):
        d = filedialog.askdirectory(title='Select output folder', initialdir=self.out_folder_var.get())
        if d:
            self.out_folder_var.set(d)

    # File operations
    def add_files(self):
        paths = filedialog.askopenfilenames(title='Select images', filetypes=[('Images', '*.jpg *.jpeg *.png *.tif *.tiff')])
        for p in self.tk.splitlist(paths):
            if not p:
                continue
            if any(e['file'] == p for e in self._entries):
                self.log(f"Skipping duplicate: {os.path.basename(p)}")
                continue
            # get quick GPS info (may be None)
            try:
                gps = get_gps_data(p)
            except Exception:
                gps = None
            lat_s = f"{gps['lat']:.6f}" if gps else ''
            lon_s = f"{gps['lon']:.6f}" if gps else ''
            ts_s = gps['timestamp'].isoformat(sep=' ') if gps and gps.get('timestamp') else ''
            self._entries.append({'file': p, 'lat': gps['lat'] if gps else None, 'lon': gps['lon'] if gps else None, 'timestamp': gps.get('timestamp') if gps else None})
            self.tree.insert('', 'end', values=(os.path.basename(p), lat_s, lon_s, ts_s))
            self.log(f"Added: {os.path.basename(p)}")

    def remove_selected(self):
        sel = list(self.tree.selection())
        for item in sel:
            idx = self.tree.index(item)
            name = self.tree.item(item, 'values')[0]
            self.tree.delete(item)
            try:
                self._entries.pop(idx)
            except Exception:
                pass
            self.log(f"Removed: {name}")

    def clear_files(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._entries.clear()
        self.log('Cleared file list')

    def move_up(self):
        sel = list(self.tree.selection())
        if not sel:
            return
        for item in sel:
            idx = self.tree.index(item)
            if idx <= 0:
                continue
            vals = self.tree.item(item, 'values')
            prev = self.tree.get_children()[idx-1]
            # swap values
            prev_vals = self.tree.item(prev, 'values')
            self.tree.item(prev, values=vals)
            self.tree.item(item, values=prev_vals)
            # swap entries
            self._entries[idx-1], self._entries[idx] = self._entries[idx], self._entries[idx-1]

    def move_down(self):
        children = self.tree.get_children()
        sel = list(self.tree.selection())
        if not sel:
            return
        for item in reversed(sel):
            idx = self.tree.index(item)
            if idx >= len(children)-1:
                continue
            vals = self.tree.item(item, 'values')
            next_item = children[idx+1]
            next_vals = self.tree.item(next_item, 'values')
            self.tree.item(next_item, values=vals)
            self.tree.item(item, values=next_vals)
            self._entries[idx+1], self._entries[idx] = self._entries[idx], self._entries[idx+1]

    # Run processing
    def on_run(self):
        if not self._entries:
            messagebox.showwarning('No files', 'Please add one or more image files.')
            return

        out_html_name = self.out_html_var.get().strip() or 'route_from_photos.html'
        out_gpx_name = self.out_gpx_var.get().strip()
        out_gpx_name = out_gpx_name if out_gpx_name != '' else None
        out_folder = self.out_folder_var.get() or os.getcwd()
        open_after = self.open_after_var.get()

        out_html = os.path.join(out_folder, out_html_name)
        out_gpx = os.path.join(out_folder, out_gpx_name) if out_gpx_name else None

        # Build file list in current order
        files = [e['file'] for e in self._entries]

        # Disable UI
        self.run_btn.config(state='disabled')
        self.progress.start(10)
        self.status_var.set('Processing...')
        self.log('Starting processing...')

        thread = threading.Thread(target=self._run_process, args=(files, out_html, out_gpx, self.sort_var.get(), open_after), daemon=True)
        thread.start()

    def _run_process(self, files: List[str], out_html: str, out_gpx: Optional[str], sort_by_timestamp: bool, open_after: bool):
        try:
            self.log(f'Extracting GPS from {len(files)} files...')
            points = extract_gps_from_files(files)
            if not points:
                self._on_done('No GPS points found in the selected images.', error=True)
                return

            if not sort_by_timestamp:
                # preserve files order: sort points by the file order provided
                order = {os.path.abspath(f): i for i, f in enumerate(files)}
                points = sorted(points, key=lambda p: order.get(os.path.abspath(p['file']), 0))

            self.log('Creating map...')
            create_map(points, output_html=out_html, output_gpx=out_gpx)
            self._last_output_html = out_html
            self._on_done(f'Done — map saved: {out_html} (GPX: {out_gpx or "skipped"})', open_after=open_after)
        except Exception as e:
            self._on_done(f'Error: {e}', error=True)

    def _on_done(self, message: str, error: bool = False, open_after: bool = False):
        def update():
            self.progress.stop()
            self.run_btn.config(state='normal')
            self.status_var.set(message)
            self.log(message)
            # enable preview button if map exists
            if self._last_output_html and os.path.isfile(self._last_output_html):
                self.preview_btn.config(state='normal')
                if open_after:
                    try:
                        os.startfile(self._last_output_html)
                    except Exception:
                        pass
            if error:
                messagebox.showerror('Error', message)
            else:
                messagebox.showinfo('Success', message)
        self.after(10, update)

    # Preview
    def preview_map(self):
        if not self._last_output_html or not os.path.isfile(self._last_output_html):
            messagebox.showwarning('No map', 'No generated map available to preview.')
            return
        path = os.path.abspath(self._last_output_html)
        url = 'file://' + path.replace('\\', '/')
        if _WEBVIEW_AVAILABLE:
            def _open():
                try:
                    webview.create_window('Map Preview', url)
                    webview.start()
                except Exception as e:
                    self.log(f'Embedded preview failed: {e}. Opening in default browser.')
                    try:
                        os.startfile(path)
                    except Exception:
                        pass
            threading.Thread(target=_open, daemon=True).start()
        else:
            try:
                os.startfile(path)
            except Exception:
                messagebox.showinfo('Preview', f'Could not open map file: {path}')


def main():
    app = TraceGUI()
    app.mainloop()


if __name__ == '__main__':
    main()
"""GUI wrapper for trace_from_images using Tkinter.

Features:
- Select multiple image files
- Set output HTML and GPX filenames
- Option to sort by EXIF timestamp
- Run processing in background and show progress/status
"""
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
from typing import List

from trace_from_images import extract_gps_from_files, create_map

# Optional embedded browser for previewing the generated HTML map
try:
    import webview
    _WEBVIEW_AVAILABLE = True
except Exception:
    webview = None
    _WEBVIEW_AVAILABLE = False


class TraceGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Trace From Images')
        self.geometry('700x420')
        self.resizable(False, False)

        self.files: List[str] = []

        self._build_ui()

    def _build_ui(self):
        frm = ttk.Frame(self, padding=10)
        frm.pack(fill='both', expand=True)

        # File list and controls
        left = ttk.Frame(frm)
        left.grid(row=0, column=0, sticky='nswe', padx=(0, 10))

        btn_frame = ttk.Frame(left)
        btn_frame.pack(fill='x', pady=(0, 6))
        ttk.Button(btn_frame, text='Add Files', command=self.add_files).pack(side='left')
        ttk.Button(btn_frame, text='Remove Selected', command=self.remove_selected).pack(side='left', padx=6)
        ttk.Button(btn_frame, text='Clear', command=self.clear_files).pack(side='left')

        self.listbox = tk.Listbox(left, width=60, height=18, selectmode=tk.EXTENDED)
        self.listbox.pack(fill='both', expand=True)

        # Right panel for options
        right = ttk.Frame(frm)
        right.grid(row=0, column=1, sticky='nswe')

        out_html_lbl = ttk.Label(right, text='Output HTML:')
        out_html_lbl.pack(anchor='w')
        self.out_html_var = tk.StringVar(value='route_from_photos.html')
        ttk.Entry(right, textvariable=self.out_html_var, width=30).pack(fill='x', pady=(0, 8))

        out_gpx_lbl = ttk.Label(right, text='Output GPX (empty to skip):')
        out_gpx_lbl.pack(anchor='w')
        self.out_gpx_var = tk.StringVar(value='route_from_photos.gpx')
        ttk.Entry(right, textvariable=self.out_gpx_var, width=30).pack(fill='x', pady=(0, 8))

        self.sort_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(right, text='Sort by EXIF timestamp when available', variable=self.sort_var).pack(anchor='w', pady=(0, 8))

        self.run_btn = ttk.Button(right, text='Run', command=self.on_run)
        self.run_btn.pack(fill='x', pady=(6, 6))

        self.preview_btn = ttk.Button(right, text='Preview Map', command=self.preview_map, state='disabled')
        self.preview_btn.pack(fill='x')

        self.status = tk.StringVar(value='Ready')
        ttk.Label(right, textvariable=self.status, foreground='blue').pack(anchor='w')

        self.progress = ttk.Progressbar(right, mode='indeterminate')
        self.progress.pack(fill='x', pady=(8, 0))

        # store last output HTML path for preview
        self._last_output_html = None

    def add_files(self):
        paths = filedialog.askopenfilenames(title='Select images', filetypes=[('Images', '*.jpg *.jpeg *.png *.tif *.tiff')])
        for p in self.tk.splitlist(paths):
            if p and p not in self.files:
                self.files.append(p)
                self.listbox.insert(tk.END, p)

    def remove_selected(self):
        sel = list(self.listbox.curselection())
        for index in reversed(sel):
            self.files.pop(index)
            self.listbox.delete(index)

    def clear_files(self):
        self.files.clear()
        self.listbox.delete(0, tk.END)

    def on_run(self):
        if not self.files:
            messagebox.showwarning('No files', 'Please add one or more image files.')
            return

        out_html = self.out_html_var.get().strip() or 'route_from_photos.html'
        out_gpx = self.out_gpx_var.get().strip()
        out_gpx = out_gpx if out_gpx != '' else None

        # Disable controls
        self.run_btn.config(state='disabled')
        self.progress.start(10)
        self.status.set('Processing...')

        # Run in background thread
        thread = threading.Thread(target=self._run_process, args=(list(self.files), out_html, out_gpx, self.sort_var.get()), daemon=True)
        thread.start()

    def _run_process(self, files: List[str], out_html: str, out_gpx: str, sort_by_timestamp: bool):
        try:
            # If user requested preserve order (sort_by_timestamp False) then we pass files as-is
            points = extract_gps_from_files(files)
            if not points:
                self._on_done('No GPS points found in the selected images.', error=True)
                return

            # If user disabled timestamp sorting, we will preserve provided order (extract_gps_from_files sorts when timestamps exist)
            if not sort_by_timestamp:
                # reorder points to match files order
                file_index = {f: i for i, f in enumerate(files)}
                points = sorted(points, key=lambda p: file_index.get(os.path.basename(p['file']), 0))

            create_map(points, output_html=out_html, output_gpx=out_gpx)
            # store for preview
            self._last_output_html = out_html
            self._on_done(f'Done — map saved: {out_html} (GPX: {out_gpx or "skipped"})')
        except Exception as e:
            self._on_done(f'Error: {e}', error=True)

    def _on_done(self, message: str, error: bool = False):
        def update():
            self.progress.stop()
            self.run_btn.config(state='normal')
            self.status.set(message)
            # enable preview button if map was created
            if self._last_output_html and os.path.isfile(self._last_output_html):
                self.preview_btn.config(state='normal')
            if error:
                messagebox.showerror('Error', message)
            else:
                messagebox.showinfo('Success', message)
        self.after(10, update)

    def preview_map(self):
        """Preview the last generated HTML map. Uses pywebview if available, otherwise opens default browser."""
        if not self._last_output_html or not os.path.isfile(self._last_output_html):
            messagebox.showwarning('No map', 'No generated map available to preview.')
            return

        path = os.path.abspath(self._last_output_html)
        url = 'file://' + path.replace('\\', '/')

        if _WEBVIEW_AVAILABLE:
            # run webview in a separate thread to avoid blocking the Tk mainloop
            def _open():
                try:
                    webview.create_window('Map Preview', url)
                    webview.start()
                except Exception as e:
                    # fallback to default browser
                    messagebox.showerror('Preview error', f'Embedded preview failed: {e}\nOpening in browser instead.')
                    os.startfile(path)

            t = threading.Thread(target=_open, daemon=True)
            t.start()
        else:
            # fallback: open in default browser
            try:
                os.startfile(path)
            except Exception:
                messagebox.showinfo('Preview', f'Could not open embedded preview. Map file: {path}')


def main():
    app = TraceGUI()
    app.mainloop()


if __name__ == '__main__':
    main()
