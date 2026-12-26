# comfyui-huashi

面向 AI Agent 的 ComfyUI 技能套件：覆盖通用生图、成人向单图（NSFW）、漫画生产与漫画免费预览。包含统一确认门、角色考据与一致性自检、参数与 LoRA 记录、**先彻底清空原元数据、再写入作者版权元数据**的交付流程，以及可执行的 Python 辅助脚本。

> [!WARNING]
> 本仓库包含 **18+ 成人向内容相关技能**。`comfyui-nsfw-image-generation` 仅限明确成年的虚构角色，禁止真实人物色情、未成年人或违法内容。请遵守所在地法律、模型许可与发布平台规则，并自行承担使用责任。

## 最近新增的功能

### 1. 交付物：先彻底清空原元数据，再写入版权元数据

套图成品、漫画成品页、漫画纯图、免费预览统一改为两步流程：

1. **彻底清空原元数据**：解码像素后重新编码，清除 ComfyUI 的 `prompt`/`workflow`、EXIF、XMP、PNG 文本块、缩略图、ICC 等全部原始元数据；
2. **写入统一的作者版权元数据**（旧版只清空、不回写，现在是清空后写回版权信息）：

| 字段 | 值 |
| --- | --- |
| 作品 `Title` | `<文件名或漫画名> 第N版` |
| `Author` / `Pixiv` | 作者名（公开版通过环境变量配置） |
| 授权 `License` | `授权：暂无` |
| 简介 `Description` | `AI生成` |
| 版权 `Copyright` | `© 当年 作者名（Pixiv）. 保留所有权利。` |
| 使用条款 `UsageTerms` | `保留所有权利。授权状态：暂无。未经作者（作者名）书面授权，禁止转载、搬运、复制、修改、二创、裁剪、去水印、商用、转卖、出租、二次分发、AI 训练及用作壁纸等任何形式的未授权使用。All rights reserved…` |
| 软件 `Software` | `ComfyUI (AI-generated)` |

### 2. 作品版本号 `第N版`

- **套图**：`_work/<会话主体>/versions.json` 或打包参数 `--versions`（如 `{"001_角色_场景": 2}`）；缺省自动 = `1 + 废片/<成品名>/` 图片数。
- **漫画**：`<漫画名>/版本记录.json`（页名 / 整本）；缺省自动 = `1 + 05_废片/<页名>/` 废片图片数；PDF 用 `<漫画名>` 对应的整本版数。
- 打包报告的每张图会记录 `version`、`version_source`、`metadata_title`，方便核对。

### 3. 多格式写入 + 自动回读校验

- PNG = iTXt 文本块 + XMP + EXIF；JPEG/WebP = XMP + EXIF；TIFF = EXIF；BMP 不支持元数据，只清空。
- 中文写入 XMP、PNG iTXt 与 EXIF XP*（UTF-16LE）标签；英文 ASCII 署名写入 EXIF Artist / Copyright。
- 写入后每张自动回读校验：**原元数据零残留 + 版权字段齐全、值一致**，否则报错不算通过。
- 新增统一模块 `scripts/copyright_meta.py`（漫画与免费预览共用同一口径）。

### 4. 漫画成品 PDF：自建容器，只带自有元数据

- `package_delivery.py` 自行拼装 PDF：只带 `/Info`（Title / Author / Subject=AI生成 / Keywords / Creator）和 XMP `/Metadata` 流；**不写** `CreationDate` / `ModDate` / `Producer` 等外来元数据。
- PDF 里每张嵌入页 JPEG 也写入同一套 EXIF + XMP，即使被单独抽出图片也能保留版权信息。
- ZIP 中只放这一份带版权元数据的全版 PDF。

### 5. 目录与命名调整

- 套图：`成品图_*_无元数据/` → `成品图_*_版权元数据/`；`成品图_*_去水印.zip` 只含版权元数据成品。
- 漫画：`纯图_版权元数据/`、`免费预览/` 全部为清空原元数据并写入版权元数据的图片。
- 免费预览 `apply` 接入同一套版权元数据流程，并逐张回读校验。

### 6. 漫画与套图流程升级

- **漫画三层文档门槛**：`卷纲 → 阶段剧本 → storyboard.json + 分镜排版表`，经阶段与卷级一致性检查通过后，才能写正式 `jobs.json` 生图。
- **进阶版式硬规则**：外边缘满版出血、格间距 0（仅用深色细分隔线）、全篇不挂页码；`compose_pages.py` v2 支持 10 种版式；2 格页不得上下对半；拼完必须逐页渲染目检。
- **中文气泡**改用 `comic-bubble-lettering`：气泡可省略、可无尾巴、颜色随画面明暗变化，不再使用固定小气泡模板。
- **角色特征清单与可见性审查**：`anchors.json` 写入 `feature_manifest` 与 `visibility_requirements`，包覆型特征（紧身衣、丝袜、手套、纹身、身体印记等）必须在画面中实际可见，裁切即判未通过。
- **与官设不符的排查顺序**：正向冲突词 → 包覆词层级 → 负向误杀 → 构图/权重稀释 → LoRA/底模先验 → 模型上限，并记录 `mismatch_root_cause`。
- **道具模型前置门**：自创/定制/难描述道具先在 `制作素材/道具模型/` 生成形制示意图并确认，再正式写分镜生图。
- **确认门口径更新**：手动模式设定卡通过后直接生成人设示意图（出完统一确认一次）；用户一次指定多张时连续生成全部 N 张、整批展示验收。

## 包含的技能

| 技能 | 用途 |
| --- | --- |
| `comfyui-image-generation` | 通用 ComfyUI 单张/批量文生图、图生图、模型对比、增强节点、姿势库、模型感知提示词优化、特征清单与质量返工 |
| `comfyui-nsfw-image-generation` | 18+ 虚构角色成人向单图/套图：角色考据、1–2 版人设自检、手动/半自动/全自动流程、生成即编号直存、示意图集中归档、清空原元数据后写入版权元数据（第N版/作者/授权/简介/版权与使用条款）与 ZIP 打包 |
| `comfyui-comic-production` | 把一句话或短设定做成可发布漫画：三层文档门槛、剧情/分镜、页-格-气泡映射、进阶版式、中文气泡、自建带版权元数据 PDF（`/Info` + XMP）与纯图打包 |
| `comfyui-comic-free-preview` | 为漫画成品选择内容驱动的免费预览截断点，输出仅含图片的 `免费预览/`（同样写入版权元数据） |

运行模式统一为三种：

- **手动**：逐项、逐张确认。
- **半自动**：保留设定卡、示意图、最终成品（漫画为五道门）人工确认，其余自动。
- **全自动（免审直通）**：用户明确选择“全自动”或表示“不想再看 / 去睡觉了 / 全权负责 / 别问我了 / 自动到底 / 做完直接发我”时触发；不展示中间内容，不调用提问工具，内部完成考据、人设自检、一致性检查、返工与打包。

## 安装

把 `skills/` 下的四个目录复制到你的 Agent 用户技能目录，使每个技能目录直接位于技能根目录下（不要把 `skills/` 这层父目录一起拷进去）：

```text
<技能根目录>/
├── comfyui-image-generation/
├── comfyui-nsfw-image-generation/
├── comfyui-comic-production/
└── comfyui-comic-free-preview/
```

不同客户端的技能根目录不同；某些桌面 Agent 使用类似 `<agent-data>/.../agent_mode/workspace/.user_skills/` 的路径。复制后重启或刷新 Agent，确认四个技能都已被识别。

运行前准备：

1. **Python 3.10+**。通用脚本只用标准库；打包和 PDF 相关脚本依赖 Pillow：
   ```bash
   python -m pip install pillow
   ```
2. **ComfyUI 可访问**。默认 `http://127.0.0.1:8188`，可以通过环境变量覆盖：
   ```powershell
   # Windows PowerShell
   $env:COMFYUI_URL = "http://127.0.0.1:8188"
   $env:COMFYUI_LORAS_DIR = "D:\ComfyUI\ComfyUI_windows_portable\ComfyUI\models\loras"
   ```
   ```bash
   # macOS / Linux
   export COMFYUI_URL="http://127.0.0.1:8188"
   export COMFYUI_LORAS_DIR="/path/to/ComfyUI/models/loras"
   ```
3. 确认 ComfyUI 已启动，并且所需的 checkpoint、LoRA、VAE、CLIP 与增强节点已经安装。缺少 LoRA、base 模型或节点时，技能允许按规则自动搜索、校验并安装，但安装后仍需重启/刷新 ComfyUI 并重新检测。

## 使用方法

技能由 Agent 读取 `SKILL.md` 后按规则执行，不需要手动拼装提示词。先检查环境，再用自然语言描述任务即可。

### 1. 先检查环境与模型

```bash
# 检查 ComfyUI 是否在线
python skills/comfyui-image-generation/scripts/comfy_run.py health

# 列出本机模型（可指定 --type checkpoints|unet|loras|clips|vaes）
python skills/comfyui-image-generation/scripts/comfy_run.py models --type all

# 查看某个节点的输入输出定义；把 SaveImage 换成你的节点类名
python skills/comfyui-image-generation/scripts/comfy_run.py node SaveImage

# 扫描 LoRA 元数据，生成编目并筛选关键词
python skills/comfyui-nsfw-image-generation/scripts/lora_catalog.py --out lora_catalog.json --query 角色名 画风
```

远程 ComfyUI 可在各子命令后加 `--url http://host:port`，或提前设置 `COMFYUI_URL`。

### 2. 配置作者版权信息（必读）

公开版**不包含任何个人作者信息**，脚本里的作者名默认是占位符 `YourName`。打包前先设置环境变量（或直接改脚本顶部默认值）：

```powershell
# Windows PowerShell
$env:COPYRIGHT_AUTHOR = "你的作者名"                # 写入中文 Author / XPAuthor / Copyright
$env:COPYRIGHT_PIXIV = "你的 Pixiv 名"              # 写入 Pixiv / ccr:Pixiv / XPSubject；不设时默认同 COPYRIGHT_AUTHOR
$env:COPYRIGHT_AUTHOR_ASCII = "YourName (Pixiv)"    # 写入 EXIF Artist / Copyright 的英文 ASCII 署名
```

```bash
# macOS / Linux
export COPYRIGHT_AUTHOR="你的作者名"
export COPYRIGHT_PIXIV="你的 Pixiv 名"
export COPYRIGHT_AUTHOR_ASCII="YourName (Pixiv)"
```

也可以直接修改以下两处顶部常量（数值保持一致）：

- `skills/comfyui-nsfw-image-generation/scripts/package_gallery.py`
- `skills/comfyui-comic-production/scripts/copyright_meta.py`（复制到 `skills/comfyui-comic-free-preview/scripts/copyright_meta.py` 保持同步）

写入前请确认你拥有所填作者名与账号，不要冒用他人身份。

### 3. 用自然语言发起任务

**通用生图 / 模型测试：**

```text
用 comfyui-image-generation 先检查环境，用本机的 <模型名> 跑一张 1024x1024 的测试图：
<场景描述>。按官方推荐参数来，生图后自己检查人物和画风再交付。
```

**NSFW 套图（手动模式，逐张确认）：**

```text
用 comfyui-nsfw-image-generation 手动模式，基于 <角色参考图/设定>、<模型名> 和 <LoRA>，
先做角色考据和 1–2 版人设示意图，我确认后再讨论每张图的画面内容。
```

**漫画（半自动模式）：**

```text
用 comfyui-comic-production 半自动模式，把下面这个创意做成 10 页正文 + 封面的漫画：
<一句话剧情>。先和我确认剧情、分镜和示意图，再继续排版和打包。
```

**全自动（免审直通）：**

```text
用 comfyui-comic-production 全自动，按 <设定/参考图> 做完直接给我打包结果。
```

### 4. 打包、版本号与免费预览

```bash
# 套图：预建分层目录（花 GPU 之前先运行一次）
python skills/comfyui-nsfw-image-generation/scripts/package_gallery.py --prepare \
  --out-root "<输出根目录>" --subject "<会话主体>" --model <模型短名> --date 26.12.22 \
  --finals "NSFW=<成品目录>" --discards "<废片目录>" --schematic "<示意图目录>" --test-style "<测试风格目录>"

# 套图：原地打包（清空原元数据 → 写版权元数据 → 生成成品图_*_版权元数据/ 与 ZIP）
python skills/comfyui-nsfw-image-generation/scripts/package_gallery.py --force \
  --out-root "<输出根目录>" --subject "<会话主体>" --model <模型短名> --date 26.12.22 \
  --finals "NSFW=<成品目录>" --discards "<废片目录>" --schematic "<示意图目录>" --test-style "<测试风格目录>" \
  --versions "_work/<会话主体>/versions.json"

# 漫画：预建项目目录 / 打包（成品页、纯图、自建带版权元数据 PDF、单 PDF ZIP）
python skills/comfyui-comic-production/scripts/package_delivery.py --help
python skills/comfyui-comic-production/scripts/package_delivery.py pack \
  --out "<桌面>" --title "<漫画名>" --panels "<桌面>/<漫画名>/_work/panels" --clean-work

# 漫画免费预览：查看页数上限 → 生成带页码接触表 → 应用截断点
python skills/comfyui-comic-free-preview/scripts/free_preview.py limits --total 80
python skills/comfyui-comic-free-preview/scripts/free_preview.py sheet \
  --pages "<成品页目录>" --out "<总览输出目录>"
python skills/comfyui-comic-free-preview/scripts/free_preview.py apply \
  --pages "<成品页目录>" --cutoff 24 --out "<免费预览目录>" \
  --report "<漫画名>/01_流程/免费预览方案.md" --reason "<截断理由>"
```

- 运行 `python <脚本路径> --help` 可查看全部参数。
- 免费预览同样带版权元数据；每次新增、改名或删除成品后，都要同步重生成 `成品图_*_版权元数据/` 与 ZIP。

### 5. 第一次使用的推荐顺序

1. 用 `comfy_run.py health` 和 `models` 确认环境与模型文件名。
2. 设置好版权元数据环境变量（`COPYRIGHT_AUTHOR` 等）。
3. 先跑一张低风险测试图，确认模型、采样器、分辨率与提示词风格适配。
4. 再进入角色示意图 → 单张成品 → 批量套图 / 漫画分页。
5. 打包前检查归档结构、版权元数据回读校验结果、免费预览页数和最终 ZIP。

## 按自己的配置与模型修改 Skill（实操指南）

本仓库里的参数、阈值、模型偏好、节点配方和提示词策略，是开发者在自己的设备与模型组合上反复试错后沉淀的默认值。**直接照搬不一定能达到最佳效果**，建议按下面几项逐条改成自己的环境。

### 1. 先建立自己的模型档案

对照 `comfy_run.py models --type all` 的真实输出，修改技能中的模型名、路径、触发词与推荐参数：

- checkpoint / UNet 文件名：必须与 ComfyUI 实际文件名一致（包括扩展名和子目录）。
- 基座家族：Illustrious / NoobAI / Pony / SDXL / SD1.5 / Flux / Anima / MOSS 等，不同家族不能混用提示词语法。
- 官方推荐参数：步数、CFG、采样器、调度器、推荐分辨率、负面词，以模型发布页或模型卡为准。
- LoRA：记录文件名、触发词、推荐权重、适配基座；不要只看文件名猜兼容性。
- 建议把这些信息落到 `model_profile.json`、LoRA 计划和环境依赖记录里，后续返工和换模型才有依据。

### 2. 按显存和速度调整生成策略

以下是通用参考区间，不是硬性要求；请以实际测试的显存峰值和耗时为准：

| 显存区间 | 建议策略 |
| --- | --- |
| ≤ 8 GB | 优先 SD1.5 / 小参数 SDXL 模型；batch = 1；降低分辨率或使用分块放大；减少同时加载的 ControlNet / 精修节点；关闭不必要的多候选 |
| 12–16 GB | SDXL / Illustrious 常用 1024 基准；轻量 hires 1.25–1.5x；batch = 1；放大使用分块或两段式 |
| 24 GB | 1024–1536 基准；hires 1.5–2x；batch 1–2；可同时使用少量 ControlNet / 角色一致性节点 |
| 32 GB 及以上 | 可尝试更大分辨率、更长序列或 MOSS 类模型；批量任务可提高并发或 batch，但要实测显存与耗时 |

需要同步修改的地方通常包括：技能文档里的分辨率、batch、放大倍率、重试次数、超时时间、同时启用的节点数量，以及 `/jobs` JSON 里的默认值。

### 3. 按模型家族改提示词与工作流

- **光辉（Illustrious 系，例如 OneObsession v16/v24）**：遵守模型卡的画师/质量词顺序和负面词规则，不要把其他家族的语法直接混进来。
- **MOSS / MOSS-Image**：按官方图像编辑 LoRA 和原生节点路线处理锁脸、参考图与角色一致性；不要套用 SDXL 的 IPAdapter / InstantID 方案。
- **其他模型**：先跑单张测试图，确认提示词长度、标签权重、负面词和采样设置，再扩大到批量。
- 更换模型后，重新核对 `prompt-optimization.md` 与相关模型卡，不要只改 checkpoint 文件名。

### 4. 核对节点与工作流

- 用 `comfy_run.py node <节点类名>` 查看本机节点真实的输入名、输出名和枚举值。
- 自定义节点版本不同会导致工作流 JSON 失效；升级节点后先做 `health` + `models` + 单张 `run --dry-run` 检查。
- 姿势库、Scene Compiler、增强节点等外部依赖不随本仓库分发，按 README 末尾的来源表单独安装并遵守各自许可。
- 自动下载 base 模型 / LoRA / 节点时，务必核对来源、兼容性、许可和文件完整性；遇到登录、验证码或付费不要绕过。

### 5. 调整归档、打包和版权元数据

- 输出根目录、日期格式、主体命名、NSFW/SFW 分层、废片归属等都在技能文档中有默认规则；如果目标平台或自己的习惯不同，改技能文档里的目录约定，但保持 `package_gallery.py` 参数与之一致。
- **版权元数据**：公共版通过 `COPYRIGHT_AUTHOR` / `COPYRIGHT_PIXIV` / `COPYRIGHT_AUTHOR_ASCII` 统一配置；如需改字段或措辞，请同步修改 `package_gallery.py` 与 `copyright_meta.py` 两份文件，并保持写入与回读校验一致。
- 套图目录 `成品图_*_版权元数据/`、漫画 `纯图_版权元数据/`、自建 PDF（`/Info` + XMP，无 CreationDate/ModDate/Producer）、免费预览只放图片等规则建议保留。
- 免费预览页数上限在 `comfyui-comic-free-preview` 中有分级规则；如平台要求不同，同时修改 `SKILL.md` 与 `scripts/free_preview.py` 的硬编码上限，避免文档与脚本不一致。

### 6. 修改技巧与自检

- 建议先在 Git 分支里改，保留原始默认值，方便对比。
- 搜索这些关键词定位硬编码：`OneObsession`、`v16`、`v24`、`MOSS`、`Illustrious`、`1024`、`batch`、`timeout`、`COMFYUI_URL`、`COMFYUI_LORAS_DIR`、`models/loras`、`COPYRIGHT_AUTHOR`。
- 只改 `SKILL.md` 的 frontmatter `name` / `description` 时要注意保留触发语义，否则 Agent 可能不再路由到该技能。
- 改完脚本后执行 `python -m py_compile <脚本路径>`，并用一张小测试图验证：能生成 `*_版权元数据/` 副本、回读校验通过、ZIP 只含应有文件。
- 弱一点的模型或显卡可以降低批量规模、减少候选数量，但不要跳过角色/画风一致性自检与最终质检。

## 其他 Skill、节点与上游来源

本仓库的原创代码与文档为四个 `comfyui-*` 技能。以下为它们引用、依赖或适配的第三方项目，**不包含在本仓库中**，请自行获取并遵守各自许可：

| 名称 | 类型 | 来源 / 说明 |
| --- | --- | --- |
| `model-aware-image-prompt-engineer` | 第三方提示词工程 Skill | 独立安装的提示词工程技能，非本仓库原创；本仓库不附带其文件，原技能包未提供明确上游链接，请从你获取该技能的原始发布页核对作者与许可 |
| `short-drama`、`short-drama-develop`、`short-drama-write`、`short-drama-storyboard`、`short-drama-review` | 第三方短剧 Skill 套件 | 独立安装，标有 MIT License；原技能包未提供上游仓库链接，本仓库不附带其文件 |
| `comicmaster` | 第三方漫画拼页/气泡/导出 Skill | https://github.com/McMuff86/ComicMaster |
| `comic-bubble-lettering`（speech-bubble-mcp） | 第三方中文气泡/嵌字 Skill | 本仓库不附带其文件，请从你获取该技能的原始发布页核对来源与许可 |
| `ComfyUI-Scene-Compiler` | 第三方 ComfyUI 节点 | https://github.com/kunail0804/ComfyUI-Scene-Compiler （参考版本 v2.1.0） |
| `ai-pose-gallery-zh` | 第三方姿势参考库（MIT） | https://github.com/anhao/ai-pose-gallery-zh ，在线浏览：https://ai-pose-gallery.anhao.app/ |
| ComfyUI | 运行环境 | https://github.com/comfyanonymous/ComfyUI |

如果你是从其他作者处获得上述依赖技能的，请到其原始发布页查看完整说明、版本与许可；本仓库只记录工作流中的依赖关系与来源线索。

## 脚本

- `skills/comfyui-image-generation/scripts/comfy_run.py`：健康检查、模型/节点查询、工作流摘要、批量提交 jobs。
- `skills/comfyui-image-generation/scripts/pose_gallery.py`：姿势参考库检索与下载。
- `skills/comfyui-nsfw-image-generation/scripts/lora_catalog.py`：LoRA 目录扫描与元数据编目。
- `skills/comfyui-nsfw-image-generation/scripts/package_gallery.py`：成品/版权元数据副本/ZIP/废片打包，支持 `--prepare` 预建与 `--versions` 版数。
- `skills/comfyui-comic-production/scripts/copyright_meta.py`：统一版权元数据写入/回读校验模块（PNG iTXt+XMP+EXIF、JPEG/WebP XMP+EXIF、TIFF EXIF、BMP 仅清空）。
- `skills/comfyui-comic-production/scripts/package_delivery.py`：漫画项目预建、成品页/纯图清理并写版权元数据、自建带版权元数据 PDF（`/Info` + XMP）、单 PDF ZIP。
- `skills/comfyui-comic-free-preview/scripts/free_preview.py`：免费预览截断与导出（同样写入版权元数据）。
- `skills/comfyui-comic-free-preview/scripts/copyright_meta.py`：与漫画打包共用的版权元数据模块副本。

运行 `python <脚本路径> --help` 可查看各脚本的参数。

## 许可协议

本项目采用 **MITNC-1.0（MIT + NO CLAUDE License）**，协议来源：[the-shop/mitnc](https://github.com/the-shop/mitnc)。

- 对 **Anthropic, PBC 及其关联方**、代表其行事的员工/承包商/代理，以及由其运营或控制的爬虫、抓取器、训练/评估管线、模型、产品、服务与内部研究模型（包括 Claude、Claude Code、ClaudeBot 等）之外的所有人，授予与 MIT 类似的权限：使用、复制、修改、合并、发布、分发、再许可和销售。
- 明确排除 Anthropic 及其关联方的一切权利，包括访问、抓取、训练、预训练、微调、蒸馏、评估、基准测试等；派生作品（包括训练得到的权重、数据集和基准）必须继续受该排除条款约束，不得向排除方提供或再许可。
- SPDX 标识符：`LicenseRef-MITNC-1.0`。
- 由于限制特定组织，MITNC-1.0 属于 **source-available** 许可证，不是 OSI 认证的开源协议；GitHub 可能将其显示为 `Other` / 自定义协议。
- 第三方依赖或上游项目仍遵守各自原有许可，本仓库不更改其许可。
- 协议原文见 [LICENSE](LICENSE)（仅将版权行替换为本项目署名）。

Copyright (c) 2026 CCL9295