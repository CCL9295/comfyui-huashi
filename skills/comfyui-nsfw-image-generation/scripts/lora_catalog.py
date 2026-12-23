#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Scan local LoRA safetensors metadata to help pick character/style/pose/outfit/SM LoRAs.

Only reads the safetensors JSON header (no torch / no GPU needed).

Usage:
  python lora_catalog.py [--loras-dir DIR] [--out catalog.json] [--query KEYWORD ...]
                         [--json]

Default LoRA directory: COMFYUI_LORAS_DIR environment variable, or common
ComfyUI portable layout under the current drive/user home if found.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import struct
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

def _find_default_loras_dir() -> str:
    env = os.environ.get("COMFYUI_LORAS_DIR")
    if env:
        return env
    candidates = [
        Path("models/loras"),
        Path("ComfyUI/models/loras"),
        Path.cwd() / "ComfyUI" / "models" / "loras",
        Path.home() / "ComfyUI" / "models" / "loras",
        Path(r"D:\ComfyUI\ComfyUI_windows_portable\ComfyUI\models\loras"),
        Path(r"C:\ComfyUI\models\loras"),
    ]
    for p in candidates:
        if p.is_dir():
            return str(p)
    return str(candidates[0])


DEFAULT_LORAS_DIR = _find_default_loras_dir()
MAX_HEADER_BYTES = 256 * 1024 * 1024


def parse_maybe_json(value):
    if not isinstance(value, str):
        return value
    text = value.strip()
    if not text:
        return value
    if text[0] in "[{":
        try:
            return json.loads(text)
        except Exception:
            return value
    return value


def read_safetensors_metadata(path: Path) -> dict:
    with path.open("rb") as f:
        raw_len = f.read(8)
        if len(raw_len) != 8:
            return {}
        header_len = struct.unpack("<Q", raw_len)[0]
        if header_len <= 0 or header_len > MAX_HEADER_BYTES:
            return {}
        raw = f.read(header_len)
    try:
        header = json.loads(raw.decode("utf-8"))
    except Exception:
        return {}
    meta = header.get("__metadata__")
    return meta if isinstance(meta, dict) else {}


def flatten_tag_counts(obj, counts: dict, depth: int = 0) -> None:
    if depth > 6:
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                flatten_tag_counts(v, counts, depth + 1)
            elif isinstance(v, (int, float)):
                key = str(k)
                counts[key] = counts.get(key, 0.0) + float(v)
    elif isinstance(obj, list):
        for item in obj:
            flatten_tag_counts(item, counts, depth + 1)


def split_words(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        out = []
        for item in value:
            out.extend(split_words(item))
        return out
    if isinstance(value, dict):
        out = []
        for v in value.values():
            out.extend(split_words(v))
        return out
    text = str(value).strip()
    if not text:
        return []
    parsed = parse_maybe_json(text)
    if parsed is not value and isinstance(parsed, (list, dict)):
        return split_words(parsed)
    parts = re.split(r"[\n,;|]+", text)
    return [p.strip().strip('"').strip("'") for p in parts if p.strip()]


def guess_base_model(meta: dict, rel_name: str) -> str:
    fields = []
    for key in (
        "ss_base_model_version", "modelspec.architecture", "modelspec.base_model",
        "ss_sd_model_name", "ss_network_dim", "ss_network_alpha",
    ):
        val = meta.get(key)
        if val:
            fields.append(str(val))
    text = " ".join(fields + [rel_name]).lower()
    if "moss" in text:
        return "moss"
    if "illustrious" in text:
        return "illustrious"
    if "noob" in text:
        return "noobai"
    if "pony" in text:
        return "pony"
    if "flux" in text:
        return "flux"
    if "sd_xl" in text or "sdxl" in text or "stable-diffusion-xl" in text:
        return "sdxl"
    if "sd_v1" in text or "sd1.5" in text or "sd 1.5" in text or "v1-5" in text:
        return "sd15"
    return "unknown"


def summarize_lora(path: Path, root: Path) -> dict:
    meta = read_safetensors_metadata(path)
    rel = str(path.relative_to(root)).replace("\\", "/")
    trigger = []
    for key in (
        "ss_trigger_words", "trigger_words", "trained_words", "activation_text",
        "modelspec.trigger_phrase", "modelspec.activation_text",
    ):
        if key in meta:
            trigger.extend(split_words(meta.get(key)))
    if not trigger and meta.get("modelspec.description"):
        desc = str(meta.get("modelspec.description"))
        if len(desc) <= 200:
            trigger.extend(split_words(desc)[:12])

    counts: dict[str, float] = {}
    for key in ("ss_tag_frequency", "tag_frequency", "modelspec.tag_frequency"):
        if key in meta:
            flatten_tag_counts(parse_maybe_json(meta.get(key)), counts)
    top_tags = [k for k, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:30]]

    base = guess_base_model(meta, rel)
    return {
        "name": rel,
        "file": str(path),
        "size_mb": round(path.stat().st_size / (1024 * 1024), 2),
        "base_guess": base,
        "architecture": meta.get("modelspec.architecture") or meta.get("ss_base_model_version") or "",
        "output_name": meta.get("ss_output_name") or meta.get("modelspec.title") or "",
        "trigger_words": list(dict.fromkeys(trigger)),
        "top_tags": top_tags,
        "network_dim": meta.get("ss_network_dim") or meta.get("network_dim") or "",
        "network_alpha": meta.get("ss_network_alpha") or meta.get("network_alpha") or "",
        "training_images": meta.get("ss_num_train_images") or "",
        "comment": str(meta.get("ss_training_comment") or meta.get("modelspec.description") or "")[:200],
        "metadata_keys": sorted(meta.keys()),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Scan LoRA safetensors metadata")
    ap.add_argument("--loras-dir", default=os.environ.get("COMFYUI_LORAS_DIR") or DEFAULT_LORAS_DIR)
    ap.add_argument("--out", help="Write catalog JSON to this path")
    ap.add_argument("--query", nargs="*", default=[], help="Filter by keyword (name/trigger/tags/base)")
    ap.add_argument("--json", action="store_true", help="Print full JSON instead of a compact table")
    args = ap.parse_args()

    root = Path(args.loras_dir)
    if not root.exists() or not root.is_dir():
        print(json.dumps({
            "error": f"LoRA directory not found: {root}",
            "hint": "Pass --loras-dir or set COMFYUI_LORAS_DIR",
        }, ensure_ascii=False))
        return 2

    files = sorted(root.rglob("*.safetensors"))
    items = []
    for path in files:
        try:
            items.append(summarize_lora(path, root))
        except Exception as exc:  # keep scanning other files
            items.append({
                "name": str(path.relative_to(root)).replace("\\", "/"),
                "file": str(path),
                "error": str(exc),
            })

    queries = [q.lower() for q in args.query if q.strip()]
    if queries:
        def haystack(item: dict) -> str:
            return " ".join([
                item.get("name", ""),
                item.get("output_name", ""),
                item.get("base_guess", ""),
                item.get("architecture", ""),
                item.get("comment", ""),
                " ".join(item.get("trigger_words", [])),
                " ".join(item.get("top_tags", [])),
            ]).lower()

        items = [it for it in items if any(q in haystack(it) for q in queries)]

    payload = {
        "loras_dir": str(root),
        "count": len(items),
        "total_safetensors": len(files),
        "loras": items,
    }

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print(f"LoRAs: {len(items)} / {len(files)}  dir={root}")
    for it in items:
        base = it.get("base_guess", "?")
        triggers = ", ".join(it.get("trigger_words", [])[:8])
        tags = ", ".join(it.get("top_tags", [])[:8])
        print(f"- [{base}] {it.get('name')} ({it.get('size_mb', '?')} MB)")
        if triggers:
            print(f"    triggers: {triggers}")
        if tags:
            print(f"    tags: {tags}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())