from __future__ import annotations

import struct
import zlib

import numpy as np
import rasterio
from rasterio.transform import from_origin

from app.api.processing import render_xyz_tile


def test_chirps_style_geotiff_renders_actual_xyz_tile_pixels(tmp_path):
    path = tmp_path / "test-only-rainfall.tif"
    values = np.arange(1, 401, dtype=np.float32).reshape(20, 20)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=20,
        height=20,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=from_origin(74.75, 12.95, 0.01, 0.01),
        nodata=-9999,
    ) as destination:
        destination.write(values, 1)

    png = render_xyz_tile(path, 8, 181, 118, 1, None, None, "precipitation_monthly")

    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    offset = 8
    compressed = bytearray()
    dimensions = None
    while offset < len(png):
        length = struct.unpack(">I", png[offset : offset + 4])[0]
        kind = png[offset + 4 : offset + 8]
        payload = png[offset + 8 : offset + 8 + length]
        if kind == b"IHDR":
            dimensions = struct.unpack(">2I", payload[:8])
        elif kind == b"IDAT":
            compressed.extend(payload)
        offset += length + 12

    assert dimensions == (256, 256)
    decoded = zlib.decompress(compressed)
    rgba_rows = [decoded[row * 1025 + 1 : row * 1025 + 1025] for row in range(256)]
    pixels = np.frombuffer(b"".join(rgba_rows), dtype=np.uint8).reshape(256, 256, 4)
    assert np.count_nonzero(pixels[..., 3]) > 0
    assert np.unique(pixels[..., :3].reshape(-1, 3), axis=0).shape[0] > 1
