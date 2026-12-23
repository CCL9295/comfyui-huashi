#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generic ComfyUI HTTP API helper for the comfyui-image-generation skill.

Only depends on the Python standard library. Works with any model/workflow as
long as the graph is in ComfyUI *API format* (a dict keyed by node id, each
value has ``class_type`` and ``inputs``).

Commands:
  health   [--url URL]
  models   [--out FILE] [--type all|checkpoints|unet|loras|clips|vaes] [--url URL]
  node     CLASS_NAME [--url URL]
  workflows [--url URL]
  workflow PATH [--raw] [--url URL]
  run      --jobs JOBS.json [--out DIR] [--only ID,ID] [--force] [--dry-run]
           [--timeout SECONDS] [--log FILE] [--url URL]
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DEFAULT_URL = "http://127.0.0.1:8188"


# --------------------------------------------------------------------------
# HTTP helpers
# --------------------------------------------------------------------------
class ComfyError(RuntimeError):
    pass


def base_url(args) -> str:
    return (getattr(args, "url", None) or os.environ.get("COMFYUI_URL") or DEFAULT_URL).rstrip("/")


def http_request(url: str, method: str = "GET", payload=None, timeout: float = 60.0) -> bytes:
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise ComfyError(f"HTTP {e.code} for {method} {url}: {body[:2000]}") from None
    except urllib.error.URLError as e:
        raise ComfyError(f"Cannot reach ComfyUI at {url}: {e.reason}") from None


def get_json(url: str, timeout: float = 120.0):
    return json.loads(http_request(url, timeout=timeout).decode("utf-8"))


def post_json(url: str, payload, timeout: float = 60.0):
    return json.loads(http_request(url, "POST", payload, timeout=timeout).decode("utf-8"))


# --------------------------------------------------------------------------
# Introspection
# --------------------------------------------------------------------------
def cmd_health(args):
    url = base_url(args)
    stats = get_json(f"{url}/system_stats", timeout=10)
    system = stats.get("system", {})
    devices = []
    for d in stats.get("devices", []):
        devices.append({
            "name": d.get("name"),
            "type": d.get("type"),
            "vram_total_gb": round((d.get("vram_total") or 0) / (1024 ** 3), 2),
            "vram_free_gb": round((d.get("vram_free") or 0) / (1024 ** 3), 2),
        })
    print(json.dumps({
        "ok": True,
        "url": url,
        "comfyui_version": system.get("comfyui_version"),
        "python_version": system.get("python_version"),
        "os": system.get("os"),
        "devices": devices,
    }, ensure_ascii=False, indent=2))


def _choices(value):
    """Extract the list-of-choices part from an /object_info input spec."""
    if isinstance(value, list) and value and isinstance(value[0], list):
        return [str(x) for x in value[0]]
    # Newer ComfyUI V3 schema: ["COMBO", {"options": [...]}]
    if isinstance(value, list) and len(value) >= 2 and value[0] == "COMBO" and isinstance(value[1], dict):
        opts = value[1].get("options")
        if isinstance(opts, list):
            return [str(x) for x in opts]
    return None


def cmd_models(args):
    url = base_url(args)
    info = get_json(f"{url}/object_info", timeout=180)

    def input_choices(node_name, input_name):
        node = info.get(node_name)
        if not node:
            return []
        for section in ("required", "optional"):
            spec = (node.get("input") or {}).get(section, {}).get(input_name)
            if spec is not None:
                return _choices(spec) or []
        return []

    result = {
        "checkpoints": [],
        "unet": [],
        "loras": [],
        "clips": [],
        "vaes": [],
        "controlnet": [],
        "upscale_models": [],
        "ipadapter": [],
        "clip_vision": [],
        "instantid": [],
        "swap_models": [],
        "face_restore_models": [],
        "reactor_face_models": [],
        "sam_models": [],
        "ultralytics": [],
        "node_availability": {},
        "enhancement_nodes": {},
        "moss_loras": [],
        "moss_edit_loras": [],
        "moss_control_loras": [],
        "moss_edit": {},
    }

    if "CheckpointLoaderSimple" in info:
        result["checkpoints"] = input_choices("CheckpointLoaderSimple", "ckpt_name")
    if "UNETLoader" in info:
        result["unet"] = input_choices("UNETLoader", "unet_name")

    lora_names = []
    for n in ("LoraLoader", "LoraLoaderModelOnly"):
        for name in input_choices(n, "lora_name"):
            if name not in lora_names:
                lora_names.append(name)
    result["loras"] = lora_names
    result["moss_loras"] = [x for x in lora_names if "moss" in x.lower()]
    result["moss_edit_loras"] = [x for x in lora_names if "moss" in x.lower() and "edit" in x.lower()]
    result["moss_control_loras"] = [
        x for x in lora_names
        if "moss" in x.lower() and any(k in x.lower() for k in ("control", "depth", "color"))
    ]

    clip_names = []
    for n, field in (("CLIPLoader", "clip_name"), ("DualCLIPLoader", "clip_name1"), ("DualCLIPLoader", "clip_name2")):
        for name in input_choices(n, field):
            if name not in clip_names:
                clip_names.append(name)
    result["clips"] = clip_names
    result["vaes"] = input_choices("VAELoader", "vae_name")

    # Optional comic-consistency assets exposed by custom nodes (face swap, pose/identity guidance, upscaling).
    for key, node_name, field in (
        ("controlnet", "ControlNetLoader", "control_net_name"),
        ("upscale_models", "UpscaleModelLoader", "model_name"),
        ("ipadapter", "IPAdapterModelLoader", "ipadapter_file"),
        ("clip_vision", "CLIPVisionLoader", "clip_name"),
        ("instantid", "InstantIDModelLoader", "instantid_file"),
        ("swap_models", "ReActorFaceSwap", "swap_model"),
        ("face_restore_models", "ReActorRestoreFace", "model"),
        ("reactor_face_models", "ReActorLoadFaceModel", "face_model"),
        ("sam_models", "SAMLoader", "model_name"),
        ("ultralytics", "UltralyticsDetectorProvider", "model_name"),
    ):
        result[key] = input_choices(node_name, field)

    # Useful metadata for building graphs: which relevant node classes exist.
    for n in (
        "CheckpointLoaderSimple", "UNETLoader", "CLIPLoader", "DualCLIPLoader", "VAELoader",
        "LoraLoader", "LoraLoaderModelOnly", "CLIPTextEncode", "EmptyLatentImage",
        "EmptySD3LatentImage", "EmptyFlux2LatentImage", "KSampler", "KSamplerAdvanced",
        "SamplerCustom", "FluxGuidance", "ModelSamplingFlux", "ModelSamplingAuraFlow",
        "VAEDecode", "SaveImage", "ImageScale", "ImageScaleToTotalPixels", "GetImageSize",
        "TextEncodeQwenImage", "TextEncodeMOSSImageEdit", "MOSSImageControl",
        "SkipLayerGuidanceDiTSimple",
    ):
        if n in info:
            result["node_availability"][n] = True

    # Enhancement node capability map (true/false shown explicitly for easier startup reporting).
    for n in (
        "ReActorFaceSwap", "ReActorFaceSwapOpt", "ReActorRestoreFace", "ReActorFaceBoost",
        "ReActorBuildFaceModel", "ReActorLoadFaceModel", "ReActorFaceSimilarity",
        "InstantIDModelLoader", "InstantIDFaceAnalysis", "ApplyInstantID", "ApplyInstantIDAdvanced",
        "IPAdapterUnifiedLoader", "IPAdapterAdvanced", "IPAdapterFaceID",
        "IPAdapterModelLoader", "CLIPVisionLoader",
        "ControlNetLoader", "ControlNetApplyAdvanced", "SetUnionControlNetType",
        "OpenposePreprocessor", "DWPreprocessor", "AIO_Preprocessor",
        "FaceDetailer", "FaceDetailerPipe", "UltralyticsDetectorProvider", "SAMLoader",
        "UltimateSDUpscale", "UpscaleModelLoader", "ImageUpscaleWithModel",
        "PoseGalleryNode", "CostumeGalleryNode", "PortraitGalleryNode", "CharacterRecipeNode",
        "TextEncodeMOSSImageEdit", "MOSSImageControl", "SkipLayerGuidanceDiTSimple",
        "ImageScaleToTotalPixels", "GetImageSize",
        "PoseNode", "PainterNode",
        "Lora Info (LoraManager)", "LoRA Trigger Words (LoraManager)", "Lora Loader (LoraManager)",
    ):
        result["enhancement_nodes"][n] = n in info

    # Optional hint for CLIPLoader type values (e.g. flux, moss_image, qwen_image...)
    clip_types = []
    node = info.get("CLIPLoader")
    if node:
        spec = (node.get("input") or {}).get("required", {}).get("type")
        types = _choices(spec)
        if types:
            clip_types = types
            result["clip_loader_types"] = types

    # MOSS-Image Edit LoRA readiness (native ComfyUI core nodes since 0.43.0).
    edit_format_options = input_choices("TextEncodeMOSSImageEdit", "edit_format")
    result["moss_edit"] = {
        "ready": bool(
            "TextEncodeMOSSImageEdit" in info
            and result["moss_edit_loras"]
            and "moss_image" in clip_types
            and "SkipLayerGuidanceDiTSimple" in info
        ),
        "node_available": "TextEncodeMOSSImageEdit" in info,
        "edit_format_options": edit_format_options,
        "default_edit_format": "Moss-Image-Edit" if "Moss-Image-Edit" in edit_format_options else (
            edit_format_options[0] if edit_format_options else None
        ),
        "edit_loras": result["moss_edit_loras"],
        "control_loras": result["moss_control_loras"],
        "moss_image_clip_supported": "moss_image" in clip_types,
        "skip_layer_guidance_available": "SkipLayerGuidanceDiTSimple" in info,
    }

    if args.type != "all":
        key = args.type
        out = {key: result.get(key, [])}
    else:
        out = result

    text = json.dumps(out, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)


def cmd_node(args):
    url = base_url(args)
    data = get_json(f"{url}/object_info/{urllib.parse.quote(args.class_name)}", timeout=60)
    if not data:
        raise ComfyError(f"Node class not found: {args.class_name}")
    print(json.dumps(data, ensure_ascii=False, indent=2))


def cmd_workflows(args):
    url = base_url(args)
    q = "/userdata?dir=workflows&recurse=true&full_info=true&split=false"
    try:
        data = get_json(url + q, timeout=30)
    except ComfyError:
        # Some versions use a slightly different signature; fall back to plain listing.
        data = get_json(url + "/userdata?dir=workflows&recurse=true", timeout=30)
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _summarize_ui_workflow(wf):
    nodes = wf.get("nodes") or []
    print(f"UI workflow: {len(nodes)} nodes (NOT API format; use only as parameter/graph reference)")
    for n in nodes:
        nid = n.get("id")
        ntype = n.get("type")
        wv = n.get("widgets_values")
        if wv is not None:
            s = json.dumps(wv, ensure_ascii=False)
            if len(s) > 800:
                s = s[:800] + "..."
            print(f"  [{nid}] {ntype}  widgets={s}")
        else:
            print(f"  [{nid}] {ntype}")


def _summarize_api_workflow(wf):
    print(f"API workflow: {len(wf)} nodes")
    for nid, node in wf.items():
        if not isinstance(node, dict):
            continue
        inputs = node.get("inputs", {})
        summary = {}
        for k, v in inputs.items():
            if isinstance(v, str) and len(v) > 300:
                summary[k] = v[:300] + "..."
            else:
                summary[k] = v
        print(f"  [{nid}] {node.get('class_type')}  inputs={json.dumps(summary, ensure_ascii=False)}")


def cmd_workflow(args):
    url = base_url(args)
    rel = args.path.replace("\\", "/").lstrip("/")
    if not rel.startswith("workflows/"):
        rel = "workflows/" + rel
    enc = urllib.parse.quote(rel, safe="")
    wf = get_json(f"{url}/userdata/{enc}", timeout=60)
    if args.raw:
        print(json.dumps(wf, ensure_ascii=False, indent=2))
        return
    if isinstance(wf, dict) and "nodes" in wf and isinstance(wf["nodes"], list):
        _summarize_ui_workflow(wf)
    elif isinstance(wf, dict) and wf and all(isinstance(v, dict) and "class_type" in v for v in wf.values()):
        _summarize_api_workflow(wf)
    else:
        print(json.dumps(wf, ensure_ascii=False, indent=2)[:4000])


# --------------------------------------------------------------------------
# Batch runner
# --------------------------------------------------------------------------
ROLE_ALIASES = {
    "positive": "positive",
    "prompt": "positive",
    "negative": "negative",
    "latent": "latent",
    "ksampler": "ksampler",
    "sampler": "ksampler",
    "save": "save",
    "saveimage": "save",
}


def _pick_input_name(node_inputs: dict, candidates):
    for c in candidates:
        if c in node_inputs:
            return c
    return candidates[0]


def _resolve_node_id(role_or_id: str, nodes_map: dict, graph: dict) -> str:
    key = str(role_or_id)
    if key in nodes_map:
        return str(nodes_map[key])
    if key in graph:
        return key
    alias = ROLE_ALIASES.get(key.lower())
    if alias and alias in nodes_map:
        return str(nodes_map[alias])
    raise ComfyError(f"Unknown node role/id: {role_or_id}")


def _apply_job(base_graph: dict, nodes_map: dict, job: dict, defaults: dict) -> dict:
    graph = copy.deepcopy(base_graph)
    merged = {}
    merged.update(defaults or {})
    for k, v in job.items():
        if k != "overrides":
            merged[k] = v

    def node_for(role):
        if role not in nodes_map:
            return None, None
        nid = str(nodes_map[role])
        if nid not in graph:
            raise ComfyError(f"nodes.{role} -> {nid} not found in base graph")
        return nid, graph[nid]

    pos_id, pos_node = node_for("positive")
    if pos_id and "prompt" in merged:
        key = _pick_input_name(pos_node.get("inputs", {}), ["text", "prompt", "string"])
        pos_node.setdefault("inputs", {})[key] = merged["prompt"]

    neg_id, neg_node = node_for("negative")
    if neg_id and "negative" in merged:
        key = _pick_input_name(neg_node.get("inputs", {}), ["text", "prompt", "string"])
        neg_node.setdefault("inputs", {})[key] = merged["negative"]

    lat_id, lat_node = node_for("latent")
    if lat_id:
        ins = lat_node.setdefault("inputs", {})
        if "width" in merged:
            ins["width"] = int(merged["width"])
        if "height" in merged:
            ins["height"] = int(merged["height"])

    ks_id, ks_node = node_for("ksampler")
    if ks_id:
        ins = ks_node.setdefault("inputs", {})
        if "seed" in merged:
            seed_key = "noise_seed" if "noise_seed" in ins else "seed"
            ins[seed_key] = int(merged["seed"])
        if "steps" in merged:
            ins["steps"] = int(merged["steps"])
        if "cfg" in merged:
            ins["cfg"] = float(merged["cfg"])
        if "sampler_name" in merged:
            ins["sampler_name"] = merged["sampler_name"]
        if "sampler" in merged:
            ins["sampler_name"] = merged["sampler"]
        if "scheduler" in merged:
            ins["scheduler"] = merged["scheduler"]
        if "denoise" in merged:
            ins["denoise"] = float(merged["denoise"])

    save_id, save_node = node_for("save")
    if save_id:
        prefix = merged.get("prefix", merged.get("save_prefix", merged.get("filename_prefix")))
        if prefix is not None:
            save_node.setdefault("inputs", {})["filename_prefix"] = prefix

    # Arbitrary per-node overrides: {"ksampler": {"cfg": 3.5}, "12": {"text": "..."}}
    for target, fields in (job.get("overrides") or {}).items():
        nid = _resolve_node_id(target, nodes_map, graph)
        if not isinstance(fields, dict):
            raise ComfyError(f"overrides[{target}] must be an object")
        graph[nid].setdefault("inputs", {}).update(fields)
    return graph


def _wait_history(url: str, prompt_id: str, timeout: float, poll: float = 2.0):
    start = time.time()
    while True:
        hist = get_json(f"{url}/history/{prompt_id}", timeout=30)
        if prompt_id in hist:
            entry = hist[prompt_id]
            status = entry.get("status") or {}
            status_str = status.get("status_str")
            if status_str == "error":
                raise ComfyError(f"ComfyUI execution error for {prompt_id}: {json.dumps(status, ensure_ascii=False)[:1500]}")
            return entry
        if time.time() - start > timeout:
            raise ComfyError(f"Timeout after {timeout}s waiting for prompt {prompt_id}")
        time.sleep(poll)


def _download_outputs(url: str, entry: dict, out_dir: Path, job_id: str):
    outputs = entry.get("outputs") or {}
    files = []
    for node_id in sorted(outputs.keys(), key=lambda x: int(x) if str(x).isdigit() else str(x)):
        node_out = outputs[node_id]
        for img in (node_out.get("images") or []):
            filename = img.get("filename")
            if not filename:
                continue
            qs = urllib.parse.urlencode({
                "filename": filename,
                "subfolder": img.get("subfolder", ""),
                "type": img.get("type", "output"),
            })
            data = http_request(f"{url}/view?{qs}", timeout=120)
            ext = Path(filename).suffix or ".png"
            target = out_dir / (f"{job_id}{ext}" if not files else f"{job_id}_{len(files) + 1}{ext}")
            target.write_bytes(data)
            files.append({"path": str(target), "comfy_filename": filename, "subfolder": img.get("subfolder", "")})
    if not files:
        raise ComfyError(f"Prompt {job_id} finished but produced no images in outputs")
    return files


def cmd_run(args):
    url = base_url(args)
    jobs_path = Path(args.jobs).resolve()
    spec = json.loads(jobs_path.read_text(encoding="utf-8"))

    if isinstance(spec, list):
        base_graph_path = args.graph
        if not base_graph_path:
            raise ComfyError("jobs file is a list; pass --graph path/to/graph_api.json")
        nodes_map = json.loads(args.nodes_json) if args.nodes_json else {}
        defaults = {}
        jobs = spec
        log_default = None
    elif isinstance(spec, dict):
        if args.graph:
            base_graph_path = args.graph
        else:
            base_graph_path = spec.get("base_graph")
        if not base_graph_path:
            raise ComfyError("jobs JSON has no 'base_graph'; pass --graph or add base_graph")
        nodes_map = spec.get("nodes") or {}
        if args.nodes_json:
            nodes_map.update(json.loads(args.nodes_json))
        defaults = spec.get("defaults") or {}
        jobs = spec.get("jobs") or []
        log_default = spec.get("log")
    else:
        raise ComfyError("Unsupported jobs JSON format")

    base_graph_path = Path(base_graph_path)
    if not base_graph_path.is_absolute():
        base_graph_path = (jobs_path.parent / base_graph_path).resolve()
    base_graph = json.loads(base_graph_path.read_text(encoding="utf-8"))
    if not isinstance(base_graph, dict) or not all(isinstance(v, dict) and "class_type" in v for v in base_graph.values()):
        raise ComfyError("base graph must be API-format JSON: dict of node_id -> {class_type, inputs}")

    nodes_map = {k: str(v) for k, v in (nodes_map or {}).items()}
    only = set(x.strip() for x in args.only.split(",") if x.strip()) if args.only else None
    out_dir = Path(args.out).resolve() if args.out else Path.cwd()
    out_dir.mkdir(parents=True, exist_ok=True)

    if not jobs:
        raise ComfyError("No jobs found")

    if args.dry_run:
        first = jobs[0]
        graph = _apply_job(base_graph, nodes_map, first, defaults)
        print(json.dumps(graph, ensure_ascii=False, indent=2))
        print(f"\n[dry-run] {len(jobs)} job(s); displayed graph for job '{first.get('id', 'job1')}'. Nothing submitted.")
        return

    log_path = Path(args.log).resolve() if args.log else (Path(log_default).resolve() if log_default else (out_dir / "_run_log.json"))
    log = []
    if log_path.exists():
        try:
            loaded = json.loads(log_path.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                log = loaded
        except Exception:
            log = []

    def upsert_log(entry):
        for i, old in enumerate(log):
            if old.get("id") == entry.get("id"):
                log[i] = entry
                return
        log.append(entry)

    client_id = f"comic-pipeline-{int(time.time())}"
    for idx, job in enumerate(jobs, 1):
        jid = str(job.get("id") or f"job{idx:02d}")
        if only and jid not in only:
            continue
        existing = out_dir / f"{jid}.png"
        if existing.exists() and not args.force:
            print(f"[{jid}] skip (exists: {existing})")
            continue
        try:
            graph = _apply_job(base_graph, nodes_map, job, defaults)
        except ComfyError as e:
            print(f"[{jid}] FAILED before submit: {e}")
            raise SystemExit(2)

        print(f"[{jid}] submitting...")
        t0 = time.time()
        try:
            resp = post_json(f"{url}/prompt", {"prompt": graph, "client_id": client_id}, timeout=60)
            if "prompt_id" not in resp:
                raise ComfyError(f"Prompt rejected: {json.dumps(resp, ensure_ascii=False)[:2000]}")
            prompt_id = resp["prompt_id"]
            entry = _wait_history(url, prompt_id, timeout=args.timeout)
            files = _download_outputs(url, entry, out_dir, jid)
            secs = round(time.time() - t0, 1)
            rec = {
                "id": jid,
                "status": "ok",
                "path": files[0]["path"],
                "files": files,
                "seed": job.get("seed"),
                "width": job.get("width"),
                "height": job.get("height"),
                "seconds": secs,
                "prompt_id": prompt_id,
                "comfy_filename": files[0]["comfy_filename"],
            }
            print(f"[{jid}] done in {secs}s -> {files[0]['path']}")
        except ComfyError as e:
            secs = round(time.time() - t0, 1)
            rec = {"id": jid, "status": "error", "seconds": secs, "error": str(e)}
            print(f"[{jid}] FAILED: {e}")
            upsert_log(rec)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
            raise SystemExit(1)
        upsert_log(rec)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"log: {log_path}")


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def build_parser():
    p = argparse.ArgumentParser(description="Generic ComfyUI API helper for comic production")
    p.add_argument("--url", default=None, help="ComfyUI base URL (default: env COMFYUI_URL or http://127.0.0.1:8188)")
    sub = p.add_subparsers(dest="cmd", required=True)

    h = sub.add_parser("health", help="check ComfyUI server")
    h.add_argument("--url", default=argparse.SUPPRESS)
    h.set_defaults(func=cmd_health)

    m = sub.add_parser("models", help="list installed models / node availability")
    m.add_argument("--out", default=None)
    m.add_argument("--type", default="all", choices=["all", "checkpoints", "unet", "loras", "clips", "vaes"])
    m.add_argument("--url", default=argparse.SUPPRESS)
    m.set_defaults(func=cmd_models)

    n = sub.add_parser("node", help="print /object_info for one node class")
    n.add_argument("class_name")
    n.add_argument("--url", default=argparse.SUPPRESS)
    n.set_defaults(func=cmd_node)

    w = sub.add_parser("workflows", help="list workflows saved in ComfyUI userdata")
    w.add_argument("--url", default=argparse.SUPPRESS)
    w.set_defaults(func=cmd_workflows)

    wf = sub.add_parser("workflow", help="show one saved workflow (summary or --raw)")
    wf.add_argument("path")
    wf.add_argument("--raw", action="store_true")
    wf.add_argument("--url", default=argparse.SUPPRESS)
    wf.set_defaults(func=cmd_workflow)

    r = sub.add_parser("run", help="run batch jobs from a jobs JSON")
    r.add_argument("--jobs", required=True)
    r.add_argument("--out", default="panels")
    r.add_argument("--graph", default=None, help="API graph path (overrides jobs.base_graph; required for list-format jobs)")
    r.add_argument("--nodes-json", default=None, help="JSON object mapping node roles to node ids")
    r.add_argument("--only", default=None, help="comma-separated job ids to run")
    r.add_argument("--force", action="store_true", help="rerun even if output file exists")
    r.add_argument("--dry-run", action="store_true", help="print merged graph for first job and exit")
    r.add_argument("--timeout", type=float, default=1800.0)
    r.add_argument("--log", default=None)
    r.add_argument("--url", default=argparse.SUPPRESS)
    r.set_defaults(func=cmd_run)
    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except ComfyError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()