# ComfyUI 通用调用与模型参数

## 1. 脚本 `scripts/comfy_run.py`

纯标准库，运行环境 Windows 用 `py`，Linux/macOS 用 `python3`。默认地址 `http://127.0.0.1:8188`，可用全局 `--url` 或环境变量 `COMFYUI_URL` 指定（远程/云端 ComfyUI 同理）。

```bash
py <skill>/scripts/comfy_run.py health
py <skill>/scripts/comfy_run.py models --out _work/<会话主体>/models.json
py <skill>/scripts/comfy_run.py node KSampler
py <skill>/scripts/comfy_run.py workflows
py <skill>/scripts/comfy_run.py workflow "03-母版_MOSS-Image文生图.json"
py <skill>/scripts/comfy_run.py run --jobs _work/<会话主体>/jobs.json --out _work/<会话主体>/raw --dry-run
py <skill>/scripts/comfy_run.py run --jobs _work/<会话主体>/jobs.json --out "<包>/成品图_NSFW" --only 002 --force --log _work/<会话主体>/logs/run_log.json
```

- `health`：读 `/system_stats`，返回 ComfyUI 版本、Python、设备与显存（判断能否跑大模型）。
- `models`：读 `/object_info` 后汇总 `checkpoints`、`unet`、`loras`、`clips`、`vaes`、`node_availability`、`clip_loader_types`（如 `CLIPLoader.type` 可选 `flux` / `moss_image` / `qwen_image` 等），以及增强资产 `controlnet`、`upscale_models`、`ipadapter`、`clip_vision`、`instantid`、`swap_models`、`face_restore_models`、`reactor_face_models`、`sam_models`、`ultralytics` 与 `enhancement_nodes`（ReActor/InstantID/IPAdapter/ControlNet/FaceDetailer/Upscale/PoseGallery/AlekPet/LoRA Manager/MOSS 编辑节点等是否存在）。另输出 `moss_loras`、`moss_edit_loras`、`moss_control_loras` 与 `moss_edit`（`ready`、`edit_format_options`、`default_edit_format`、`edit_loras`、`control_loras`、`moss_image_clip_supported`、`skip_layer_guidance_available`）。启动时先看这些字段，再决定能不能启用增强链；节点接线与兼容性见 `enhanced-nodes.md`。
- `pose_gallery.py`：姿势库检索/下载兜底（不属于 ComfyUI API 部分，读 `anhao/ai-pose-gallery-zh` 官方 JSON，默认含全部条目/NSFW，`--sfw-only` 可收紧）：
  `py <skill>/scripts/pose_gallery.py search 坐姿 单手支撑 --angle 正面 --limit 5` / `... fetch <id> --out _work/<会话主体>/考据/pose_refs [--depth]`。
- `node CLASS`：打印该节点的 required/optional 输入、类型、默认值与枚举（搭图前必查）。
- `workflows` / `workflow PATH [--raw]`：列出并摘要查看 ComfyUI userdata 中的工作流。带 `nodes`/`links` 的是 **UI 格式**，不能 POST `/prompt`，只用来抄参数、看 `Note` 备注；`--raw` 看完整 JSON。
- `run`：批量提交 jobs；自动轮询 `/history/{prompt_id}` 并下载 `/view` 输出到 `--out`；记录日志（默认 `out/_run_log.json`，或 `--log`）。同名输出已存在时跳过，`--force` 强制重跑；`--only id1,id2` 只跑指定 id；`--dry-run` 只打印第一个 job 合并后的 API 图不提交。

在后台执行服务（Windows PowerShell）：

```powershell
Start-Process -FilePath "<ComfyUI目录>\run_nvidia_gpu.bat" -WorkingDirectory "<ComfyUI目录>"
# 轮询直到 health 返回 ok（约每 2–3 秒一次）
```

启动前先 `Test-Path` 常见位置（`D:\ComfyUI\ComfyUI_windows_portable`、`D:\ComfyUI`、`C:\ComfyUI`、用户桌面快捷方式目标），找不到就问用户路径；不要擅自下载安装 ComfyUI。

## 2. ComfyUI HTTP API 速查

| 端点 | 用途 |
|---|---|
| `GET /system_stats` | 健康检查、版本、显存 |
| `GET /object_info` / `/object_info/{Class}` | 节点定义与模型文件名枚举 |
| `GET /userdata?dir=workflows&recurse=true&full_info=true&split=false` | 列出已保存工作流 |
| `GET /userdata/workflows%2F<name>` | 读取某个工作流 |
| `POST /prompt` body `{"prompt": <API graph>, "client_id": "..."}` | 提交任务，返回 `prompt_id`；校验失败时返回 `node_errors` |
| `GET /history/{prompt_id}` | 查询结果，含 `outputs[节点id].images[{filename, subfolder, type}]` 与 `status` |
| `GET /view?filename=&subfolder=&type=` | 下载生成的图片 |

**API 图格式**：`{"<节点id>": {"class_type": "<节点类名>", "inputs": {"<输入名>": 值或 ["<上游节点id>", <输出索引>]}}}`。连线用 `[节点id字符串, 输出序号]`；字面量直接写值。文本编码节点到采样器的连线通常为 `["<positive节点>", 0]`（具体以 `/object_info` 中该模型家族默认结构为准）。

## 3. jobs.json 结构

```json
{
  "base_graph": "graph_api.json",
  "nodes": {
    "positive": "4",
    "negative": "7",
    "latent": "5",
    "ksampler": "3",
    "save": "9"
  },
  "defaults": {
    "negative": "text, watermark, lowres, bad anatomy, extra digits",
    "steps": 25, "cfg": 2.5, "sampler": "er_sde", "scheduler": "simple",
    "width": 512, "height": 768
  },
  "jobs": [
    {"id": "p01", "prompt": "...", "seed": 12345},
    {"id": "p02", "prompt": "...", "seed": 67890, "width": 768, "height": 512},
    {"id": "p08b", "prompt": "...", "seed": 24680, "overrides": {"ksampler": {"cfg": 4.0}}}
  ]
}
```

- 路径：`base_graph` 相对 jobs 文件所在目录解析；也可以命令行 `--graph 路径 --nodes-json '{"positive":"4",...}'`，此时 jobs 文件可以是纯数组（旧格式）。
- 支持字段：`id`、`prompt`（写入 positive 节点）、`negative`、`width`、`height`、`seed`（自动识别 `seed`/`noise_seed`）、`steps`、`cfg`、`sampler`/`sampler_name`、`scheduler`、`denoise`、`prefix`（`SaveImage.filename_prefix`）。
- `overrides` 可按角色名或节点 id 精确覆盖任意输入，如 `{"positive": {"text": "..."}, "3": {"cfg": 1.0}}`；角色名简称：positive/prompt、negative、latent、ksampler/sampler、save/saveimage。增强节点也走这里：把 `LoadImage` / `ReActorFaceSwap` / `IPAdapterAdvanced` / `ControlNetApplyAdvanced` 等的节点 id 写进 override 即可单格切参考图/开关换脸/改强度（先用 `--dry-run` 看合并后的图；节点 id 以 `graph_api.json` 为准）。
- 若模型用非标准节点（例如需要 `FluxGuidance`、`ModelSamplingAuraFlow`、`TextEncodeQwenImage` 等），把固定值写进 `base_graph`，或用 `overrides` 覆盖。
- 日志每条含 `id`、`status`、`path`、`files`、`seed`、`width`、`height`、`seconds`、`prompt_id`、`comfy_filename`；重跑同 id 会更新该条。

## 4. 各模型家族最小 API 图配方

搭图前必须用 `comfy_run.py node <Class>` 核对每个输入名与枚举；下列只是结构参考，节点名/输入名以本机 `/object_info` 为准。

### A. Checkpoint 一站式（SD1.5 / SDXL / Illustrious / NoobAI / Pony）

节点链：`CheckpointLoaderSimple` → `CLIPTextEncode`(正) & `CLIPTextEncode`(负) → `KSampler` ← `EmptyLatentImage` → `VAEDecode` ← `VAELoader` 同 checkpoint 或 `CheckpointLoaderSimple` 的 VAE 输出 → `SaveImage`。

- 典型参数：SDXL/Illustrious 832×1216 或 1024×1024、28–30 步、CFG 4–7、`euler_ancestral` + `normal`，负向 `lowres, bad anatomy, worst quality, low quality, watermark, text`；Pony 用 `score_9, score_8_up...` 触发词、CFG 6–7、`euler_ancestral`。
- 家族专属参数以模型卡为准（写进 `model_profile.json`）。

### B. Flux.1（dev / schnell / Krea 等）

节点链：`UNETLoader`（unet_name, weight_dtype）+ `DualCLIPLoader`（clip_name1=t5xxl, clip_name2=clip_l, type=flux）+ `VAELoader`（ae.safetensors）+ 可选 `LoraLoaderModelOnly` → `CLIPTextEncode`(正/负) → `FluxGuidance`（guidance≈3.5）→ `EmptySD3LatentImage` → `KSampler`（steps 20–28，cfg 1.0，对 scheduler 用 simple/sgm_uniform，sampler euler）→ `VAEDecode` → `SaveImage`。Flux 的 cfg 通常为 1.0，引导靠 `FluxGuidance`。

### C. Qwen-Image（及带 AuraFlow 采样节点的新模型）

节点链：`UNETLoader` + `CLIPLoader`（type 见 `clip_loader_types` 如 `qwen_image`）+ `VAELoader` → `CLIPTextEncode` → `ModelSamplingAuraFlow` / `KSampler`（CFG 2.5–4、steps 20–50，视模型卡）→ `VAEDecode` → `SaveImage`。以模型官方模板为准。

### D. MOSS-Image（本机实测过的完整 API 图示例）

```json
{
  "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "moss_image_sft_int8_convrot.safetensors", "weight_dtype": "default"}},
  "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3.5_9b_w4a8_gptq.safetensors", "type": "moss_image"}},
  "3": {"class_type": "VAELoader", "inputs": {"vae_name": "flux2-vae_small.safetensors"}},
  "4": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["2", 0]}},
  "5": {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": 512, "height": 768, "batch_size": 1}},
  "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["2", 0]}},
  "7": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["4", 0], "negative": ["6", 0], "latent_image": ["5", 0], "seed": 1, "steps": 25, "cfg": 2.5, "sampler_name": "er_sde", "scheduler": "simple", "denoise": 1.0}},
  "8": {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["3", 0]}},
  "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": "manga"}}
}
```

MOSS 官方模板要点：UNET、CLIP（`type=moss_image`）、VAE（flux2-vae_small）必须成套；默认 `er_sde` + `simple` + 25 步 + CFG 2.5；宽高须为 16 的倍数；CFG < 2 会发灰，短提示词可提到 3–4；提示词用自然语言描述并可画中英文文字（换行手动加）。`nodes` 映射：positive=4, negative=6, latent=5, ksampler=7, save=9。

### D.2 MOSS-Image Edit LoRA（锁脸/换装/换背景/参考图适配，官方模板）

- 模板：ComfyUI 模板库 `MOSS-Image: Image Edit LoRA`（本机 `image_moss_image_edit.json`）；核心节点自 ComfyUI 0.43.0 起；本机 0.46.0 已验证节点/LoRA 都在（`models` 的 `moss_edit.ready=true`）。
- **最小 API 图要点**（所有节点类名、输入名以 `node <Class>` 为准）：
  - `UNETLoader(moss_image_sft_int8_convrot, weight_dtype=default) → LoraLoaderModelOnly(moss_image_edit_lora_rank_64_bf16.safetensors, strength_model=1.0) → SkipLayerGuidanceDiTSimple(double_layers="", single_layers="22", start_percent=0.0, end_percent=1.0) → KSampler.model`
  - `LoadImage(底图) → ImageScaleToTotalPixels(lanczos, megapixels=1.0, resolution_steps=16)`，输出分别接 `GetImageSize`（其 width/height 接 `EmptyFlux2LatentImage`）以及正/负两个 `TextEncodeMOSSImageEdit` 的 `images.image_0`。
  - 多参考：第 2–4 张各自 `LoadImage → ImageScaleToTotalPixels(1.0,16) → TextEncodeMOSSImageEdit.images.image_1 / image_2 / image_3`；正/负两个编码节点接同一组图。API 图字段名是带点的字面量 `"images.image_0"`、`"images.image_1"`。
  - `CLIPLoader(qwen3.5_9b_w4a8_gptq, type=moss_image) → 正/负 TextEncodeMOSSImageEdit.clip`；`VAELoader(flux2-vae_small) → 正/负 TextEncodeMOSSImageEdit.vae（必须接）与 VAEDecode.vae`。
  - `TextEncodeMOSSImageEdit` 必填：`clip`、`prompt`、`edit_format="Moss-Image-Edit"`、`images.image_0`、`image_strength=1.0`；`vae` 在接口里是 optional 但必须接。
  - `KSampler(steps=30, cfg=4.0, sampler_name="euler", scheduler="normal", denoise=1.0)`；VAEDecode → SaveImage。负向官方值：`nsfw, worst quality, bad anatomy, watermark, jpeg artifact`。
- **jobs.json 用法**：MOSS Edit 图的 `positive`/`negative` 映射到两个 `TextEncodeMOSSImageEdit`，`latent` 映射到 `EmptyFlux2LatentImage`，`ksampler`/`save` 照常；每格只改底图/指令时，用 `overrides` 覆盖底图 `LoadImage.image` 节点与 positive/negative 文本即可（`nodes` 里补 `"base_image": "<LoadImage节点id>"` 亦可，但 run 不自动认这个名字，直接用节点 id override）。不要用普通 MOSS 文生图的 25 步/2.5/er_sde 参数。
- 完整接线、三种用法、角色定妆母版与约束见 `enhanced-nodes.md` 3.6。

### E. 挂 LoRA

- checkpoint 系：`CheckpointLoaderSimple` → `LoraLoader`（输入 `model`、`clip`、`lora_name`、`strength_model`、`strength_clip`）→ 下游 `CLIPTextEncode` 与 `KSampler` 使用 `LoraLoader` 输出。
- UNET 系：`UNETLoader` → `LoraLoaderModelOnly`（`lora_name`、`strength_model`）→ `KSampler`；CLIP 是否也需过 LoRA 看 LoRA 类型。
- 用 `models` 的 `loras` 清单确认文件名；**缺失 LoRA、base 模型、节点/增强资产：手动/半自动不得私自下载**——先列 2–4 个候选（名称｜来源｜基座｜大小｜触发词｜许可），同轮 `interaction_ask` 卡片让用户选，选中的那一个才下（绝不批量全下）；全自动可直接下最合适 1 个。优先 Civitai/HuggingFace/Liblib/ModelScope/模型或节点作者官方仓库等公开可信来源，核对基座/模型家族兼容、显存与磁盘、版本、触发词、许可与文件完整性，记录来源 URL/作者/版本/校验值；LoRA 用 `.safetensors` 放 `models/loras/`，base 模型放对应 `models/` 子目录；节点从可信官方仓库安装到 `custom_nodes/`，在 ComfyUI 虚拟环境装依赖后重启并重跑 `health`/`models` 验证。不下载来路不明或可执行文件，遇登录/验证码/付费不绕过；用户选「都不下」、安装失败或不兼容时换备用来源或回退现有方案并说明。`Lora Info (LoraManager)` / `LoRA Trigger Words (LoraManager)` 可查触发词和元数据；MOSS 只能挂 MOSS 专用 LoRA，SDXL LoRA 不能跨家族用。

### F. 增强节点链（按需，详见 `enhanced-nodes.md`）

- **跨模型后处理**：ReActor 换脸/修脸（`VAEDecode → ReActorFaceSwap → SaveImage`，`LoadImage` 提供权威脸参考：官方/实机截图/可信解包建模）、`ImageUpscaleWithModel` 放大；可以直接塞进任意家族 API 图的 VAEDecode 后面，只用改 `jobs` 的 `overrides` 开关。
- **SDXL 专用前置/并行**（本机 `One obsession_1.55_noobAi` / `OneObsession 24`）：`IPAdapterAdvanced`（权威立绘/实机建模/服装参考，官方或可信解包建模均可）、`InstantID`（权威正脸，provider CPU 省显存）、ControlNet Union SDXL（`LoadImage/PoseGalleryNode → DWPreprocessor → SetUnionControlNetType(type=openpose) → ControlNetApplyAdvanced`）、`FaceDetailer`、`UltimateSDUpscale`。
- **MOSS 不接** SDXL 的 ControlNet/IPAdapter/InstantID；MOSS 锁脸/参考图适配走 `moss_image_edit_lora_rank_64_bf16` + `TextEncodeMOSSImageEdit`（同帧锁脸、换装/换背景、角色定妆母版见 `enhanced-nodes.md` 3.6）；姿势/轮廓可用 `MOSSImageControl` + `moss_image_color_depth_control`（只控构图不锁脸）；ReActor 后处理注意纯动漫脸可能 `Cannot detect any Target`；普通 img2img 不锁脸。所有增强先 `node <Class>` 核对输入名，再做 `--dry-run` 单格验证。

## 5. 官方推荐参数怎么查

1. **模型官方发布页**：Civitai / HuggingFace 模型卡 / 作者 Liblib 页 / 官方仓库 README 的 “Recommended settings / Usage / Sampler settings”。记录 URL。
2. **官方 ComfyUI 模板/文档**：ComfyUI 官方示例工作流、模型作者提供的 ComfyUI 工作流或 `Note` 节点；本机已保存工作流用 `workflow` 查看 `Note` 内容。
3. **本机已有同模型工作流**：用户自己保存的母版（如 `00-母版_*.json`、`03-母版_MOSS-Image文生图.json`）——直接读取其 sampler/steps/cfg/分辨率，标 `source: local-workflow`。
4. **无官方信息时**：节点默认值或社区通用值，必须标注 `source: fallback-non-official`，先出 1 张示意图/小样验证不崩再批量。

写进 `_work/<会话主体>/model_profile.json` 的字段：

```json
{
  "family": "MOSS-Image",
  "files": {"unet": "...", "clip": "...", "clip_type": "moss_image", "vae": "...", "lora": null},
  "recommended": {"steps": 25, "cfg": 2.5, "sampler": "er_sde", "scheduler": "simple", "denoise": 1.0, "width": 512, "height": 768, "width_multiple": 16},
  "prompt_language": "natural language / zh+en",
  "negative_recommended": "...",
  "source": ["https://...", "user workflow: 03-母版_MOSS-Image文生图.json"]
}
```

## 6. 故障排查

| 报错 / 现象 | 原因 | 处理 |
|---|---|---|
| `Prompt rejected: node_errors` | 节点输入名错、模型文件名不在枚举、连线类型不匹配、缺必填输入 | 读返回的 `node_errors` 逐节点修；用 `node <Class>` 对照输入名与枚举；模型文件名直接复制 `models` 输出 |
| `base graph must be API-format JSON` | 拿了 UI 工作流当 API 图 | 换成 API 图；UI 工作流只用 `workflow` 摘要抄参数 |
| `Cannot reach ComfyUI` | 服务没开、端口不是 8188 | 启动 ComfyUI 或 `--url` 指定地址 |
| 等 history 超时 | 首次加载模型慢、显存不足、队列卡住 | 提高 `--timeout`；查 ComfyUI 控制台日志；降分辨率/换更小模型 |
| 输出纯黑/发灰/噪点 | VAE 不配套、CFG 过低/过高、steps 为 0、sampler 不匹配 | 核对官方 VAE 与 CLIP type；用官方推荐 CFG/steps |
| 画面尺寸被报错 | 宽高不符倍数 | 改成模型要求的倍数（SD 系 8/64，Flux/MOSS 系 16/64） |
| 出图没有 `SaveImage` 输出 | 图里缺输出节点 | 补 `SaveImage` 并在 `nodes.save` 指向它 |
| 同一 prompt 每张细节漂移大 | 采样器随机性 + 无固定角色描述 | 每格复制同一 anchor、固定风格；必要时固定 seed 只改动作词、加角色 LoRA |

## 7. 多模型混用注意

- 不同家族的 API 图不通用：换模型 = 换 `base_graph.json` 并更新 `jobs.json` 的 `base_graph`、`nodes`、`defaults`（或另建 `_work/<会话主体>/jobs_<模型名>.json`）。
- 同一项目跨模型对比时，保持 `anchors.json`、分镜与拼页脚本不变，只切图与 jobs；流程文档里写明每格所用模型。
- 如果模型只支持英文提示词（SD 系常见），保持 anchor 与风格句英文；支持自然语言的模型（MOSS、Qwen-Image、Flux 等）可直接用中英混合，但同一角色的 anchor 仍保持原文不变。
- 负向词：部分模型（Flux、MOSS 等）对负向不敏感或忽略，禁画项优先通过正向描述规避（写“无角、短发双马尾”而不是仅靠 negative）。