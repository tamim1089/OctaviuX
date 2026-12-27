#!/bin/sh
cd "$(dirname "$0")" || exit 1
[ -x .venv/bin/python ] && [ -f models/speech/silero_vad.onnx ] || ./setup.sh || exit 1
exec .venv/bin/python -m octaviux "$@"
