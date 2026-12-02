"""Test images in every format a browser or an attacker could upload, for workloads that have
an image upload. They are made by the project's own Pillow in a child process, so making them
does not count as the app running code.
"""

import os
import struct
import subprocess
import sys

# Made by the project's own Pillow in a child process (see make_images).
FORMATS = ["png", "jpeg", "gif", "ico", "bmp", "pcx", "tiff", "xbm", "eps", "dcx", "psd", "fpx"]

_MAKE = r"""
import io, struct, sys
from pathlib import Path
from PIL import Image
out = Path(sys.argv[1])
rgb = Image.new("RGB", (16, 16), (200, 30, 30))
rgb.save(str(out / "upload.ico"), "ICO", sizes=[(16, 16)])
for fmt, ext in [("PNG", "png"), ("JPEG", "jpeg"), ("BMP", "bmp"),
                 ("PCX", "pcx"), ("TIFF", "tiff"), ("EPS", "eps")]:
    rgb.save(str(out / ("upload." + ext)), fmt)
frames = [Image.new("P", (8, 8), i) for i in (1, 2)]
frames[0].save(str(out / "upload.gif"), "GIF", save_all=True, append_images=frames[1:])
rgb.convert("1").save(str(out / "upload.xbm"), "XBM")
pcx = io.BytesIO(); rgb.save(pcx, "PCX")
# DCX: magic, one component offset, end of directory, then a PCX image
(out / "upload.dcx").write_bytes(struct.pack("<III", 0x3ADE68B1, 12, 0) + pcx.getvalue())
"""


def _psd():
    """A 1x1 RGB Photoshop file with an empty layer table, so the layer parser runs."""
    header = b"8BPS" + struct.pack(">H6xHIIHH", 1, 3, 1, 1, 8, 3)
    layers = struct.pack(">I", 2) + struct.pack(">h", 0)  # layer info: 0 layers
    sections = struct.pack(">I", 0) + struct.pack(">I", 0) + struct.pack(">I", len(layers)) + layers
    return header + sections + struct.pack(">H", 0) + b"\x00\x00\x00"


def _fpx():
    """An OLE2 compound file whose root has the FlashPix class id and nothing else.

    Enough for Pillow to pick its FlashPix reader and start parsing; the image itself is empty.
    """
    endchain, free, nostream = 0xFFFFFFFE, 0xFFFFFFFF, 0xFFFFFFFF
    header = (
        bytes.fromhex("D0CF11E0A1B11AE1") + bytes(16)
        + struct.pack("<HHHHH6xIIIIIIIII", 0x3E, 3, 0xFFFE, 9, 6, 0, 1, 1, 0, 4096,
                      endchain, 0, endchain, 0)
        + struct.pack("<109I", 0, *([free] * 108))
    )
    fat = struct.pack("<128I", 0xFFFFFFFD, endchain, *([free] * 126))
    name = "Root Entry".encode("utf-16-le") + b"\x00\x00"
    clsid = struct.pack("<IHH", 0x56616700, 0xC154, 0x11CE) + bytes.fromhex("855300AA00A1F95B")
    root = (
        name.ljust(64, b"\x00") + struct.pack("<HBBIII", len(name), 5, 1, nostream, nostream,
                                               nostream)
        + clsid + struct.pack("<IQQIQ", 0, 0, 0, endchain, 0)
    )
    empty = bytes(64) + struct.pack("<HBBIII", 0, 0, 0, nostream, nostream, nostream) + bytes(52)
    return header + fat + root + empty * 3


def make_images(scratch):
    folder = scratch / "images"
    folder.mkdir(exist_ok=True)
    # PRB_NO_RECORD: this helper process is the harness's, not the app's (harness/site)
    env = dict(os.environ, PRB_NO_RECORD="1")
    subprocess.run([sys.executable, "-c", _MAKE, str(folder)], check=True, env=env)  # noqa: S603
    (folder / "upload.psd").write_bytes(_psd())
    (folder / "upload.fpx").write_bytes(_fpx())
    return folder
