#!/bin/sh
# Install Splicairn for the current user, then check the installation.
#
#   curl -LsSf https://github.com/Mustafa-elsherif/splicairn/releases/latest/download/install.sh | sh
#
# Installs the release wheel with uv, pipx or pip --user, whichever is found
# first, and runs `splicairn doctor`. Set SPLICAIRN_WHEEL to a local wheel file
# or another wheel URL to install that wheel instead.
set -eu

version="@VERSION@"
wheel="${SPLICAIRN_WHEEL:-}"
if [ -z "$wheel" ]; then
  case "$version" in
    @*)
      echo "This copy has no release version. Set SPLICAIRN_WHEEL to a wheel file or URL." >&2
      exit 1
      ;;
  esac
  wheel="https://github.com/Mustafa-elsherif/splicairn/releases/download/v$version/splicairn-$version-py3-none-any.whl"
elif [ -f "$wheel" ]; then
  wheel="$(cd "$(dirname "$wheel")" && pwd)/$(basename "$wheel")"
fi

if command -v uv >/dev/null 2>&1; then
  echo "Installing $wheel with uv"
  uv tool install --force --python 3.12 "$wheel"
  bin="$(uv tool dir --bin)"
  hint="Run 'uv tool update-shell' or add $bin to PATH to use splicairn in new terminals."
elif command -v pipx >/dev/null 2>&1; then
  echo "Installing $wheel with pipx"
  pipx install --force "$wheel"
  bin="$(pipx environment --value PIPX_BIN_DIR)"
  hint="Run 'pipx ensurepath' or add $bin to PATH to use splicairn in new terminals."
else
  python=""
  for candidate in python3.12 python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 &&
      "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
      python="$candidate"
      break
    fi
  done
  if [ -z "$python" ]; then
    echo "Splicairn needs uv, pipx or Python 3.11 or newer. Install uv from https://docs.astral.sh/uv/ and run this again." >&2
    exit 1
  fi
  echo "Installing $wheel with $python -m pip --user"
  if ! "$python" -m pip install --user --upgrade "$wheel"; then
    echo "pip could not install Splicairn here. Install uv from https://docs.astral.sh/uv/ and run this again." >&2
    exit 1
  fi
  bin="$("$python" -c 'import sysconfig; print(sysconfig.get_path("scripts", sysconfig.get_preferred_scheme("user")))')"
  hint="Add $bin to PATH to use splicairn in new terminals."
fi

exe="$bin/splicairn"
if [ ! -x "$exe" ]; then
  echo "The installer finished, but $exe was not found." >&2
  exit 1
fi
case ":$PATH:" in
  *":$bin:"*) ;;
  *) echo "$hint" ;;
esac
echo "Checking the installation"
"$exe" doctor
echo
echo "Splicairn is installed. Start with: splicairn setup"
