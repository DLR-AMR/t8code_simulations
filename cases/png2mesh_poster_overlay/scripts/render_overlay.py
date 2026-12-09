"""Render a png2mesh mesh as a wireframe on top of the original image.

Run with pvbatch (ParaView >= 5.13 recommended; no Threshold filter used):
  pvbatch render_overlay.py IMAGE.png MESH.pvtu OUT.png [--state OUT.pvsm]
      [--resolution 4096] [--color bw|level|solid] [--line-width 1.5]
      [--image-opacity 0.8] [--crop x0 x1 y0 y1]
The mesh lives on [0,1]^2 (t8code unit square); the image is scaled to match.

Mesh line colors (--color):
  bw    (default) black lines over light image areas, white lines over dark
        ones, so the mesh is visible everywhere (image sampled at mesh vertices)
  level colored by refinement level
  solid one dark blue color
"""
import argparse
import os

from paraview.simple import *  # noqa: F401,F403

ap = argparse.ArgumentParser()
ap.add_argument("image")
ap.add_argument("mesh")
ap.add_argument("output")
ap.add_argument("--state", default=None)
ap.add_argument("--resolution", type=int, default=4096)
ap.add_argument("--color", choices=["bw", "level", "solid"], default="bw")
ap.add_argument("--line-width", type=float, default=1.5)
ap.add_argument("--image-opacity", type=float, default=0.8)
ap.add_argument("--crop", type=float, nargs=4, default=None,
                metavar=("X0", "X1", "Y0", "Y1"),
                help="visible region in unit-square coordinates")
args = ap.parse_args()

image_path = os.path.abspath(args.image)
mesh_path = os.path.abspath(args.mesh)

# --- Image as background -------------------------------------------------
img = PNGSeriesReader(registrationName="poster", FileNames=[image_path])
img.UpdatePipeline()
x0, x1, y0, y1, _, _ = img.GetDataInformation().GetExtent()
nx, ny = x1 - x0 + 1, y1 - y0 + 1
# Pixel centers: the outermost pixel centers sit half a pixel inside [0,1].
img.DataSpacing = [1.0 / nx, 1.0 / ny, 1.0]

view = CreateView("RenderView")
view.ViewSize = [args.resolution, args.resolution]
view.OrientationAxesVisibility = 0
view.UseColorPaletteForBackground = 0
view.Background = [1.0, 1.0, 1.0]
view.CameraParallelProjection = 1

img_disp = Show(img, view)
img_disp.SetRepresentationType("Slice")
ColorBy(img_disp, ("POINTS", "PNGImage"))
img_disp.MapScalars = 0  # show true RGB values
img_disp.Opacity = args.image_opacity
img_disp.Translation = [0.5 / nx, 0.5 / ny, 0.0]  # pixel centers

# --- Mesh as wireframe ---------------------------------------------------
mesh = XMLPartitionedUnstructuredGridReader(registrationName="mesh",
                                            FileName=[mesh_path])
mesh_out = mesh
if args.color == "bw":
    # Sample the image brightness (0..255) at the mesh vertices.
    sampled = ResampleWithDataset(registrationName="sample_image",
                                  SourceDataArrays=img, DestinationMesh=mesh)
    gray = Calculator(registrationName="gray", Input=sampled)
    gray.AttributeType = "Point Data"
    gray.ResultArrayName = "gray"
    gray.Function = "(PNGImage_X + PNGImage_Y + PNGImage_Z) / 3"
    mesh_out = gray
# lift mesh slightly above the image to avoid z-fighting
lift = Transform(registrationName="lift", Input=mesh_out)
lift.Transform = "Transform"
lift.Transform.Translate = [0.0, 0.0, 1e-3]

mesh_disp = Show(lift, view)
mesh_disp.SetRepresentationType("Wireframe")
mesh_disp.LineWidth = args.line_width
mesh_disp.RenderLinesAsTubes = 0
if args.color == "bw":
    ColorBy(mesh_disp, ("POINTS", "gray"))
    lut = GetColorTransferFunction("gray")
    # step function: dark image (< 128) -> white line, light image -> black line
    lut.RGBPoints = [0.0, 1.0, 1.0, 1.0,
                     127.0, 1.0, 1.0, 1.0,
                     128.0, 0.0, 0.0, 0.0,
                     255.0, 0.0, 0.0, 0.0]
    lut.AutomaticRescaleRangeMode = "Never"
    mesh_disp.InterpolateScalarsBeforeMapping = 1  # sharp switch along a line
    mesh_disp.SetScalarBarVisibility(view, False)
elif args.color == "level":
    ColorBy(mesh_disp, ("CELLS", "level"))
    lut = GetColorTransferFunction("level")
    lut.ApplyPreset("Plasma (matplotlib)", True)
    lut.InvertTransferFunction()  # coarse = yellow, fine = dark purple
    rng = mesh.CellData["level"].GetRange()
    lut.RescaleTransferFunction(rng[0], rng[1])
    mesh_disp.SetScalarBarVisibility(view, False)
else:
    ColorBy(mesh_disp, None)
    mesh_disp.AmbientColor = mesh_disp.DiffuseColor = [0.0, 0.33, 0.62]

# --- Camera --------------------------------------------------------------
cx0, cx1, cy0, cy1 = args.crop if args.crop else (0.0, 1.0, 0.0, 1.0)
w, h = cx1 - cx0, cy1 - cy0
view.ViewSize = [args.resolution, int(round(args.resolution * h / w))]
# The first Render() auto-resets the camera, so do it before positioning.
Render(view)
view.CameraPosition = [(cx0 + cx1) / 2, (cy0 + cy1) / 2, 5.0]
view.CameraFocalPoint = [(cx0 + cx1) / 2, (cy0 + cy1) / 2, 0.0]
view.CameraViewUp = [0.0, 1.0, 0.0]
view.CameraParallelScale = h / 2

Render(view)
SaveScreenshot(args.output, view, ImageResolution=view.ViewSize,
               TransparentBackground=0)
print(f"[render_overlay] wrote {args.output} ({view.ViewSize[0]}x{view.ViewSize[1]})")
if args.state:
    SaveState(args.state)
    print(f"[render_overlay] wrote {args.state}")
