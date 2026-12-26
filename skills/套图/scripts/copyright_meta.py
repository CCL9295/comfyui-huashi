#!/usr/bin/env python3

# -*- coding: utf-8 -*-

"""版权元数据工具：先彻底清空原元数据（解码像素后重编码），再写入作者版权元数据。


固定字段（2026-12-26 用户确认）：

  Title(作品)      = <文件名或漫画名> 第N版

  Author / Pixiv   = <作者名>

  License(授权)    = 暂无

  Description(简介)= AI生成

  Copyright        = © 当年 <作者名>（Pixiv）. 保留所有权利。

  UsageTerms       = 保留所有权利…未经作者（<作者名>）书面授权，禁止转载/搬运/复制/修改/二创/

                     裁剪/去水印/商用/转卖/出租/二次分发/AI 训练/用作壁纸等任何未授权使用

  Software         = ComfyUI (AI-generated)


PNG 写 iTXt 文本块 + XMP(iTXt XML:com.adobe.xmp) + EXIF(eXIf)；JPEG/WebP 写 XMP + EXIF；

TIFF 写 EXIF；BMP 无法带元数据（只清空原数据）。中文放 XMP / PNG iTXt / EXIF XP* 标签（UTF-16LE）。

"""

from __future__ import annotations


import os
from datetime import datetime

from xml.sax.saxutils import escape as xml_escape


from PIL import Image, PngImagePlugin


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


EXIF_KEYS = {0x010E, 0x0131, 0x013B, 0x8298, 0x9C9B, 0x9C9C, 0x9C9D, 0x9C9E, 0x9C9F}



def work_title(stem: str, version: int) -> str:

    """作品：名字 + 第 N 版"""

    return f"{stem} 第{version}版"



def _ucs2(text: str) -> bytes:

    """EXIF XP* tags use UTF-16LE with a trailing NUL pair (Windows-compatible Chinese text)."""

    return text.encode("utf-16-le") + b"\x00\x00"



def build_xmp(title: str, version: int) -> str:

    e = xml_escape

    return (

        '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'

        '<x:xmpmeta xmlns:x="adobe:ns:meta/">\n'

        ' <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'

        '  <rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/" '

        'xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmlns:xmpRights="http://ns.adobe.com/xap/1.0/rights/" '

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

JFIF_ALLOWED = {"jfif", "jfif_version", "jfif_unit", "jfif_density", "dpi", "exif", "xmp"}

WEBP_ALLOWED = {"exif", "xmp", "loop", "background"}



def _verify_xmp(xmp_raw: str, path: Image.Image | object, title: str, version: int) -> None:

    name = getattr(path, "name", str(path))

    for needle in (

        xml_escape(title),

        xml_escape(AUTHOR_NAME),

        xml_escape(COPYRIGHT_TEXT),

        xml_escape(USAGE_TEXT),

        f"<dc:description><rdf:Alt><rdf:li xml:lang=\"x-default\">{xml_escape(DESCRIPTION_TEXT)}</rdf:li></rdf:Alt></dc:description>",

        f"<ccr:License>{xml_escape(LICENSE_STATUS)}</ccr:License>",

        f"<ccr:WorkVersion>{version}</ccr:WorkVersion>",

        "xmpRights:UsageTerms",

    ):

        if needle not in xmp_raw:

            raise RuntimeError(f"XMP missing {needle!r} in {name}")



def verify_copyright_image(path, title: str, version: int) -> None:

    """确认：原元数据零残留 + 我们写入的版权字段齐全、值完全一致。"""

    from pathlib import Path


    path = Path(path)

    suffix = path.suffix.lower().lstrip(".")

    with Image.open(path) as check:

        info = dict(check.info)

        exif = check.getexif()

        if suffix in ("png",):

            allowed_info = PNG_TEXT_KEYS | {"xmp", "exif"}

            if set(info) - allowed_info:

                raise RuntimeError(f"Unexpected leftover metadata in {path.name}: {sorted(set(info) - allowed_info)}")

            if set(exif.keys()) != EXIF_KEYS:

                raise RuntimeError(f"EXIF keys mismatch in {path.name}: {sorted(exif.keys())}")

            text = dict(check.text)

            if set(text.keys()) != PNG_TEXT_KEYS:

                raise RuntimeError(f"PNG text keys mismatch in {path.name}: {sorted(text.keys())}")

            if text["Title"] != title or text["Author"] != AUTHOR_NAME or text["Pixiv"] != AUTHOR_PIXIV:

                raise RuntimeError(f"PNG text fields mismatch in {path.name}")

            if text["Description"] != DESCRIPTION_TEXT or text["License"] != f"授权：{LICENSE_STATUS}" or text["UsageTerms"] != USAGE_TEXT:

                raise RuntimeError(f"PNG description/license/usage mismatch in {path.name}")

            _verify_xmp(text["XML:com.adobe.xmp"], path, title, version)

        elif suffix in ("jpg", "jpeg"):

            if set(info) - JFIF_ALLOWED:

                raise RuntimeError(f"Unexpected leftover metadata in {path.name}: {sorted(set(info) - JFIF_ALLOWED)}")

            if set(exif.keys()) != EXIF_KEYS:

                raise RuntimeError(f"EXIF keys mismatch in {path.name}: {sorted(exif.keys())}")

            xmp_val = info.get("xmp")

            xmp_raw = xmp_val.decode("utf-8", "replace") if isinstance(xmp_val, (bytes, bytearray)) else (xmp_val or "")

            _verify_xmp(xmp_raw, path, title, version)

        elif suffix == "webp":

            if set(info) - WEBP_ALLOWED:

                raise RuntimeError(f"Unexpected leftover metadata in {path.name}: {sorted(set(info) - WEBP_ALLOWED)}")

            if set(exif.keys()) != EXIF_KEYS:

                raise RuntimeError(f"EXIF keys mismatch in {path.name}: {sorted(exif.keys())}")

            xmp_val = info.get("xmp")

            xmp_raw = xmp_val.decode("utf-8", "replace") if isinstance(xmp_val, (bytes, bytearray)) else (xmp_val or "")

            _verify_xmp(xmp_raw, path, title, version)

        elif suffix in ("tif", "tiff"):

            if set(exif.keys()) != EXIF_KEYS:

                raise RuntimeError(f"EXIF keys mismatch in {path.name}: {sorted(exif.keys())}")

        elif suffix == "bmp":

            if info or exif:

                raise RuntimeError(f"BMP should carry no metadata: {path.name}")

        else:

            raise RuntimeError(f"Unsupported image suffix for copyright metadata: {path.name}")

        if suffix != "bmp":

            xp_title = exif[0x9C9B].decode("utf-16-le").rstrip("\x00")

            xp_author = exif[0x9C9D].decode("utf-16-le").rstrip("\x00")

            if xp_title != title or xp_author != AUTHOR_NAME:

                raise RuntimeError(f"EXIF XP* fields mismatch in {path.name}: {xp_title!r}/{xp_author!r}")



def save_copyright_image(src, dst, title: str, version: int) -> None:

    """清空全部原始元数据（解码像素后重新编码），写入作者版权元数据，再回读校验。"""

    dst.parent.mkdir(parents=True, exist_ok=True)

    from pathlib import Path


    dst = Path(dst)

    suffix = dst.suffix.lower().lstrip(".")

    xmp = build_xmp(title, version)

    exif_bytes = build_exif(title)

    with Image.open(src) as im:

        im.load()

        mode = im.mode

        if suffix in ("jpg", "jpeg"):

            out = im if mode in ("RGB", "L") else im.convert("RGB")

            out.save(dst, format="JPEG", quality=95, subsampling=0, optimize=True, exif=exif_bytes, xmp=xmp.encode("utf-8"))

        elif suffix == "webp":

            out = im if mode in ("RGB", "RGBA") else im.convert("RGB")

            out.save(dst, format="WEBP", quality=95, method=6, exif=exif_bytes, xmp=xmp.encode("utf-8"))

        elif suffix in ("tif", "tiff"):

            has_alpha = mode in ("RGBA", "LA") or (mode == "P" and "transparency" in im.info)

            out = im if im.mode in ("RGB", "RGBA", "L", "LA") else im.convert("RGBA" if has_alpha else "RGB")

            out.save(dst, format="TIFF", exif=exif_bytes)

        elif suffix == "bmp":

            out = im if mode in ("RGB", "L") else im.convert("RGB")

            out.save(dst, format="BMP")

        else:

            has_alpha = mode in ("RGBA", "LA") or (mode == "P" and "transparency" in im.info)

            out = im if mode in ("1", "L", "LA", "P", "RGB", "RGBA", "I", "I;16") else im.convert("RGBA" if has_alpha else "RGB")

            pnginfo = PngImagePlugin.PngInfo()

            for key, value in png_text_fields(title):

                pnginfo.add_itxt(key, value)

            pnginfo.add_itxt("XML:com.adobe.xmp", xmp)

            out.save(dst, format="PNG", pnginfo=pnginfo, exif=exif_bytes)

    verify_copyright_image(dst, title, version)
