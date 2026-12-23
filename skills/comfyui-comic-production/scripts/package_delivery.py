#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deliverable packager for the comfyui-comic-production skill.

Standard archive layout (under <out>/<title>/)
------------------------------------------------
01_流程/                     process docs, research, storyboard, logs, model profile
  过程产物/<page>/<panel>/    layered intermediates + rejected panel attempts (never zipped)
02_示意图与试拍/              ALL schematic drafts + ALL test-style drafts (raw, no split)
03_成品图片/
  成品页/                    final lettered / composed pages (no thumbnails)
04_成品打包/
  <title>_在线预览.pdf       metadata-free full PDF built from metadata-stripped pages
  <title>.zip               ONLY the metadata-free full PDF
  纯图去元数据/              pre-lettering pure panels, metadata stripped
  免费预览/                  image-only content-aware free preview (filled by
                             comfyui-comic-free-preview after packing)
05_废片/                    whole-page layout rejects: <page_stem>/page_attempt_*.png

Commands
--------
prepare  Pre-create the final folder skeleton before spending GPU time.
pack     Finalize in place: strip image metadata, build metadata-free PDF,
         ZIP only that PDF, leave 免费预览/ for comfyui-comic-free-preview.
strip    Copy images while re-encoding them without EXIF / PNG text metadata.

Requires: Pillow (PIL). Standard library otherwise.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

try:
    from PIL import Image
except Exception as exc:  # pragma: no cover
    print("ERROR: Pillow (PIL) is required: pip install pillow", file=sys.stderr)
    raise SystemExit(2) from exc

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
TOP_DIRS = ("01_流程", "02_示意图与试拍", "03_成品图片", "04_成品打包", "05_废片")
PROCESS_SUBDIRS = (
    "考据资料",
    "考据资料/refs",
    "考据资料/pose_refs",
    "考据资料/母版",
    "剧情与分镜",
    "过程产物",
    "模型档案",
    "prompts",
    "logs",
    "scripts",
)
PDF_FORBIDDEN_TOKENS = (
    b"/Info",
    b"/Metadata",
    b"/Producer",
    b"/Creator",
    b"/CreationDate",
    b"/ModDate",
    b"/Title",
    b"/Author",
    b"/Subject",
    b"/Keywords",
    b"xmpmeta",
)


def strip_image(src: Path, dst: Path) -> None:
    """Re-encode one image so EXIF / PNG text chunks / comments are dropped."""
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


def strip_image_inplace(path: Path) -> None:
    """Re-encode an image in place (used for final pages already in the archive)."""
    tmp = path.with_name(path.stem + ".__strip__" + path.suffix)
    strip_image(path, tmp)
    os.replace(tmp, path)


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


def assert_pdf_metadata_free(path: Path) -> None:
    data = path.read_bytes()
    if not data.startswith(b"%PDF-"):
        raise SystemExit(f"ERROR: not a valid PDF header: {path}")
    skeleton = _strip_pdf_skeleton(data)
    found = [t.decode("ascii") for t in PDF_FORBIDDEN_TOKENS if t.lower() in skeleton.lower()]
    if found:
        raise SystemExit(f"ERROR: PDF still has metadata tokens in {path}: {found}")
    if b"/Info" in skeleton or b"/Metadata" in skeleton:
        raise SystemExit(f"ERROR: PDF has Info/Metadata dictionary: {path}")


def build_pdf(pages: list[Path], pdf_path: Path) -> None:
    """Build a minimal PDF from metadata-stripped page images.

    The PDF container itself has NO /Info dictionary, NO XMP /Metadata, NO
    title/author/dates, and only the minimal trailer (Size + Root).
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
        for idx, page in enumerate(pages):
            jpg_path = tmp_dir / f"page_{idx:04d}.jpg"
            with Image.open(page) as im:
                im.load()
                rgb = im.convert("RGB")
                w, h = rgb.size
                rgb.save(jpg_path, "JPEG", quality=95, optimize=True)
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

        objects[catalog_id] = b"<< /Type /Catalog /Pages 2 0 R >>"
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
    out += f"trailer\n<< /Size {max_id + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    pdf_path.write_bytes(out)
    assert_pdf_metadata_free(pdf_path)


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


def prepare_tree(root: Path) -> dict[str, Path]:
    dirs = {
        "root": root,
        "process": root / "01_流程",
        "schematic": root / "02_示意图与试拍",
        "final": root / "03_成品图片",
        "pages": root / "03_成品图片" / "成品页",
        "bundle": root / "04_成品打包",
        "clean": root / "04_成品打包" / "纯图去元数据",
        "free": root / "04_成品打包" / "免费预览",
        "discards": root / "05_废片",
        "work": root / "_work" / "panels",
    }
    for key in TOP_DIRS:
        base = root / key
        base.mkdir(parents=True, exist_ok=True)
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    for sub in PROCESS_SUBDIRS:
        (dirs["process"] / sub).mkdir(parents=True, exist_ok=True)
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
    for key in ("process", "schematic", "final", "bundle", "free", "discards", "work"):
        print(f"  {dirs[key].relative_to(dirs['root'])}")


def cmd_pack(args) -> None:
    title = args.title.strip()
    if not title:
        raise SystemExit("ERROR: --title is required")
    root = Path(args.out).resolve() / title
    dirs = prepare_tree(root)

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
            strip_image(p, dirs["pages"] / p.name)
    page_files = list_images(dirs["pages"])
    if not page_files:
        raise SystemExit(f"ERROR: no page images found in {dirs['pages']}")
    for p in page_files:
        strip_image_inplace(p)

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
        strip_image(p, dirs["clean"] / p.name)

    pdf_path = dirs["bundle"] / f"{title}_在线预览.pdf"
    build_pdf(page_files, pdf_path)
    assert_pdf_metadata_free(pdf_path)

    # Free preview is content-driven; it is filled by comfyui-comic-free-preview.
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
        with Image.open(p) as im:
            if im.info:
                raise SystemExit(f"ERROR: metadata remains in panel {p}: {im.info}")

    if args.clean_work and (root / "_work").is_dir():
        try:
            shutil.rmtree(root / "_work")
        except Exception as exc:
            print(f"WARN: could not remove _work: {exc}", file=sys.stderr)

    print(f"packed -> {root}")
    for key in ("process", "schematic", "final", "pages", "bundle", "clean", "free", "discards"):
        print(f"  {dirs[key].relative_to(root)}")
    print(f"  PDF   : {pdf_path.relative_to(root)}")
    print(f"  ZIP   : {zip_path.relative_to(root)} (only {zip_name})")
    print(f"  FREE  : pending -> run comfyui-comic-free-preview -> {dirs['free'].relative_to(root)}")
    print(f"  pages : {len(page_files)}  panels: {len(panel_files)}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Package comic deliverables (metadata strip + PDF/ZIP; free preview delegated to comfyui-comic-free-preview)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("strip", help="copy a directory and strip image metadata")
    s.add_argument("--src", required=True)
    s.add_argument("--dst", required=True)
    s.set_defaults(func=cmd_strip)

    prep = sub.add_parser("prepare", help="pre-create the five-folder comic archive skeleton")
    prep.add_argument("--out", required=True, help="parent directory that will contain <title>/")
    prep.add_argument("--title", required=True, help="comic title (folder name)")
    prep.set_defaults(func=cmd_prepare)

    p = sub.add_parser("pack", help="finalize the five-folder comic archive (PDF/ZIP/metadata cleanup; free preview via comfyui-comic-free-preview)")
    p.add_argument("--out", required=True, help="parent directory containing <title>/")
    p.add_argument("--title", required=True, help="comic title (folder and file name)")
    p.add_argument("--panels", default=None, help="pre-lettering pure panels dir (default: <root>/_work/panels)")
    p.add_argument("--pages", default=None, help="final lettered pages dir (default: <root>/03_成品图片/成品页)")
    p.add_argument("--process", default=None, help="optional separate 01_流程 source dir to import")
    p.add_argument("--schematic", default=None, help="optional separate 02_示意图与试拍 source dir to import unchanged")
    p.add_argument("--discards", default=None, help="optional separate 05_废片 source dir to import unchanged")
    p.add_argument("--clean-work", action="store_true", help="remove <root>/_work after a successful pack")
    p.set_defaults(func=cmd_pack)

    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args.func(args)


if __name__ == "__main__":
    main()