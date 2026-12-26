#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""漫画 skill 防漏步守卫（step_guard，v1）

用 `<漫画项目>/流程进度.json`（+ 同名 .md 供速览）记录当前步骤，
并在进入下一步前机械校验「产物文件 + 确认门」是否真的落地。

固定 13 步（0–12）：
  0 需求与模式确认（写确认记录 + set-mode）
  1 项目初始化与设定文件（00_目录索引.md、设定_世界观与角色.md、设定_创作要求与考据.md）
  2 环境检测（制作素材/模型档案/env_check.json；仅文本模式跳过）
  3 考据与设定卡（门：设定卡通过）
  4 示意图与道具模型（门：示意图通过；仅文本跳过）
  5 模型档案与 API 图（model_profile.json、graph_api.json；仅文本跳过）
  6 卷纲与阶段剧情（门：剧情通过）
  7 分镜与排版（门：分镜通过）
  8 一致性检查（阶段 + 卷级）
  9 提示词与 jobs（制作素材/prompts/jobs.json；仅文本跳过）
  10 生图、质检与返工（_work/panels/*.png；仅文本跳过）
  11 拼页加字、逐页目检与排版确认（门：排版通过；仅文本跳过）
  12 打包、版权元数据与免费预览（最终交付；仅文本跳过）

口径：
  * `--work` 传 `<桌面>/<漫画名>`（项目根）；项目改名时把进度文件一起改名移动。
  * 手动/半自动：每道门必须先用 `--gate "<门名>"` 记录用户明确同意。
  * 仅文本模式：`确认记录.md` 写明「不负责生图 / 仅文本 / 只做剧本 / 只做分镜 / 不做生图」时，
    生图相关步骤（2、4、5、9、10、11、12）自动视为通过。
  * 长篇多阶段：完成一批阶段后可 `reopen --step 6`（保留 0–5）继续下一阶段。

用法：
  py <skill>/scripts/step_guard.py init   --work "<项目根>" [--mode 手动|半自动]
  py <skill>/scripts/step_guard.py set-mode --work "<项目根>" --mode 手动|半自动
  py <skill>/scripts/step_guard.py status --work "<项目根>"
  py <skill>/scripts/step_guard.py check  --work "<项目根>"
  py <skill>/scripts/step_guard.py done   --work "<项目根>" --step N --note "…" [--gate 设定卡通过|示意图通过|剧情通过|分镜通过|排版通过]
  py <skill>/scripts/step_guard.py reopen --work "<项目根>" --step N [--note 返工]

退出码：0 正常/允许执行；2 被阻塞或校验不通过；1 参数或用法错误。
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path

IMG_EXT = {".png", ".jpg", ".jpeg", ".webp"}
MODES = ("手动", "半自动")
PENDING = "待定"
TEXT_ONLY_HINTS = ("不负责生图", "仅文本", "只做剧本", "只做分镜", "不做生图")

# (step, 名称, 产物/特殊标记, 需要用户确认门的模式, 门名)
STEPS = [
    (0, "需求与模式确认（写确认记录 + set-mode）", ["@record"], set(), None),
    (1, "项目初始化与设定文件", ["00_目录索引.md", "设定_世界观与角色.md", "设定_创作要求与考据.md"], set(), None),
    (2, "环境检测（env_check.json）", ["@env"], set(), None),
    (3, "考据与设定卡", ["制作素材/考据资料/设定卡.md", "制作素材/考据资料/anchors.json", "制作素材/考据资料/来源审查.md"], {"手动", "半自动"}, "设定卡通过"),
    (4, "示意图与道具模型", ["@schematics"], {"手动", "半自动"}, "示意图通过"),
    (5, "模型档案与 API 图", ["制作素材/模型档案/model_profile.json", "制作素材/模型档案/graph_api.json"], set(), None),
    (6, "卷纲与阶段剧情", ["@story"], {"手动", "半自动"}, "剧情通过"),
    (7, "分镜与排版", ["@flow"], {"手动", "半自动"}, "分镜通过"),
    (8, "一致性检查（阶段 + 卷级）", ["@consistency"], set(), None),
    (9, "提示词与 jobs（--dry-run）", ["制作素材/prompts/jobs.json"], set(), None),
    (10, "生图、质检与返工", ["@panels"], set(), None),
    (11, "拼页加字、逐页目检与排版确认", ["@pages"], {"手动", "半自动"}, "排版通过"),
    (12, "打包、版权元数据与免费预览", ["@pack"], set(), None),
]
STEP_MAP = {s[0]: s for s in STEPS}
TEXT_ONLY_SKIP = {2, 4, 5, 9, 10, 11, 12}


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


def _save(work: Path, st: dict) -> None:
    _state_path(work).write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
    cur = _current_step(st)
    lines = [f"# 流程进度（{st.get('subject') or work.name}）", "",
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


def _text_only(work: Path) -> bool:
    p = work / "确认记录.md"
    if not p.exists():
        return False
    try:
        txt = p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    return any(h in txt for h in TEXT_ONLY_HINTS)


def _imgs(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return [p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in IMG_EXT]


def _verify_step(work: Path, sid: int, st: dict, gate_override: str | None = None) -> list[str]:
    _, name, reqs, need_modes, gate = STEP_MAP[sid]
    problems: list[str] = []
    rec = st["steps"].get(str(sid), {})
    text_only = _text_only(work)
    if text_only and sid in TEXT_ONLY_SKIP:
        return []
    for req in reqs:
        if req == "@record":
            if not (work / "确认记录.md").exists():
                problems.append("缺少产物：确认记录.md（手动/半自动都写：模式、漫画名、页数、主题、用户原话与确认）")
            if st["mode"] not in MODES:
                problems.append("模式尚未确定：先在对话里确认 手动/半自动，再 set-mode --mode …")
        elif req == "@env":
            if not (work / "制作素材/模型档案/env_check.json").exists():
                problems.append(f"缺少产物：{work / '制作素材/模型档案/env_check.json'}")
        elif req == "@schematics":
            if not _imgs(work / "02_示意图与试拍"):
                problems.append(f"缺少产物：{work / '02_示意图与试拍'} 里没有示意图（verify_<角色>_vN.png）")
        elif req == "@story":
            outlines = [p for p in (work / "卷纲").glob("*.md")] if (work / "卷纲").is_dir() else []
            stages = [p for p in (work / "阶段").glob("*/阶段*.md")] if (work / "阶段").is_dir() else []
            if not outlines:
                problems.append(f"缺少产物：{work / '卷纲'}/*.md（每卷一份卷纲）")
            if not stages:
                problems.append(f"缺少产物：{work / '阶段'}/<卷名>/阶段*.md（每阶段一份阶段剧本）")
        elif req == "@flow":
            flows = []
            root = work / "流程"
            if root.is_dir():
                for d in root.glob("*/阶段*"):
                    if (d / "storyboard.json").exists() and (d / "分镜排版表.md").exists():
                        flows.append(d)
            if not flows:
                problems.append(f"缺少产物：{work / '流程'}/<卷名>/阶段XX_<阶段名>/storyboard.json 与 分镜排版表.md")
        elif req == "@consistency":
            bad = []
            root = work / "流程"
            if root.is_dir():
                for d in root.glob("*/阶段*"):
                    if not (d / "一致性检查.md").exists():
                        bad.append(str(d / "一致性检查.md"))
                for vol in [d for d in root.iterdir() if d.is_dir()]:
                    if not list(vol.glob("*_一致性检查.md")):
                        bad.append(str(vol / "<卷名>_一致性检查.md"))
            else:
                bad.append(str(root))
            if bad:
                problems.append("缺少一致性检查：" + "；".join(bad))
        elif req == "@panels":
            if not _imgs(work / "_work/panels"):
                problems.append(f"缺少产物：{work / '_work/panels'} 里没有格图（拼页用未加字纯图）")
        elif req == "@pages":
            pages = _imgs(work / "03_成品图片/成品页")
            if len(pages) < 2:
                problems.append(f"缺少产物：{work / '03_成品图片/成品页'} 至少应有 00_cover 与正文页（当前 {len(pages)} 张）")
        elif req == "@pack":
            pack = work / "04_成品打包"
            need = [
                pack / f"{work.name}_在线预览.pdf",
                pack / f"{work.name}.zip",
            ]
            for n in need:
                if not n.exists():
                    problems.append(f"缺少产物：{n}")
            if not list(pack.glob("纯图_版权元数据/*")):
                problems.append(f"缺少产物：{pack / '纯图_版权元数据'} 里没有带版权元数据的纯图")
            if not _imgs(pack / "免费预览"):
                problems.append(f"缺少产物：{pack / '免费预览'} 里没有免费预览图片")
            plan = list(work.glob("免费预览方案.md")) + list(work.glob("流程/*/免费预览方案.md"))
            if not plan:
                problems.append(f"缺少产物：免费预览方案.md（项目根目录或 流程/<卷名>/）")
        elif "*" in req:
            if not list(work.glob(req)):
                problems.append(f"缺少产物：{work / req}")
        elif not (work / req).exists():
            problems.append(f"缺少产物：{work / req}")
    if gate and st["mode"] in need_modes and not (rec.get("gate") or gate_override):
        problems.append(f"步骤 {sid}（{name}）在 {st['mode']} 模式下必须通过确认门「{gate}」——先在对话里问用户并拿到明确同意，再用 --gate \"{gate}\" 记录")
    return problems


def _print_status(st: dict):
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
        raise SystemExit("--mode 必须是 手动 / 半自动（未知可省略，待确认后用 set-mode 写入）")
    st = {"subject": args.subject or work.name, "mode": mode,
          "created": _now(), "updated": _now(), "steps": {}}
    _save(work, st)
    print(f"[step_guard] 已初始化 {_state_path(work)}（模式={mode}）")
    _print_status(st)


def cmd_set_mode(args):
    work = Path(args.work)
    st = _load(work)
    if args.mode not in MODES:
        raise SystemExit("--mode 必须是 手动 / 半自动")
    st["mode"] = args.mode
    st["updated"] = _now()
    _save(work, st)
    print(f"[step_guard] 模式已设为 {args.mode}")
    _print_status(st)


def cmd_status(args):
    work = Path(args.work)
    _print_status(_load(work))


def cmd_check(args):
    work = Path(args.work)
    st = _load(work)
    cur = _current_step(st)
    if cur == 99:
        print("[step_guard] 全部步骤已完成，无需 check。")
        return 0
    blockers: list[str] = []
    for prev in range(cur):
        if not st["steps"].get(str(prev), {}).get("done"):
            blockers.append(f"前一步 {prev}（{STEP_MAP[prev][1]}）尚未 done")
        else:
            for p in _verify_step(work, prev, st, gate_override=st["steps"][str(prev)].get("gate")):
                blockers.append(f"前一步 {prev} 的完成判定不成立：{p}")
    if cur == 0 and st["mode"] not in MODES and not blockers:
        print("[step_guard] ✅ 允许执行步骤 0：需求与模式确认（先问清 手动/半自动 并 set-mode）")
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
    problems = _verify_step(work, sid, st, gate_override=args.gate)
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


def main(argv=None):
    ap = argparse.ArgumentParser(description="漫画 skill 防漏步守卫：记录流程进度并校验确认门与产物")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="初始化进度文件（开始任务第一步，模式未定可先不带 --mode）")
    p.add_argument("--work", required=True, help="<桌面>/<漫画名>（项目根）")
    p.add_argument("--mode", default=None, help="手动 / 半自动（可省略，之后用 set-mode）")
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
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("done", help="把当前步骤标记完成（校验产物与确认门）")
    p.add_argument("--work", required=True)
    p.add_argument("--step", type=int, required=True)
    p.add_argument("--note", default="")
    p.add_argument("--gate", default=None, help="确认门名称：设定卡通过 / 示意图通过 / 剧情通过 / 分镜通过 / 排版通过")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_done)

    p = sub.add_parser("reopen", help="返工/开下一阶段时重开某一步（自动作废后续步骤）")
    p.add_argument("--work", required=True)
    p.add_argument("--step", type=int, required=True)
    p.add_argument("--note", default="")
    p.set_defaults(func=cmd_reopen)

    args = ap.parse_args(argv)
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())