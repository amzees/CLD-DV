#!/usr/bin/env bash
# Build the vertexer and the generator. Needs the pinned stack: run after bootstrap.sh
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/env.sh"

echo "=== DisplacedVertexing ==="
cd "$DV"
rm -rf build
cmake -B build -S . -DCMAKE_BUILD_TYPE=RelWithDebInfo -DCMAKE_INSTALL_PREFIX="$PWD/install"
cmake --build build -j8 --target install
ls -l install/lib64/libDisplacedVertexing.so

echo "=== generator ==="
cd "$TUT"
rm -f generate_dv_sample
./build_generator.sh
./test_generation.sh

echo
echo "build complete"
