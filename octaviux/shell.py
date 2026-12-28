"""Terminal commands. For files, disk, memory and settings one command is faster and surer than clicking.

Only programs that read run at once, and only without the options that make them write. Everything else shows the
whole command and waits for a yes."""
import re
import shlex
import subprocess
from pathlib import Path

READS = dict.fromkeys("ls df du free cal uptime uname hostname nproc pwd echo ps top lscpu lsblk lsusb head tail wc cut grep stat sensors pgrep whoami acpi".split(), r"$^") | {
    "find": r"-(?:delete|exec|ok|fprint|fls)", "sort": r"-[a-zA-Z]*o|--[oc]", "date": r"-[a-zA-Z]*s|--s"}


def reads_only(cmd):
    cmd = cmd.replace("2>/dev/null", "")
    if re.search(r"[;&<>`\\{}\n]|\$(?!(?:HOME|USER)\b)", cmd):       # anything that can hide a second command or another option
        return False
    try:
        parts = [shlex.split(p) for p in cmd.split("|")]
    except ValueError:
        return False
    return all(p and p[0] in READS and not any(re.match(READS[p[0]], w) for w in p[1:]) for p in parts)


def run(cmd):
    """(did it work, what it said)"""
    if re.search(r"\b(?:sudo|su|pkexec)\b", cmd):
        return False, "That needs your password, so run it in a terminal."
    cmd = re.sub(r"^top\b(?!.*\s-b)", "top -b -n 1", cmd)      # without it top wants a terminal
    try:
        r = subprocess.run(["bash", "-c", cmd], cwd=Path.home(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=20)
    except subprocess.TimeoutExpired:
        return False, "It took longer than 20 seconds, so I stopped it."
    return r.returncode == 0, (r.stdout + r.stderr).strip()[:4000]
