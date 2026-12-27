#!/bin/sh
# Installs the Python packages and downloads the models (about 610 MB, and 1 GB more with ollama). Safe to run again.
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
    if command -v uv >/dev/null; then uv venv --python 3.12 .venv; else python3 -m venv .venv; fi
fi
if command -v uv >/dev/null; then uv pip install --python .venv/bin/python -r requirements.txt
else .venv/bin/pip install -r requirements.txt; fi

from=https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models
fetch() {   # folder, archive
    [ -f "models/speech/$1/tokens.txt" ] && return
    tmp=$(mktemp -d)
    echo "Downloading $2"
    curl -fL --progress-bar "$from/$2.tar.bz2" -o "$tmp/a.tar.bz2"
    tar -xjf "$tmp/a.tar.bz2" -C "$tmp"
    mkdir -p "models/speech/$1"
    mv "$tmp/$2"/*.int8.* "$tmp/$2/tokens.txt" "models/speech/$1/"
    rm -r "$tmp"
}
fetch fast sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8
fetch big sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8
[ -f models/speech/silero_vad.onnx ] || curl -fL "$from/silero_vad.onnx" -o models/speech/silero_vad.onnx
mkdir -p models/meaning
hf=https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/main
[ -f models/meaning/model.onnx ] || curl -fL "$hf/onnx/model_quantized.onnx" -o models/meaning/model.onnx
[ -f models/meaning/vocab.txt ] || curl -fL "$hf/vocab.txt" -o models/meaning/vocab.txt
if command -v ollama >/dev/null; then       # optional: writes code and texts, and works out long orders (about 1 GB)
    if [ ! -d models/llm/manifests ]; then
        export OLLAMA_HOST=127.0.0.1:11539 OLLAMA_MODELS="$PWD/models/llm"
        ollama serve >/dev/null 2>&1 & server=$!
        sleep 2
        ollama pull qwen2.5-coder:1.5b || echo "The writing model did not download. Everything else works without it."
        kill $server
    fi
else echo "To let him write code and long orders, install ollama from https://ollama.com and run ./setup.sh again."; fi
sha256sum --quiet -c models/speech.sha256 && echo "Models are complete."

[ -w /dev/uinput ] || echo 'One more step, so it may move the mouse. Run this, then log out and in:
  echo '"'"'KERNEL=="uinput", GROUP="input", MODE="0660"'"'"' | sudo tee /etc/udev/rules.d/60-octaviux.rules && sudo usermod -aG input $USER && sudo modprobe uinput'
