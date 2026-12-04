"""Histórico de execuções: arquivos JSON imutáveis (nunca sobrescreve). A persistência no banco vem na integração com o Django."""
from __future__ import annotations

import json
import os


def save_run(response: dict, out_dir: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"run_{response['run_id']}.json")
    with open(path, "x", encoding="utf-8") as f:       # modo 'x': falha se já existir
        json.dump(response, f, ensure_ascii=False, indent=2, default=str)
    return path


def load_run(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def list_runs(out_dir: str) -> list:
    return sorted(p for p in os.listdir(out_dir) if p.startswith("run_") and p.endswith(".json")) if os.path.isdir(out_dir) else []
