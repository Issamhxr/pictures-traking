#!/usr/bin/env python3
"""
trace_from_images.py

Extract GPS coordinates from images' EXIF metadata, plot route on a Folium map,
and export an interactive HTML map and a GPX file.

Usage (CLI):
  python trace_from_images.py --files img1.jpg img2.jpg ...
  python trace_from_images.py           # opens a file chooser dialog

You can package this script with PyInstaller (see README.md).
"""
import argparse
import os
import sys
import logging
from datetime import datetime
from typing import List, Optional, Dict, Tuple

import exifread
import folium
import gpxpy.gpx

try:
    # Tkinter is included with standard Python but may not be present in minimal builds
    import tkinter as tk
    from tkinter import filedialog
except Exception:
    tk = None
    filedialog = None

logging.basicConfig(level=logging.INFO, format='%(message)s')


def _rational_to_float(r):
    # exifread returns Ratio objects with num and den
    try:
        return float(r.num) / float(r.den)
    except Exception:
        return float(r)


def _dms_to_decimal(dms_values) -> float:
    # dms_values is typically a list of 3 Ratio objects: degrees, minutes, seconds
    if len(dms_values) < 3:
        # fallback: try converting a single value
        return _rational_to_float(dms_values[0])
    deg = _rational_to_float(dms_values[0])
    minute = _rational_to_float(dms_values[1])
    sec = _rational_to_float(dms_values[2])
    return deg + (minute / 60.0) + (sec / 3600.0)


def get_gps_data(image_path: str) -> Optional[Dict]:
    """Extract GPS and timestamp EXIF data from an image.

    Returns a dict with keys: 'file', 'lat', 'lon', 'timestamp' (datetime or None)
    or None if no GPS data found.
    """
    try:
        with open(image_path, 'rb') as f:
            tags = exifread.process_file(f, details=False)

        lat_tag = tags.get('GPS GPSLatitude')
        lat_ref_tag = tags.get('GPS GPSLatitudeRef')
        lon_tag = tags.get('GPS GPSLongitude')
        lon_ref_tag = tags.get('GPS GPSLongitudeRef')

        if not lat_tag or not lon_tag or not lat_ref_tag or not lon_ref_tag:
            return None

        lat = _dms_to_decimal(lat_tag.values)
        lon = _dms_to_decimal(lon_tag.values)

        lat_ref = lat_ref_tag.printable.strip()
        lon_ref = lon_ref_tag.printable.strip()

        if lat_ref and lat_ref.upper() != 'N':
            lat = -abs(lat)
        if lon_ref and lon_ref.upper() != 'E':
            lon = -abs(lon)

        # Attempt to get timestamp if available
        timestamp = None
        time_tag = tags.get('EXIF DateTimeOriginal') or tags.get('Image DateTime')
        if time_tag:
            time_str = time_tag.printable.replace('\x00', '').strip()
            try:
                # Typical format: 'YYYY:MM:DD HH:MM:SS'
                timestamp = datetime.strptime(time_str, '%Y:%m:%d %H:%M:%S')
            except Exception:
                try:
                    timestamp = datetime.fromisoformat(time_str)
                except Exception:
                    timestamp = None

        return {'file': image_path, 'lat': lat, 'lon': lon, 'timestamp': timestamp}
    except Exception as e:
        logging.debug(f"Error reading EXIF from {image_path}: {e}")
        return None


def extract_gps_from_files(file_paths: List[str]) -> List[Dict]:
    """Process a list of files and return a list of GPS dicts sorted by timestamp when available."""
    points = []
    for p in file_paths:
        if not os.path.isfile(p):
            logging.warning(f"Skipping non-file: {p}")
            continue
        gps = get_gps_data(p)
        if gps:
            points.append(gps)
            logging.info(f"[OK] GPS found in {os.path.basename(p)} -> ({gps['lat']:.6f}, {gps['lon']:.6f})")
        else:
            logging.info(f"[X] No GPS in {os.path.basename(p)}")

    # If timestamps are available, sort by timestamp; else preserve provided order
    if any(pt['timestamp'] for pt in points):
        points = sorted(points, key=lambda x: (x['timestamp'] or datetime.min))

    return points


def create_map(points: List[Dict], output_html: str = 'route_from_photos.html',
               output_gpx: Optional[str] = 'route_from_photos.gpx', zoom_start: int = 15) -> None:
    """Create and save a Folium map and optional GPX from a list of point dicts."""
    if not points:
        raise ValueError('No points to plot')

    center = (points[0]['lat'], points[0]['lon'])
    m = folium.Map(location=center, zoom_start=zoom_start)

    route_coords: List[Tuple[float, float]] = []
    for i, pt in enumerate(points, start=1):
        coord = (pt['lat'], pt['lon'])
        route_coords.append(coord)
        popup = os.path.basename(pt['file'])
        if pt['timestamp']:
            popup += f"\n{pt['timestamp'].isoformat(sep=' ')}"
        folium.Marker(location=coord, popup=popup).add_to(m)

    folium.PolyLine(route_coords, color='blue', weight=3).add_to(m)
    m.save(output_html)
    logging.info(f"✔ Map saved: {output_html}")

    if output_gpx:
        gpx = gpxpy.gpx.GPX()
        track = gpxpy.gpx.GPXTrack()
        gpx.tracks.append(track)
        segment = gpxpy.gpx.GPXTrackSegment()
        track.segments.append(segment)
        for lat, lon in route_coords:
            segment.points.append(gpxpy.gpx.GPXTrackPoint(latitude=lat, longitude=lon))
        with open(output_gpx, 'w', encoding='utf-8') as f:
            f.write(gpx.to_xml())
        logging.info(f"✔ GPX saved: {output_gpx}")


def choose_files_gui() -> List[str]:
    if filedialog is None:
        raise RuntimeError('Tkinter file dialog is not available in this Python build')
    root = tk.Tk()
    root.withdraw()
    file_paths = filedialog.askopenfilenames(title='Select images', filetypes=[('Images', '*.jpg *.jpeg *.png *.tif *.tiff')])
    return list(root.tk.splitlist(file_paths))


def parse_args():
    p = argparse.ArgumentParser(description='Build a map from images with GPS EXIF data')
    p.add_argument('--files', '-f', nargs='+', help='Image files to process')
    p.add_argument('--output-html', '-o', default='route_from_photos.html', help='Output HTML map filename')
    p.add_argument('--output-gpx', '-g', default='route_from_photos.gpx', help='Output GPX filename (use "" to skip)')
    p.add_argument('--nogui', action='store_true', help='Do not open file chooser GUI')
    return p.parse_args()


def main():
    args = parse_args()
    files: List[str] = []

    if args.files:
        files = args.files
    elif not args.nogui and filedialog is not None:
        logging.info('Opening file chooser...')
        files = choose_files_gui()
    else:
        logging.error('No files specified. Use --files or run without --nogui to open a file chooser.')
        sys.exit(1)

    if not files:
        logging.error('No files selected.')
        sys.exit(1)

    points = extract_gps_from_files(files)
    if not points:
        logging.error('No GPS points found in the selected images.')
        sys.exit(1)

    output_gpx = args.output_gpx if args.output_gpx != '' else None
    create_map(points, output_html=args.output_html, output_gpx=output_gpx)


if __name__ == '__main__':
    main()

