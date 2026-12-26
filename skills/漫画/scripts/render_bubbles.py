# -*- coding: utf-8 -*-
"""中文漫画气泡/嵌字包装脚本（底层引擎：PyPI speech-bubble-mcp 0.2.0 的 bubbles/lettering 模块）。

用法示例：
  python render_bubbles.py --base page.png --spec bubbles.json --out out.png --dry-run
  python render_bubbles.py --base page.png --spec bubbles.json --out out.png --font-scale 0.045 --reading rtl

bubbles.json 每项字段（坐标为 0-1 的画面比例，可写小数或 [x, y]）：
  id     可选，气泡编号
  kind   speech | thought | caption | shout | whisper（默认 speech）
  text   台词；可用 "\\n" 手动断行
  at     气泡中心位置，或命名位置 top-left/top/top-right/left/center/right/bottom-left/bottom/bottom-right；省略则自动避让
  tail   尾巴指向（说话人嘴/头的位置），或命名位置 far-left/left/center/right/far-right；省略为无尾

说明：
  - 只负责“机械嵌字”：字号、换行、气泡随字撑开、尾巴朝向由引擎算，不翻译不改词。
  - 字号统一由一个 font_scale 控制（相对画面短边），不要给单个气泡单独缩小字号。
  - --style 可传 JSON 文件覆盖 Style 字段：font_scale/max_width/reading/line_spacing/
    pad_scale/stroke_scale/fill/stroke/text/thought_style/fonts 等。
"""
import argparse
import importlib.util
import json
import os
import sys


def load_engine():
    spec = importlib.util.find_spec("speech_bubble_mcp")
    if spec is None or not spec.origin:
        raise SystemExit("未找到 speech-bubble-mcp，请先安装：python -m pip install speech-bubble-mcp")
    pkg_dir = os.path.dirname(spec.origin)
    if pkg_dir not in sys.path:
        sys.path.insert(0, pkg_dir)
    import bubbles as bb  # noqa: E402  （包内使用顶层名互相 import，需把包目录加入 sys.path）
    return bb


THEMES = {
    # 米白纸色气泡：配项目纸底 #f7f4ee，不刺眼
    "paper": {"fill": [246, 243, 236], "stroke": [46, 54, 70], "text": [22, 26, 34],
              "caption_fill": [243, 239, 222], "caption_text": [22, 26, 34]},
    # 冷白带蓝调：雪景/冷色场景
    "ink": {"fill": [236, 241, 248], "stroke": [26, 32, 46], "text": [16, 20, 28],
            "caption_fill": [232, 238, 246], "caption_text": [16, 20, 28]},
    # 暗底浅字：夜景/暗色画面不突兀
    "dark": {"fill": [34, 40, 54], "stroke": [222, 230, 242], "text": [242, 245, 250],
             "caption_fill": [30, 36, 48], "caption_text": [236, 240, 246]},
}


def _rgb(s):
    parts = [int(p.strip()) for p in s.split(",")]
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("颜色格式应为 R,G,B")
    return parts


def main():
    ap = argparse.ArgumentParser(description="中文漫画气泡嵌字（speech-bubble-mcp lettering engine）")
    ap.add_argument("--base", required=True, help="底图路径（单格图或已拼好的成品页）")
    ap.add_argument("--spec", required=True, help="气泡 JSON 文件路径（数组；空数组=不加气泡）")
    ap.add_argument("--out", default="", help="输出 PNG 路径；--dry-run 时可省略")
    ap.add_argument("--lang", default="zh", help="文字语言，默认 zh")
    ap.add_argument("--style", default="", help="可选：样式 JSON 文件")
    ap.add_argument("--theme", default="paper", choices=sorted(THEMES), help="配色主题，默认 paper（paper/ink/dark）")
    ap.add_argument("--font-scale", type=float, default=None, help="字号占画面短边比例，默认 0.045")
    ap.add_argument("--max-width", type=float, default=None, help="气泡最大宽度占画面宽比例")
    ap.add_argument("--reading", default=None, choices=["ltr", "rtl"], help="阅读方向，日漫用 rtl")
    ap.add_argument("--font", default="", help="中文字体文件覆盖，如 C:\\Windows\\Fonts\\msyhbd.ttc")
    ap.add_argument("--no-tail", action="store_true", help="全部气泡都不画尾巴（覆盖 spec 里的 tail）")
    ap.add_argument("--fill", type=_rgb, default=None, help="气泡底色，如 246,243,236")
    ap.add_argument("--stroke", type=_rgb, default=None, help="描边色，如 46,54,70")
    ap.add_argument("--text-color", type=_rgb, default=None, help="字色，如 22,26,34")
    ap.add_argument("--dry-run", action="store_true", help="只打印每个气泡的框/换行/出界检查，不输出图片")
    args = ap.parse_args()

    from PIL import Image

    bb = load_engine()
    style_dict = {"font_scale": 0.045, "max_width": 0.5, "reading": "rtl"}
    style_dict.update(THEMES[args.theme])
    if args.style:
        with open(args.style, "r", encoding="utf-8") as fh:
            style_dict.update(json.load(fh))
    if args.font_scale is not None:
        style_dict["font_scale"] = args.font_scale
    if args.max_width is not None:
        style_dict["max_width"] = args.max_width
    if args.reading is not None:
        style_dict["reading"] = args.reading
    if args.font:
        style_dict.setdefault("fonts", {})[args.lang] = args.font
    if args.fill is not None:
        style_dict["fill"] = args.fill
    if args.stroke is not None:
        style_dict["stroke"] = args.stroke
    if args.text_color is not None:
        style_dict["text"] = args.text_color

    with open(args.spec, "r", encoding="utf-8") as fh:
        bubbles = json.load(fh)
    if isinstance(bubbles, dict):
        bubbles = bubbles.get("bubbles", [])
    if args.no_tail:
        bubbles = [dict(b, tail=None) for b in bubbles]

    img = Image.open(args.base).convert("RGBA")
    frame = img.size
    style = bb.Style.from_dict(style_dict)
    placed = bb.plan(bubbles, args.lang, frame, style, image=img.convert("RGB"))
    report = [bb.describe(p, frame) for p in placed]
    print(json.dumps({"frame": frame, "font_px": placed[0].body.font_px if placed else None,
                      "bubbles": report}, ensure_ascii=False, indent=2))

    if args.dry_run:
        return
    if not args.out:
        raise SystemExit("--out 不能为空（除非 --dry-run）")
    layer = bb.layer(frame, placed)
    out = Image.alpha_composite(img, layer).convert("RGB")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    out.save(args.out, "PNG", optimize=True)
    print(f"[ok] {args.out} {out.size[0]}x{out.size[1]}")


if __name__ == "__main__":
    main()