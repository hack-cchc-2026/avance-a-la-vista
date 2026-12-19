"""Identidad del servidor, capturada una sola vez al arrancar."""
import os
from pathlib import Path
import re
import subprocess


def identificar(raiz):
    # git archive sustituye el marcador al exportar un commit.
    sha = "$Format:%H$"
    if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", sha):
        sha = os.getenv("ODINIA_COMMIT", "").strip().lower()
        if not sha and (raiz.parent / ".git").exists():
            try:
                sha = subprocess.check_output(
                    ["git", "rev-parse", "--verify", "HEAD"], cwd=raiz,
                    stderr=subprocess.DEVNULL, timeout=2, text=True
                ).strip()
            except (OSError, subprocess.SubprocessError):
                return ""
    return sha if re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", sha) else ""


COMMIT = identificar(Path(__file__).resolve().parent)
