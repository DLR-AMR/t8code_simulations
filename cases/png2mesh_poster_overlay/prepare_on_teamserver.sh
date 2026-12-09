#!/usr/bin/env bash

# Get root directory of git repository
REPO_ROOT="$(git rev-parse --show-toplevel)"
source $REPO_ROOT/scripts/helpers.sh

log_msg "--------------------------------------------------"
log_msg "---------- Preparing Teamserver settings ---------"
log_msg "--------------------------------------------------"

# Purge currently loaded modules.
echo "Purge loaded modules"
module purge

# Load required modules.
echo "Load required modules"
module load t8code/t8code-development-gcc13-mpich

# ParaView for the edge map (pvpython) and the rendering (pvbatch).
# The ParaView 5.12.0-RC1 AMR module crashes, and the spack paraview/5.13.2
# module fails to load its adios2 dependency, so use the spack binaries directly.
export PARAVIEW_BIN=/tools/modulesystem/spack-25.1/opt/spack/linux-ubuntu22.04-x86_64_v3/gcc-13.3.0/paraview-5.13.2-h6n3n7ljfmbzyjspsztqjzsummwqihzl/bin

echo "Done preparing Teamserver"
