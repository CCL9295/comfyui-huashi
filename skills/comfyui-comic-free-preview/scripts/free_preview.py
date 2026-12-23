#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Help choose and apply a content-aware free preview for a comic.

Commands
--------
limits  Show the hard page-count limits for a full comic.
sheet   Build numbered contact sheets so the agent can inspect all pages.
apply   Validate the chosen cutoff, copy pages as metadata-free images into
        the free-preview folder, and write a rationale report.

Requires: Pillow (PIL). Standard library otherwise.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
SOFT_OVERRUN_MAX = 3


def natural_key(p: Path):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def list_pages(pages_dir: Path) -> list[Path]:
    if not pages_dir.is_dir():
        raise SystemExit(f"ERROR: pages dir not found: {pages_dir}")
    pages = [p for p in pages_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS]
    if not pages:
        raise SystemExit(f"ERROR: no images found in {pages_dir}")
    return sorted(pages, key=natural_key)


def limits_for(total: int) -> dict[str, int | None]:
    """Hard base cap: never over half; <=100=>30, >100=>40, >200=>90, >300=>140.
    A natural content hook may go at most SOFT_OVERRUN_MAX pages over the base cap.
    """
    if total < 1:
        return {"total": total, "half": 0, "tier_cap": 30, "max_free": 0, "soft_max": 0}
    half = total // 2
    if total > 300:
        tier_cap = 140
    elif total > 200:
        tier_cap = 90
    elif total > 100:
        tier_cap = 40
    else:
        tier_cap = 30
    max_free = min(half, tier_cap)
    soft_max = min(total - 1, max_free + SOFT_OVERRUN_MAX) if total > 1 else 0
    return {
        "total": total,
        "half": half,
        "tier_cap": tier_cap,
        "max_free": max_free,
        "soft_max": soft_max,
    }


def strip_image(src: Path, dst: Path) -> None:
    """Re-encode image without EXIF / PNG text chunks so no metadata remains."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        im.load()
        ext = dst.suffix.lower()
        has_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
        if ext in (".jpg", ".jpeg"):
            out = im.convert("RGB")
            out.save(dst, format="JPEG", quality=95, optimize=True)
        elif ext == ".webp":
            out = im.convert("RGBA" if has_alpha else "RGB")
            out.save(dst, format="WEBP", quality=95, method=6)
        elif ext == ".bmp":
            out = im.convert("RGB")
            out.save(dst, format="BMP")
        elif ext in (".tif", ".tiff"):
            out = im.convert("RGBA" if has_alpha else "RGB")
            out.save(dst, format="TIFF")
        else:
            out = im.convert("RGBA" if has_alpha else "RGB")
            out.save(dst, format="PNG", optimize=True)
        out.close()


JFIF_INFO_KEYS = {"jfif", "jfif_version", "jfif_unit", "jfif_density", "progressive", "progression"}


def residual_metadata(im: Image.Image) -> dict:
    """Return meaningful metadata left in an image (ignoring the JPEG JFIF header)."""
    bad = {k: v for k, v in im.info.items() if k.lower() not in JFIF_INFO_KEYS}
    exif = im.getexif()
    if exif:
        bad["exif"] = dict(exif)
    return bad


def _font(size: int):
    for p in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()


def cmd_limits(args) -> None:
    info = limits_for(args.total)
    print(
        f"total={info['total']} half={info['half']} "
        f"tier_cap={info['tier_cap']} max_free={info['max_free']} "
        f"soft_max={info['soft_max']} (overrun up to {SOFT_OVERRUN_MAX})"
    )


def cmd_sheet(args) -> None:
    pages = list_pages(Path(args.pages).resolve())
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.iterdir():
        if old.is_file() or old.is_symlink():
            old.unlink()
        elif old.is_dir():
            shutil.rmtree(old)

    cols, rows = 4, 5
    per_sheet = cols * rows
    cell_w, cell_h = 280, 420
    label_h = 30
    margin = 12
    font = _font(18)
    sheet_paths: list[Path] = []

    for sheet_idx in range(0, len(pages), per_sheet):
        batch = pages[sheet_idx:sheet_idx + per_sheet]
        rows_used = (len(batch) + cols - 1) // cols
        sheet = Image.new(
            "RGB",
            (margin + cols * cell_w, margin + rows_used * (cell_h + label_h)),
            (245, 245, 245),
        )
        draw = ImageDraw.Draw(sheet)
        for i, p in enumerate(batch):
            r, c = divmod(i, cols)
            x = margin + c * cell_w
            y = margin + r * (cell_h + label_h)
            try:
                with Image.open(p) as im:
                    im.load()
                    thumb = im.convert("RGB")
                    thumb.thumbnail((cell_w - 12, cell_h - 12), Image.LANCZOS)
                    ox = x + (cell_w - thumb.width) // 2
                    oy = y + (cell_h - thumb.height) // 2
                    sheet.paste(thumb, (ox, oy))
                    thumb.close()
            except Exception as exc:
                draw.rectangle((x + 4, y + 4, x + cell_w - 4, y + cell_h - 4), fill=(255, 230, 230))
                draw.text((x + 10, y + 20), f"READ ERROR: {exc}", fill=(120, 0, 0), font=font)
            label = f"{sheet_idx + i + 1:03d}  {p.name}"
            draw.text((x + 4, y + cell_h + 4), label, fill=(20, 20, 20), font=font)
        sheet_file = out_dir / f"sheet_{sheet_idx // per_sheet + 1:02d}.jpg"
        sheet.save(sheet_file, "JPEG", quality=88, optimize=True)
        sheet.close()
        sheet_paths.append(sheet_file)
    for sp in sheet_paths:
        print(sp)
    print(f"sheets={len(sheet_paths)} pages={len(pages)}")


def cmd_apply(args) -> None:
    pages = list_pages(Path(args.pages).resolve())
    info = limits_for(len(pages))
    max_free = info["max_free"]
    if max_free < 1:
        raise SystemExit(f"ERROR: comic has only {len(pages)} page(s); cannot obey half-page limit with a non-empty preview")
    cutoff = args.cutoff
    allow_overrun = args.allow_overrun
    if allow_overrun < 0 or allow_overrun > SOFT_OVERRUN_MAX:
        raise SystemExit(f"ERROR: --allow-overrun must be 0..{SOFT_OVERRUN_MAX}")
    allowed = min(len(pages) - 1, max_free + allow_overrun)
    if cutoff < 1 or cutoff > allowed:
        raise SystemExit(
            f"ERROR: cutoff must be 1..{allowed} "
            f"(base max_free={max_free}, half={info['half']}, tier_cap={info['tier_cap']}, "
            f"allow_overrun={allow_overrun}; a slight overrun up to +{SOFT_OVERRUN_MAX} pages "
            f"requires --allow-overrun N and --reason)"
        )
    actual_overrun = max(0, cutoff - max_free)
    if actual_overrun > 0 and not (args.reason and args.reason.strip()):
        raise SystemExit("ERROR: overrunning the base limit requires --reason explaining the better content hook")
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in list(out_dir.iterdir()):
        if old.is_file() or old.is_symlink():
            old.unlink()
        elif old.is_dir():
            shutil.rmtree(old)

    selected = pages[:cutoff]
    for p in selected:
        dst = out_dir / p.name
        strip_image(p, dst)
        with Image.open(dst) as im:
            bad = residual_metadata(im)
            if bad:
                raise SystemExit(f"ERROR: metadata remains in free preview image {dst}: {bad}")
    if any(p.suffix.lower() not in IMAGE_EXTS for p in out_dir.iterdir() if p.is_file()):
        raise SystemExit("ERROR: free preview folder must contain images only")

    report_path = Path(args.report).resolve() if args.report else None
    if report_path:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            "# 免费预览方案",
            "",
            f"- 完整版总页数：{info['total']}",
            f"- 基准上限：全版一半 = {info['half']}；页数档位上限 = {info['tier_cap']}；**基准最多 {max_free} 页**",
            f"- 轻微超限：最多可再超 {SOFT_OVERRUN_MAX} 页（本次允许 +{allow_overrun} 页，实际超限 {actual_overrun} 页）",
            f"- 实际截断：前 **{cutoff}** 页（{cutoff}/{info['total']}）",
            f"- 判定理由：{args.reason.strip() if args.reason else '（未填写）'}",
            "",
            "## 免费预览页",
            "",
        ]
        for i, p in enumerate(selected, 1):
            lines.append(f"{i}. {p.name}")
        lines += ["", "## 说明", "", "- 免费预览只包含图片，不含 PDF/ZIP；截断点之后的页面属于付费全版。", ""]
        report_path.write_text("\n".join(lines), encoding="utf-8")
        print(f"report -> {report_path}")

    print(
        f"applied -> {out_dir}\n"
        f"total={info['total']} half={info['half']} tier_cap={info['tier_cap']} "
        f"max_free={max_free} allow_overrun={allow_overrun} cutoff={cutoff} actual_overrun={actual_overrun}"
    )
    for p in selected:
        print(f"  {p.name}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Select and apply a content-aware comic free preview")
    sub = ap.add_subparsers(dest="cmd", required=True)

    l = sub.add_parser("limits", help="print the hard page-count limit for a total page count")
    l.add_argument("--total", type=int, required=True)
    l.set_defaults(func=cmd_limits)

    s = sub.add_parser("sheet", help="build numbered contact sheets for visual review")
    s.add_argument("--pages", required=True, help="folder containing final ordered page images")
    s.add_argument("--out", required=True, help="folder for contact sheet JPGs")
    s.set_defaults(func=cmd_sheet)

    a = sub.add_parser("apply", help="copy first N pages into free preview as clean images and write report")
    a.add_argument("--pages", required=True, help="folder containing final ordered page images")
    a.add_argument("--cutoff", type=int, required=True, help="number of pages included (first N pages)")
    a.add_argument("--out", required=True, help="free preview output folder (images only)")
    a.add_argument("--report", default=None, help="optional markdown report path")
    a.add_argument("--reason", default=None, help="rationale for the chosen cutoff (required when overrunning base limit)")
    a.add_argument("--allow-overrun", type=int, default=0, help="allow up to N pages over the base limit (0-3), only for a clearly better content hook")
    a.set_defaults(func=cmd_apply)

    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args.func(args)


if __name__ == "__main__":
    main()