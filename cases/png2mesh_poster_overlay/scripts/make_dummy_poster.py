"""Generate a dummy A0-style poster with the t8code logo as png2mesh input.

Layout (portrait, A0 aspect ratio 841:1189, centered on a white square canvas):
  - light background with a thin dark frame
  - t8code logo (taken from the fetched t8code sources)
  - large "t8code" title and a subtitle
  - black bottom band with white text

Run with pvpython (needs numpy + vtk):
  pvpython make_dummy_poster.py LOGO.png OUT.png [--size 2048]
"""
import argparse
import os
import sys

import numpy as np
import vtk
from vtk.util import numpy_support

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_edge_map import write_png  # noqa: E402

BACKGROUND = np.array([245, 245, 242], float)
DARK = np.array([20, 20, 20], float)
TITLE = np.array([22, 78, 89], float)  # dark teal of the logo triangle
WHITE = np.array([255, 255, 255], float)


def read_rgba(path):
    """Read a PNG as float RGBA array, rows top-down."""
    reader = vtk.vtkPNGReader()
    reader.SetFileName(path)
    reader.Update()
    img = reader.GetOutput()
    nx, ny, _ = img.GetDimensions()
    arr = numpy_support.vtk_to_numpy(img.GetPointData().GetScalars()).astype(float)
    arr = arr.reshape(ny, nx, -1)[::-1]
    if arr.shape[2] == 3:
        arr = np.concatenate([arr, np.full((ny, nx, 1), 255.0)], axis=2)
    return arr


def resize_rgba(arr, width):
    """Resample an RGBA array to the given width (keeps aspect, windowed-sinc filter)."""
    ny, nx, nc = arr.shape
    img = vtk.vtkImageData()
    img.SetDimensions(nx, ny, 1)
    flat = np.ascontiguousarray(arr[::-1]).reshape(-1, nc)
    img.GetPointData().SetScalars(numpy_support.numpy_to_vtk(flat, deep=1))
    resize = vtk.vtkImageResize()
    resize.SetInputData(img)
    height = int(round(ny * width / nx))
    resize.SetOutputDimensions(width, height, 1)
    resize.InterpolateOn()
    resize.Update()
    out = numpy_support.vtk_to_numpy(resize.GetOutput().GetPointData().GetScalars())
    return np.clip(out.reshape(height, width, nc)[::-1], 0, 255)


def render_text(text, height_px, bold=False, family="Arial"):
    """Render text with VTK's FreeType backend; returns alpha mask (rows top-down)."""
    tprop = vtk.vtkTextProperty()
    if family == "Times":
        tprop.SetFontFamilyToTimes()
    else:
        tprop.SetFontFamilyToArial()
    tprop.SetFontSize(int(height_px))
    tprop.SetBold(bold)
    tprop.SetColor(1, 1, 1)
    image = vtk.vtkImageData()
    renderer = vtk.vtkTextRenderer()
    if not renderer.RenderString(tprop, text, image, [0, 0], 72):
        raise RuntimeError(f"Could not render text '{text}'")
    nx, ny, _ = image.GetDimensions()
    arr = numpy_support.vtk_to_numpy(image.GetPointData().GetScalars()).reshape(ny, nx, -1)
    alpha = arr[::-1, :, 3].astype(float) / 255.0
    # crop to the inked bounding box
    rows = np.where(alpha.max(axis=1) > 0)[0]
    cols = np.where(alpha.max(axis=0) > 0)[0]
    return alpha[rows.min():rows.max() + 1, cols.min():cols.max() + 1]


def blend(canvas, alpha, color, top, left):
    """Alpha-blend a uniformly colored mask into the canvas."""
    h, w = alpha.shape
    region = canvas[top:top + h, left:left + w]
    a = alpha[..., None]
    region[:] = (1 - a) * region + a * color


def blend_rgba(canvas, rgba, top, left):
    h, w, _ = rgba.shape
    region = canvas[top:top + h, left:left + w]
    a = rgba[..., 3:4] / 255.0
    region[:] = (1 - a) * region + a * rgba[..., :3]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("logo")
    ap.add_argument("output")
    ap.add_argument("--size", type=int, default=2048, help="square canvas size in pixels")
    args = ap.parse_args()

    n = args.size
    canvas = np.full((n, n, 3), 255.0)

    # Poster rectangle with A0 aspect ratio, nearly full canvas height.
    ph = int(round(0.98 * n))
    pw = int(round(ph * 841 / 1189))
    top, left = (n - ph) // 2, (n - pw) // 2
    frame = max(2, int(0.008 * n))
    canvas[top:top + ph, left:left + pw] = DARK
    canvas[top + frame:top + ph - frame, left + frame:left + pw - frame] = BACKGROUND

    def cx(width):  # left offset to center an object horizontally on the poster
        return left + (pw - width) // 2

    # Logo
    logo = resize_rgba(read_rgba(args.logo), int(0.55 * pw))
    logo_top = top + int(0.08 * ph)
    blend_rgba(canvas, logo, logo_top, cx(logo.shape[1]))

    # Title and subtitle
    title = render_text("t8code", 0.15 * ph, bold=True)
    title_top = logo_top + logo.shape[0] + int(0.05 * ph)
    blend(canvas, title, TITLE, title_top, cx(title.shape[1]))

    sub = render_text("Adaptive Mesh Refinement", 0.035 * ph)
    sub_top = title_top + title.shape[0] + int(0.035 * ph)
    blend(canvas, sub, DARK, sub_top, cx(sub.shape[1]))

    # Black bottom band with white text
    band_h = int(0.2 * ph)
    band_top = top + ph - frame - band_h
    canvas[band_top:top + ph - frame, left + frame:left + pw - frame] = DARK
    stripe = max(2, int(0.006 * ph))  # thin light line above the band text
    band_text = render_text("github.com/DLR-AMR/t8code", 0.03 * ph)
    text_top = band_top + (band_h - band_text.shape[0]) // 2
    blend(canvas, band_text, WHITE, text_top, cx(band_text.shape[1]))
    line_w = int(0.6 * pw)
    line_top = text_top - int(0.04 * ph)
    canvas[line_top:line_top + stripe, cx(line_w):cx(line_w) + line_w] = WHITE

    write_png(args.output, np.clip(canvas, 0, 255).round())
    print(f"[dummy_poster] wrote {args.output} ({n}x{n}, poster {pw}x{ph} px at "
          f"x={left}, y={top})")


if __name__ == "__main__":
    main()
