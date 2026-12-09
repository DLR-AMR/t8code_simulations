#!/usr/bin/env bash

# Get root directory of git repository
REPO_ROOT="$(git rev-parse --show-toplevel)"
source $REPO_ROOT/scripts/helpers.sh

log_msg "--------------------------------------------------"
log_msg "-------- Cleaning png2mesh_poster_overlay --------"
log_msg "--------------------------------------------------"

# Remove fetched dependencies, builds and installation
rm -rf libs/
rm -rf install/

# Remove generated output (the input/ folder is kept)
rm -rf output/

# Remove CMake artifacts created by the top-level workflow
rm -rf CMakeCache.txt CMakeFiles/ Makefile cmake_install.cmake

log_msg "Cleaning complete"
