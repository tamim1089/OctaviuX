"""Runs on the rented machine: ollama, the model, the gate and a tunnel. Prints the address on the last line."""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE, MODEL = Path("/content"), os.environ.get("MODEL", "qwen3.5:4b")
ENV = dict(os.environ, OLLAMA_HOST="127.0.0.1:11577", OLLAMA_FLASH_ATTENTION="1", OLLAMA_KV_CACHE_TYPE="q8_0", OLLAMA_NUM_PARALLEL="1",
           OLLAMA_MAX_LOADED_MODELS="1", OLLAMA_LLM_LIBRARY="cuda_v12")


def sh(command):
    subprocess.run(command, shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def stay(log, *command):
    """Starts something that goes on after this script. Its words go to a file, because a full pipe would stop it."""
    return subprocess.Popen(command, env=ENV, stdin=subprocess.DEVNULL, stdout=open(HERE / log, "w"), stderr=subprocess.STDOUT, start_new_session=True)


def up(url):
    try:
        return urllib.request.urlopen(url, timeout=2).status == 200
    except OSError:
        return False


if not shutil.which("ollama"):
    sh("command -v zstd || (apt-get -qq update && apt-get -qq install -y zstd)")
    sh("curl -fsSL https://ollama.com/install.sh | sh")
if not (HERE / "cloudflared").exists():
    sh(f"curl -fsSL -o {HERE}/cloudflared https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 && chmod +x {HERE}/cloudflared")
if not up("http://127.0.0.1:11577/api/version"):
    stay("ollama.log", "ollama", "serve")
subprocess.run("pkill -f content/gate.py; pkill -f content/cloudflared", shell=True)
stay("tunnel.log", str(HERE / "cloudflared"), "tunnel", "--no-autoupdate", "--url", "http://127.0.0.1:8091")
while not up("http://127.0.0.1:11577/api/version"):
    time.sleep(0.3)
subprocess.run(["ollama", "pull", MODEL], env=ENV, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
# Loaded now, so that your first order does not wait for it.
urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11577/api/chat", json.dumps({"model": MODEL, "messages": [{"role": "user", "content": "hello"}],
                       "think": False, "stream": False, "keep_alive": -1, "options": {"num_ctx": 4096, "num_predict": 1}}).encode()), timeout=300).read()
stay("gate.log", sys.executable, str(HERE / "gate.py"), MODEL)
for _ in range(100):
    m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", (HERE / "tunnel.log").read_text())
    if m:
        break
    time.sleep(0.3)
print("ADDRESS", m[0] if m else "none")
