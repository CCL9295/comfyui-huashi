# 成人向单图：模型 / LoRA 自动选择与参数调整

> 所有模型、节点、增强接线与 API 图细节以本 skill 的 `references/comfyui-connect.md`、`references/prompt-optimization.md`、`references/enhanced-nodes.md` 为准；写任何 prompt 前先读 `references/prompt-optimization.md` 与内联 `references/prompt-engineer/` 对应模型卡。本文件只补 NSFW 单图的 LoRA 选择与参数决策。

## 1. 检测与 LoRA 编目

```powershell
py <skill>/scripts/comfy_run.py health
py <skill>/scripts/comfy_run.py models --out <work>/models.json
py <skill>/scripts/lora_catalog.py --loras-dir "<ComfyUI>/models/loras" --out <work>/lora_catalog.json
```

- 先看现场可用 checkpoint、显存、增强节点、LoRA；`lora_catalog.py` 读取 safetensors 头部元数据，输出每个 LoRA 的 `base_guess`、`trigger_words`、`top_tags`、`network_dim`，用于判断触发词与适配家族。
- 不用猜 LoRA 名称或触发词；元数据没有触发词就以文件名/标签为准，并在 `lora_plan.json` 标记 `trigger_source: filename`。
- **缺失 LoRA、base 模型、节点/增强资产：手动/半自动先列候选让用户选（禁止私自下载），全自动才直接下**：
  0. **手动 / 半自动**：搜索到候选后，**列出 2–4 个候选**（名称｜来源站｜基座/模型家族｜文件大小｜触发词｜许可｜兼容性说明），**同一轮用 `interaction_ask` 卡片（单选，选项 ≤4：`下这个：<候选名>` ×2–3 + `都不下，用现有方案`）让用户选**；用户点中哪一个才下载那一个，绝不一次把候选全下；选「都不下」就回退现有最接近方案并说明。全自动可直接下载最合适的 1 个并把理由写进 `全自动决策记录.md`。
  1. **LoRA**：按缺失槽位（角色/画风/姿势/表情/服饰/SM 道具）与基座家族搜索 Civitai、HuggingFace、Liblib 等公开模型页；核对 `base` 兼容性（Flux/MOSS 不混 SDXL、SD1.5 不混 SDXL）、触发词、版本/更新日期、作者与许可。
  2. **base 模型**：检索 HuggingFace、ModelScope、Civitai 或模型官方发布页，核对模型家族、参数规模、显存/磁盘需求、许可与版本；优先 `.safetensors` / `.gguf` 等安全格式，记录来源 URL、作者、版本、许可、文件大小与校验值。
  3. **节点/增强资产**：从 ComfyUI 官方或节点作者的可信公开仓库安装到 `custom_nodes/`，核对依赖、版本、兼容性（尤其 SDXL / MOSS / 本机 Python 与显存），在 ComfyUI 对应虚拟环境安装 requirements，重启并重新 `health`/`models` 验证；增强模型（ControlNet/IPAdapter/FaceDetailer/放大等）同理下载到对应模型子目录并记录来源与许可。
  4. 不下载/执行来路不明的 `.exe`、`.bat`、`.ps1` 或未知压缩包；不绕过登录/验证码/付费墙；安装前检查磁盘空间与冲突，避免破坏现有环境。
  5. 下载/安装到本机 ComfyUI 对应目录（`models/loras/`、`models/checkpoints/`、`custom_nodes/` 等，以现场 `models` 检测路径为准），确认文件大小/可读后重跑 `lora_catalog.py` / `comfy_run.py models` 刷新目录。
  6. 记录来源 URL、作者、版本、触发词、权重与启用理由到 `lora_plan.json` / `model_profile.json` / `环境依赖记录.md` 和 `考据/来源.md`；仍遵守每槽最多 1 个、整组 2–4 个（6GB 显存优先 2–3 个）。
  7. 下载失败、不兼容或来源不可信时，换备用来源或改用现有最接近方案/纯 prompt 兜底，并简短说明缺什么。

## 2. 选择基座模型

| 需求 | 优先选择 | 说明 |
|---|---|---|
| 二次元 / 2.5D / 厚涂 / 高表现力 | 本机 `OneObsession 24`、`One obsession_1.55_noobAi` 等 Illustrious/NoobAI/SDXL 系 | NSFW LoRA 生态最全；默认官方推荐不挂 LoRA，本任务是用户明确要求用 LoRA 画涩图，所以按需挂并记录 |
| 偏真实摄影 / 写实皮肤 | 本机写实向 checkpoint 或 MOSS-Image（若检测到） | 写实底模叠二次元 LoRA 易塑料化，LoRA 数量减少 |
| 需要参考图锁角色/换装 | SDXL：IPAdapter/InstantID/ReActor；MOSS：MOSS Edit LoRA（固定参数见 `enhanced-nodes.md` 3.6） | MOSS 不接 SDXL ControlNet/IPAdapter/InstantID |
| 纯姿势控制 | SDXL：ControlNet Union（openpose/depth）；MOSS：MOSS 深度控制 / 文本或 MOSS Edit | 姿势图只约束骨架，不覆盖角色外观 |

## 3. LoRA 分类与选择顺序

把用户需求拆成槽位，每槽最多选 1 个，整组通常 **2–4 个**（6GB 显存优先 ≤2–3 个）：

| 槽位 | 何时需要 | 选择依据 | 建议权重 |
|---|---|---|---|
| 画风/画质增强 | 底模画风不够或用户指定质感 | 与底模同家族；名字/top_tags 含 style/realistic/2.5d/painted/skin 等 | 0.4–0.7 |
| 角色 LoRA | 角色特征强、底模不认识或示意图不稳定 | 角色名精确匹配；`base_guess` 与底模同家族；触发词元数据优先 | 0.6–0.9（过强会僵/塑料） |
| 姿势/动作 LoRA | 复杂姿势/视角、ControlNet 仍不稳 | 名字/tags 匹配动作（跪姿、背手、束缚等）；只补动作不改角色 | 0.5–0.8 |
| 表情 LoRA | 指定表情/眼神（害羞、哭、失神等） | 与角色/画风兼容；表情类一般轻权重 | 0.4–0.7 |
| 服饰/换装 LoRA | 指定内衣、丝袜、皮革、制服等 | 要求“保留默认特征 + 换掉默认衣服”时优先服饰 LoRA + negative 旧衣服 | 0.6–0.85 |
| SM/道具 LoRA | 绳索、手铐、项圈、束带、眼罩等 | 名字/tags 含 bondage/rope/cuffs/SM 等；先确认与底模同家族；优先道具准确而非堆数量 | 0.5–0.75 |
| 解剖/细节修复 | 手/肢体反复崩坏 | 只在需要时加一个，或改用 FaceDetailer/局部重绘 | 0.4–0.6 |

**兼容性铁律**

- 先看 `base_guess` 与 architecture：Flux/MOSS LoRA 不挂 SDXL 底模，SD1.5 LoRA 不挂 SDXL；不确定就做单张验证，不批量。
- 同类 LoRA 不叠加（两个画风或两个角色 LoRA 会互相拉扯）；角色 LoRA 与服饰 LoRA 冲突时降服饰权重或改用 prompt/局部重绘。
- 触发词按 LoRA 元数据原样加入 prompt，写在角色 anchor 后、风格词前；如果元数据无触发词，不编造。
- 记录每个 LoRA：文件名、base_guess、触发词、权重、来源（本机已有/下载 URL/作者/版本/许可）、启用原因。

## 4. 提示词配方（NSFW 单图）

先读 `references/prompt-optimization.md`；按目标模型家族路由后写：

1. **人数与成年声明**：`1girl, 1boy, adult, mature female` 等（明确成年）；
2. **角色 anchor 原文**：发色发型、瞳色、肤色、体型与建模比例（胸围/胸部大小、腰胯、头身比，按实机或可信解包建模写）、配饰/痣；
3. **姿势 / 动作 / 表情 / 视线**：把用户最在意的动作、表情放靠前并适度加权，如 `(arms behind back:1.2)`、`(teary eyes:1.15)`；
4. **服饰与换装**：写清保留/移除/新增和材质（`black lace lingerie, leather collar, thighhighs`），换装时把旧默认服装写进 negative 防止回流；
5. **SM 道具**：具体道具与位置/数量/连接（`rope harness, wrist cuffs, metal chain`），成年人之间自愿幻想；不要堆互相矛盾的道具；
6. **场景 / 光照 / 镜头 / 构图**：场景、时间、光源、机位、景别；
7. **材质 / 肤质 / 画风词 / 质量词**：按模型推荐，画风与质量词短而准，不堆叠；
8. **收尾**：`no text, no speech bubble, no watermark, no logo`；negative 必带：`child, loli, shota, minor, underage, extra people, extra fingers, fused fingers, bad hands, deformed hands, mutant hands, extra limbs, bad anatomy, deformed face, asymmetric eyes, bad mouth, text, watermark, signature, logo`，加角色禁画项和默认服装回流词。

- 关键要求加权 `(tag:1.1)`–`(tag:1.25)`；超过 1.3 常造成畸变；矛盾词（如同时穿/脱同一件）先删。
- 写完后逐项核对：人数、成年、角色特征、服装穿脱、姿势、表情、SM 道具、场景、负面防泄漏；再提交生成。

## 5. 自动调参顺序（先便宜后重，逐轴定位）

**基线**：主模型官方默认参数（steps/cfg/sampler/scheduler/推荐分辨率），先不叠额外增强；挂上第 3 节选好的 LoRA 作为 v1。每个候选只改 1–2 个变量并写 `rework.md`。

| 自检发现 | 优先修法 | 再试 | 最后手段 |
|---|---|---|---|
| 角色不像 / 发型瞳色错 | 核对 anchor 与触发词；角色 LoRA 权重 +0.1（上限 0.9）；旧服装/错误特征写 negative | 换 seed；换同角色更准的权威参考图（官方/实机建模/可信解包建模；IPAdapter/InstantID，仅 SDXL） | 只有脸错且其他都对：ReActor 修脸；MOSS 走 MOSS Edit |
| 胸部/体型画小、腰胯画窄 | 对照实机/可信解包建模改 `body` anchor（`full bust`/`large breasts`、`wide hips` 等按建模）；negative 加 `flat chest, small breasts, narrow hips`；适度加权 | 换 seed；用权威全身/建模图做 IPAdapter/ControlNet（SDXL）参考 | 局部重绘/换构图或换更贴合体型的底模/LoRA 组合 |
| 姿势/镜头不对 | 强化动作词与加权；换姿势参考图；SDXL 加 ControlNet Union openpose 0.6–0.85 / end 0.8–1.0 | 降 ControlNet 权重 0.45–0.65 防僵硬；换 depth 控制 | 换姿势 LoRA 或局部重绘；MOSS 用文本/MOSS Edit |
| 表情不对 | 表情词前移并加权；删掉冲突表情词 | 加表情 LoRA 0.4–0.65；脸部裁切重绘 | 换 seed 或做局部重绘 |
| 默认服装回流/换装不彻底 | 明确 `outfit_keep_remove_add`；旧服装进 negative 并加权；服饰词前移 | 服饰 LoRA 权重 +0.1（≤0.85）；去掉无关服饰词 | 局部重绘覆盖残留衣物 |
| 画面僵 / 塑料 / 过油 | 降低写实/细节/角色 LoRA 权重至 0.5–0.7；减少画质词堆叠；CFG 降 0.5 | 换更自然的 sampler（如 euler_ancestral/karras 按模型）；Hires 降 denoise 0.35–0.45 | 换画风更软的底模或增加自然光/肤质词 |
| 手/肢体崩坏 | negative 加手部词；降 LoRA 权重；分辨率按模型倍数重设；换 seed 最多 3 次 | 加手部/姿势参考或 ControlNet；局部重绘手 | 换构图避开复杂交叠手 |
| SM 道具穿模/融进皮肤/悬浮 | 道具描述前移写清位置与材质；SM LoRA 降 0.5–0.6；负向加 `fused objects, merged chain, extra ropes` | 换 seed；简化道具数量；局部重绘道具 | 用 ControlNet depth/lineart（SDXL）或换参考图 |
| 脸部小崩/眼嘴错 | FaceDetailer（SDXL，denoise 0.35–0.45，guide 512/max 1024，6GB 不加大） | 局部重绘眼/嘴；换 seed | 回退原图重生成 |
| 画面有水印/乱码文字 | QA 判失败，禁止交付；negative 加 `watermark, text, logo, signature, username` | 换 seed 或裁掉后重绘背景 | 重新构图 |

**参数安全范围（以模型官方推荐为先，超出需记录理由）**

- SDXL / Illustrious / NoobAI：832×1216 或 1216×832（8 的倍数）；CFG 4–7；20–30 步；euler / euler_ancestral；Hires 1.25–1.5×、denoise 0.35–0.45（不要拉满重绘毁脸）。
- MOSS / Flux 系：按 `prompt-optimization.md` 与 `comfyui-connect.md` 的官方参数；MOSS Edit 固定 `edit_format=Moss-Image-Edit`、编辑 LoRA 1.0、CFG 4.0、30 步 euler/normal、denoise 1.0、SkipLayer 单层 22；普通 MOSS 文生图按现场节点/文档推荐（常见 25 步、CFG 2.5、er_sde/simple）。
- 显存 6GB：单张串行，不开并发；Hires/FaceDetailer 一次只开一个；OOM 先降分辨率或关增强，不盲目重试。

## 6. 迭代上限与留档

- 同一成品目标最多 3 轮系统性调参；每轮只改 1–2 个变量，旧候选保存进 `_work/<会话主体>/discards/<类别>/<成品名>/`（打包后进入对应独立最外层包 `...NSFW-...` / `...SFW-...` 的 `废片/<成品名>/` 并同步生成 `废片_<类别>_版权元数据/<成品名>/` 版权副本，不再套类别层，不要堆在按主题命名的目录）。3 轮仍不过：换路线（换基座/换 LoRA/简化构图）或暂停向用户确认，不无限抽卡。
- 留档文件放 `_work/<会话主体>/`：`model_profile.json`、`lora_plan.json`、`jobs.json`、`qa/qa_report.json`、`logs/run_log.json`、`rework.md`；记录每张的模型、LoRA+权重、参数、seed、增强节点与返工原因。