# trace_from_images

Extract GPS coordinates from images' EXIF metadata, plot a route between locations on a Folium map, and export an interactive HTML and GPX file.

Features

- Extract GPS latitude/longitude and (when available) timestamp from images using `exifread`.
- Interactive map generation with `folium` including markers and a connecting polyline.
- GPX export using `gpxpy`.
- Choose input images via a GUI file chooser (Tkinter) or pass file paths via the CLI.

Quick start

1. Install dependencies (recommended in a virtualenv):

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Run the script and choose images via a file dialog:

```powershell
python trace_from_images.py
```

Or pass files on the command line:

```powershell
python trace_from_images.py --files photo1.jpg photo2.jpg photo3.jpg
```

Output

- `route_from_photos.html` — Interactive map viewable in any browser.
- `route_from_photos.gpx` — GPX track of the route.

Packaging with PyInstaller

To create a single-file executable (Windows example):

```powershell
pip install pyinstaller
pyinstaller --onefile trace_from_images.py
```

Notes:

- On Windows the `--add-data` syntax is `"SRC;DEST"`. The above example doesn't bundle extra files; adapt if you include assets.
- Tkinter is required for the file dialog GUI. If you plan to run the app without Python installed, ensure the target machine will include any GUI dependencies.

If you want, I can build the PyInstaller spec for you and run PyInstaller locally (I will need permission to run commands).
