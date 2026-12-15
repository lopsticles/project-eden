#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
if ! test -x .venv/bin/eden; then
    python3 -m venv .venv
    .venv/bin/python -m pip install -e '.[server]'
fi
exec .venv/bin/eden start "$@"
