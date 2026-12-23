#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Assemble split-per-category NSFW / SFW gallery deliveries (one top-level folder each).

Layout (default):
  <out-root>/<subject>NSFW-<model>-<YY.MM.DD>/
    成品图_NSFW/                     NSFW finals (original files)
    成品图_NSFW_无元数据/             metadata-stripped copies of NSFW finals
    成品图_NSFW_去水印.zip            zip containing only 成品图_NSFW_无元数据/
    废片/<final-stem>/               discards for each NSFW final
    示意图/                          ALL role-schematic drafts (accepted + rejected)
                                       + ALL test-style drafts & final images (originals, no folders),
  <out-root>/<subject>SFW-<model>-<YY.MM.DD>/
    成品图_SFW/
    成品图_SFW_无元数据/
    成品图_SFW_去水印.zip
    废片/<final-stem>/

Notes:
  - NSFW and SFW are two separate top-level folders under <out-root>.
  - 测试风格 is NOT a delivery category: no separate folder, no metadata-stripped copy, no zip.
    EVERY test-style draft (v1/v2/v3 base/hires + final) goes together with EVERY role-schematic draft
    (accepted or rejected) into the main package's 示意图/ folder (NSFW package if NSFW exists, otherwise
    SFW package). Nothing from test style goes into 废片/.
  - --prepare only creates the layered folders (before spending); packaging later fills them in place.
  - In-place sync supported: --finals may point directly at the target package's 成品图_* folder
    (generated finals already saved there); self-copy is skipped and 无元数据/ZIP are rebuilt.
  - 废片/<final-stem>/ is only created when a real discard candidate exists (no empty shells).

Usage:
  # 0) Pre-create layered folders before spending:
  python package_gallery.py --prepare --out-root "path/to/output" \
      --subject "<subject>" --model v24 --date 26.12.22 \
      --finals "NSFW=work/finals/NSFW" --finals "SFW=work/finals/SFW" \
      --discards work/discards --test-style work/test_style --schematic work/schematics

  # 1) Package in place:
  python package_gallery.py --force --out-root "path/to/output" \
      --subject "<subject>" --model v24 --date 26.12.22 \
      --finals "NSFW=work/finals/NSFW" --finals "SFW=work/finals/SFW" \
      --discards work/discards --test-style work/test_style --schematic work/schematics
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import zipfile
from collections import OrderedDict
from datetime import datetime
from pathlib import Path

from PIL import Image, PngImagePlugin

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
BAD_CHARS = '\\/:*?"<>|'


def natural_key(path: Path):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", path.name)]


def safe_name(text: str) -> str:
    text = text.strip()
    for ch in BAD_CHARS:
        text = text.replace(ch, "_")
    return re.sub(r"\s+", " ", text)


def canon_category(raw: str) -> str:
    s = raw.strip()
    u = s.upper()
    if u == "NSFW":
        return "NSFW"
    if u == "SFW":
        return "SFW"
    if s in ("测试风格", "TEST", "TEST_STYLE") or u in ("TEST", "TEST_STYLE"):
        raise SystemExit("测试风格不是独立类别：请用 --test-style 传入，它会和示意图一起放进主包的 示意图/，不做无元数据与 ZIP")
    return s


def final_folder(cat: str) -> str:
    return f"成品图_{cat}"


def clean_folder(cat: str) -> str:
    return f"成品图_{cat}_无元数据"


def zip_filename(cat: str) -> str:
    return f"成品图_{cat}_去水印.zip"


def list_files(folder: Path) -> list[Path]:
    if not folder.exists() or not folder.is_dir():
        return []
    return sorted(
        [p for p in folder.iterdir() if p.is_file() and not p.name.startswith(".")],
        key=natural_key,
    )


def list_images(folder: Path) -> list[Path]:
    return [p for p in list_files(folder) if p.suffix.lower() in IMAGE_SUFFIXES]


def clean_save(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        im.load()
        mode = im.mode
        if dst.suffix.lower() in {".jpg", ".jpeg"}:
            if mode not in ("RGB", "L"):
                im = im.convert("RGB")
            im.save(dst, format="JPEG", quality=95, subsampling=0, optimize=True)
        elif dst.suffix.lower() == ".webp":
            if mode not in ("RGB", "RGBA"):
                im = im.convert("RGB")
            im.save(dst, format="WEBP", quality=95, method=6)
        else:
            if mode not in ("1", "L", "LA", "P", "RGB", "RGBA", "I", "I;16"):
                im = im.convert("RGB")
            im.save(dst, format="PNG", pnginfo=PngImagePlugin.PngInfo())
    with Image.open(dst) as check:
        info = dict(check.info)
        exif = check.getexif()
        allowed = {"jfif", "jfif_version", "jfif_unit", "jfif_density"} if dst.suffix.lower() in {".jpg", ".jpeg"} else set()
        leftover = set(info) - allowed
        if leftover or len(exif) > 0:
            raise RuntimeError(f"Metadata not fully stripped for {dst.name}: info={info}, exif_keys={list(exif.keys())}")


def parse_finals(items: list[str]) -> "OrderedDict[str, Path]":
    cats: "OrderedDict[str, Path]" = OrderedDict()
    for item in items:
        if "=" not in item:
            raise SystemExit(f"--finals must be CATEGORY=DIR, got: {item!r}")
        cat_raw, folder = item.split("=", 1)
        cat = canon_category(cat_raw)
        if cat in cats:
            raise SystemExit(f"Duplicate category: {cat}")
        cats[cat] = Path(folder)
    if not cats:
        raise SystemExit("At least one --finals CATEGORY=DIR is required")
    return cats


def build_title(subject: str, cat: str, model: str, date: str) -> str:
    left = f"{safe_name(subject)}{cat}"
    parts = [left]
    if model.strip():
        parts.append(safe_name(model))
    parts.append(safe_name(date))
    return "-".join(parts)


def find_discard_src(discards_dir: Path | None, cat: str, stem: str, single_cat: bool) -> Path | None:
    if discards_dir is None:
        return None
    primary = discards_dir / cat / stem
    if primary.is_dir():
        return primary
    if single_cat:
        alt = discards_dir / stem
        if alt.is_dir():
            return alt
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="Package NSFW and SFW galleries into separate top-level folders (test style with schematics)")
    ap.add_argument("--out-root", required=True, help="Parent directory (e.g. path/to/output)")
    ap.add_argument("--subject", required=True, help="Character / subject name, e.g. sample_character")
    ap.add_argument("--model", default="", help="Model short name, e.g. v24")
    ap.add_argument("--date", default="", help="Date in YY.MM.DD, e.g. 26.12.22 (default: today)")
    ap.add_argument("--finals", action="append", default=[], help="CATEGORY=DIR, repeatable. Categories: NSFW, SFW")
    ap.add_argument("--discards", default="", help="Discard root with <CATEGORY>/<final-stem>/ subfolders")
    ap.add_argument("--schematic", default="", help="Folder containing ALL role-schematic drafts (accepted + rejected); all images copied into main package 示意图/")
    ap.add_argument("--test-style", default="", help="Folder containing ALL test-style drafts + final images; all copied as originals into main package 示意图/ (never into 废片/)")
    ap.add_argument("--prepare", action="store_true", help="Only pre-create the split layered folder structure, then exit")
    ap.add_argument("--force", action="store_true", help="Fill/overwrite existing target folders in place (safe after --prepare)")
    args = ap.parse_args()

    cats = parse_finals(args.finals)
    date = args.date.strip() or datetime.now().strftime("%y.%m.%d")
    out_root = Path(args.out_root)
    discards_dir = Path(args.discards) if args.discards else None
    schematic_dir = Path(args.schematic) if args.schematic else None
    test_style_dir = Path(args.test_style) if args.test_style else None
    single_cat = len(cats) == 1
    main_cat = "NSFW" if "NSFW" in cats else next(iter(cats))
    titles = {cat: build_title(args.subject, cat, args.model, date) for cat in cats}
    for cat, title in titles.items():
        if not title or title in {".", ".."} or Path(title).name != title:
            raise SystemExit(f"Invalid title for {cat}: {title!r}")

    if args.prepare:
        prepared = []
        for cat in cats:
            target = out_root / titles[cat]
            target.mkdir(parents=True, exist_ok=True)
            for name in (final_folder(cat), clean_folder(cat), "废片"):
                (target / name).mkdir(parents=True, exist_ok=True)
            prepared.append({"category": cat, "target": str(target), "created": [final_folder(cat), clean_folder(cat), "废片", zip_filename(cat)]})
        if schematic_dir is not None or test_style_dir is not None:
            main_target = out_root / titles[main_cat]
            (main_target / "示意图").mkdir(parents=True, exist_ok=True)
            for entry in prepared:
                if entry["category"] == main_cat:
                    entry["created"].append("示意图")
        print(json.dumps({"prepared": prepared}, ensure_ascii=False, indent=2))
        return 0

    for cat in cats:
        target = out_root / titles[cat]
        if target.exists() and not args.force:
            print(json.dumps({"error": f"Target already exists: {target}", "hint": "Pass --force to fill/overwrite in place"}, ensure_ascii=False))
            return 2

    report = {
        "date": date,
        "categories": {},
        "schematic": {"target": "", "copied": 0, "files": []},
        "test_style": {"target": "", "copied": 0, "files": []},
        "warnings": [],
        "errors": [],
    }
    errors = report["errors"]
    warnings = report["warnings"]

    for cat, finals_dir in cats.items():
        target = out_root / titles[cat]
        target.mkdir(parents=True, exist_ok=True)
        finals = list_images(finals_dir)
        if not finals:
            errors.append(f"No final images found for category {cat}: {finals_dir}")
            continue
        ffolder = final_folder(cat)
        cfolder = clean_folder(cat)
        final_out = target / ffolder
        clean_out = target / cfolder
        final_out.mkdir(parents=True, exist_ok=True)
        clean_out.mkdir(parents=True, exist_ok=True)
        discard_out_root = target / "废片"
        discard_out_root.mkdir(parents=True, exist_ok=True)
        cat_report = {
            "target": str(target),
            "final_folder": ffolder,
            "clean_folder": cfolder,
            "finals": [],
            "discards": {},
        }
        for src in finals:
            stem = src.stem
            # In-place sync: generated finals may already live in 成品图_* of this package.
            dst = final_out / src.name
            if not (dst.exists() and dst.resolve() == src.resolve()):
                shutil.copy2(src, dst)
            clean_save(src, clean_out / src.name)
            copied = 0
            src_discard = find_discard_src(discards_dir, cat, stem, single_cat)
            if src_discard is not None:
                discard_files = [item for item in sorted(src_discard.iterdir(), key=natural_key)
                                 if item.is_file() and not item.name.startswith(".")]
                if discard_files:
                    per_final = discard_out_root / stem
                    per_final.mkdir(parents=True, exist_ok=True)
                    for item in discard_files:
                        shutil.copy2(item, per_final / item.name)
                        copied += 1
            cat_report["finals"].append({"name": src.name, "discard_count": copied})
            cat_report["discards"][stem] = copied

        zip_path = target / zip_filename(cat)
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for src in sorted(clean_out.iterdir(), key=natural_key):
                if not src.is_file():
                    continue
                zi = zipfile.ZipInfo(filename=f"{cfolder}/{src.name}", date_time=(1980, 1, 1, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = 0o644 << 16
                zi.create_system = 0
                zf.writestr(zi, src.read_bytes())
        with zipfile.ZipFile(zip_path) as zf:
            if zf.testzip() is not None:
                errors.append(f"ZIP integrity failure: {zip_path}")
        cat_report["zip"] = str(zip_path)
        cat_report["top_level"] = sorted(p.name for p in target.iterdir())
        report["categories"][cat] = cat_report

    main_target = out_root / titles[main_cat]
    shared_out = main_target / "示意图"
    shared_names: set[str] = set()

    # Schematics: ALL drafts (accepted + rejected) copied as originals into main package 示意图/
    if schematic_dir is not None:
        if not schematic_dir.exists():
            warnings.append(f"schematic folder missing: {schematic_dir}")
        else:
            schematics = list_images(schematic_dir)
            if not schematics:
                warnings.append(f"schematic folder has no images: {schematic_dir}")
            else:
                shared_out.mkdir(parents=True, exist_ok=True)
            for src in schematics:
                if src.name in shared_names:
                    warnings.append(f"schematic filename collides, skipped: {src.name}")
                    continue
                shutil.copy2(src, shared_out / src.name)
                shared_names.add(src.name)
                report["schematic"]["files"].append(src.name)
                report["schematic"]["copied"] += 1
            report["schematic"]["target"] = str(shared_out)

    # Test style: ALL drafts + final images copied as originals together with schematics;
    # NO separate folder, NO metadata-stripped copy, NO zip, and NOTHING goes into 废片/.
    if test_style_dir is not None:
        if not test_style_dir.exists():
            warnings.append(f"test-style folder missing: {test_style_dir}")
        else:
            shared_out.mkdir(parents=True, exist_ok=True)
            tests = list_images(test_style_dir)
            if not tests:
                warnings.append(f"test-style folder has no images: {test_style_dir}")
            for src in tests:
                if src.name in shared_names:
                    warnings.append(f"test-style filename collides, skipped: {src.name}")
                    continue
                shutil.copy2(src, shared_out / src.name)
                shared_names.add(src.name)
                report["test_style"]["files"].append(src.name)
                report["test_style"]["copied"] += 1
            report["test_style"]["target"] = str(shared_out)

    report["titles"] = titles
    if errors:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())