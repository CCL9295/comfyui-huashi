---
name: comfyui-image-generation
description: 用本地或远程 ComfyUI 做单张/批量文生图、图生图/参考图编辑、模型对比与增强节点装配的通用生图技能。覆盖环境与模型/节点检测、模型官方推荐参数与 API 图搭建、模型感知提示词优化（model-aware-image-prompt-engineer、Scene Compiler 草稿辅助）、增强节点（IPAdapter/InstantID/ControlNet/FaceDetailer/ReActor/Upscale/PoseGallery、MOSS Edit LoRA 锁脸/换装）、参考资产与姿势库、质检返工与交付。用户说“生图 / 跑一张图 / 用 ComfyUI 出图 / 复刻官方样图 / 模型对比 / 给图加参考或换脸 / 优化生图提示词 / 做示意图 / 批量出图”时使用；漫画分页、分镜、排版、打包交付改用 `comfyui-comic-production`。
---

# ComfyUI 通用生图

用 ComfyUI 稳定生成单张或批量图片，并确保模型参数、提示词、参考资产与增强链都可追溯。**仅问答模式**：用户只问流程、模型、概念时直接回答，不启动项目、不调用 ComfyUI。

## 资源索引（按需读取）

- `references/comfyui-connect.md`：`scripts/comfy_run.py` 用法、ComfyUI API、各模型家族 API 图配方、官方参数查法、故障排查。
- `references/prompt-optimization.md`：**写任何 prompt 前必读**。模型感知提示词规则、OneObsession v16/v24 官方设置与画师/质量词顺序、防泄漏词、Scene Compiler 用法。同时读取已安装的 `model-aware-image-prompt-engineer/SKILL.md` 及对应 `references/model-cards-open-local.md` 模型卡，按目标模型家族路由后再写。
- `references/enhanced-nodes.md`：**扩展工作流前必读**。本机增强节点/资产检测结果、按模型兼容性、IPAdapter/InstantID/ControlNet/FaceDetailer/ReActor/Upscale/姿势库/MOSS Edit 接线与启用规则。
- `references/autopilot-self-check.md`：**全自动模式必读**。用户选择全自动，或说“去睡觉了 / 不想再看 / 全权负责 / 别问我了”时跳过中间展示与提问，按“角色身份、画风、背景故事/背景图”三硬门 + 扩展自检清单内部核对并留档；漫画与 NSFW 技能共用。
- `scripts/comfy_run.py`：ComfyUI 健康检查、模型/节点/增强资产查询、工作流摘要、批量提交 jobs。
- `scripts/pose_gallery.py`：姿势参考库检索与参考图下载（读取 `anhao/ai-pose-gallery-zh` 官方数据，默认含全部条目/NSFW，`--sfw-only` 可收紧；本机已装节点时优先用 `PoseGalleryNode`/`CharacterRecipeNode`，脚本作为兜底）。

## 标准流程

### 1. 检测环境（每次任务先做）

运行 `python <skill>/scripts/comfy_run.py health` 与 `models`（ComfyUI 未启动先尝试启动，找不到再问；**缺失 LoRA、base 模型、节点/增强资产均可自动搜索下载安装到本机 ComfyUI 对应目录**，须核对兼容性/许可/完整性并记录来源）。读取并简短告知用户：

- 可用 checkpoint / unet / clip / vae / lora、显存与设备情况；
- `enhancement_nodes` 与资产（`controlnet`、`ipadapter`、`clip_vision`、`instantid`、`swap_models`、`face_restore_models`、`sam_models`、`ultralytics`、`upscale_models`）；
- `moss_edit`（`ready` / `edit_loras` / `control_loras` / `edit_format_options`）与姿势库节点（`PoseGalleryNode` / `CharacterRecipeNode`）。

缺失的增强不影响基础出图，跳过并说明即可。

### 2. 明确目标与参数口径

- 先确认：出图目标/画面描述、使用模型、画风、尺寸/比例、单张还是批量、是否需要参考图/姿势/换脸/放大、输出目录；能从上下文确定的不要重复问。
- **参数默认采用模型与节点的官方推荐/默认值**，不逐项追问 steps/cfg/sampler/尺寸；用户主动调整时记录到 profile/overrides，并确认是全局调整还是单图覆盖。
- 官方推荐=**不挂 LoRA**；社区样图 LoRA 仅在用户明确要求对比时启用，并记录来源与权重。

### 3. 模型档案与 API 图

- 读 `references/comfyui-connect.md`；用 `comfy_run.py node <Class>` 核对节点输入名与枚举，用 `workflow <名称>` 查看本机母版工作流参数。
- 在工作目录写 `model_profile.json`：模型文件、家族、steps/cfg/sampler/scheduler/denoise、推荐分辨率、提示词语言、触发词、官方负向、来源 URL 或本机工作流名；无官方信息标 `fallback-non-official`。
- 写 API 格式基础图 `graph_api.json`：必须是 `{"1": {"class_type": ..., "inputs": ...}}`；带 `nodes`/`links` 的 UI 工作流不能 POST `/prompt`。
- 批量任务写 `jobs.json`（`base_graph`、`nodes` 映射 positive/negative/latent/ksampler/save、`defaults`、`jobs`），先 `--dry-run` 验证合并图再提交。

### 4. 参考资产与增强节点（按需启用）

- 读 `references/enhanced-nodes.md`，以现场 `models` 检测为准，不硬编码旧快照。
- **兼容性铁律**：SDXL 系 checkpoint（如 `One obsession_1.55_noobAi` / `OneObsession 24`）可用 ControlNet Union SDXL、IPAdapter Plus/Face、InstantID、FaceDetailer、UltimateSDUpscale、ReActor 后处理与 `ImageUpscaleWithModel`；**MOSS-Image 不接 SDXL 的 ControlNet/IPAdapter/InstantID**，只用原模型 + MOSS 专用 LoRA（`moss_image_edit_lora_rank_64_bf16` 编辑 LoRA、`moss_image_color_depth_control` 深度控制 LoRA）、ReActor 后处理（纯动漫脸可能检测失败）与 `ImageUpscaleWithModel`。
- **MOSS 锁脸/参考图适配**（`moss_edit.ready=true`）：`LoadImage → ImageScaleToTotalPixels(lanczos, 1.0 MP, 16) → images.image_0`（其他参考 `image_1..`，最多 4 张）；正负编码节点接同一组图与同一个 `VAELoader(flux2-vae_small)`；`UNETLoader → LoraLoaderModelOnly(1.0) → SkipLayerGuidanceDiTSimple(single_layers="22",0→1) → KSampler(30步, CFG 4.0, euler, normal, denoise 1.0)`；`edit_format` 两个编码节点都为 `Moss-Image-Edit`；负向 `nsfw, worst quality, bad anatomy, watermark, jpeg artifact`。普通 `04-母版_MOSS-图生图` denoise 0.6 不是锁脸。详细三种用法见 `enhanced-nodes.md` 3.6。
- **角色一致性**（按需，不堆叠）：SDXL 优先 `IPAdapterAdvanced`（weight 0.5–0.8 保画风）或 `InstantID`（强身份，provider 用 CPU）；仍不行再用 ReActor 修脸（只对“其他都对、只有脸错”的图开 `enabled`，旧图入废稿）；崩眼/小脸用 FaceDetailer（SDXL，denoise 0.35–0.45，6GB 用 guide_size 512/max_size 1024）；最终用 `ImageUpscaleWithModel`（`RealESRGAN_x4plus_anime_6B` 优先）或 UltimateSDUpscale。
- **姿势参考**：优先已安装的 `PoseGalleryNode`/`CharacterRecipeNode`；未装用 `scripts/pose_gallery.py search/fetch` 或在线站点兜底。姿势图只约束骨架/构图，不覆盖角色服装/发型/画风；成人向参考只用于成年角色。
- **记录与回退**：profile/jobs 记录增强节点、权重、参考图；增强导致画风跑偏、OOC、瞳色/刘海/服装变化或塑料化 → 弃用该增强，回退纯 anchor/纯文本流程。

### 5. 写提示词与生图

- 先读 `references/prompt-optimization.md` 与 `model-aware-image-prompt-engineer` 对应模型卡，再写 prompt；OneObsession v16（NoobAI 系）/v24（Illustrious 系）按“主体/人数/角色 anchor → 服饰/关键道具 → 动作/表情/景别 → 场景/光照/镜头 → 材质/肤质 → 短画风词 → 质量词”顺序写；关键动作/服饰用 `(tag:1.2)` 加权；避开已知泄漏词（`rose pink`→紫玫瑰、`wing rings`→戒指、`circular lens lights`→光环、`hands empty`→张掌）。
- **Scene Compiler 节点只作草稿辅助**：本机已装 `ComfyUI-Scene-Compiler`（需 Ollama `qwen4b-uncensored:latest`）；只用于纯文生图新场景编译 Illustrious tag 草稿，输出需按 `prompt-optimization.md` 复核补齐后再用，不替代 anchor/参考图主链路。
- 写词后核对：角色/服装/道具/瞳色/人数、画风模型是否匹配、负向是否覆盖禁画项；单图先跑无增强或必要增强验证，再批量。
- 运行：`python <skill>/scripts/comfy_run.py run --jobs <jobs.json> --out <输出目录> [--only <id>] [--force] --log <run_log.json>`；超时查日志、降分辨率或减少并发，不要盲目重试。
- **输出不落 `<输出根目录>` 根目录表层**：默认输出根目录为桌面 `ComfyUI出图`（示例：`C:\Users\<用户名>\Desktop\ComfyUI出图`，按本机实际路径替换），jobs 里每个 job 的 `prefix`（SaveImage `filename_prefix`）必须写成带子目录的形式，如 `<对应包名>/原始输出/<名字>` 或 `<对应包名>/<名字>`，让 ComfyUI 的原始输出直接进对应套图/漫画文件夹；`--out` 也指向该包。漫画图同样落各自漫画项目文件夹，不散在表层。

### 6. 质检与返工

- 逐张检查：角色/服饰/易混特征、手与肢体、多余人/重影、裁头、乱码/水印、场景与时段、画面叙事与用户要求。
- **返工顺序（先便宜后重）**：改 prompt/negative/seed → 角色脸/服装不稳加 IPAdapter 或 InstantID（仅 SDXL，先单图）→ 姿势不对加 ControlNet Union（仅 SDXL）或换姿势参考/改动作文字 → 只有脸错其余都对试 ReActor 修脸（二次元脸变塑料就弃用）→ 崩眼/小脸试 FaceDetailer（SDXL，denoise 0.35–0.45）→ 选定图后再放大。
- 每次返工把用了什么节点/模型/权重记录到 `rework.md` 与 `model_profile.json`；被弃用旧图移 `discarded/`，不混入成品；增强后仍 OOC 则回退原方案。

### 6.5 生图前特征清单与可见性审查（防“审查丢失”硬门）

- **先建清单再写 prompt**：从官方立绘/实机截图/可信解包建模逐项列出该角色该形态的全部视觉特征：发型发色、瞳色/瞳型、头饰/耳饰、脸/身体标志、上身服饰层次、手臂/手套、躯干包覆、腿部/丝袜、鞋、披风/翅膀/尾巴/武器、配色与纹样。每项标 `必见`、`仅全身/大腿以上可见` 或 `画内不可见也需在设定中保留`。
- **构图必须匹配必见特征**：有全身包覆型特征（黑色半透明紧身衣/连体衣、黑丝袜、长手套、腿环、纹身、身体印记）时，不得用遮掉该部位的半身/胸口特写冒充角色示意图；至少一张必须拍到该部位（全身或至少大腿以上），否则直接判“特征不可见=未通过”。
- **出图后逐项打勾**：`可见且正确` / `可见但错误` / `画外不可见`。不得把“画外不可见”写成“已通过”；关键特征丢失或错误时先改构图、prompt、negative 重画，不靠二次局部修补或记忆补完。
- **伪装/真身等形态分开建清单**：同一角色的不同形态不能共用一份特征清单；`anchors.json` 中写入 `feature_manifest` 与 `visibility_requirements`，后续每格原样复用。

### 6.6 与官设/设定不符时的排查顺序（先查提示词冲突，不先怪 LoRA）

出现“图与官设/设定不符”（漏特征、衣服画错、多露/少露、颜色或层次不对）时，**必须按以下顺序逐项排查，禁止跳过前四项直接归因 LoRA 或二次修图**：

1. **正向冲突词**：目标要求包覆的部位，是否同时写了暴露/相反穿法词（如要求胸口黑丝包覆，却写 `strapless, bare upper chest, collarbone, cleavage, off-shoulder, low-cut, sweetheart neckline`；要求长裙却写 `short skirt`）；发现后先删冲突词。
2. **包覆词层级/语义错误**：是否写成 `under the gown`、`inner layer` 被模型降级为不可见内衬；是否只写 `bodysuit` 没写 `covering chest/legs`、没写高领/封闭领口；改为“外层可见、覆盖部位明确”的表述。
3. **负向误杀**：负向是否排除了需要的东西（`full body, distant shot, wide shot, sheer clothing, see-through clothing`；要画裸足却保留 `barefoot`；要画露肩却保留 `off-shoulder` 等）。
4. **构图/权重稀释**：半身/胸口特写是否裁掉必见特征；包覆词权重是否被 `full body`、翅膀、背景、胸围词压过；是否缺少 `chest fully encased` 这类闭合表述。
5. **LoRA/底模默认先验**：前四项都排除后，才判断 LoRA 自带的默认服装（抹胸、露胸、短裙、开衩）把服装拉回默认；处理顺序为先把覆盖词加权/改封闭领口，再逐步降低 LoRA 权重（如 0.86→0.68），最后才换 LoRA/底模。
6. **模型能力上限**：仍不行再换模型、加 ControlNet/IPAdapter 或改构图重画。

- **生图前冲突扫描**：把目标“要包的部位/要露的部位”各列一列，目标为包覆的部位不得残留任何暴露词；`under/inside` 必须改成“穿在外层/可见”表述；再检查负向是否误杀。每轮重画先删冲突、再补正向、再补负向，最后才调 LoRA 权重。
- **用户明确要求优先于官设露肤**：用户指出“胸口应有黑丝包覆”时，官设的抹胸/露胸先验必须让位于用户要求；对照官设只用于确认内层/外层/纹样位置，不得拿官设顶回用户。
- **返工记录**：每次不符必须在日志/核对文件写 `mismatch_root_cause`：`prompt_conflict` / `negative_kill` / `wording_layer` / `framing` / `weight_dilution` / `lora_prior` / `model_limit`；用户指出不符时先标根因再动手，禁止未排查就修脸/局部重绘。

### 7. 交付

- 按用户指定目录交付最终图；同时给出所用模型、关键参数/seed、LoRA/增强节点来源与权重、原图路径；批量任务附 `jobs.json`、`model_profile.json` 与运行日志。
- 用户要漫画分页/分镜/气泡排版/三文件夹归档时，转用 `comfyui-comic-production`，不要在本 skill 里临时拼页。

## 硬规则

1. 每次任务先运行 `comfy_run.py health` 与 `models`，简短报告可用模型/显存/增强；**缺失 LoRA、base 模型、节点/增强资产均可自动搜索下载安装到本机 ComfyUI 对应目录（优先官方/公开可信来源，记录来源 URL/作者/版本/触发词/许可/校验值并校验文件完整性；节点安装后重启并重新检测；失败或不兼容时改用现有最接近方案或纯 prompt 兜底并说明）**。
2. 参数默认全部用模型官方推荐；用户要求调整时记录并区分全局/单图；官方推荐不挂 LoRA 的模型默认不挂；角色/主题缺 LoRA 或用户明确要求时可搜索下载并启用社区 LoRA，记录来源、版本、触发词与权重。
3. 写任何 prompt 前必读 `references/prompt-optimization.md` 与 `model-aware-image-prompt-engineer` 对应模型卡；光辉/NoobAI 系主体与 anchor 先行、画风/画质后置且不堆叠。
4. 增强节点按需启用、先单图验证后批量：SDXL 才接 ControlNet/IPAdapter/InstantID，MOSS 走 MOSS 专用 LoRA 与兼容后处理；MOSS Edit 固定 `edit_format=Moss-Image-Edit`、LoRA 1.0、CFG 4.0、30 步/euler/normal、denoise 1.0、SkipLayer 单层 22、正负编码节点同图同 VAE。
5. **缺失 LoRA、base 模型、节点/增强资产均允许自动搜索下载安装**到本机 ComfyUI 对应目录：优先官方/公开可信来源与 `.safetensors`/`.gguf` 等安全格式，核对模型家族/基座/显存/磁盘兼容性、版本/触发词/许可与文件完整性，记录来源 URL/作者/版本/校验值；节点从可信官方仓库安装到 `custom_nodes/`，核对依赖与兼容性，重启并重新 `health`/`models` 验证；不下载来路不明或可执行文件，遇登录/验证码/付费不绕过，失败用现有方案兜底并说明。不用未经授权的真人脸做 ReActor；参考图/姿势图不混入成品目录。
6. 所有模型档案、提示词、jobs、返工记录与运行日志留档在工作目录，不只留在对话里。
7. 用户选择“全自动”，或明确说“不想再看 / 去睡觉了 / 全权负责 / 别问我了”时按 `references/autopilot-self-check.md` 执行：不展示中间过程、不提问、不等确认，但必须完成三硬门（角色身份一致、画风一致、背景故事/背景图一致）+ 扩展自检并写决策与自检报告，失败品不进成品。
8. **角色特征清单与可见性审查**：角色示意图/正片生图前必须先建特征清单；连体衣、黑丝袜、手套、纹身、身体印记等包覆型特征必须在画面中可见，画外不可见按未通过处理，不得跳过审查；关键特征丢失时改构图或提示词重画，不靠二次局部修补。
9. **与官设不符先查提示词冲突**：图片与官设/设定不符时，必须先按 6.6 节顺序检查正向冲突词、包覆词层级、负向误杀、构图/权重，前四项排除后才能归因 LoRA/底模先验；禁止未做提示词冲突扫描就断言“LoRA 问题”或直接局部修图；用户明确要求优先于官设露肤先验。