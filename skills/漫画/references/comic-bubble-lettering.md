# 漫画中文气泡嵌字（内联参考）

> 本文件是「漫画」skill 内联的中文气泡/嵌字规范；脚本为同目录 `scripts/render_bubbles.py`。

把“字”从生图阶段彻底剥离：生图只出无字画面，气泡与中文台词全部由本技能在后期叠上去。
引擎来自 PyPI 包 `speech-bubble-mcp` 0.2.0 的 `bubbles.py` / `lettering.py`（CPU、本地、无网络），本技能只是把它包装成中文漫画排版用的命令行脚本。

## 前提

- 解释器：`D:\Apps\Python312\python.exe`（Python 3.12），已安装 `speech-bubble-mcp`（`python -m pip install speech-bubble-mcp`，会带 Pillow/numpy/mcp）。
- 中文字体：自动用 Windows 的 `C:\Windows\Fonts\msyhbd.ttc`（微软雅黑粗体）；找不到时用 `--font C:\Windows\Fonts\msyh.ttc` 或别的中文粗体覆盖。
- 脚本：本 skill 目录下 `scripts\render_bubbles.py`。

## 运行

```powershell
& "D:\Apps\Python312\python.exe" "<本技能目录>\scripts\render_bubbles.py" `
  --base  "C:\...\成品页_base.png" `
  --spec  "C:\...\bubbles_page04.json" `
  --out   "C:\...\成品页\04.png" `
  --lang zh --reading rtl --dry-run
```

参数：
- `--base`：底图（单个分格图，或已拼好但未加字的成品页）。
- `--spec`：气泡 JSON 数组（也可为 `{"bubbles":[...]}`）；**空数组＝不加气泡**（有的页确实不需要气泡，直接跳过本步或用 `[]`）。
- `--out`：输出 PNG；`--dry-run` 时只打印检查报告不写图。
- `--lang zh`（默认）；`--reading rtl`（日漫右→左，默认 rtl）；`--font-scale`（默认 0.045，占画面短边比例）；`--max-width`（默认 0.5，占画面宽比例）；`--style`（JSON 样式文件）；`--font`（字体覆盖）。
- `--no-tail`：**所有气泡都不画尾巴**（覆盖 spec 里的 `tail`）；也可以只在单个气泡里不写 `tail`。
- `--theme paper|ink|dark`：配色主题，默认 `paper`。不要用纯白 `#FFFFFF` 配纯黑描边——太跳。浅色画面用 `paper`（米白 `246,243,236` 配纸底 `#f7f4ee`）或 `ink`（冷白偏蓝）；夜景/暗场景用 `dark`（深蓝灰底浅字）。也可 `--fill 246,243,236 --stroke 46,54,70 --text-color 22,26,34` 单独指定。

## 气泡 spec 字段

| 字段 | 说明 |
|---|---|
| `id` | 气泡编号，便于对照 storyboard |
| `kind` | `speech`（对白椭圆+尾巴）/ `thought`（云朵+点）/ `caption`（旁白框）/ `shout`（爆炸框）/ `whisper`（低语虚线） |
| `text` | 台词。可用 `\n` 手动断行（引擎自动按中文禁则换行，手动 `\n` 优先） |
| `at` | 气泡中心，`[x, y]` 为 0–1 的画面比例；也可用命名位置 `top-left/top/top-right/left/center/right/bottom-left/bottom/bottom-right`；省略则按画面空白自动避让 |
| `tail` | 尾巴指向“说话人的嘴/头”，`[x, y]` 0–1 比例，或 `far-left/left/center/right/far-right`；**省略＝无尾巴**（气泡不一定要有尾巴，独白/特写/画外音/人不在画面里时不加更自然） |

其他：`seed`（爆炸/云朵边缘随机种子，可复现）。

## 用法原则（2026-12-25 用户反馈加入）

- **气泡可以不用**：有的页/有的格不需要气泡，直接不给 spec 或空数组 `[]`，不要硬加。
- **尾巴可以不要**：画外音、独白、说话人不在画面内、或气泡贴近主体时省略 `tail`，整页都不要尾巴用 `--no-tail`。
- **颜色别突兀**：默认用 `paper` 米白，别用刺眼纯白+纯黑粗边；暗色场景改 `--theme dark`，冷色场景可 `--theme ink`，或按底图主色自己给 `--fill/--stroke/--text-color`。描边别超过 `stroke_scale` 默认（0.09 字高）。

## 样式（全程统一，不要逐泡改字号）

`--style style.json` 可写：

```json
{"font_scale": 0.045, "max_width": 0.5, "line_spacing": 1.18, "pad_scale": 0.62,
 "stroke_scale": 0.09, "fill": [255,255,255], "stroke": [18,18,20], "text": [18,18,20],
 "thought_style": "cloud", "fonts": {"zh": "C:\\Windows\\Fonts\\msyhbd.ttc"}}
```

- **全篇一个 `font_scale`**（默认 0.045：1800 宽页面短边 1800 → 81px 字，明显大于旧 compose_pages 的 36–40px；若嫌大改 0.038–0.042）。
- 永远不让单个气泡缩字号去挤空间——放不下就靠 `at` 换位置或手动 `\n` 断行。
- `reading: "rtl"` 才会按日漫从右到左；横排/竖排由语言和 `vertical_ja` 控制。

## 执行流程

1. 先拿到无字底图（拼好的成品页或单格 panels）。
2. 从 `storyboard.json` 的 `bubbles` 取每页台词，按画面位置填 `at`（气泡中心现算自 `at` 坐标 + 自动尺寸）与 `tail`（指向说话人嘴/头位置）；两者都写 0–1 的**画面比例**。
3. 先跑 `--dry-run`，看每泡的 `box_px`（框范围）、`lines`（断行）、`off_frame`（是否出界），确认不遮脸、不遮关键动作、不出框、互相不重叠。
4. 去 `--dry-run` 再跑一次出成品图。
5. 整页逐页目检：气泡遮脸/压关键动作→改 `at` 或 `tail`；断行难看→在 `text` 加 `\n`；字太小→调全局 `font_scale`（不要调单个）。

## 与现有项目的关系

- 漫画排版阶段先用 `compose_pages.py`（或进阶版式脚本）拼版**不加字**，再用 `scripts/render_bubbles.py` 叠气泡与中文。
- 本脚本可替代 `compose_pages.py` 里 `draw_bubble()` 的固定左上角小气泡逻辑；不要再用它出文字。
- 生图提示词继续带 `no text, no speech bubble`，画面里不生成任何字。