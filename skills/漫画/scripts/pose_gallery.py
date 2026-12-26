#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Lightweight lookup helper for the open-source AI pose gallery (anhao/ai-pose-gallery-zh).

It reads the gallery's official public metadata JSON and downloads the chosen
reference image. It is only a convenience wrapper; if the full repository (and
its own agent skills) is installed, prefer those original skills.

Data source: https://github.com/anhao/ai-pose-gallery-zh (data/pose-zh.json)
Online gallery: https://ai-pose-gallery.anhao.app/

Commands:
  search [QUERY ...] [--system TEXT] [--category TEXT] [--angle TEXT]
         [--limit N] [--sfw-only] [--refresh] [--json]
  get ID [--refresh] [--json]
  fetch ID --out DIR [--depth] [--sfw-only] [--refresh] [--force]

Default: the whole library is searchable/downloadable, including NSFW entries
(全身单人・性感系 / 双人缠绵 etc.). Pass --sfw-only to restrict to SFW entries.
Caller is responsible for compliance with the gallery's licenses and content
rules (18+ entries must never be used with minor-looking characters).
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DATA_URL = "https://raw.githubusercontent.com/anhao/ai-pose-gallery-zh/main/data/pose-zh.json"
SITE_URL = "https://ai-pose-gallery.anhao.app/"
CACHE_MAX_AGE = 7 * 24 * 3600


def fetch_json(refresh: bool = False):
    cache = Path(tempfile.gettempdir()) / "ai_pose_gallery_pose_zh.json"
    if not refresh and cache.exists() and time.time() - cache.stat().st_mtime < CACHE_MAX_AGE:
        try:
            return json.loads(cache.read_text(encoding="utf-8"))
        except Exception:
            pass
    req = urllib.request.Request(DATA_URL, headers={"User-Agent": "comfyui-image-generation/pose-lookup"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def is_sfw(item: dict) -> bool:
    system = item.get("体系", "")
    category = item.get("分类", "")
    if "性感" in system or "缠绵" in system:
        return False
    if any(k in category for k in ("性感", "大胆", "挤胸", "事业线")):
        return False
    return True


def filter_items(items, sfw_only: bool):
    return [x for x in items if is_sfw(x)] if sfw_only else items


def item_urls(item: dict, depth: bool = False):
    raw = str(item.get("原图", "")).lstrip("/")
    if depth and raw.startswith("img/") and not raw.startswith("img/depth/"):
        stem = raw[len("img/"):].rsplit(".", 1)[0]
        raw = f"img/depth/{stem}.webp"
    quoted = urllib.parse.quote(raw, safe="/")
    thumb = str(item.get("缩略图", "")).lstrip("/")
    return SITE_URL + quoted, (SITE_URL + urllib.parse.quote(thumb, safe="/")) if thumb else ""


def compact(item: dict):
    return {
        "id": item.get("id"),
        "体系": item.get("体系"),
        "分类": item.get("分类"),
        "姿势名称": item.get("姿势名称"),
        "角度": item.get("角度"),
        "缩略图": item_urls(item)[1],
    }


def cmd_search(args):
    items = filter_items(fetch_json(args.refresh), args.sfw_only)
    if args.system:
        items = [x for x in items if args.system in (x.get("体系") or "")]
    if args.category:
        items = [x for x in items if args.category in (x.get("分类") or "")]
    if args.angle:
        items = [x for x in items if args.angle == (x.get("角度") or "")]

    tokens = [t.lower() for q in args.query for t in q.split() if t.strip()]

    def score(item):
        text_name = (item.get("姿势名称") or "").lower()
        text_cat = (item.get("分类") or "").lower()
        text_sys = (item.get("体系") or "").lower()
        text_angle = (item.get("角度") or "").lower()
        text_id = (item.get("id") or "").lower()
        matched_all = True
        total = 0
        for tok in tokens:
            hit = False
            if tok in text_name:
                total += 6; hit = True
            if tok in text_cat:
                total += 3; hit = True
            if tok in text_sys:
                total += 2; hit = True
            if tok in text_angle:
                total += 2; hit = True
            if tok in text_id:
                total += 2; hit = True
            if not hit:
                matched_all = False
        return (1 if matched_all else 0, total)

    if tokens:
        scored = [(score(x), x) for x in items]
        strict = [x for s, x in scored if s[0] == 1 and s[1] > 0]
        pool = strict or [x for s, x in scored if s[1] > 0]
        # Keep one angle per pose group at the top, but still allow explicit angle filtering.
        if not args.angle:
            seen = set()
            uniq = []
            for x in pool:
                key = (x.get("姿势名称"), x.get("体系"), x.get("分类"))
                if key not in seen:
                    seen.add(key); uniq.append(x)
            pool = uniq
        pool.sort(key=lambda x: -score(x)[1])
        items = pool
    else:
        items = sorted(items, key=lambda x: (x.get("体系", ""), x.get("分类", ""), x.get("姿势编号", "")))

    items = items[: args.limit]
    if args.json:
        print(json.dumps([compact(x) for x in items], ensure_ascii=False, indent=2))
        return
    if not items:
        print("没有找到匹配的姿势。可放宽关键词，或先用常见大类词：站姿/坐姿/蹲姿/回眸/弯腰/伸手/抱。")
        return
    scope = "仅 SFW" if args.sfw_only else "包含全部条目，含 NSFW"
    print(f"共命中 {len(items)} 条（{scope}；id 可用于 get/fetch 与 PoseGalleryNode 的 image_id）：")
    for x in items:
        print(f"- {x.get('id')} | {x.get('体系')} / {x.get('分类')} | {x.get('姿势名称')} | {x.get('角度')}")


def find_item(items, image_id: str):
    for x in items:
        if x.get("id") == image_id:
            return x
    raise SystemExit(f"未找到姿势 id：{image_id}")


def cmd_get(args):
    item = find_item(fetch_json(args.refresh), args.id)
    if args.json:
        print(json.dumps(compact(item), ensure_ascii=False, indent=2))
        return
    print(json.dumps(compact(item), ensure_ascii=False, indent=2))
    print("原图:", item_urls(item)[0])
    print("Depth:", item_urls(item, depth=True)[0])


def cmd_fetch(args):
    item = find_item(fetch_json(args.refresh), args.id)
    if args.sfw_only and not is_sfw(item):
        raise SystemExit("该条目属于非 SFW 体系/分类；当前指定 --sfw-only 拒绝下载。")
    url, _ = item_urls(item, depth=args.depth)
    suffix = "_depth.webp" if args.depth else Path(urllib.parse.urlparse(url).path).suffix or ".png"
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{item['id']}{suffix}"
    if out_path.exists() and not args.force:
        print(f"已存在: {out_path}")
        return
    req = urllib.request.Request(url, headers={"User-Agent": "comfyui-image-generation/pose-lookup"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = resp.read()
    out_path.write_bytes(data)
    meta = compact(item)
    meta.update({"原图URL": url, "本地文件": str(out_path.resolve()), "深度图": bool(args.depth)})
    meta_path = out_path.with_suffix(".json")
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2))


def build_parser():
    p = argparse.ArgumentParser(description="AI pose gallery lookup helper (all entries by default, including NSFW; --sfw-only to restrict)")
    p.add_argument("--refresh", action="store_true", help="ignore cached metadata and re-download")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("search", help="search poses by Chinese keywords")
    s.add_argument("query", nargs="*")
    s.add_argument("--system", default=None)
    s.add_argument("--category", default=None)
    s.add_argument("--angle", default=None, help="正面/斜侧/侧面/俯视/仰视")
    s.add_argument("--limit", type=int, default=10)
    s.add_argument("--sfw-only", action="store_true", help="only return SFW entries")
    s.add_argument("--refresh", action="store_true")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_search)

    g = sub.add_parser("get", help="show one pose record and image URLs")
    g.add_argument("id")
    g.add_argument("--refresh", action="store_true")
    g.add_argument("--json", action="store_true")
    g.set_defaults(func=cmd_get)

    f = sub.add_parser("fetch", help="download a pose reference image (NSFW allowed by default; --sfw-only to restrict)")
    f.add_argument("id")
    f.add_argument("--out", required=True)
    f.add_argument("--depth", action="store_true")
    f.add_argument("--sfw-only", action="store_true")
    f.add_argument("--refresh", action="store_true")
    f.add_argument("--force", action="store_true")
    f.set_defaults(func=cmd_fetch)
    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()