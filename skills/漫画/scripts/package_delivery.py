#!/usr/bin/env python3

# -*- coding: utf-8 -*-

"""Deliverable packager for the 漫画 skill.


Standard desktop project layout (under <out>/<title>/)

======================================================

00_目录索引.md / 设定_世界观与角色.md / 设定_创作要求与考据.md / 确认记录.md

卷纲/                     each volume outline: <volume>_卷纲.md

阶段/                     stage scripts: <volume>/阶段XX_<stage>.md

流程/                     storyboard + checks: <volume>/阶段XX_<stage>/{storyboard.json,分镜排版表.md,一致性检查.md}

制作素材/

  考据资料/               refs/, pose_refs/, 母版/, 设定卡, anchors

  道具模型/               custom prop reference designs

  模型档案/               model_profile.json, graph_api.json, lora_plan.json, env_check.json

  prompts/                jobs.json

  scripts/                compose_pages.py etc.

  logs/                   run logs, rework notes, reuse notes

  过程产物/<page>/<panel>/ layered intermediates + rejected panel attempts (never zipped)

02_示意图与试拍/           ALL schematic drafts + ALL test-style drafts (raw, no split)

03_成品图片/

  成品页/                 final lettered / composed pages (stripped + copyright metadata written)

04_成品打包/

  <title>_在线预览.pdf     full PDF with our copyright metadata (/Info + XMP), original metadata stripped

  <title>.zip             ONLY that PDF

  纯图_版权元数据/          pre-lettering pure panels: stripped + copyright metadata written

  免费预览/                image-only content-aware free preview (filled by

                          scripts/free_preview.py after packing; also stripped + copyright metadata)

05_废片/                  whole-page layout rejects: <page_stem>/page_attempt_*.png

_work/panels/             transient panel files used for page composition

版本记录.json              optional {"<页名或漫画名>": N} → 第N版 (default auto: 1 + 该页废片图片数)


Copyright metadata written after stripping ALL original metadata (same fields as the NSFW gallery):

  作品 Title = "<漫画名> <页名> 第N版"（PDF 为 "<漫画名> 第N版"）; Author/Pixiv = <作者名>;

  授权 License = 暂无; 简介 Description = AI生成; Copyright + UsageTerms = 保留所有权利、

  未经作者（<作者名>）书面授权禁止任何未授权使用; Software = ComfyUI (AI-generated).

  Images: PNG iTXt+XMP+EXIF, JPEG/WebP XMP+EXIF, TIFF EXIF, BMP none. PDF: /Info + XMP stream,

  and each embedded page JPEG carries the same EXIF+XMP.


Commands

--------

prepare  Pre-create the final folder skeleton before spending GPU time.

pack     Finalize in place: strip original metadata and write copyright metadata on pages,

         panels and PDF; build the PDF with our /Info + XMP; ZIP only that PDF; leave 免费预览/

         for scripts/free_preview.py.

strip    Copy images while re-encoding them without EXIF / PNG text metadata (raw strip only).


Requires: Pillow (PIL). Standard library otherwise.

"""

from __future__ import annotations


import argparse

import json

import os

import re

import shutil

import sys

import tempfile

import zipfile

from pathlib import Path

from xml.sax.saxutils import escape as xml_escape


try:

    from PIL import Image

except Exception as exc:  # pragma: no cover

    print("ERROR: Pillow (PIL) is required: pip install pillow", file=sys.stderr)

    raise SystemExit(2) from exc


sys.path.insert(0, str(Path(__file__).resolve().parent))

from copyright_meta import (  # noqa: E402

    AUTHOR_NAME,

    AUTHOR_PIXIV,

    COPYRIGHT_TEXT,

    DESCRIPTION_TEXT,

    LICENSE_STATUS,

    SOFTWARE_TEXT,

    USAGE_TEXT,

    build_xmp,

    build_exif,

    save_copyright_image,

    verify_copyright_image,

    work_title,

)



def rewrite_in_place(path: Path, work: str, version: int) -> None:

    """清空原元数据+写版权元数据，原地替换（经临时文件，避免 Windows 读写同文件冲突）。"""

    tmp = path.with_name(path.stem + ".__meta__" + path.suffix)

    save_copyright_image(path, tmp, work, version)

    os.replace(tmp, path)


IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}

TOP_DIRS = ("卷纲", "阶段", "流程", "制作素材", "02_示意图与试拍", "03_成品图片", "04_成品打包", "05_废片")

MATERIAL_SUBDIRS = (

    "考据资料",

    "考据资料/refs",

    "考据资料/pose_refs",

    "考据资料/母版",

    "道具模型",

    "模型档案",

    "prompts",

    "scripts",

    "logs",

    "过程产物",

)

PDF_FORBIDDEN_TOKENS = (b"/CreationDate", b"/ModDate", b"/Producer")



def strip_image(src: Path, dst: Path) -> None:

    """Raw strip only: re-encode one image so EXIF / PNG text chunks / comments are dropped."""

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



def copy_and_strip_tree(src_dir: Path, dst_dir: Path) -> None:

    for p in sorted(src_dir.rglob("*")):

        rel = p.relative_to(src_dir)

        target = dst_dir / rel

        if p.is_dir():

            target.mkdir(parents=True, exist_ok=True)

        elif p.suffix.lower() in IMAGE_EXTS:

            strip_image(p, target)

        else:

            target.parent.mkdir(parents=True, exist_ok=True)

            shutil.copy2(p, target)



def copy_tree_raw(src_dir: Path, dst_dir: Path) -> None:

    """Copy files unchanged (source raw images must NOT be stripped)."""

    src = src_dir.resolve()

    dst = dst_dir.resolve()

    if not src.is_dir():

        raise SystemExit(f"ERROR: source dir not found: {src}")

    if src == dst:

        return

    for p in sorted(src.rglob("*")):

        rel = p.relative_to(src)

        target = dst / rel

        if p.is_dir():

            target.mkdir(parents=True, exist_ok=True)

        else:

            target.parent.mkdir(parents=True, exist_ok=True)

            shutil.copy2(p, target)



def _strip_pdf_skeleton(data: bytes) -> bytes:

    """Remove stream payloads before checking PDF-level metadata tokens."""

    return re.sub(rb"stream\r?\n.*?endstream", b"stream...endstream", data, flags=re.S)



def _pdf_utf16(text: str) -> bytes:

    """PDF text string as UTF-16BE hex string with BOM (safe for Chinese)."""

    return b"<" + (b"\xfe\xff" + text.encode("utf-16-be")).hex().upper().encode("ascii") + b">"



def build_pdf_info(title: str, version: int) -> bytes:

    parts = [

        b"/Title " + _pdf_utf16(title),

        b"/Author " + _pdf_utf16(AUTHOR_NAME),

        b"/Subject " + _pdf_utf16(DESCRIPTION_TEXT),

        b"/Keywords " + _pdf_utf16(f"Pixiv：{AUTHOR_PIXIV}；授权：{LICENSE_STATUS}；{COPYRIGHT_TEXT}"),

        b"/Creator " + _pdf_utf16(SOFTWARE_TEXT),

    ]

    return b"<< " + b" ".join(parts) + b" >>"



def verify_pdf_metadata(path: Path, title: str, version: int) -> None:

    """PDF 必须带我们的版权元数据（/Info + XMP），且没有 CreationDate/ModDate/Producer。"""

    data = path.read_bytes()

    if not data.startswith(b"%PDF-"):

        raise SystemExit(f"ERROR: not a valid PDF header: {path}")

    skeleton = _strip_pdf_skeleton(data)

    found = [t.decode("ascii") for t in PDF_FORBIDDEN_TOKENS if t.lower() in skeleton.lower()]

    if found:

        raise SystemExit(f"ERROR: PDF still has foreign metadata tokens in {path}: {found}")

    for token in (b"/Info", b"/Metadata", b"/Title", b"/Author", b"/Subject", b"/Creator"):

        if token not in skeleton:

            raise SystemExit(f"ERROR: PDF missing copyright metadata token {token!r}: {path}")

    if _pdf_utf16(title) not in skeleton:

        raise SystemExit(f"ERROR: PDF /Title does not match {title!r}: {path}")

    if _pdf_utf16(AUTHOR_NAME) not in skeleton:

        raise SystemExit(f"ERROR: PDF /Author does not match: {path}")

    xmp = build_xmp(title, version).encode("utf-8")

    if xmp not in data:

        raise SystemExit(f"ERROR: PDF XMP metadata stream missing or altered: {path}")

    if xml_escape(USAGE_TEXT).encode("utf-8") not in data:

        raise SystemExit(f"ERROR: PDF XMP usage terms missing: {path}")



def build_pdf(pages: list[tuple[Path, str, int]], pdf_path: Path, title: str, version: int) -> None:

    """Build a PDF from page images (each embedded JPEG carries our copyright EXIF+XMP).


    pages: list of (page_image_path, page_title, page_version)

    The PDF container itself carries ONLY our copyright metadata (/Info + XMP /Metadata stream):

    no dates, no Producer, nothing else.

    """

    if not pages:

        raise SystemExit("ERROR: no page images found for PDF")

    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    page_defs = []

    objects: dict[int, bytes] = {}

    catalog_id = 1

    pages_id = 2

    next_id = 3


    with tempfile.TemporaryDirectory() as td:

        tmp_dir = Path(td)

        for idx, (page, page_title, page_version) in enumerate(pages):

            jpg_path = tmp_dir / f"page_{idx:04d}.jpg"

            xmp = build_xmp(page_title, page_version).encode("utf-8")

            exif_bytes = build_exif(page_title)

            with Image.open(page) as im:

                im.load()

                rgb = im.convert("RGB")

                w, h = rgb.size

                rgb.save(jpg_path, "JPEG", quality=95, optimize=True, exif=exif_bytes, xmp=xmp)

                rgb.close()

            jpeg = jpg_path.read_bytes()

            # Use 150 dpi page sizing (pixels -> PDF points), same as previous workflow.

            pw = w * 72.0 / 150.0

            ph = h * 72.0 / 150.0

            page_id, content_id, image_id = next_id, next_id + 1, next_id + 2

            next_id += 3

            page_defs.append(

                {

                    "page_id": page_id,

                    "content_id": content_id,

                    "image_id": image_id,

                    "w": w,

                    "h": h,

                    "pw": pw,

                    "ph": ph,

                    "jpeg": jpeg,

                }

            )


        info_id = next_id

        meta_id = next_id + 1

        next_id += 2

        xmp_doc = build_xmp(title, version).encode("utf-8")

        info_bytes = build_pdf_info(title, version)

        objects[catalog_id] = f"<< /Type /Catalog /Pages 2 0 R /Metadata {meta_id} 0 R >>".encode("ascii")

        kids = " ".join(f"{d['page_id']} 0 R" for d in page_defs)

        objects[pages_id] = f"<< /Type /Pages /Count {len(page_defs)} /Kids [ {kids} ] >>".encode("ascii")

        for d in page_defs:

            content = f"q {d['pw']:.4f} 0 0 {d['ph']:.4f} 0 0 cm /Im0 Do Q\n".encode("ascii")

            objects[d["page_id"]] = (

                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {d['pw']:.4f} {d['ph']:.4f}] "

                f"/Resources << /ProcSet [ /PDF /ImageC ] /XObject << /Im0 {d['image_id']} 0 R >> >> "

                f"/Contents {d['content_id']} 0 R >>"

            ).encode("ascii")

            objects[d["content_id"]] = (

                f"<< /Length {len(content)} >>\nstream\n".encode("ascii") + content + b"\nendstream"

            )

            objects[d["image_id"]] = (

                f"<< /Type /XObject /Subtype /Image /Width {d['w']} /Height {d['h']} "

                f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(d['jpeg'])} >>\nstream\n"

            ).encode("ascii") + d["jpeg"] + b"\nendstream"

        objects[info_id] = info_bytes

        objects[meta_id] = (

            f"<< /Type /Metadata /Subtype /XML /Length {len(xmp_doc)} >>\nstream\n".encode("ascii")

            + xmp_doc

            + b"\nendstream"

        )


    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")

    offsets: dict[int, int] = {}

    max_id = max(objects)

    for oid in range(1, max_id + 1):

        if oid not in objects:

            raise SystemExit(f"ERROR: missing PDF object {oid}")

        offsets[oid] = len(out)

        out += f"{oid} 0 obj\n".encode("ascii") + objects[oid] + b"\nendobj\n"

    xref_pos = len(out)

    out += f"xref\n0 {max_id + 1}\n".encode("ascii")

    out += b"0000000000 65535 f \n"

    for oid in range(1, max_id + 1):

        out += f"{offsets[oid]:010d} 00000 n \n".encode("ascii")

    out += (

        f"trailer\n<< /Size {max_id + 1} /Root 1 0 R /Info {info_id} 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")

    )

    pdf_path.write_bytes(out)

    verify_pdf_metadata(pdf_path, title, version)



def _fixed_zipinfo(name: str) -> zipfile.ZipInfo:

    zi = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))

    zi.compress_type = zipfile.ZIP_DEFLATED

    zi.external_attr = 0o644 << 16

    zi.create_system = 0

    return zi



def add_bytes(zf: zipfile.ZipFile, name: str, data: bytes) -> None:

    zf.writestr(_fixed_zipinfo(name), data)



def list_images(folder: Path) -> list[Path]:

    if not folder.is_dir():

        return []

    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)



def load_versions(path: Path | None) -> dict[str, int]:

    """读取 版本记录.json：{"<页名/漫画名>": N}（可带扩展名，读取时会去掉）。"""

    if path is None or not path.exists():

        return {}

    data = json.loads(path.read_text(encoding="utf-8"))

    out: dict[str, int] = {}

    for k, v in data.items():

        if not isinstance(v, int) or v < 1:

            raise SystemExit(f"ERROR: 版本记录.json values must be integers >= 1, got {k}={v!r}")

        key = str(k)

        for suf in IMAGE_EXTS:

            if key.lower().endswith(suf):

                key = key[: -len(suf)]

                break

        out[key] = v

    return out



def page_version(stem: str, root: Path, versions: dict[str, int]) -> tuple[int, str]:

    """页的版数：版本记录.json 有记录就用；否则自动 = 1 + 05_废片/<页名>/ 的废稿图片数（首版为 1）。"""

    if stem in versions:

        return versions[stem], "版本记录.json"

    disc = root / "05_废片" / stem

    cnt = 0

    if disc.is_dir():

        cnt = sum(1 for f in disc.rglob("*") if f.is_file() and f.suffix.lower() in IMAGE_EXTS)

    return 1 + cnt, "auto"



def prepare_tree(root: Path) -> dict[str, Path]:

    dirs = {

        "root": root,

        "outline": root / "卷纲",

        "stages": root / "阶段",

        "flow": root / "流程",

        "materials": root / "制作素材",

        "process": root / "制作素材",

        "schematic": root / "02_示意图与试拍",

        "final": root / "03_成品图片",

        "pages": root / "03_成品图片" / "成品页",

        "bundle": root / "04_成品打包",

        "clean": root / "04_成品打包" / "纯图_版权元数据",

        "free": root / "04_成品打包" / "免费预览",

        "discards": root / "05_废片",

        "work": root / "_work" / "panels",

    }

    for key in TOP_DIRS:

        (root / key).mkdir(parents=True, exist_ok=True)

    for d in dirs.values():

        d.mkdir(parents=True, exist_ok=True)

    for sub in MATERIAL_SUBDIRS:

        (dirs["materials"] / sub).mkdir(parents=True, exist_ok=True)

    return dirs



def cmd_strip(args) -> None:

    src = Path(args.src).resolve()

    dst = Path(args.dst).resolve()

    if not src.is_dir():

        raise SystemExit(f"ERROR: source dir not found: {src}")

    copy_and_strip_tree(src, dst)

    print(f"stripped -> {dst}")



def cmd_prepare(args) -> None:

    title = args.title.strip()

    if not title:

        raise SystemExit("ERROR: --title is required")

    root = Path(args.out).resolve() / title

    dirs = prepare_tree(root)

    print(f"prepared -> {dirs['root']}")

    for key in ("outline", "stages", "flow", "materials", "schematic", "final", "bundle", "free", "discards", "work"):

        print(f"  {dirs[key].relative_to(dirs['root'])}")



def cmd_pack(args) -> None:

    title = args.title.strip()

    if not title:

        raise SystemExit("ERROR: --title is required")

    root = Path(args.out).resolve() / title

    dirs = prepare_tree(root)

    versions_path = Path(args.versions).resolve() if args.versions else (root / "版本记录.json")

    versions = load_versions(versions_path)


    # Optional import from separate working dirs (never strip schematic/test-style/discards).

    if args.process:

        copy_tree_raw(Path(args.process), dirs["process"])

    if args.schematic:

        copy_tree_raw(Path(args.schematic), dirs["schematic"])

    if args.discards:

        copy_tree_raw(Path(args.discards), dirs["discards"])


    pages_src = Path(args.pages).resolve() if args.pages else dirs["pages"]

    if not pages_src.is_dir():

        raise SystemExit(f"ERROR: pages dir not found: {pages_src}")

    if pages_src != dirs["pages"]:

        for p in list_images(pages_src):

            stem = p.stem

            ver, _ = page_version(stem, root, versions)

            save_copyright_image(p, dirs["pages"] / p.name, work_title(f"{title} {stem}", ver), ver)

    page_files = list_images(dirs["pages"])

    if not page_files:

        raise SystemExit(f"ERROR: no page images found in {dirs['pages']}")

    page_meta: list[tuple[Path, str, int]] = []

    for p in page_files:

        ver, _src = page_version(p.stem, root, versions)

        work = work_title(f"{title} {p.stem}", ver)

        rewrite_in_place(p, work, ver)

        page_meta.append((p, work, ver))


    panels_src = Path(args.panels).resolve() if args.panels else dirs["work"]

    if not panels_src.is_dir():

        raise SystemExit(f"ERROR: panels dir not found: {panels_src}")

    panel_files = list_images(panels_src)

    if not panel_files:

        raise SystemExit(f"ERROR: no panel images found in {panels_src}")

    for old in list(dirs["clean"].iterdir()):

        if old.is_file() or old.is_symlink():

            old.unlink()

        elif old.is_dir():

            shutil.rmtree(old)

    for p in panel_files:

        ver = versions.get(p.stem, 1)

        work = work_title(f"{title} {p.stem}", ver)

        save_copyright_image(p, dirs["clean"] / p.name, work, ver)


    comic_ver = versions.get(title, 1)

    pdf_title = work_title(title, comic_ver)

    pdf_path = dirs["bundle"] / f"{title}_在线预览.pdf"

    build_pdf(page_meta, pdf_path, pdf_title, comic_ver)

    verify_pdf_metadata(pdf_path, pdf_title, comic_ver)


    # Free preview is content-driven; it is filled by scripts/free_preview.py (references/comic-free-preview.md).

    # Clear stale preview images so an old half-cut preview is never delivered.

    for old in list(dirs["free"].iterdir()):

        if old.is_file() or old.is_symlink():

            old.unlink()

        elif old.is_dir():

            shutil.rmtree(old)


    zip_path = dirs["bundle"] / f"{title}.zip"

    zip_name = f"{title}_在线预览.pdf"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:

        add_bytes(zf, zip_name, pdf_path.read_bytes())


    # Validate archive contents and metadata hygiene.

    with zipfile.ZipFile(zip_path) as zf:

        names = zf.namelist()

        if names != [zip_name]:

            raise SystemExit(f"ERROR: ZIP must contain only {zip_name}, got: {names}")

        if zf.read(zip_name) != pdf_path.read_bytes():

            raise SystemExit("ERROR: ZIP PDF bytes differ from full PDF")

    for p in list_images(dirs["clean"]):

        verify_copyright_image(p, work_title(f"{title} {p.stem}", versions.get(p.stem, 1)), versions.get(p.stem, 1))


    if args.clean_work and (root / "_work").is_dir():

        try:

            shutil.rmtree(root / "_work")

        except Exception as exc:

            print(f"WARN: could not remove _work: {exc}", file=sys.stderr)


    print(f"packed -> {root}")

    for key in ("process", "schematic", "final", "pages", "bundle", "clean", "free", "discards"):

        print(f"  {dirs[key].relative_to(root)}")

    print(f"  PDF   : {pdf_path.relative_to(root)} (title={pdf_title})")

    print(f"  ZIP   : {zip_path.relative_to(root)} (only {zip_name})")

    print(f"  FREE  : pending -> run scripts/free_preview.py (references/comic-free-preview.md) -> {dirs['free'].relative_to(root)}")

    print(f"  pages : {len(page_files)}  panels: {len(panel_files)}")

    for p, work, ver in page_meta:

        print(f"    {p.name}: {work}")



def main() -> None:

    ap = argparse.ArgumentParser(description="Package comic deliverables (strip original metadata + write copyright metadata on images/PDF; free preview delegated to scripts/free_preview.py)")

    sub = ap.add_subparsers(dest="cmd", required=True)


    s = sub.add_parser("strip", help="copy a directory and strip image metadata (raw strip only, no copyright metadata)")

    s.add_argument("--src", required=True)

    s.add_argument("--dst", required=True)

    s.set_defaults(func=cmd_strip)


    prep = sub.add_parser("prepare", help="pre-create the desktop comic project skeleton")

    prep.add_argument("--out", required=True, help="parent directory that will contain <title>/")

    prep.add_argument("--title", required=True, help="comic title (folder name)")

    prep.set_defaults(func=cmd_prepare)


    p = sub.add_parser("pack", help="finalize the comic project archive (copyright metadata on pages/panels/PDF, ZIP, free preview via scripts/free_preview.py)")

    p.add_argument("--out", required=True, help="parent directory containing <title>/")

    p.add_argument("--title", required=True, help="comic title (folder and file name)")

    p.add_argument("--panels", default=None, help="pre-lettering pure panels dir (default: <root>/_work/panels)")

    p.add_argument("--pages", default=None, help="final lettered pages dir (default: <root>/03_成品图片/成品页)")

    p.add_argument("--process", default=None, help="optional separate 制作素材 source dir to import")

    p.add_argument("--schematic", default=None, help="optional separate 02_示意图与试拍 source dir to import unchanged")

    p.add_argument("--discards", default=None, help="optional separate 05_废片 source dir to import unchanged")

    p.add_argument("--versions", default=None, help="optional 版本记录.json path (default: <root>/版本记录.json if present)")

    p.add_argument("--clean-work", action="store_true", help="remove <root>/_work after a successful pack")

    p.set_defaults(func=cmd_pack)


    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):

        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args.func(args)



if __name__ == "__main__":

    main()
