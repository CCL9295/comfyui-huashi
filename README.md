# comfyui-huashi · 画师向 ComfyUI Agent Skills

一套给 **AI Agent**（能读 `SKILL.md`、会跑 Python 脚本的桌面 Agent，如豆包办公模式 / Claude Code 等）用的 **ComfyUI 画师技能包**。
里面只有两个 skill，**彼此完全独立、各自自包含**（不共享任何文件、不跨 skill 引用，可以只装其中一个）：

| skill 目录 | 用途 | 默认产物 |
|---|---|---|
| `skills/套图/` | 单张 / 少量套图（NSFW 或 SFW 都行） | 按会话打包的成品文件夹 + 去水印 ZIP（带作者版权元数据） |
| `skills/漫画/` | 短篇 / 长篇漫画生产（设定 → 卷纲 → 阶段剧本 → 分镜排版 → 生图 → 拼页嵌字 → 打包） | 项目文件夹 + 带版权元数据的成品 PDF + 只含 PDF 的 ZIP + 纯图 + 图片免费预览 |

每个 skill 里都内联了：提示词工程（先判断模型家族再写词）、角色考据与自检规则、ComfyUI HTTP API 脚本、LoRA 编目脚本、防漏步状态机、版权元数据处理、打包脚本。

> [!WARNING]
> 本仓库面向 **18+ 成人向虚构角色**创作。仅限明确成年的虚构角色；禁止真实人物色情、未成年人或违法内容。请遵守所在地法律、模型许可与发布平台规则，自行承担使用责任。
>
> 仓库里**不附带**任何模型权重、LoRA 文件或成品图片，只包含说明文档与脚本；模型 / LoRA 由使用者自行准备（skill 里也写了“缺失时先列 2–4 个候选 + 交互卡片让你选、选中才下载；全自动才直接下并留档”的规则）。

---

## 作者声明：这套 skill 是按「光辉（Illustrious）」系模型调的

这一点请先看，直接决定你拿到手能不能用：

- 作者本机的主力底模是 **光辉（Illustrious / SDXL）系**，比如 `OneObsession v24` 这类；skill 里的**提示词配方、官方参数（steps / CFG / sampler / 分辨率）、防泄漏词、画风固定句、LoRA 槽位与权重建议、显存与步数经验**，都是按光辉系 + **作者自己的 LoRA 与画风**在作者本机反复实测调出来的。
- 所以这些优化**不保证适配其他模型**（Flux、MOSS-Image、Anima、NoobAI、Qwen-Image、SD1.5 等），也**不保证适配别人**的显卡、LoRA 组合与画风偏好。直接照搬换模型，很可能出现画风跑偏、官设还原变差、显存爆、速度极慢等问题。
- 仓库里凡是出现具体模型名、参数、LoRA 名、画风句的地方（`references/prompt-optimization.md`、`references/prompt-engineer/model-cards-open-local.md`、`references/nsfw-lora-and-params.md`、`references/image-generation.md`、`references/enhanced-nodes.md`、`references/comfyui-connect.md` 等）都是**作者本机配置的记录**，不是通用推荐。它们是“示例 + 填写范本”，请按自己机器改写。
- 换模型 / 换画风的正确做法：先看 `references/prompt-engineer/model-router.md` 确定你的模型属于哪个家族，再去改对应的 `model-cards-*.md` 与 `prompt-optimization.md` 里该模型的参数段；**不要照搬光辉系的长提示词和参数去跑别家模型**。
- 内置的 `prompt-engineer/`（先路由后写词）内联自公开的模型感知提示词工程方法并做了精简改写；漫画的 `story-craft.md` / `research-and-verification.md` 等是把通用创作规则内化后的版本，不依赖外部 skill。

---

## 这套东西是什么、能做什么

- **两个互不共享、各自完全自包含的 ComfyUI Agent Skill**：`skills/套图/`（单张 / 少量成人向套图，SFW 单图也走同一流程）和 `skills/漫画/`（一句话创意 → 分页分镜 → 拼页加字 → 打包的完整漫画生产线）。各自带自己的 `SKILL.md`、`references/`、`scripts/`，互不引用、不依赖第三方 skill。
- **一句话说清功能**：你说一句“给 XX 画一张 XX 姿势”，Agent 会按固定步骤把 考据 → 设定卡 → 角色示意图 → 选模型/LoRA/参数 → 生图 → 自检返工 → 版权元数据归档 走完；漫画则是 需求 → 设定卡 → 示意图与道具模型 → 卷纲/阶段剧本 → 分镜与排版 → 一致性检查 → 生成质检 → 拼页嵌字 → 打包与免费预览。
- **防漏步是硬机制**：`scripts/step_guard.py` 把步骤、产物、确认门写成状态机，`status` / `check` / `done` 不通过就带不动；两个 SKILL.md 顶部有执行纪律 + 固定汇报格式。
- **全程交互卡片**：所有要你点头的地方（模式确认、设定卡门、示意图门、单张/整批验收、漫画五门、路线选择、截断页、进下一阶段）都是「展示内容 + 同一轮 `interaction_ask` 小卡片」一条消息发完，你点通过类选项即视为明确通过，Agent 同轮继续下一步，不用你打字说“继续”；想改就点「要改…」再补一句。

### 相对最初版本新增 / 改动的功能

| 新增 / 改动 | 效果 | 在哪 |
|---|---|---|
| 拆成 `套图` / `漫画` 两个独立 skill | 各自自包含，不再共用文件 | `skills/套图/`、`skills/漫画/` |
| 补步红线 + 进度文件 + `step_guard.py` | 不再“忘记步骤”；`done` 只在产物真存在、门真过时才打勾 | 各 `scripts/step_guard.py`、`流程进度.md` |
| 套图 `done --step 6` 强校验手动确认记录 | 手动模式没在 `确认记录.md` 记过「按此生成」就拒绝打勾，防止跳过生图前确认 | `套图/scripts/step_guard.py` |
| 所有人工确认门改交互卡片（含选项与“点通过即同轮继续”） | 少一次你打字发消息；选项原话记进 `确认记录.md` | 两 `SKILL.md`、`README.md` |
| 套图手动每次生图前：自然语言画面描述 + **紧跟一行参数** + 卡片 | 先看到“会画出什么样”和本次真实参数（模型/LoRA×权重/步数·CFG·采样器·调度器/尺寸/seed/增强），点 `按此生成` 才跑 | `套图/SKILL.md` 步骤 6、硬规则 5.1 |
| LoRA / 模型 / 节点缺失：手动/半自动先列 2–4 个候选 + 卡片让你选，选中才下；全自动才直接下 | 不会一次把候选全下、不私自下载；来源与许可仍全部留档 | 套图底线第 3 条 + 硬规则 5.3、漫画步骤 9–10、各 references |
| 清掉对外部技能的依赖（原稿里曾提到过的第三方剧本/拼页技能） | 装在干净环境也能跑，不诱导调用已不存在的技能 | 漫画 `SKILL.md`、`story-craft.md`、`manga-production.md`、`layout-design.md` |
| 套图废片增加版权元数据副本 `废片_<类别>_版权元数据/<成品名>/` | 废片也有一份清原元数据 + 写作者版权的镜像（只含图片，Title=`<成品名> 废片 第k版`），随打包自动生成/同步，守卫校验张数一致 | 套图 `scripts/package_gallery.py`、`scripts/step_guard.py`、`SKILL.md`、README |
| 模式口径：套图保留 手动/半自动/全自动 三模式；漫画只保留 手动/半自动（无全自动） | 套图说“去睡觉了/别问我了”可全自动直通；漫画每一步都过人审 | 各 `SKILL.md` 运行模式表 |

---

## 仓库结构

```
comfyui-huashi/
├─ README.md
├─ LICENSE                     MIT + NO CLAUDE（MITNC-1.0）
└─ skills/
   ├─ 套图/                     ← 单张/套图 skill（含全自动模式）
   │  ├─ SKILL.md               总流程与硬规则（Agent 首先读它）
   │  ├─ references/
   │  │  ├─ image-generation.md           通用生图入口：环境检测、模型档案/API 图、写词、增强节点、返工顺序
   │  │  ├─ prompt-optimization.md        写 prompt 前必读：模型路由、OneObsession v16/v24 参数、防泄漏词
   │  │  ├─ nsfw-lora-and-params.md       LoRA 自动选择、NSFW 提示词配方、调参决策表
   │  │  ├─ character-research-and-qa.md  角色考据、设定卡、示意图、逐项质检
   │  │  ├─ autopilot-self-check.md       全自动（免审直通）三硬门与自检清单
   │  │  ├─ comfyui-connect.md            API 图配方、模型档案字段
   │  │  ├─ enhanced-nodes.md             增强节点接线（ControlNet/IPAdapter/FaceDetailer/放大等）
   │  │  └─ prompt-engineer/              8 篇：guide / model-router / prompt-formats / 模型卡×2 / 安全 / 评估 / 示例
   │  └─ scripts/
   │     ├─ step_guard.py       防漏步守卫（init / set-mode / status / check / done / reopen）
   │     ├─ comfy_run.py        health / models / node / workflow / run
   │     ├─ lora_catalog.py     扫描本机 LoRA 元数据做编目
   │     ├─ package_gallery.py  --prepare 预建交付目录；打包 + 版权元数据副本 + ZIP
   │     ├─ copyright_meta.py   清原元数据 → 写版权元数据 → 回读校验
   │     └─ pose_gallery.py     姿势参考库检索/下载兜底
   └─ 漫画/                     ← 漫画 skill（手动 / 半自动，没有全自动）
      ├─ SKILL.md               13 步总流程、确认门、硬规则
      ├─ references/
      │  ├─ image-generation.md           生图通用入口
      │  ├─ prompt-optimization.md        模型路由与参数
      │  ├─ comfyui-connect.md / enhanced-nodes.md
      │  ├─ research-and-verification.md  考据顺序、三问审查、设定卡/anchors、示意图核实
      │  ├─ story-craft.md                页节奏、翻页钩子、镜头→页/格映射、一致性清单
      │  ├─ manga-production.md           10 页节奏、分镜 JSON、提示词配方、质检、打包
      │  ├─ layout-design.md              进阶版式（斜切/出血/破格/宽银幕条/条漫/封面）
      │  ├─ comic-free-preview.md         免费预览截断规则
      │  ├─ comic-bubble-lettering.md     中文气泡/嵌字规范
      │  ├─ comic-worldbuilding-setup.md + timeline-and-question-bank.md  世界观与剧情前期设定
      │  └─ prompt-engineer/              同套 8 篇（各自独立的一份）
      └─ scripts/
         ├─ step_guard.py       13 步防漏步守卫（含五道确认门、仅文本跳过生图、多阶段 reopen）
         ├─ comfy_run.py / pose_gallery.py
         ├─ package_delivery.py prepare 预建项目骨架；pack 清原元数据+写版权元数据+PDF+ZIP
         ├─ copyright_meta.py   图片版权元数据写入与校验
         ├─ free_preview.py     limits / sheet / apply（免费预览截断与写入）
         └─ render_bubbles.py   中文气泡/嵌字（微软雅黑粗体，主题色 paper/ink/dark）
```

> 说明：漫画的**拼页脚本 `compose_pages.py` 不随 skill 分发**——它由 Agent 在每个漫画项目的 `制作素材/scripts/compose_pages.py` 里按 `references/layout-design.md` 的规范现场生成/维护（支持 10 种 layout 与 `box`/`poly` 坐标）。skill 自带的是拼完之后的嵌字脚本 `render_bubbles.py`。

---

## 安装

1. 把 `skills/套图`、`skills/漫画` 两个文件夹复制到你的 Agent 的 skill 目录（例如 Agent 工作区的 `.user_skills/` 或 `skills/`；作者的 Agent 用的是 `<agent_workspace>/.user_skills/套图`、`.../.user_skills/漫画`）。可以只装一个。
2. 环境依赖（Python 3.10+）：
   ```powershell
   pip install pillow pyyaml
   ```
3. 需要有一个能连上的 **ComfyUI**：默认地址 `http://127.0.0.1:8188`，可用 `--url` 或环境变量 `COMFYUI_URL` 指定；没开的话 skill 会尝试启动，找不到会问你。
4. 重开一个会话（或重载 skill），让 Agent 识别到 `套图` / `漫画`。
5. 第一次用先确认 ComfyUI 通不通：
   ```powershell
   py "<skill>/scripts/comfy_run.py" health
   py "<skill>/scripts/comfy_run.py" models
   ```

---

## 开工前需要你自己改的部分（必改清单）

| # | 改什么 | 在哪（两个 skill 各有一份，互不共享） | 怎么改 |
|---|---|---|---|
| 1 | **版权作者信息**（必改） | 环境变量最省事：`COPYRIGHT_AUTHOR`、`COPYRIGHT_PIXIV`、`COPYRIGHT_AUTHOR_ASCII`；或直接改文件：`<skill>/scripts/copyright_meta.py`（套图另有一份常量在 `<skill>/scripts/package_gallery.py`） | 默认是 `YourName`（`COPYRIGHT_AUTHOR_ASCII` 不设时默认 = `<COPYRIGHT_AUTHOR> (Pixiv)`）。不设的话写进图片的 Author / Pixiv / Copyright 就是 `YourName`。两个 skill 都各自改一遍（或统一设环境变量）。 |
| 2 | **输出根目录** | 套图：`套图/scripts/step_guard.py` 的 `DEFAULT_OUT_ROOT`（默认 `~\Desktop\ComfyUI出图`）；漫画：默认 `<桌面>/<漫画名>/` | 改常量，或每次命令带 `--out-root` / `--out`。 |
| 3 | **ComfyUI 地址** | 两个 skill 的 `scripts/comfy_run.py` 的 `DEFAULT_URL = "http://127.0.0.1:8188"` | 建议直接用环境变量 `COMFYUI_URL`，不改代码。 |
| 4 | **模型 / LoRA / 参数** | `references/prompt-optimization.md`、`references/nsfw-lora-and-params.md`、`references/prompt-engineer/model-cards-open-local.md` 等 | 写的是作者本机光辉系模型（OneObsession v16/v24 等）的官方参数、LoRA 槽位、触发词示例。换成你自己的底模、LoRA 名与参数。 |
| 5 | **画风固定句 / 写词模板** | 各 `references/` 里的 prompt 配方段、`prompt-engineer/prompt-packs-examples.md` | 作者自己的画风串，替换成你的。 |
| 6 | **增强节点类名** | `references/enhanced-nodes.md`、`references/comfyui-connect.md` | 按你 ComfyUI 实际装的节点核对：`py comfy_run.py node <Class>`。没装就别用。 |
| 7 | **中文字体** | 漫画 `scripts/render_bubbles.py`（默认找 Windows 的微软雅黑粗体 `msyhbd.ttc`） | macOS / Linux 用 `--font <路径>` 或 Style JSON 的 `fonts` 指到你系统里的中文字体。 |
| 8 | **步骤表 / 确认门** | 两个 skill 的 `scripts/step_guard.py` 里的 `STEPS` / `MODES`（以及对应 `SKILL.md`） | 想增删步骤、改哪些模式需要过门时改这里；改完 SKILL.md 的执行纪律同步写。 |
| 9 | **资源下载口径** | 套图：`SKILL.md` 底线第 3 条 + 硬规则 5.3；漫画：`SKILL.md` 步骤 9–10；以及各 `references/` 里“缺失 LoRA / 模型 / 节点”段 | 默认：手动/半自动**先列 2–4 个候选 + 同轮 `interaction_ask` 卡片让你选，选中哪个才下哪个**（不批量全下）；全自动可直接下最合适 1 个并写 `全自动决策记录.md`。想让全自动也先问，把“全自动可直接下”那句删掉即可。 |

---

## 可以自己增加 / 调整的部分

这些是**作者已经加进去的优化**，保留就能用；也可以按自己习惯继续改：

- **防漏步守卫**（`scripts/step_guard.py`）：把“固定第几步、做完要有哪些产物文件、哪些模式必须过哪个确认门”写成状态机，Agent 每进新步骤前跑 `status` + `check`，产物不在或门没过就带不动。你可以往 `STEPS` 里加自己的步骤/产物/门。
- **执行纪律 + 固定汇报格式**（SKILL.md 顶部）：要求 Agent 每轮回复开头写 `流程进度：步骤 N/8（或 N/13）· <步骤名>`，结尾写 `下一步：<步骤名>`；上下文被压缩/换会话后先重读 `流程进度.md`。删掉这节，防漏步效果会明显下降。
- **确认门**：套图两道（设定卡、示意图）+ 手动/半自动的最终成品审核；漫画五道（设定卡、示意图、剧情、分镜、排版）。改 `STEPS` 里的门名就能加门。
- **生成后先自审再给用户看**：套图有 OOC/要求核对清单；漫画有逐格质检、缺陷返工顺序、“先查提示词冲突再归因 LoRA”的排查顺序。可以在 `references/character-research-and-qa.md` / `references/manga-production.md` 加你自己的检查项。
- **缺失资源先列候选让你选、再下载（手动/半自动），全自动才直接下**：缺 LoRA / 底模 / 节点时，先搜索并列出 2–4 个候选（名称｜来源站｜基座｜文件大小｜触发词｜许可｜兼容性），同轮用 `interaction_ask` 卡片（`下这个：<候选名>` ×2–3 / `都不下，用现有方案`）让你选，点中哪个才下哪个，**不会一次把候选全下**；只有套图全自动模式可直接下最合适的 1 个并写 `全自动决策记录.md`。所有下载都只走官方/公开可信来源，记录来源 URL / 作者 / 版本 / 触发词 / 校验值到 `lora_plan.json`、`model_profile.json`、`环境依赖记录.md`。想改口径看「开工前必改清单」第 9 条。
- **内联 prompt-engineer**：先判断模型家族 → 读对应模型卡 → 再写词。**加自己的模型卡**就往 `references/prompt-engineer/model-cards-open-local.md`（或新建 `model-cards-我的.md`）追加条目，并在 `model-router.md` 加路由。
- **结构化分镜**（漫画）：`storyboard.json` 用 `regions[].box`（1800×2600 画布坐标）/ `poly` + `bubbles` 描述每页；`compose_pages.py` 按 `box`/`layout` 拼图，`render_bubbles.py` 按 `bubbles` 叠字。
- **版权元数据两步法**：先解码像素重编码彻底清空原元数据（ComfyUI prompt/workflow、EXIF、XMP、PNG 文本块、缩略图、ICC……），再写入作者字段（成品 Title=`<名字> 第N版`、套图废片副本 Title=`<成品名> 废片 第k版`、Author、Pixiv、License=授权：暂无、Description=AI生成、Copyright、UsageTerms、Software=ComfyUI (AI-generated)），写完逐张回读校验、不一致就报错。PNG=iTXt+XMP+EXIF；JPEG/WebP=XMP+EXIF；TIFF=EXIF；BMP 只清空。改署名字段去改 `copyright_meta.py` 的 `USAGE_TEXT` 等常量。
- **版本号 `第N版` 自动推导**：套图看 `_work/<会话主体>/versions.json`（缺省 = 1 + 该成品废片数）；漫画看项目根 `版本记录.json`（缺省 = 1 + `05_废片/<页名>/` 数量）。想改成手填就传 `--versions`。
- **免费预览（漫画）**：上限 = `min(half(总页数), 分档上限)`，分档：≤100 页 30、>100 页 40、>200 页 90、>300 页 140；为了一个更自然的断点最多可超 3 页（要写理由）。想改去 `free_preview.py` 的 `SOFT_OVERRUN_MAX` 与分档常量。
- **完全自包含，不依赖外部技能**：剧情/分镜/审稿规则内化在 `漫画/references/story-craft.md`，拼页与中文嵌字用 `漫画/scripts/compose_pages.py` + `render_bubbles.py`；两个 skill 互不共享文件、不调用第三方技能。
- **全自动模式**：只有 **套图** 有（`references/autopilot-self-check.md`）；漫画刻意只保留手动/半自动。想给漫画加全自动，需要自己仿照套图补 `autopilot-self-check.md` 并改 `漫画/scripts/step_guard.py` 的 `MODES` 与 `STEPS`。

---

# 一、套图 skill（`skills/套图/`）

## 它是干什么的

用户一句话（“画 xxx 的涩图 / 换个姿势再来一张 / 穿这套衣服”），Agent 从零走完：**问清需求与模式 → 检测环境 → 考据并写设定卡 → 预建交付目录 → 角色示意图 → 选底模/LoRA/参数并写 jobs → 生成+自审+返工+落位 → 打包导出**。SFW 单图也走同一套流程。

交付：`<输出根目录>/<会话主体>NSFW-<模型短名>-<YY.MM.DD>/`（SFW 同理另建一个独立外层夹）
`成品图_NSFW/`（原文件，保留原元数据）、`成品图_NSFW_版权元数据/`（清空原元数据+写版权）、`成品图_NSFW_去水印.zip`（只含版权副本）、`废片/<成品名>/`（原元数据的返工废片）、`废片_NSFW_版权元数据/<成品名>/`（废片的清原元数据+写版权副本，Title=`<成品名> 废片 第k版`）、`示意图/`（仅主包，示意图+测试风格所有稿）。

工作目录 `_work/<会话主体>/`：`流程进度.json` + `流程进度.md`、`确认记录.md`、`考据/`（设定卡/anchors/来源）、`schematics/`、`test_style/`、`discards/`、`versions.json`、`prompts/`、`qa/qa_report.json`、`logs/`、`model_profile.json`、`lora_plan.json`、`jobs.json`、`rework.md`（全自动另有 `全自动决策记录.md`、`全自动自检报告.md`）。

## 触发方式

对 Agent 说人话即可：“用套图 skill 画…… / 出几张 NSFW 图…… / 换姿势或衣服再来一张……”。只问流程或概念时 Agent 只回答、不启动项目。

## 固定 8 步（编号 = `step_guard.py` 的步骤号）

| 步 | 做什么 | 关键产物 | 卡点（手动/半自动） |
|---|---|---|---|
| 0 | 需求与模式确认：角色与出处、张数、姿势/表情/服饰/SM/场景/比例、运行模式、模型偏好（最多 4 题一次问） | `确认记录.md`，`set-mode` | 模式没定不能开跑 |
| 1 | 环境检测：`comfy_run.py health` / `models` + `lora_catalog.py` 扫 LoRA 编目 | `lora_catalog.json`、`logs/env_check.json` | 缺资源：手动/半自动先列候选 + 卡片让你选，选中才下；全自动直接下并记录 |
| 2 | 考据与设定卡：每角色 ≥2 独立来源；**必须找实机建模/可信解包建模核对胸围腰胯头身比**，不能只看立绘 | `考据/设定卡.md`、`anchors.json`、`来源.md` | **门：设定卡通过**（全自动内部核对写 `设定卡核对.md`） |
| 3 | 预建交付目录：`package_gallery.py --prepare`（生成示意图前就要建） | 两套独立外层包 + 分层 | — |
| 4 | 角色示意图：逐角色串行 1–2 版人设自检（v1 对得上就锁定，完全对不上才 v2；首角色 v2 仍不对必须停下） | `schematics/`、主包 `示意图/` | **门：示意图通过**（出完统一展示一次） |
| 5 | 选模型、LoRA 与参数：写 `model_profile.json`、`lora_plan.json`、`jobs.json` 并 `--dry-run` 看合并后的 API 图与 prompt | 三份 json | — |
| 6 | **生成 → 自审 → 返工 → 落位**（循环）：生成即编号直存 `成品图_*`；每张按 OOC/要求/手/肢体/道具/画质自检；不过就移进 `discards/` 并重跑；每增删改一张立刻同步版权副本与 ZIP | `成品图_*`、`qa/rework.md`、`qa/qa_report.json` | 手动：每次生图前自然语言描绘画面 + 参数行 + 交互卡片确认，单张逐张确认 / 多张连续生成后整批一次性验收；半自动：自检返工后统一提交成品审核；全自动：自检通过直接打包 |
| 7 | 最终打包总校验：`package_gallery.py --force`，核对 `warnings` 为空、成品与版权副本一一对应、版数正确、废片无空壳、`废片_<类别>_版权元数据/<成品名>/` 张数与废片一致且逐张回读校验通过 | ZIP + 交付 | 按模式过最终审核 |

硬规则速查：
- 没确认模式 / 没预建交付目录 / 没写 jobs 没 dry-run / 生成后没写 `qa_report.json` 没自审 → 都算跳步，必须退回。
- **手动每次生图前（含返工）**：先用**自然语言**描绘这条 prompt 实际会画出来的画面（看到的样子，不是 tag 列表），**描述结束紧跟着一行参数**：`参数：底模｜LoRA 名×权重｜步数·CFG·采样器·调度器｜宽×高｜seed（没定写随机）｜降噪/Hires/FaceDetailer 等增强`（多张每张各跟自己的参数行，值要与 `jobs.json` 一致），发完**不停下等回复**，同一轮用交互式小卡片（`interaction_ask` 单选：`按此生成` / `改一下再生成` / `先不生`）问要不要生图；拿到「按此生成」才跑，选项记进 `确认记录.md`。多张：每张各写画面描述 + 参数行，整批用一张卡片确认后连续生成。
- **LoRA / 模型缺失不许私自下载**：手动/半自动缺 LoRA、base 模型、节点/增强资产时，先列 2–4 个候选 + 同轮卡片让你选，点中哪个才下哪个；全自动才可直接下（记 `全自动决策记录.md`）。
- **所有人工确认门也走卡片**（不再纯文字问完就停下等用户再发一条消息）：设定卡门（`设定卡通过` / `要改设定卡` / `先停一下`）、示意图门（`示意图通过` / `要改示意图` / `先停一下`）、手动单张验收（`通过，下一张` / `要改` / `先停一下`）、整批验收（`整批通过` / `要改` / `先停一下`）、半自动成品审核与步骤 7 最终审核（`成品通过，打包交付` / `要改` / `先停一下`）、首角色 v2 失败时给路线选项。**展示内容 + 同轮卡片一条消息发完**，点通过类选项即视为明确通过：同轮写 `确认记录.md`、打 `--gate` 并直接继续下一步（设定卡通过→直接生成示意图；单张通过→直接描绘下一张画面 + 出新卡片；成品通过→直接打包交付）。
- 半自动与全自动：新角色/新题材/新服饰/新 SM 道具，或单批 ≥3 张时，先用同一 `jobs.json` 跑 1 张代表图自审通过再批量。
- 示意图与测试风格的所有稿只进主包 `示意图/`，不进 `废片/`、不做版权副本、不做 ZIP。废片除原样放 `废片/<成品名>/` 外，另有 `废片_<类别>_版权元数据/<成品名>/` 镜像（只含图片，清原元数据+写作者版权元数据，Title=`<成品名> 废片 第k版`，不进 ZIP）。
- ComfyUI 原始输出不许散落在 `ComfyUI出图` 根目录表层，每个 job 的 `prefix` 要带 `<包名>/原始输出/<job>`。

## 三种运行模式的区别

| | 手动 | **半自动（默认）** | 全自动（免审直通） |
|---|---|---|---|
| 怎么进入 | 用户选“手动” | 用户没说模式时的默认 | 用户明确选“全自动”，或说出触发词：“不想再看 / 去睡觉了 / 先睡了 / 接下来你全权负责 / 别问我了 / 自动到底 / 做完直接发我”。**没这么说就一律按手动/半自动问清楚，Agent 不得自己默认全自动** |
| 设定卡 | 用户审 | 用户审 | 不展示，内部核对写 `设定卡核对.md` |
| 示意图 | 出完统一确认一次 | 出完统一确认一次 | 不展示，内部核对写 `示意图核对.md`、`全自动自检报告.md` |
| 画面方案 | 每张生图前先用**自然语言描绘 prompt 实际画出的画面**，**描述后紧跟一行参数**（模型/LoRA×权重/步数·CFG·采样器·调度器/尺寸/seed/增强）→ 同一轮用交互式小卡片（`interaction_ask`）问要不要生图；单张确认后生成；一次点名多张 → 每张有描述 + 参数行，一张卡片整批确认后连续生成全部 | 自动定方案，不逐张确认画面；先验 1 张再批量 | 同半自动，不追问；默认假设写 `全自动决策记录.md` |
| 成品审核 | 单张逐张确认；多张整批展示、一次性验收 | 自检返工后统一提交审核 | 自检通过直接打包导出，不回头提问 |
| 人工确认次数 | 每张都要 | **3 次**：设定卡、示意图、最终成品 | 0 |

## 常用命令

```powershell
# 进度守卫（<work> 指 _work/<会话主体>）
py <skill>/scripts/step_guard.py init --work "_work/<主体>" --mode 半自动
py <skill>/scripts/step_guard.py status --work "_work/<主体>"
py <skill>/scripts/step_guard.py check  --work "_work/<主体>" --out-root "<输出根目录>"
py <skill>/scripts/step_guard.py done   --work "_work/<主体>" --step 2 --gate 设定卡通过 --note "用户：通过"
py <skill>/scripts/step_guard.py reopen --work "_work/<主体>" --step 4 --note "示意图返工"

# 环境与 LoRA
py <skill>/scripts/comfy_run.py health
py <skill>/scripts/comfy_run.py models
py <skill>/scripts/lora_catalog.py --out "_work/<主体>/lora_catalog.json"

# 预建交付目录（生成示意图前）
py <skill>/scripts/package_gallery.py --prepare --out-root "<输出根目录>" --subject "<主体>" --model "<模型短名>" --date "26.12.26" --finals "NSFW=<输出根目录>/<主体>NSFW-<模型短名>-26.12.26/成品图_NSFW" --discards "_work/<主体>/discards" --schematic "_work/<主体>/schematics"

# 打包同步（每次增删改成品后都跑，可重复）
py <skill>/scripts/package_gallery.py --force --out-root "<输出根目录>" --subject "<主体>" --model "<模型短名>" --date "26.12.26" --finals "NSFW=<...>/成品图_NSFW" --discards "_work/<主体>/discards" --versions "_work/<主体>/versions.json" --schematic "_work/<主体>/schematics"
```

## 典型对话长什么样

1. 用户：“用套图 skill，画 XX 的 3 张 NSFW，分别是 A/B/C 场景。”
2. Agent：`step_guard init` → 一次问清（模式 / 角色出处 / 张数与内容 / 模型偏好）→ 写 `确认记录.md` → `set-mode` → 环境检测 → 考据写设定卡 → 停下给用户看设定卡（**门 1**）。
3. 通过后：`--prepare` 建目录 → 串行出 1–2 版示意图 → 统一展示（**门 2**）→ 写 jobs `--dry-run` → 先验 1 张 → 批量跑完 → 逐张自审返工 → 整批一次展示验收（**门 3，仅手动/半自动**）→ `package_gallery --force` → 交付 ZIP 与成品图卡。

---

# 二、漫画 skill（`skills/漫画/`）

## 它是干什么的

把一句话创意或一段设定做成**可发布漫画**：世界观与角色考据 → 设定卡 → 示意图/道具模型 → 卷纲 → 阶段剧本 → 分镜+排版表（`storyboard.json`）→ 逐页逐格一致性检查 → 提示词与 jobs → 生图质检返工 → 拼页+中文气泡嵌字 → 打包（清原元数据+写版权元数据的成品页 / 纯图 / 自建 PDF / 只含 PDF 的 ZIP / 图片免费预览）。

默认：短篇 10 页正文 + 1 页封面；长篇按 10–20 页一阶段、按卷/阶段推进。
项目目录默认在桌面：`<桌面>/<漫画名>/`（含 `00_目录索引.md`、两份设定、`确认记录.md`、`卷纲/`、`阶段/<卷名>/`、`流程/<卷名>/<阶段>/`、`制作素材/`、`02_示意图与试拍/`、`03_成品图片/成品页/`、`04_成品打包/`、`05_废片/`、`版本记录.json`）。

**也支持“只做文本”**：用户明确说“只负责剧本/分镜/排版、不负责生图”时，`确认记录.md` 写明“责任边界：不负责生图”，守卫会自动跳过步骤 2/4/5/9/10/11/12，只走 卷纲 → 阶段剧本 → 分镜与排版 → 一致性检查。

## 触发方式

“做漫画 / 生漫画 / 用 ComfyUI 画漫画 / 把这段剧情做成漫画 / 长篇漫画”。只问流程或概念时只回答、不启动项目。

## 固定 13 步（编号 = `step_guard.py` 的步骤号）

| 步 | 做什么 | 关键产物 | 卡点（手动/半自动都要） |
|---|---|---|---|
| 0 | 需求与模式确认：模式（手动/半自动）、漫画名、剧情与页数、模型与画风 | `确认记录.md`，`set-mode` | 文本-only 写“责任边界：不负责生图” |
| 1 | 项目初始化与设定文件：`package_delivery.py prepare` 建骨架；写索引、`设定_世界观与角色.md`、`设定_创作要求与考据.md`；先判前情来源（本地有只读用户给的目录；没有才联网搜） | 项目骨架 + 三份文件 | — |
| 2 | 环境检测：`health`/`models`、模型/LoRA 情况 | `制作素材/模型档案/env_check.json` | 文本-only 跳过 |
| 3 | 考据与设定卡：每角色 ≥2 独立来源，**必须找实机建模/可信解包建模核对体型比例**；网上资料进任何文件前过“三问审查”并写 `来源审查.md` | `制作素材/考据资料/设定卡.md`、`anchors.json`、`来源审查.md` | **门：设定卡通过** |
| 4 | 示意图与道具模型：逐角色 1–2 版人设自检 + 特征清单可见性审查（全身包覆型特征必须可见）；自创/定制/难描述道具在此一并出形制图 | `02_示意图与试拍/`、`制作素材/道具模型/` | **门：示意图通过**（道具形制并入同一门） |
| 5 | 模型档案与 API 图：`model_profile.json`、`graph_api.json`（按需增强节点） | 模型档案 | — |
| 6 | 卷纲与阶段剧情：`卷纲/<卷名>_卷纲.md`、`阶段/<卷名>/阶段XX_*.md`（一页速查 + 逐页逐格画面/台词/连续性） | 卷纲 + 阶段剧本 | **门：剧情通过** |
| 7 | 分镜与排版：`storyboard.json`（`regions[].box/poly` + `bubbles`）+ `分镜排版表.md`；连续两页不同版式、不整篇等分网格 | 分镜 json + md | **门：分镜通过** |
| 8 | 一致性检查：逐页逐格逐句核对原著/设定/跨阶段连续性/道具状态/台词顺序/统计；写阶段级 + 卷级 `一致性检查.md` | 两份一致性检查 | 有硬冲突不得进生图 |
| 9 | 提示词与 jobs：`制作素材/prompts/jobs.json` + `--dry-run` | jobs.json | — |
| 10 | 生图、质检与返工：逐张对照 `feature_manifest` 质检；缺陷先查提示词冲突；自动返工、旧图入 `过程产物/` | `_work/panels/`、`logs/rework.md` | 手动逐格审；半自动自判 |
| 11 | 拼页加字、逐页目检：`compose_pages.py` 出无字底图 → `render_bubbles.py` 叠字 → `03_成品图片/成品页/`；逐页渲染目检 | 成品页 | **门：排版通过**（同轮用一张卡片同时确认成品页与推荐免费预览截断页：`排版通过，按推荐截断页` / `排版通过，截断页另说` / `要改版面或文字` / `先停一下`） |
| 12 | 打包、版权元数据与免费预览：`package_delivery.py pack` 清原元数据+写版权+PDF+ZIP；`free_preview.py` 写免费预览与方案；`--clean-work` 清 `_work` | `04_成品打包/`、`免费预览方案.md` | 全部自检通过才 `done --step 12` |

**长篇多阶段**：一整阶段走完步骤 6→11（排版确认）后，还有下一阶段就 `step_guard.py reopen --step 6 --note "进入下一阶段"`（保留 0–5 的考据/示意图/模型档案，作废 6–12），再走 6→12；全部阶段完成、最后一次打包后才 `done --step 12` 交付。

## 两种模式 + 五道确认门

| | 手动（全程把关） | **半自动（默认）** |
|---|---|---|
| 你必须审的节点 | 设定卡 → 示意图（含道具）→ 剧本 → **逐个分镜卡（过一格只生一张，单图也要过）** → 排版成品（含免费预览截断页） | **五道门**：设定卡 → 示意图 → 剧情（卷纲/阶段剧本）→ 分镜 → 最终排版（成品页与免费预览截断页一起确认） |
| 其余环节 | 通过后才进下一步 | 模型档案、提示词、批量生图、质检返工、打包、免费预览选点都自判 |

五道门的固定门名（`step_guard.py done --gate` 只认这五个）：`设定卡通过`、`示意图通过`、`剧情通过`、`分镜通过`、`排版通过`。Agent 必须先拿到你明确同意，把你的原话写进 `确认记录.md`，再 `--gate` 记录——不能代替你点通过。

**所有确认都用交互式小卡片（`interaction_ask`）**：不只是生图前，五道门、手动逐分镜/逐格、单图验收、路线选择、截断页、是否进下一阶段，一律是「展示内容 + 同一轮卡片」一条消息发完，发完不结束回合等你打字；你点通过类选项（如 `设定卡通过` / `示意图通过` / `剧情通过` / `分镜通过` / `排版通过，按推荐截断页` / `这格通过，下一格`）就算明确通过，Agent 同轮写 `确认记录.md`、打 `--gate` 并直接继续下一步；想改就点「要改…」再补一句文字。

## 文档与版式硬规则（最常踩的几条）

- 分镜三层缺一不可：`卷纲 → 阶段剧本 → storyboard.json + 分镜排版表.md`，且一致性检查通过后才写 `jobs.json`、才生图。
- 版式：10 页内 ≥3 种版式、≥1 页满版出血、连续两页不同构；**外边缘满版出血不留纸色缝隙、贴边侧不画框线、格间 `GUTTER=0`（只用深色细分隔线）、全篇不挂页码**；2 格页禁用 `page_2x2` 上下对半。
- 气泡可选：不需要就不加；独白/画外音不画尾巴（`tail: null`）；颜色随画面明暗（`paper`/`ink`/`dark` 或自定义），不用刺眼纯白+纯黑粗边；全篇统一 `font_scale`，气泡随文字撑开不截字。
- 示意图/试拍/废稿各有固定去处：示意图与试拍 → `02_示意图与试拍/`；格图废片与分层中间图 → `制作素材/过程产物/<成品页名>/<格id>/`；整页排版废稿 → `05_废片/<成品页同名>/`。
- 免费预览：只放图片（同样清原元数据+写版权），上限 `min(总页数的一半, 分档上限)`（≤100 页 30、>100 页 40、>200 页 90、>300 页 140），自然断点最多可超 3 页并写理由；`04_成品打包/` 里不放缩略预览。
- 打包产物：`<漫画名>_在线预览.pdf`（自建 PDF 容器，只带 `/Info` + XMP 版权流，不写 CreationDate/ModDate/Producer，嵌入页 JPEG 也带同一套 EXIF+XMP）、`<漫画名>.zip`（只含那一个 PDF）、`纯图_版权元数据/`、`免费预览/`。

## 常用命令

```powershell
# 进度守卫（<项目根> 通常是 桌面\<漫画名>）
py <skill>/scripts/step_guard.py init --work "<项目根>" --mode 半自动
py <skill>/scripts/step_guard.py status --work "<项目根>"
py <skill>/scripts/step_guard.py check  --work "<项目根>"
py <skill>/scripts/step_guard.py done   --work "<项目根>" --step 3 --gate 设定卡通过 --note "用户：设定卡通过"
py <skill>/scripts/step_guard.py reopen --work "<项目根>" --step 6 --note "进入阶段02"

# 预建项目骨架
py <skill>/scripts/package_delivery.py prepare --out "<桌面>" --title "<漫画名>"

# 打包（清理原元数据 → 写版权 → 成品页/纯图/PDF/ZIP/免费预览目录）
py <skill>/scripts/package_delivery.py pack --out "<桌面>" --title "<漫画名>" --panels "<桌面>/<漫画名>/_work/panels" --clean-work

# 免费预览
py <skill>/scripts/free_preview.py limits --total <总页数>
py <skill>/scripts/free_preview.py sheet  --pages "<漫画名>/03_成品图片/成品页" --out "<临时接触表目录>"
py <skill>/scripts/free_preview.py apply  --pages "<漫画名>/03_成品图片/成品页" --cutoff <前N页> --out "<漫画名>/04_成品打包/免费预览" --report "<漫画名>/免费预览方案.md" --reason "断点理由"

# 气泡嵌字（由 Agent 拼页后调用）
py <skill>/scripts/render_bubbles.py --base page.png --spec bubbles.json --out out.png --font-scale 0.045
```

## 典型对话长什么样

1. 用户：“用漫画 skill 把这段剧情做成漫画，半自动，10 页正文 + 封面，用 XX 模型。”
2. Agent：`init` → 问清模式/漫画名/页数/画风 → 写 `确认记录.md` → 建项目 + 索引 + 两份设定 → 环境检测 → 考据写设定卡（**门 1**）→ 示意图 + 道具模型（**门 2**）→ 模型档案 → 卷纲 + 阶段剧本（**门 3**）→ 分镜 json + 排版表（**门 4**）→ 一致性检查 → jobs dry-run → 批量生图质检返工 → 拼页嵌字 → 逐页目检并展示成品页 + 推荐免费预览截断页（**门 5**）→ `package_delivery pack` → `free_preview apply` → 自检 → `done --step 12` → 交付 PDF/ZIP/纯图/免费预览。

---

## 两个 skill 的区别一览

| | 套图 | 漫画 |
|---|---|---|
| 产物 | 一组编号成品图 + 版权副本 + 去水印 ZIP | 完整漫画项目 + 成品页 + 带版权 PDF + 单 PDF ZIP + 纯图 + 图片免费预览 |
| 步骤数 | 8 步（0–7） | 13 步（0–12），长篇可多轮 `reopen --step 6` |
| 运行模式 | 手动 / **半自动** / 全自动 | 手动 / **半自动**（无全自动） |
| 确认门 | 设定卡、示意图（+ 手动/半自动最终成品审核） | 设定卡、示意图、剧情、分镜、排版 |
| 分镜 | 不做分页分镜 | 卷纲 → 阶段剧本 → storyboard.json + 分镜排版表（三层）+ 一致性检查 |
| 版权元数据脚本 | `scripts/copyright_meta.py` + `scripts/package_gallery.py` | `scripts/copyright_meta.py` + `scripts/package_delivery.py` |
| 进度文件 | `_work/<会话主体>/流程进度.json/.md` | `<项目根>/流程进度.json/.md` |
| 共享文件 | 不共享；各自都有自己的一份 | 不共享 |

---

## 常见问题

- **Agent 又忘步骤了怎么办？** 先看 `流程进度.md`（套图在 `_work/<会话主体>/`，漫画在项目根），它就是唯一进度表；让 Agent 先跑 `step_guard.py status` + `check` 再动手。如果它跳步了，按 SKILL.md 执行纪律退回被跳过的步骤重做。`done` 只有在产物文件真的存在、确认门真的过了才会被脚本接受。
- **脚本报“缺少产物”**：按提示补文件；确认门步骤还要用户明确说过“通过”并写进 `确认记录.md`，`--gate` 才生效。
- **图里的 Author / Copyright 还是 YourName**：没设版权作者。设环境变量 `COPYRIGHT_AUTHOR`（+ `COPYRIGHT_PIXIV` / `COPYRIGHT_AUTHOR_ASCII`，见上表）或改两个 skill 的 `copyright_meta.py`。
- **换了底模之后官设/画风不对**：按 `references/image-generation.md` 的“先查提示词冲突”顺序排查（正向冲突词 → 包覆词被降级 → 负向误杀 → 构图/权重稀释 → 最后才是 LoRA/底模先验）；再看 `prompt-optimization.md` 里你那个模型家族的参数段，别沿用光辉系的长提示词和 CFG。
- **我不用 Windows**：改三处——套图 `step_guard.py` 的 `DEFAULT_OUT_ROOT`、漫画项目路径约定（沿用它“桌面/<漫画名>”即可）、`render_bubbles.py` 的字体路径。
- **想删掉 step_guard？** 可以，但它就是防漏步的核心；删掉后只剩 SKILL.md 的文字约束。

## 许可

仓库内 `LICENSE` 为 **MIT + NO CLAUDE（MITNC-1.0）**，SPDX: `LicenseRef-MITNC-1.0`。使用、修改、分发前请读一遍原文。