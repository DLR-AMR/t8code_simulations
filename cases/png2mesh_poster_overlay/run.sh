#!/usr/bin/env bash

# Get root directory of git repository
REPO_ROOT="$(git rev-parse --show-toplevel)"
source $REPO_ROOT/scripts/helpers.sh

log_msg "\n##################################################"
log_msg "####### Running case: png2mesh_poster_overlay #####"
log_msg "##################################################\n"

CASE_DIR=$(pwd)
export CASE_INSTALL_DIR=$CASE_DIR/install

# Do not pull in the deprecated OpenMPI C++ bindings via mpi.h. Otherwise, C++ code
# including mpi.h has to be linked against libmpi_cxx, which only the mpicxx wrapper does.
# The define has no effect without MPI or with other MPI implementations.
export CXXFLAGS="${CXXFLAGS:+$CXXFLAGS }-DOMPI_SKIP_MPICXX"

# ---- parameters (can be overridden via environment) -----------------------
# By default a dummy poster with the t8code logo is generated. Set INPUT_IMAGE
# to use an own image instead (resampled with ImageMagick).
INPUT_IMAGE=${INPUT_IMAGE:-}
NAME=${NAME:-t8code_poster}
IMAGE_SIZE=${IMAGE_SIZE:-2048}         # poster/image size: IMAGE_SIZE^2 pixels
EDGE_THRESHOLD=${EDGE_THRESHOLD:-60}   # local r+g+b contrast that counts as an edge
EDGE_RADIUS=${EDGE_RADIUS:-1}          # edge thickness in pixels
MAXLEVEL=${MAXLEVEL:-9}                # 9: 4px cells on a 2048px image
NP=${NP:-4}
RESOLUTION=${RESOLUTION:-4096}         # width of the rendered overlay in pixels
CROP=${CROP:-"0.14 0.86 0.0 1.0"}      # visible region in unit-square coordinates
# Folder containing pvpython and pvbatch (ParaView >= 5.13). Set by
# prepare_on_teamserver.sh on the teamserver; otherwise taken from PATH.
if [ -z "${PARAVIEW_BIN:-}" ]; then
  if ! command -v pvbatch > /dev/null; then
    echo "Error: pvbatch not found. Set PARAVIEW_BIN or add ParaView to PATH."
    exit 1
  fi
  PARAVIEW_BIN=$(dirname "$(command -v pvbatch)")
fi
# ---------------------------------------------------------------------------

log_msg "\n##################################################"
log_msg "### Step 1: Build and install t8code"
log_msg "##################################################"
cd libs/t8code-build
# Build t8code, libsc, and p4est as static libraries, so the executables cannot pick up
# other installations of them at runtime, e.g., via LD_LIBRARY_PATH.
cmake ../t8code-src/ -GNinja -DCMAKE_INSTALL_PREFIX=$CASE_INSTALL_DIR \
  -DT8CODE_BUILD_AS_SHARED_LIBRARY=OFF -DBUILD_SHARED_LIBS=OFF
ninja -j 32
ninja install
cd $CASE_DIR

log_msg "\n##################################################"
log_msg "### Step 2: Build png2mesh"
log_msg "##################################################\n"
mkdir -p libs/png2mesh-build && cd libs/png2mesh-build
cmake ../png2mesh-src -GNinja \
  -DCMAKE_PREFIX_PATH=$CASE_INSTALL_DIR \
  -DT8CODE_DIR=$CASE_INSTALL_DIR/lib/cmake/t8code \
  -DP4EST_DIR=$CASE_INSTALL_DIR/lib/cmake/p4est \
  -DSC_DIR=$CASE_INSTALL_DIR/lib/cmake/sc
ninja -j 32
PNG2MESH=$CASE_DIR/libs/png2mesh-build/png2mesh_demo
cd $CASE_DIR

log_msg "\n##################################################"
log_msg "### Step 3: Prepare poster image and edge map"
log_msg "##################################################\n"
mkdir -p output && cd output
if [ -z "$INPUT_IMAGE" ]; then
  # Dummy poster: t8code logo (from the fetched t8code sources), title, black band.
  "$PARAVIEW_BIN/pvpython" $CASE_DIR/scripts/make_dummy_poster.py \
    $CASE_DIR/libs/t8code-src/t8code_logo.png ${NAME}.png --size $IMAGE_SIZE 2>&1 | grep -v "library ABI"
else
  # Own image (absolute or relative to the case folder): scale it to fit into
  # IMAGE_SIZE^2 and pad it with white to a square, because png2mesh maps the
  # image onto the unit square (ImageMagick, Lanczos filter).
  INPUT_IMAGE=$(cd "$CASE_DIR" && realpath "$INPUT_IMAGE")
  convert "$INPUT_IMAGE" -alpha off -filter Lanczos -resize "${IMAGE_SIZE}x${IMAGE_SIZE}" \
    -gravity center -background white -extent "${IMAGE_SIZE}x${IMAGE_SIZE}" ${NAME}.png
fi
# Black-on-white map of all color boundaries; png2mesh refines at its black pixels.
"$PARAVIEW_BIN/pvpython" $CASE_DIR/scripts/make_edge_map.py ${NAME}.png ${NAME}_edges.png \
  --mode gradient --threshold $EDGE_THRESHOLD --radius $EDGE_RADIUS --blur 0 2>&1 | grep -v "library ABI"

log_msg "\n##################################################"
log_msg "### Step 4: Build meshes and render overlays"
log_msg "##################################################\n"
# shape name | png2mesh -e value | png2mesh output label | maxlevel
# The hybrid coarse mesh has 6 trees of size 0.5 (instead of one unit-square
# tree), so one level less gives the same finest element size.
for SHAPE_SPEC in "quad 0 Quad $MAXLEVEL" \
                  "triangle 1 Triangle $MAXLEVEL" \
                  "hybrid 2 quadtrihybrid $((MAXLEVEL - 1))"; do
  read -r SHAPE ECHOICE LABEL LEVEL <<< "$SHAPE_SPEC"
  log_msg "--------------------------------------------------"
  log_msg "($SHAPE) png2mesh -e $ECHOICE -m $LEVEL"
  log_msg "--------------------------------------------------"
  mkdir -p $SHAPE && cd $SHAPE
  mpirun -np $NP $PNG2MESH -f ../${NAME}_edges.png -e $ECHOICE -m $LEVEL -t 100 > log
  grep "t8_forest_balance with" log
  # shellcheck disable=SC2086
  "$PARAVIEW_BIN/pvbatch" $CASE_DIR/scripts/render_overlay.py ../${NAME}.png \
    t8_png_balance_${NAME}_edges.png_${LABEL}_t100.pvtu \
    ${NAME}_${SHAPE}_overlay.png --state ${NAME}_${SHAPE}_overlay.pvsm \
    --resolution $RESOLUTION --line-width 1 --crop $CROP 2>&1 | grep -v "library ABI"
  cd ..
done

log_msg "\n##################################################"
log_msg "### Step 5: Summary"
log_msg "##################################################\n"
ls -1 $CASE_DIR/output/*/*_overlay.png

log_msg "\n##################################################"
log_msg "############# Leaving without errors #############"
log_msg "##################################################\n"

exit 0
