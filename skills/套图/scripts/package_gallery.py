#!/usr/bin/env python3

# -*- coding: utf-8 -*-

"""Assemble split-per-category NSFW / SFW gallery deliveries (one top-level folder each).


Layout (category only appears in the OUTERMOST package folder name; inner folders are identical):

  <out-root>/<subject>NSFW-<model>-<YY.MM.DD>/

    成品图/                                    NSFW finals (original files, untouched metadata)

    成品图_版权元数据/                         copies with ALL original metadata stripped, then

                                               our own copyright metadata written (Title/Author/License/Usage)

    成品图_去水印.zip                          zip containing only 成品图_版权元数据/

    废片/<final-stem>/                         discards for each final (originals, untouched metadata)

    废片_版权元数据/<final-stem>/              mirror of 废片 for the same finals: ALL original metadata

                                               stripped, then our own copyright metadata written

                                               (Title = "<final-stem> 废片 第<k>版", k = 1-based image order)

    示意图/                                    ALL role-schematic drafts (accepted + rejected)

                                               + ALL test-style drafts & final images (originals, no folders),

  <out-root>/<subject>SFW-<model>-<YY.MM.DD>/   (same inner folders: 成品图/, 成品图_版权元数据/,

                                                 成品图_去水印.zip, 废片/, 废片_版权元数据/)


Written metadata (same on PNG / JPEG / WebP):

  - 作品 / Title : <图片文件名> 第<N>版   (N = 同一画面生成/改进到第几版, 首版为 1)

  - 作者 / Author: <作者名>（Pixiv）

  - 授权 / License: 暂无

  - 版权 + 使用条款: 保留所有权利；未经作者授权禁止转载/搬运/二创/修改/去水印/商用/转卖/

    二次分发/AI 训练/用作壁纸等任何未授权使用

  N is taken from --versions JSON ({"<final-stem>": 2}) when provided for that final;

  otherwise auto = 1 + number of files in that final's 废片/<final-stem>/ folder.

  PNG gets iTXt text chunks + XMP + EXIF; JPEG/WebP get XMP + EXIF (ASCII EXIF + Unicode XP* tags).


Notes:

  - NSFW and SFW are two separate top-level folders under <out-root>.

  - 测试风格 is NOT a delivery category: no separate folder, no stripped/copyright copy, no zip.

    EVERY test-style draft (v1/v2/v3 base/hires + final) goes together with EVERY role-schematic draft

    (accepted or rejected) into the main package's 示意图/ folder (NSFW package if NSFW exists, otherwise

    SFW package). Nothing from test style goes into 废片/.

  - --prepare only creates the layered folders (before spending); packaging later fills them in place.

  - In-place sync supported: --finals may point directly at the target package's 成品图/ folder

    (generated finals already saved there); self-copy is skipped and 版权元数据/ZIP are rebuilt.

  - 废片/<final-stem>/ is only created when a real discard candidate exists (no empty shells);

    the same applies to its metadata mirror 废片_版权元数据/<final-stem>/ (images only,

    each stripped of original metadata and stamped with Title "<final-stem> 废片 第<k>版").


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

import os
from datetime import datetime

from pathlib import Path


from PIL import Image, PngImagePlugin

from xml.sax.saxutils import escape as xml_escape


if hasattr(sys.stdout, "reconfigure"):

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}

BAD_CHARS = '\\/:*?"<>|'


# ---- 版权元数据固定字段（清空原元数据后写入） ----

AUTHOR_NAME = os.environ.get("COPYRIGHT_AUTHOR", "YourName")

AUTHOR_PIXIV = os.environ.get("COPYRIGHT_PIXIV", AUTHOR_NAME)

AUTHOR_ASCII = os.environ.get("COPYRIGHT_AUTHOR_ASCII", f"{AUTHOR_NAME} (Pixiv)")

LICENSE_STATUS = "暂无"

SOFTWARE_TEXT = "ComfyUI (AI-generated)"

DESCRIPTION_TEXT = "AI生成"

USAGE_TEXT = (

    f"保留所有权利。授权状态：暂无。未经作者（{AUTHOR_NAME}）书面授权，"

    "禁止转载、搬运、复制、修改、二创、裁剪、去水印、商用、转卖、出租、二次分发、"

    "AI 训练及用作壁纸等任何形式的未授权使用。"

    "All rights reserved. Unauthorized reproduction, redistribution, modification, resale or AI training is strictly prohibited."

)

COPYRIGHT_TEXT = f"© {datetime.now().year} {AUTHOR_NAME}（Pixiv）. 保留所有权利。"

XMP_NS_CUSTOM = "urn:copyright:meta:1.0"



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

        raise SystemExit("测试风格不是独立类别：请用 --test-style 传入，它会和示意图一起放进主包的 示意图/，不做版权元数据副本与 ZIP")

    return s



def final_folder(cat: str) -> str:

    # 类别只在最外层包名（<主体>NSFW-… / SFW-…）体现，内层目录一律不带 NSFW/SFW

    return "成品图"



def clean_folder(cat: str) -> str:

    return "成品图_版权元数据"



def zip_filename(cat: str) -> str:

    return "成品图_去水印.zip"



def discard_clean_folder(cat: str) -> str:

    return "废片_版权元数据"



def discard_work_title(stem: str, idx: int) -> str:

    """废片副本的作品名：<成品名> 废片 第 k 版（k 为该成品废片目录里图片的 1 起序号）"""

    return f"{stem} 废片 第{idx}版"



def list_files(folder: Path) -> list[Path]:

    if not folder.exists() or not folder.is_dir():

        return []

    return sorted(

        [p for p in folder.iterdir() if p.is_file() and not p.name.startswith(".")],

        key=natural_key,

    )



def list_images(folder: Path) -> list[Path]:

    return [p for p in list_files(folder) if p.suffix.lower() in IMAGE_SUFFIXES]



def _ucs2(text: str) -> bytes:

    """EXIF XP* tags use UTF-16LE with a trailing NUL pair (Windows-compatible Chinese text)."""

    return text.encode("utf-16-le") + b"\x00\x00"



def work_title(stem: str, version: int) -> str:

    """作品：图片文件名 + 第 N 版"""

    return f"{stem} 第{version}版"



def build_xmp(title: str, version: int) -> str:

    e = xml_escape

    return (

        '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'

        '<x:xmpmeta xmlns:x="adobe:ns:meta/">\n'

        ' <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'

        f'  <rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/" '

        f'xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmlns:xmpRights="http://ns.adobe.com/xap/1.0/rights/" '

        f'xmlns:ccr="{XMP_NS_CUSTOM}">\n'

        f'   <dc:title><rdf:Alt><rdf:li xml:lang="x-default">{e(title)}</rdf:li></rdf:Alt></dc:title>\n'

        f'   <dc:creator><rdf:Seq><rdf:li>{e(AUTHOR_NAME)}</rdf:li></rdf:Seq></dc:creator>\n'

        f'   <dc:description><rdf:Alt><rdf:li xml:lang="x-default">{e(DESCRIPTION_TEXT)}</rdf:li></rdf:Alt></dc:description>\n'

        f'   <dc:rights><rdf:Alt><rdf:li xml:lang="x-default">{e(COPYRIGHT_TEXT)}</rdf:li></rdf:Alt></dc:rights>\n'

        f'   <xmp:CreatorTool>{e(SOFTWARE_TEXT)}</xmp:CreatorTool>\n'

        f'   <xmpRights:UsageTerms><rdf:Alt><rdf:li xml:lang="x-default">{e(USAGE_TEXT)}</rdf:li></rdf:Alt></xmpRights:UsageTerms>\n'

        '   <xmpRights:Marked>True</xmpRights:Marked>\n'

        f'   <ccr:Pixiv>{e(AUTHOR_PIXIV)}</ccr:Pixiv>\n'

        f'   <ccr:License>{e(LICENSE_STATUS)}</ccr:License>\n'

        f'   <ccr:WorkVersion>{version}</ccr:WorkVersion>\n'

        '  </rdf:Description>\n'

        ' </rdf:RDF>\n'

        '</x:xmpmeta>\n'

        '<?xpacket end="w"?>'

    )



EXIF_KEYS = {0x010E, 0x0131, 0x013B, 0x8298, 0x9C9B, 0x9C9C, 0x9C9D, 0x9C9E, 0x9C9F}



def build_exif(title: str) -> bytes:

    """EXIF: ASCII fields + Windows XP* Unicode fields (carry Chinese)."""

    ex = Image.Exif()

    ex[0x010E] = f"AI-generated artwork. (c) {AUTHOR_ASCII}. All rights reserved. Unauthorized use prohibited."  # ImageDescription

    ex[0x0131] = SOFTWARE_TEXT  # Software

    ex[0x013B] = AUTHOR_ASCII  # Artist

    ex[0x8298] = f"Copyright (c) {AUTHOR_ASCII}. All rights reserved. Unauthorized use prohibited."  # Copyright

    ex[0x9C9B] = _ucs2(title)  # XPTitle

    ex[0x9C9C] = _ucs2(f"授权：{LICENSE_STATUS}。{USAGE_TEXT}")  # XPComment

    ex[0x9C9D] = _ucs2(AUTHOR_NAME)  # XPAuthor

    ex[0x9C9E] = _ucs2("AI生成, 版权所有, 保留所有权利, 禁止未授权使用")  # XPKeywords

    ex[0x9C9F] = _ucs2(f"Pixiv：{AUTHOR_PIXIV}")  # XPSubject

    return ex.tobytes()



def png_text_fields(title: str) -> list[tuple[str, str]]:

    return [

        ("Title", title),

        ("Author", AUTHOR_NAME),

        ("Pixiv", AUTHOR_PIXIV),

        ("Copyright", COPYRIGHT_TEXT),

        ("License", f"授权：{LICENSE_STATUS}"),

        ("UsageTerms", USAGE_TEXT),

        ("Description", DESCRIPTION_TEXT),

        ("Software", SOFTWARE_TEXT),

    ]



PNG_TEXT_KEYS = {k for k, _ in png_text_fields("x")} | {"XML:com.adobe.xmp"}



def write_copyright_copy(src: Path, dst: Path, title: str, version: int) -> None:

    """清空全部原始元数据（解码像素后重新编码），再写入作者版权元数据，并逐项回读校验。"""

    dst.parent.mkdir(parents=True, exist_ok=True)

    xmp = build_xmp(title, version)

    exif_bytes = build_exif(title)

    suffix = dst.suffix.lower()

    with Image.open(src) as im:

        im.load()

        mode = im.mode

        if suffix in {".jpg", ".jpeg"}:

            out = im if mode in ("RGB", "L") else im.convert("RGB")

            out.save(dst, format="JPEG", quality=95, subsampling=0, optimize=True, exif=exif_bytes, xmp=xmp.encode("utf-8"))

        elif suffix == ".webp":

            out = im if mode in ("RGB", "RGBA") else im.convert("RGB")

            out.save(dst, format="WEBP", quality=95, method=6, exif=exif_bytes, xmp=xmp.encode("utf-8"))

        else:

            out = im if mode in ("1", "L", "LA", "P", "RGB", "RGBA", "I", "I;16") else im.convert("RGB")

            pnginfo = PngImagePlugin.PngInfo()

            for key, value in png_text_fields(title):

                pnginfo.add_itxt(key, value)

            pnginfo.add_itxt("XML:com.adobe.xmp", xmp)

            out.save(dst, format="PNG", pnginfo=pnginfo, exif=exif_bytes)

    verify_copyright_copy(dst, title, version)



def verify_copyright_copy(path: Path, title: str, version: int) -> None:

    """确认：原有元数据一个不剩，且我们写入的版权字段全部存在、内容一致。"""

    suffix = path.suffix.lower()

    with Image.open(path) as check:

        info = dict(check.info)

        exif = check.getexif()

        if suffix in {".jpg", ".jpeg"}:

            allowed_info = {"jfif", "jfif_version", "jfif_unit", "jfif_density", "dpi", "exif", "xmp"}

        elif suffix == ".webp":

            allowed_info = {"exif", "xmp", "loop", "background"}

        else:

            allowed_info = PNG_TEXT_KEYS | {"xmp", "exif"}

        leftover = set(info) - allowed_info

        if leftover:

            raise RuntimeError(f"Unexpected leftover metadata in {path.name}: {sorted(leftover)}")

        if set(exif.keys()) != EXIF_KEYS:

            raise RuntimeError(f"EXIF keys mismatch in {path.name}: {sorted(exif.keys())}")

        xp_title = exif[0x9C9B].decode("utf-16-le").rstrip("\x00")

        xp_author = exif[0x9C9D].decode("utf-16-le").rstrip("\x00")

        if xp_title != title or xp_author != AUTHOR_NAME:

            raise RuntimeError(f"EXIF XP* fields mismatch in {path.name}: {xp_title!r}/{xp_author!r}")

        if suffix == ".png":

            text = dict(check.text)

            if set(text.keys()) != PNG_TEXT_KEYS:

                raise RuntimeError(f"PNG text keys mismatch in {path.name}: {sorted(text.keys())}")

            if text["Title"] != title or text["Author"] != AUTHOR_NAME or text["Pixiv"] != AUTHOR_PIXIV:

                raise RuntimeError(f"PNG text fields mismatch in {path.name}")

            if text["License"] != f"授权：{LICENSE_STATUS}" or text["UsageTerms"] != USAGE_TEXT:

                raise RuntimeError(f"PNG license/usage mismatch in {path.name}")

            xmp_raw = text["XML:com.adobe.xmp"]

        else:

            xmp_val = info.get("xmp")

            xmp_raw = xmp_val.decode("utf-8", "replace") if isinstance(xmp_val, (bytes, bytearray)) else (xmp_val or "")

        for needle in (

            xml_escape(title),

            xml_escape(AUTHOR_NAME),

            xml_escape(COPYRIGHT_TEXT),

            xml_escape(USAGE_TEXT),

            f"<ccr:License>{xml_escape(LICENSE_STATUS)}</ccr:License>",

            f"<ccr:WorkVersion>{version}</ccr:WorkVersion>",

            "xmpRights:UsageTerms",

        ):

            if needle not in xmp_raw:

                raise RuntimeError(f"XMP missing {needle!r} in {path.name}")



def load_versions(path: str) -> dict[str, int]:

    if not path:

        return {}

    p = Path(path)

    if not p.exists():

        raise SystemExit(f"--versions file not found: {p}")

    data = json.loads(p.read_text(encoding="utf-8"))

    out: dict[str, int] = {}

    for key, val in data.items():

        if isinstance(val, dict):  # allow {"NSFW": {"stem": 2}} or {"stem": {"version": 2}}

            for sub_k, sub_v in val.items():

                if sub_k in ("version", "版数") and not isinstance(sub_v, dict):

                    out[str(key)] = int(sub_v)

                else:

                    out[str(sub_k)] = int(sub_v)

        else:

            out[str(key)] = int(val)

    # normalize keys: strip image extension if present

    norm: dict[str, int] = {}

    for key, val in out.items():

        k = key

        for suf in IMAGE_SUFFIXES:

            if k.lower().endswith(suf):

                k = k[: -len(suf)]

                break

        norm[k] = val

    return norm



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

    ap.add_argument("--versions", default="", help="Optional JSON mapping final stem -> 版数 (e.g. {\"001_角色_场景\": 2}); missing entries fall back to 1 + 废片张数")

    ap.add_argument("--prepare", action="store_true", help="Only pre-create the split layered folder structure, then exit")

    ap.add_argument("--force", action="store_true", help="Fill/overwrite existing target folders in place (safe after --prepare)")

    args = ap.parse_args()


    cats = parse_finals(args.finals)

    date = args.date.strip() or datetime.now().strftime("%y.%m.%d")

    out_root = Path(args.out_root)

    discards_dir = Path(args.discards) if args.discards else None

    schematic_dir = Path(args.schematic) if args.schematic else None

    test_style_dir = Path(args.test_style) if args.test_style else None

    versions_map = load_versions(args.versions)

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

            for name in (final_folder(cat), clean_folder(cat), "废片", discard_clean_folder(cat)):

                (target / name).mkdir(parents=True, exist_ok=True)

            prepared.append({"category": cat, "target": str(target), "created": [final_folder(cat), clean_folder(cat), "废片", discard_clean_folder(cat), zip_filename(cat)]})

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

        discard_clean_out_root = target / discard_clean_folder(cat)

        discard_clean_out_root.mkdir(parents=True, exist_ok=True)

        cat_report = {

            "target": str(target),

            "final_folder": ffolder,

            "clean_folder": cfolder,

            "discard_clean_folder": discard_clean_folder(cat),

            "finals": [],

            "discards": {},

            "discards_clean": {},

        }

        stems_with_discards: set[str] = set()

        for src in finals:

            stem = src.stem

            # In-place sync: generated finals may already live in 成品图/ of this package.

            dst = final_out / src.name

            if not (dst.exists() and dst.resolve() == src.resolve()):

                shutil.copy2(src, dst)

            copied = 0

            src_discard = find_discard_src(discards_dir, cat, stem, single_cat)

            discard_files = []

            if src_discard is not None:

                discard_files = [item for item in sorted(src_discard.iterdir(), key=natural_key)

                                 if item.is_file() and not item.name.startswith(".")]

                if discard_files:

                    per_final = discard_out_root / stem

                    per_final.mkdir(parents=True, exist_ok=True)

                    for item in discard_files:

                        shutil.copy2(item, per_final / item.name)

                        copied += 1

                    # 废片版权元数据副本：与废片同名的镜像文件夹，逐张清原元数据 + 写作者版权元数据

                    stems_with_discards.add(stem)

                    per_clean = discard_clean_out_root / stem

                    per_clean.mkdir(parents=True, exist_ok=True)

                    keep_names: set[str] = set()

                    img_idx = 0

                    for item in discard_files:

                        if item.suffix.lower() not in IMAGE_SUFFIXES:

                            continue

                        img_idx += 1

                        d_title = discard_work_title(stem, img_idx)

                        write_copyright_copy(item, per_clean / item.name, d_title, img_idx)

                        keep_names.add(item.name)

                    # 同步清理：源废片已删除的旧文件不要残留

                    for old in per_clean.iterdir():

                        if old.is_file() and old.name not in keep_names:

                            old.unlink()

                    cat_report["discards_clean"][stem] = img_idx

            # 版数：--versions 有明确记录就用记录；否则自动 = 1 + 该成品废片图片数（首版为 1）

            if stem in versions_map:

                version = versions_map[stem]

                version_source = "versions.json"

            else:

                discard_images = sum(1 for f in discard_files if f.suffix.lower() in IMAGE_SUFFIXES)

                version = 1 + discard_images

                version_source = "auto"

            if version < 1:

                raise SystemExit(f"版数必须 >= 1: {stem} -> {version}")

            work = work_title(stem, version)

            write_copyright_copy(src, clean_out / src.name, work, version)

            cat_report["finals"].append({

                "name": src.name,

                "version": version,

                "version_source": version_source,

                "metadata_title": work,

                "discard_count": copied,

            })

            cat_report["discards"][stem] = copied


        # 清理：源里已经没有废片的成品，其版权元数据废片镜像目录也删掉（原废片目录保持原逻辑不动）

        for sub in discard_clean_out_root.iterdir():

            if sub.is_dir() and sub.name not in stems_with_discards:

                shutil.rmtree(sub)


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
