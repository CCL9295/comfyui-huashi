#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""套图 skill 防漏步守卫（step_guard，v2）

用 `_work/<会话主体>/流程进度.json`（+ 同名 .md 供速览）记录当前步骤，
并在进入下一步前机械校验「产物文件 + 确认门」是否真的落地。

固定 8 步：
  0 需求与模式确认（写确认记录）→ 1 环境检测 → 2 考据与设定卡（门）→ 3 预建交付目录
  → 4 角色示意图（门）→ 5 模型/LoRA/参数与 jobs → 6 生成→自审→返工→落位（循环）→ 7 最终打包总校验

用法：
  py <skill>/scripts/step_guard.py init   --work "_work/<会话主体>" [--mode 手动|半自动|全自动]
  py <skill>/scripts/step_guard.py set-mode --work "_work/<会话主体>" --mode 手动|半自动|全自动
  py <skill>/scripts/step_guard.py status --work "_work/<会话主体>"
  py <skill>/scripts/step_guard.py check  --work "_work/<会话主体>" [--out-root "<输出根目录>"]
  py <skill>/scripts/step_guard.py done   --work "_work/<会话主体>" --step N --note "…" [--gate 设定卡通过|示意图通过] [--out-root …]
  py <skill>/scripts/step_guard.py reopen --work "_work/<会话主体>" --step N [--note 返工]

退出码：0 正常/允许执行；2 被阻塞或校验不通过；1 参数或用法错误。
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import sys
from pathlib import Path

DEFAULT_OUT_ROOT = Path(os.path.expanduser(r"~\Desktop\ComfyUI出图"))
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp"}
MODES = ("手动", "半自动", "全自动")
PENDING = "待定"

# (step, 名称, 产物/特殊标记, 需要用户确认门的模式, 门名)
STEPS = [
    (0, "需求与模式确认（写确认记录）", ["@record"], set(), None),
    (1, "环境检测（health/models + lora_catalog）", ["lora_catalog.json"], set(), None),
    (2, "考据与设定卡", ["考据/设定卡.md", "考据/anchors.json", "考据/来源.md"], {"手动", "半自动"}, "设定卡通过"),
    (3, "预建交付目录（package_gallery --prepare）", ["@prepared"], set(), None),
    (4, "角色示意图", ["schematics/*.png"], {"手动", "半自动"}, "示意图通过"),
    (5, "模型/LoRA/参数与 jobs（--dry-run）", ["model_profile.json", "lora_plan.json", "jobs.json"], set(), None),
    (6, "生成→自审→返工→落位（循环）", ["@finals_image", "qa/qa_report.json"], set(), None),
    (7, "最终打包总校验（版权元数据 + ZIP）", ["@package"], set(), None),
]
STEP_MAP = {s[0]: s for s in STEPS}


def _now() -> str:
    return _dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def _state_path(work: Path) -> Path:
    return work / "流程进度.json"


def _md_path(work: Path) -> Path:
    return work / "流程进度.md"


def _load(work: Path) -> dict:
    p = _state_path(work)
    if not p.exists():
        raise SystemExit(f"[step_guard] 未初始化：找不到 {p}；先运行 init --work \"{work}\"（模式未定可不带 --mode）")
    return json.loads(p.read_text(encoding="utf-8"))


def _subject(st: dict, work: Path) -> str:
    return st.get("subject") or work.name


def _pkg_dirs(st: dict, work: Path, out_root: Path) -> list[Path]:
    subj = _subject(st, work)
    return sorted(d for d in out_root.glob(f"{subj}*") if d.is_dir())


def _save(work: Path, st: dict) -> None:
    _state_path(work).write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
    cur = _current_step(st)
    lines = [f"# 流程进度（{_subject(st, work)}）", "",
             f"- 模式：**{st['mode']}**　初始化：{st['created']}　最后更新：{st['updated']}",
             "- 规则：只能执行第一个未打勾的步骤；`done` 前必须把产物落盘，手动/半自动还要过确认门。",
             "- 何时跑 status/check：开工时、进入新步骤前、每次与用户交互后续跑前、上下文被压缩/换会话后。", "",
             "| 步骤 | 状态 | 门 | 备注 | 时间 |", "|---|---|---|---|---|"]
    for sid, name, _, need_modes, gate in STEPS:
        rec = st["steps"].get(str(sid), {})
        mark = "✅" if rec.get("done") else ("⬜" if sid == cur else "·")
        g = rec.get("gate") or (f"需：{gate}" if (gate and st["mode"] in need_modes) else "")
        lines.append(f"| {sid} {name} | {mark} | {g} | {rec.get('note', '')} | {rec.get('time', '')} |")
    _md_path(work).write_text("\n".join(lines) + "\n", encoding="utf-8")


def _current_step(st: dict) -> int:
    for sid, *_ in STEPS:
        if not st["steps"].get(str(sid), {}).get("done"):
            return sid
    return 99


def _out_root(args) -> Path:
    return Path(args.out_root) if getattr(args, "out_root", None) else DEFAULT_OUT_ROOT


def _verify_step(work: Path, sid: int, st: dict, out_root: Path, gate_override: str | None = None) -> list[str]:
    _, name, reqs, need_modes, gate = STEP_MAP[sid]
    problems: list[str] = []
    rec = st["steps"].get(str(sid), {})
    for req in reqs:
        if req == "@record":
            ok = (work / "确认记录.md").exists() or (st["mode"] == "全自动" and (work / "全自动决策记录.md").exists())
            if not ok:
                problems.append("缺少产物：确认记录.md（手动/半自动/全自动都写：模式、角色、张数、主题、用户原话；全自动写触发原话与默认假设；也可写 全自动决策记录.md）")
            if st["mode"] not in MODES:
                problems.append("模式尚未确定：先在对话里确认 手动/半自动/全自动，再 set-mode --mode …")
        elif req == "@prepared":
            dirs = _pkg_dirs(st, work, out_root)
            good = [d for d in dirs if any(d.glob("成品图_*"))]
            if not good:
                problems.append(f"输出根目录 {out_root} 下没有预建好的 <主体>NSFW-…/SFW-… 交付目录（成品图_*/版权元数据/废片/示意图），先运行 package_gallery.py --prepare")
        elif req == "@finals_image":
            hits = [p for d in _pkg_dirs(st, work, out_root)
                    for sub in d.glob("成品图_*") if sub.is_dir() and "版权元数据" not in sub.name
                    for p in sub.glob("*") if p.suffix.lower() in IMG_EXT]
            if not hits:
                problems.append(f"输出根目录 {out_root} 下没有找到 {_subject(st, work)}*/成品图_*/ 里的成图（生成即编号直存成品目录）")
        elif req == "@package":
            dirs = _pkg_dirs(st, work, out_root)
            if not dirs:
                problems.append(f"输出根目录 {out_root} 下没有 {_subject(st, work)}* 交付文件夹")
            for d in dirs:
                for want_glob in ("成品图_*_版权元数据", "成品图_*_去水印.zip"):
                    if not list(d.glob(want_glob)):
                        problems.append(f"{d.name} 缺少 {want_glob}")
                for meta in d.glob("成品图_*_版权元数据"):
                    if meta.is_dir() and not any(p.suffix.lower() in IMG_EXT for p in meta.glob("*")):
                        problems.append(f"{meta} 里没有版权元数据成品图")
                # 废片版权元数据副本：有废片就必须有对应的 废片_<类别>_版权元数据/<成品名>/，且图片数一致
                for disc_root in [p for p in d.iterdir() if p.is_dir() and p.name == "废片"]:
                    for cat_dir in [p for p in d.glob("成品图_*") if p.is_dir() and "版权元数据" not in p.name]:
                        cat = cat_dir.name.split("_", 1)[1] if "_" in cat_dir.name else ""
                        mirror_root = d / f"废片_{cat}_版权元数据"
                        if not mirror_root.is_dir():
                            problems.append(f"{d.name} 缺少 废片_{cat}_版权元数据/（废片的清元数据+写版权副本）")
                            continue
                        for stem_dir in [p for p in disc_root.iterdir() if p.is_dir()]:
                            raw_imgs = [p for p in stem_dir.iterdir() if p.is_file() and p.suffix.lower() in IMG_EXT]
                            if not raw_imgs:
                                continue
                            mirror_dir = mirror_root / stem_dir.name
                            mirror_imgs = [p for p in mirror_dir.iterdir() if p.is_file() and p.suffix.lower() in IMG_EXT] if mirror_dir.is_dir() else []
                            if len(mirror_imgs) != len(raw_imgs):
                                problems.append(f"{d.name}/{mirror_root.name}/{stem_dir.name} 图片数（{len(mirror_imgs)}）与废片（{len(raw_imgs)}）不一致——重跑 package_gallery.py --force")
        elif "*" in req:
            if not list(work.glob(req)):
                problems.append(f"缺少产物：{work / req}")
        elif not (work / req).exists():
            problems.append(f"缺少产物：{work / req}")
    if gate and st["mode"] in need_modes and not (rec.get("gate") or gate_override):
        problems.append(f"步骤 {sid}（{name}）在 {st['mode']} 模式下必须通过确认门「{gate}」——先在对话里问用户并拿到明确同意，再用 --gate \"{gate}\" 记录")
    if sid == 6 and st["mode"] == "手动":
        rec_file = work / "确认记录.md"
        txt = rec_file.read_text(encoding="utf-8", errors="ignore") if rec_file.exists() else ""
        if "按此生成" not in txt:
            problems.append("手动模式步骤 6 必须先在确认记录.md 里记过生图确认卡片的结果（含「按此生成」或「整批按此生成」字样）——每次生图前要先发自然语言画面描述 + 参数行 + interaction_ask 卡片，拿到「按此生成」才跑")
    return problems


def _print_status(st: dict, work: Path | None = None):
    cur = _current_step(st)
    for sid, name, _, need_modes, gate in STEPS:
        rec = st["steps"].get(str(sid), {})
        mark = "✅" if rec.get("done") else ("▶ 当前" if sid == cur else "⬜")
        g = rec.get("gate") or ""
        note = rec.get("note") or ""
        print(f"  {sid} {mark} {name}" + (f"  [门:{g}]" if g else "") + (f"  ({note})" if note else ""))
    if cur == 99:
        print("  —— 全部步骤已完成 ——")
    else:
        print(f"  => 当前只允许执行步骤 {cur}：{STEP_MAP[cur][1]}")


def cmd_init(args):
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    mode = args.mode or PENDING
    if mode not in MODES + (PENDING,):
        raise SystemExit("--mode 必须是 手动 / 半自动 / 全自动（未知可省略，待确认后用 set-mode 写入）")
    st = {"subject": args.subject or work.name, "mode": mode,
          "created": _now(), "updated": _now(), "steps": {}}
    _save(work, st)
    print(f"[step_guard] 已初始化 {_state_path(work)}（模式={mode}）")
    _print_status(st)


def cmd_set_mode(args):
    work = Path(args.work)
    st = _load(work)
    if args.mode not in MODES:
        raise SystemExit("--mode 必须是 手动 / 半自动 / 全自动")
    st["mode"] = args.mode
    st["updated"] = _now()
    _save(work, st)
    print(f"[step_guard] 模式已设为 {args.mode}")
    _print_status(st)


def cmd_status(args):
    work = Path(args.work)
    _print_status(_load(work), work)


def cmd_check(args):
    work = Path(args.work)
    st = _load(work)
    cur = _current_step(st)
    if cur == 99:
        print("[step_guard] 全部步骤已完成，无需 check。")
        return 0
    out_root = _out_root(args)
    blockers: list[str] = []
    for prev in range(cur):
        if not st["steps"].get(str(prev), {}).get("done"):
            blockers.append(f"前一步 {prev}（{STEP_MAP[prev][1]}）尚未 done")
        else:
            for p in _verify_step(work, prev, st, out_root, gate_override=st["steps"][str(prev)].get("gate")):
                blockers.append(f"前一步 {prev} 的完成判定不成立：{p}")
    if cur == 0 and st["mode"] not in MODES and not blockers:
        print("[step_guard] ✅ 允许执行步骤 0：需求与模式确认（先问清 手动/半自动/全自动 并 set-mode）")
        return 0
    if blockers:
        print(f"[step_guard] ❌ 当前不允许执行步骤 {cur}（{STEP_MAP[cur][1]}）：")
        for b in blockers:
            print("  -", b)
        return 2
    print(f"[step_guard] ✅ 允许执行步骤 {cur}：{STEP_MAP[cur][1]}")
    return 0


def cmd_done(args):
    work = Path(args.work)
    st = _load(work)
    sid = args.step
    if sid not in STEP_MAP:
        raise SystemExit(f"未知步骤 {sid}")
    cur = _current_step(st)
    if sid != cur and not args.force:
        print(f"[step_guard] ❌ 被阻塞：只能完成当前步骤 {cur}（{STEP_MAP[cur][1]}），不能跳到 {sid}；确需跳过用 --force")
        return 2
    out_root = _out_root(args)
    problems = _verify_step(work, sid, st, out_root, gate_override=args.gate)
    if args.gate:
        gate_needed = STEP_MAP[sid][4]
        if gate_needed and args.gate != gate_needed:
            problems.append(f"门名应为「{gate_needed}」，收到「{args.gate}」")
    if problems:
        print(f"[step_guard] ❌ 步骤 {sid} 不能标记完成：")
        for p in problems:
            print("  -", p)
        return 2
    st["steps"][str(sid)] = {"done": True, "note": args.note or "", "gate": args.gate or "", "time": _now()}
    st["updated"] = _now()
    _save(work, st)
    print(f"[step_guard] ✅ 已完成步骤 {sid}：{STEP_MAP[sid][1]}")
    _print_status(st)
    return 0


def cmd_reopen(args):
    work = Path(args.work)
    st = _load(work)
    sid = args.step
    if str(sid) not in st["steps"]:
        raise SystemExit(f"步骤 {sid} 尚未完成，无需 reopen")
    st["steps"][str(sid)] = {"done": False, "note": args.note or "重开", "gate": "", "time": _now()}
    invalidated = []
    for later, *_ in STEPS:
        if later > sid and st["steps"].get(str(later), {}).get("done"):
            st["steps"][str(later)] = {"done": False, "note": "因重开上游步骤作废", "gate": "", "time": _now()}
            invalidated.append(later)
    st["updated"] = _now()
    _save(work, st)
    print(f"[step_guard] ↩ 已重开步骤 {sid}" + (f"，并作废后续步骤 {invalidated}" if invalidated else ""))
    _print_status(st)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="套图 skill 防漏步守卫：记录流程进度并校验确认门与产物")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="初始化进度文件（开始任务第一步，模式未定可先不带 --mode）")
    p.add_argument("--work", required=True)
    p.add_argument("--mode", default=None, help="手动 / 半自动 / 全自动（可省略，之后用 set-mode）")
    p.add_argument("--subject", default=None)
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("set-mode", help="写入/更改运行模式")
    p.add_argument("--work", required=True)
    p.add_argument("--mode", required=True)
    p.set_defaults(func=cmd_set_mode)

    p = sub.add_parser("status", help="查看当前进度与下一步")
    p.add_argument("--work", required=True)
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("check", help="校验当前是否允许继续执行下一步（非 0 即被阻塞）")
    p.add_argument("--work", required=True)
    p.add_argument("--out-root", default=None, help=f"输出根目录（默认 {DEFAULT_OUT_ROOT}）")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("done", help="把当前步骤标记完成（校验产物与确认门）")
    p.add_argument("--work", required=True)
    p.add_argument("--step", type=int, required=True)
    p.add_argument("--note", default="")
    p.add_argument("--gate", default=None, help="确认门名称：设定卡通过 / 示意图通过")
    p.add_argument("--out-root", default=None)
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_done)

    p = sub.add_parser("reopen", help="返工时重开某一步（自动作废后续步骤）")
    p.add_argument("--work", required=True)
    p.add_argument("--step", type=int, required=True)
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_reopen)

    args = ap.parse_args(argv)
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())