#!/usr/bin/env bash
# Source this; do not execute it.   source env.sh

LLP_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export LLP_ROOT

# Key4hep stack, PINNED. The vertexer and the generator are compiled against this;
# following the generic setup.sh would eventually move the stack out from under them.
export K4STACK="${K4STACK:-/cvmfs/sw.hsf.org/key4hep/releases/2026-04-08/x86_64-almalinux9-gcc14.2.0-opt/key4hep-stack/2026-04-08-i6h4f2/setup.sh}"

# Upstream working trees. bootstrap.sh puts them in external/.
# If you already have clones elsewhere, export these before sourcing:
#   export TUT=~/llp-dv/DisplacedVertexTutorial-FCCee
#   export DV=~/llp-dv/DisplacedVertexing
export TUT="${TUT:-$LLP_ROOT/external/DisplacedVertexTutorial-FCCee}"
export DV="${DV:-$LLP_ROOT/external/DisplacedVertexing}"

if [[ -n "${LLPDV_ENV:-}" ]]; then
  echo "llp-dv environment already set up in this shell"
  return 0
fi

if [[ ! -r "$K4STACK" ]]; then
  echo "ERROR: K4STACK not readable:" >&2
  echo "  $K4STACK" >&2
  echo "Do NOT fall through to the generic setup.sh -- the tutorial's setup.sh will" >&2
  echo "silently drop you on an LCG nightly with a different k4geo and DETECTOR." >&2
  return 1
fi
source "$K4STACK"

export LD_LIBRARY_PATH="$DV/install/lib64:${LD_LIBRARY_PATH:-}"
export PYTHONPATH="$DV/install/python:${PYTHONPATH:-}"

cd "$TUT" || return 1
source setup.sh

export LLPDV_ENV=1
echo "llp-dv ready"
echo "  k4run    : $(command -v k4run)"
echo "  DETECTOR : ${DETECTOR:-<UNSET -- STOP, do not run anything>}"
echo "  TUT      : $TUT"
echo "  DV       : $DV"
