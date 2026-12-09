"""Turn a photo/poster PNG into a black-on-white edge map for png2mesh.

png2mesh refines every element containing a dark pixel. Feeding it this edge
map instead of the raw image makes the mesh follow dark/bright boundaries
(letters, band borders) while uniform dark regions stay coarse.

Run with pvpython (needs numpy + vtk):
  pvpython make_edge_map.py IN.png OUT.png [--threshold 300] [--radius 1] [--blur 1]
                            [--mode dark|gradient]
"""
import argparse

import numpy as np
import vtk
from vtk.util import numpy_support


def read_png(path):
    reader = vtk.vtkPNGReader()
    reader.SetFileName(path)
    reader.Update()
    img = reader.GetOutput()
    nx, ny, _ = img.GetDimensions()
    arr = numpy_support.vtk_to_numpy(img.GetPointData().GetScalars())
    ncomp = arr.shape[1] if arr.ndim == 2 else 1
    # VTK stores rows bottom-up; flip to file order (top row first).
    return arr.reshape(ny, nx, ncomp)[::-1].astype(np.float64)


def write_png(path, rgb):
    ny, nx, _ = rgb.shape
    img = vtk.vtkImageData()
    img.SetDimensions(nx, ny, 1)
    flat = np.ascontiguousarray(rgb[::-1]).reshape(-1, 3).astype(np.uint8)
    vtk_arr = numpy_support.numpy_to_vtk(flat, deep=1, array_type=vtk.VTK_UNSIGNED_CHAR)
    img.GetPointData().SetScalars(vtk_arr)
    writer = vtk.vtkPNGWriter()
    writer.SetFileName(path)
    writer.SetInputData(img)
    writer.Write()


def box_blur(a, r):
    """Separable box blur with edge padding."""
    if r <= 0:
        return a
    k = 2 * r + 1
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r, r)
        p = np.pad(a, pad, mode="edge")
        c = np.cumsum(p, axis=axis)
        c = np.concatenate([np.zeros_like(np.take(c, [0], axis=axis)), c], axis=axis)
        a = (np.take(c, range(k, c.shape[axis]), axis=axis)
             - np.take(c, range(0, c.shape[axis] - k), axis=axis)) / k
    return a


def dilate(mask, r):
    """Binary dilation with a (2r+1)^2 square via shifted ORs."""
    out = mask.copy()
    p = np.pad(mask, r, mode="edge")
    ny, nx = mask.shape
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= p[r + dy:r + dy + ny, r + dx:r + dx + nx]
    return out


def local_range(a, r):
    """max - min of a over a (2r+1)^2 square neighborhood."""
    p = np.pad(a, r, mode="edge")
    ny, nx = a.shape
    lo, hi = a.copy(), a.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            win = p[r + dy:r + dy + ny, r + dx:r + dx + nx]
            np.minimum(lo, win, out=lo)
            np.maximum(hi, win, out=hi)
    return hi - lo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--threshold", type=float, default=300,
                    help="dark if r+g+b < threshold (0..765)")
    ap.add_argument("--radius", type=int, default=1, help="edge thickness in px")
    ap.add_argument("--blur", type=int, default=1, help="box blur radius before thresholding")
    ap.add_argument("--mode", choices=["dark", "gradient"], default="dark",
                    help="dark: boundaries of r+g+b<threshold; gradient: any local "
                         "r+g+b contrast > threshold (best on flat/cleaned images)")
    args = ap.parse_args()

    img = read_png(args.input)
    rgb_sum = img[..., :3].sum(axis=2)
    rgb_sum = box_blur(rgb_sum, args.blur)
    dark = rgb_sum < args.threshold
    if args.mode == "dark":
        # Edge: dark pixel next to a bright pixel, or bright pixel next to a dark one.
        edge = (dark & dilate(~dark, args.radius)) | (~dark & dilate(dark, args.radius))
    else:
        edge = local_range(rgb_sum, args.radius) > args.threshold

    out = np.full(img.shape[:2] + (3,), 255, dtype=np.uint8)
    out[edge] = 0
    write_png(args.output, out)
    msg = f"[edge_map] {edge.sum()} edge pixels of {edge.size} ({100.0 * edge.mean():.2f}%)"
    if args.mode == "dark":
        msg += f", dark fraction {100.0 * dark.mean():.1f}%"
    print(msg)


if __name__ == "__main__":
    main()
