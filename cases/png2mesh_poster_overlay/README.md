# Case README: png2mesh poster overlay

## Case description

This case turns a poster image into adaptive t8code meshes. It then renders each mesh as a wireframe on top of the poster, for visualizations of adaptive mesh refinement.

The case is self-contained: by default it generates a dummy A0-style poster ([scripts/make_dummy_poster.py](scripts/make_dummy_poster.py)) with the t8code logo (`t8code_logo.png` from the fetched t8code sources), a "t8code" title and a black bottom band. An own image can be used instead via `INPUT_IMAGE`.

The mesh is refined along the *edges* of the poster's graphics (letters, logo, frame and bands), and stays coarse in uniform areas. To do this, the case first converts the image into a black-on-white edge map and passes that map to [png2mesh](https://github.com/dlr-amr/png2mesh). png2mesh refines every element that contains a dark pixel. Passing it the raw image would instead fill whole dark regions with the finest elements.

Three meshes are produced:
* `quad`: quadrilateral mesh (one quad tree on the unit square)
* `triangle`: triangle mesh (two triangle trees on the unit square)
* `hybrid`: mixed triangle/quad mesh (t8code's periodic hybrid coarse mesh with 6 trees)

## Workflow

The `run.sh` script executes the following steps:
1. Configure, build and install t8code.
2. Configure and build png2mesh against the installed t8code.
3. Generate the 2048x2048 dummy poster (or resample `INPUT_IMAGE` with ImageMagick) and compute the edge map ([scripts/make_edge_map.py](scripts/make_edge_map.py), run with `pvpython`).
4. For each element shape: run `png2mesh_demo` on the edge map (with 2:1 balance), then render the balanced mesh on top of the image ([scripts/render_overlay.py](scripts/render_overlay.py), run with `pvbatch`).
5. List the rendered images.

The parameters at the top of `run.sh` can be overridden with environment variables, e.g. `MAXLEVEL=10`, `EDGE_THRESHOLD`, `CROP`, `RESOLUTION`, `INPUT_IMAGE` or `PARAVIEW_BIN`.

## Output

Each `output/<shape>/` folder (`quad`, `triangle`, `hybrid`) contains:
* `t8code_poster_<shape>_overlay.png`: the image with the mesh drawn on top (4096 px wide; black mesh lines over light areas, white lines over dark areas. Other line colors via `--color level|solid` in `scripts/render_overlay.py`)
* `t8code_poster_<shape>_overlay.pvsm`: a ParaView state file for interactive adjustment (load it with ParaView 5.13)
* `t8_png_adapt_*.pvtu` / `t8_png_balance_*.pvtu`: the adapted and the 2:1 balanced mesh

`output/t8code_poster.png` is the generated poster, `output/t8code_poster_edges.png` the edge map that png2mesh received.

## Dependencies

### Fetched repositories

* `t8code` commit e90aa8f from `https://github.com/DLR-AMR/t8code.git`
* `png2mesh` commit a522e4f from `https://github.com/dlr-amr/png2mesh.git`

### Teamserver modules

`t8code/t8code-development-gcc13-mpich`

### Other dependencies

* MPI version 3.0 or higher
* C++ compiler supporting C++20
* Ninja build system
* PNG library development files
* ImageMagick (`convert`), only when using an own image via `INPUT_IMAGE`
* ParaView 5.13 (`pvpython`, `pvbatch`, including numpy), found via `PARAVIEW_BIN` or `PATH`. On the teamserver, `prepare_on_teamserver.sh` sets `PARAVIEW_BIN` to the spack ParaView 5.13.2 binaries, because the `paraview/5.13.2-*` module fails to load its adios2 dependency. ParaView 5.12.0-RC1 from the AMR modules crashes on this machine and should not be used.

## Usage

To run this case:
```bash
cmake . -DCASE_DIR=cases/png2mesh_poster_overlay -DON_TEAMSERVER=ON
```
Omit `-DON_TEAMSERVER=ON` on other systems and provide the dependencies listed above yourself.

To use an own poster image instead of the generated dummy poster, set `INPUT_IMAGE` (absolute path or relative to the case folder; any format ImageMagick reads, e.g. PNG, JPEG, WebP). Non-square images are padded with white to a square. Adjust `CROP` to the poster area in unit-square coordinates if needed:
```bash
INPUT_IMAGE=/path/to/my_poster.png CROP="0.15 0.85 0.0 1.0" \
  cmake . -DCASE_DIR=cases/png2mesh_poster_overlay -DON_TEAMSERVER=ON
```
All other parameters at the top of `run.sh` (e.g. `MAXLEVEL`, `EDGE_THRESHOLD`, `NAME`) can be set the same way.

## Contact person:

johannes.holke@dlr.de
