# 增强节点、参考图与姿势库（按本机检测结果启用）

> 使用前必须先运行 `comfy_run.py models` 看 `enhancement_nodes` 与资产列表；本文件记录 2026-12-19 的本机快照和接线规则。缺失的增强节点/资产按 SKILL 底线第 3 条处理（手动/半自动先列候选 + 卡片让用户选，选中才下；全自动直接下），记录来源/版本/许可/校验值，装后重启并重新检测；不兼容或安装失败时跳过对应增强并说明。
> 原则：**先用原生节点，增强只在不破坏画风与用户要求时启用**；任何增强管线先跑 1 张示意图/单格验证，再批量。参数默认用节点默认/官方推荐；用户要调参按主 SKILL 的“全部 or 某一张，单张仅手动/半自动”规则。

## 1. 本机已检测到的增强节点（2026-12-19）

| 用途 | 节点包 | 关键节点 | 本机模型/权重 |
|---|---|---|---|
| 换脸/修脸 | `ComfyUI-ReActor` | `ReActorFaceSwap`、`ReActorFaceSwapOpt`、`ReActorRestoreFace`、`ReActorFaceBoost`、`ReActorBuildFaceModel`、`ReActorLoadFaceModel`、`ReActorFaceSimilarity` | `inswapper_128.onnx`、`codeformer-v0.1.0.pth`、`GFPGANv1.4.pth`；检测器 `retinaface_resnet50` 等 |
| 脸部重绘 | `ComfyUI-Impact-Pack` | `FaceDetailer`、`FaceDetailerPipe`、`UltralyticsDetectorProvider`、`SAMLoader` | `bbox/face_yolov8m.pt`、`bbox/hand_yolov8s.pt`、`segm/person_yolov8m-seg.pt`、`sam_vit_b_01ec64.pth` |
| 角色身份参考 | `ComfyUI_InstantID` | `InstantIDModelLoader`、`InstantIDFaceAnalysis`、`ApplyInstantID`、`ApplyInstantIDAdvanced` | `instantid/ip-adapter.bin`、`controlnet/instantid-controlnet.safetensors`、`insightface/models/antelopev2/*`（**仅 SDXL**） |
| 角色/服装/画风参考 | `ComfyUI_IPAdapter_plus` | `IPAdapterModelLoader`、`IPAdapterUnifiedLoader`、`IPAdapterAdvanced`、`IPAdapterFaceID` | `ipadapter/ip-adapter-plus_sdxl_vit-h.safetensors`、`ipadapter/ip-adapter-plus-face_sdxl_vit-h.safetensors`、`clip_vision/CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors`（**SDXL**） |
| 姿势/线稿/深度控制 | `comfyui_controlnet_aux` + 本机 ControlNet | `DWPreprocessor`、`OpenposePreprocessor`、`AIO_Preprocessor`、`AnimeLineArtPreprocessor`、`DepthAnythingV2Preprocessor`、`ControlNetLoader`、`SetUnionControlNetType`、`ControlNetApplyAdvanced` | `controlnet/controlnet-union-sdxl-1.0.safetensors`（SDXL Union）、`controlnet/instantid-controlnet.safetensors`（InstantID 专用） |
| 放大 | `ComfyUI_UltimateSDUpscale` | `UltimateSDUpscale`、`UpscaleModelLoader`、`ImageUpscaleWithModel` | `upscale_models/RealESRGAN_x4plus_anime_6B.pth`、`4x-UltraSharp.pth`、`4x_foolhardy_Remacri.pth`、`4x_NMKD-Siax_200k.pth`、`RealESRGAN_x4plus.pth` |
| 手工姿势/草图（仅 UI） | `ComfyUI_Custom_Nodes_AlekPet` | `PoseNode`、`PainterNode` | 画布手工摆姿势/涂草图；输出 IMAGE/MASK 可接 ControlNet 预处理 |
| LoRA 辅助 | `ComfyUI-Lora-Manager` | `Lora Info (LoraManager)`、`LoRA Trigger Words (LoraManager)`、`Lora Loader (LoraManager)` | 查触发词/元数据；自动化 jobs 仍可用标准 `LoraLoader`/`LoraLoaderModelOnly` |
| 姿势/服装/人像参考库 | 外部 `anhao/ai-pose-gallery-zh`（安装于 `custom_nodes/ai-pose-gallery-zh`，约 1.12GB） | `PoseGalleryNode`、`CostumeGalleryNode`、`PortraitGalleryNode`、`CharacterRecipeNode` | 重启后 4 节点检测为 true，本地路由数据约 pose 1,439 / costume 3,224 / portrait 1,499；在线站点与 `scripts/pose_gallery.py` 保留为兜底 |
| MOSS 图像编辑/锁脸 | ComfyUI 原生核心节点 + `moss_image_edit_lora_rank_64_bf16` | `TextEncodeMOSSImageEdit`、`SkipLayerGuidanceDiTSimple`、`ImageScaleToTotalPixels`、`GetImageSize`、`EmptyFlux2LatentImage`、`LoraLoaderModelOnly` | `moss_edit.ready=true`；`edit_loras` 含 `moss_image_edit_lora_rank_64_bf16.safetensors`，`control_loras` 含 `moss_image_color_depth_control.safetensors`；官方模板 `image_moss_image_edit.json`（3.6） |

> `ComfyUI-Prompt-Assistant`（提示词小助手）需要 UI 内配置云端 API/Ollama，属于可选人工辅助，不是流水线依赖；不要把它写进自动 jobs。
>
> **可选节点：`ComfyUI-Scene-Compiler`（确定性 Illustrious 提示词编译器；不自动启用）**：
> - 节点（category `Scene Compiler`）：`SceneCompilerConfiguration`（Configuration：`analyzer_model` 默认 `llama3`，需改成你本机 Ollama 实际可用的模型如 `qwen4b-uncensored:latest`；输出 config/knowledge_base）、`SceneCompilerAnalyzer`（Scene Analyzer：`natural_language` + config → scene）、`SceneCompilerValidator`（Scene Validator）、`SceneCompilerResolver`（Resolver：scene + knowledge_base + config → prompt）、`SceneCompilerDebugViewer`（Debug Viewer）。
> - 接法：`Configuration.config → Analyzer/Validator/Resolver`，`Configuration.knowledge_base → Resolver`；`Analyzer → Validator → Resolver → prompt`。依赖 Ollama（默认 `http://127.0.0.1:11434`，按本机实际路径启动），仅做“纯文生图新场景 → 合法 Danbooru tag 草稿”；**不能替代角色 anchor/参考图/IPAdapter**，不用于参考转绘主链路。使用细则与官方模型参数见 `prompt-optimization.md`。

## 2. 按基础模型选择（不要跨家族硬接）

| 基础模型 | 可用的增强 | 不要接 |
|---|---|---|
| **SDXL 系 checkpoint**（本机 `One obsession_1.55_noobAi` / `OneObsession 24`） | ControlNet Union SDXL（姿势/深度/线稿）、IPAdapter Plus / Plus Face、InstantID（仅 SDXL）、FaceDetailer、UltimateSDUpscale、`ImageUpscaleWithModel`、ReActor 后处理 | 把 SDXL ControlNet/IPAdapter/InstantID 接到 MOSS/Flux 图上 |
| **MOSS-Image（UNET + qwen3.5 CLIP + flux2 VAE）** | 原模型 + MOSS 专用 LoRA；**锁脸/参考图适配走 `moss_image_edit_lora_rank_64_bf16` + `TextEncodeMOSSImageEdit`（见 3.6）**；`MOSSImageControl` + `moss_image_color_depth_control` 控制姿势/轮廓/色区（不锁脸）；ReActor 作像素级后处理（先无 restore 试，别默认 CodeFormer，纯动漫脸可能检测失败）；`ImageUpscaleWithModel` 放大；姿势参考转为文字/人工看图 | SDXL 的 `ControlNetLoader` 模型、IPAdapter、InstantID（架构不兼容）；OpenPose 骨架 MOSS 不认；普通 img2img（denoise 0.6）或纯文本 anchor 不能锁脸；不要指望 `UltimateSDUpscale`/`FaceDetailer` 直接套 MOSS，除非先在示意图验证通过 |
| **任意已生成图片（跨模型通用）** | ReActor 换脸/修脸、`ImageUpscaleWithModel`、`ReActorRestoreFace`、`ReActorFaceSimilarity` 诊断 | 用 ReActor 改整张画风；用 CodeFormer 过度恢复导致“塑料写实脸” |
| **外部参考库** | 姿势白模/深度图、`PoseGalleryNode` 输出、`PoseNode`/`PainterNode` 草图 → 用于 SDXL ControlNet；用于 MOSS 时仅作文字/视觉参考 | 把参考图的服装/发型/画风当官方设定写进角色 anchor |

## 3. 接线配方（节点输入/输出名以 `comfy_run.py node <Class>` 为准）

### 3.1 ReActor：生成后面部修正（跨模型可用）

- 基础链：`VAEDecode → ReActorFaceSwap.input_image`；权威正脸图（官方/实机截图/可信解包建模）经 `LoadImage` 或 `ReActorLoadFaceModel` 接到 `source_image` / `face_model`；`ReActorFaceSwap` 输出第 0 个 `SWAPPED_IMAGE` → `SaveImage`。
- `ReActorFaceSwap` 必填：`enabled=true`、`swap_model=inswapper_128.onnx`、`facedetection=retinaface_resnet50`、`face_restore_model`（先 `none`，二次元崩风格时试 `codeformer` 但 `face_restore_visibility` 0.3–0.6）、`face_restore_visibility`、`codeformer_weight`、`detect_gender_input/source=no`、`input_faces_index`、`source_faces_index`、`console_log_level`；可选 `source_image` 或 `face_model` 二选一。
- 双人同框：串两个 `ReActorFaceSwap`（第一个换角色 A，第二个换角色 B），用分镜指定的 `input_faces_index`/`source_faces_index`（顺序可用 `ReActorOptions` 的 `input_faces_order` 如 large-small/left-right 控制）；先在示意图确认索引对应哪张脸。
- 多张权威参考：`ReActorBuildFaceModel(images=..., face_model_name="charA", compute_method=Mean)` 保存后 `ReActorLoadFaceModel` 复用；`ReActorFaceSimilarity(image1=成品, image2=权威参考)` 只用于诊断，不是硬性指标。
- 建议把 ReActor 节点放进基础图并默认 `enabled=false`，只对“脸错但身体/场景/构图都对”的格子用 `overrides` 单格打开，旧图移 `_work/<会话主体>/discards/<类别>/<成品名>/`：
  ```json
  {"id": "p08b", "prompt": "...", "overrides": {
     "13": {"image": "charA_face.png"},
     "14": {"enabled": true, "input_faces_index": "0", "source_faces_index": "0"}
  }}
  ```
  其中 `13` 是 `LoadImage`，`14` 是 `ReActorFaceSwap`（节点 id 随图变化，先 `--dry-run` 确认）。
- 来源用权威参考（官方立绘、游戏内实机建模/截图、可信解包建模/截图，或用户授权的虚构角色参考；同人二创不当设定）；不要用于未经授权的真人换脸。ReActor 对二次元脸的融合度有限，若换完变“写实塑料脸”或瞳色/刘海不对，弃用并回退 anchor/LoRA 方案。

### 3.2 InstantID：SDXL 身份一致性（仅 SDXL checkpoint）

- 链：`CheckpointLoaderSimple → InstantIDModelLoader(instantid_file=ip-adapter.bin) + InstantIDFaceAnalysis(provider=CPU 优先，6GB 省显存) + ControlNetLoader(control_net_name=instantid-controlnet.safetensors) + LoadImage(权威正脸) + CLIPTextEncode(正/负) → ApplyInstantID(instantid, insightface, control_net, image, model, positive, negative, weight≈0.6–0.8) → 输出 MODEL/positive/negative 接 EmptyLatentImage→KSampler→VAEDecode→SaveImage`。
- 需要更细控制用 `ApplyInstantIDAdvanced`（`ip_weight`、`cn_strength`、`noise`）。CFG 按官方建议压低到约 4–5；分辨率避开标准 1024×1024（如 1016×1016）减少水印。
- 脸型/姿势会跟随参考图关键点；如需不同姿势，把姿势图接到 `image_kps`。二次元画风可能被拉向写实，先示意图对比；不像就回退 IPAdapter Plus Face 或纯 anchor。

### 3.3 IPAdapter Plus：角色发型/服装/画风参考（SDXL）

- 链：`CheckpointLoaderSimple.model → IPAdapterModelLoader(ipadapter_file=ip-adapter-plus-face_sdxl_vit-h.safetensors 或 ip-adapter-plus_sdxl_vit-h.safetensors) + LoadImage(权威立绘/实机建模/服装图) + 可选 CLIPVisionLoader(clip_name=CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors) → IPAdapterAdvanced(model, ipadapter, image, weight≈0.5–0.8, weight_type="ease in-out"/"style transfer"/"composition", combine_embeds/start_at/end_at/embeds_scaling 用默认) → 输出 MODEL 接 KSampler`。也可用 `IPAdapterUnifiedLoader` 预设 `PLUS (high strength)` / `PLUS FACE (portraits)`（文件名已匹配，自动带 CLIP Vision）。
- `image` 只放裁剪清楚的权威正脸/全身立绘/游戏内建模截图（官方或可信解包建模均可；避免拼图/同人二创）；weight 过高会抢走动作/场景，先 0.5 试；`IPAdapterUnifiedLoaderFaceID`/`IPAdapterFaceID` 需 insightface + FaceID 模型（本机未装 FaceID 权重），暂不使用。

### 3.4 ControlNet 姿势/线稿/深度（SDXL Union）

- 预处理：`LoadImage(姿势参考)` 或 `PoseGalleryNode.姿势图` → `DWPreprocessor`（DWPose，手部/身体/面部，默认开）或 `OpenposePreprocessor` → 得到骨架 hint `IMAGE`；也可 `DepthAnythingV2Preprocessor` / `AnimeLineArtPreprocessor` 得深度/线稿 hint。
- 应用：`ControlNetLoader(control_net_name=controlnet-union-sdxl-1.0.safetensors) → SetUnionControlNetType(control_net, type=对应类型)` → `ControlNetApplyAdvanced(positive, negative, control_net, image=hint, strength≈0.5–0.8, start_percent=0, end_percent≈0.8–1.0)` → 输出的 pos/neg 接 KSampler。
- `SetUnionControlNetType.type` 可选：`auto`、`openpose`、`depth`、`hed/pidi/scribble/ted`、`canny/lineart/anime_lineart/mlsd`、`normal`、`segment`、`tile`、`repaint`。姿势参考用 `openpose`；图库 `use_depth=True` 的深度图直接接 `depth`；草图用 `canny/lineart/anime_lineart/mlsd`。
- `PoseGalleryNode` 的白模图不能直接当骨架给 `openpose`；要先经 `DWPreprocessor`/`OpenposePreprocessor` 提骨架，或开 `use_depth=True` 走 `depth`。若节点未安装，用网页/`pose_gallery.py` 下载参考图到 `_work/<会话主体>/考据/pose_refs/`，再 `LoadImage`（本地 ComfyUI 可复制到 `input/`，远程用 `/upload/image`）。

### 3.5 FaceDetailer 与放大

- `FaceDetailer`（SDXL 优先）：`VAEDecode` 图 + 同管线 `model/clip/vae/positive/negative` + `UltralyticsDetectorProvider(model_name=bbox/face_yolov8m.pt)`（可选 `SAMLoader(sam_vit_b_01ec64.pth)`）→ 输出 IMAGE。6GB 建议 `guide_size=512`、`max_size=1024`、`denoise≈0.35–0.45`、`feather=5`；先单格验证，过度会改脸/糊背景。MOSS 管线不默认用。
- 快速放大（任意模型）：`UpscaleModelLoader(RealESRGAN_x4plus_anime_6B.pth 二次元优先 / 4x-UltraSharp 通用) → ImageUpscaleWithModel(image=VAEDecode图)`，4× 后按需 `ImageScale` 缩回目标尺寸（如面板宽 1024–1280）。
- 细节重绘式放大（SDXL）：`UltimateSDUpscale(image, model, positive, negative, vae, upscale_model, upscale_by≈1.5–2.0, steps/cfg/sampler/scheduler 同模型推荐, denoise≈0.2–0.3, tile_width=512, tile_height=512, seam_fix_mode=None)`；面板多时逐张或批量，记录耗时；放大图替换 `_work/panels/` 原图，原图移废稿。

### 3.6 MOSS-Image 图像编辑 LoRA：锁脸、换装、换背景、参考图适配

> 来源：ComfyUI 官方教程 https://docs.comfy.org/tutorials/image/moss-image/moss-image 、官方模板 `MOSS-Image: Image Edit LoRA`（本机 `comfyui_workflow_templates_json/templates/image_moss_image_edit.json`）与作者说明 https://moss-image.com/moss-image-comfyui 。本机 ComfyUI 0.46.0 原生支持（核心节点自 0.43.0 起），启动时 `models` 的 `moss_edit.ready=true` 表示可用。

- **适用**：MOSS 不接 SDXL 的 IPAdapter/InstantID/ControlNet；需要锁脸、换装、换色、换光线、换背景或参考图适配时走此路线。**编辑 LoRA 只按指令改指定部分，换装/换色/换光/换画风时尽量保持脸、发型、姿势与构图不变**。模型文件 `moss_image_edit_lora_rank_64_bf16.safetensors` 必须在 `loras` 清单内。
- **核心接线（照官方模板改）**：
  ```text
  LoadImage（Picture 1 = 要改的底图）
    → ImageScaleToTotalPixels(lanczos, megapixels=1.0, resolution_steps=16)
        ├─ GetImageSize → EmptyFlux2LatentImage(width, height)
        └─ TextEncodeMOSSImageEdit 正/负两个节点都接 images.image_0（同尺寸底图）
  其他参考图（Picture 2..4，可选）：各自 LoadImage → ImageScaleToTotalPixels(1.0 MP, 16)
    → 正/负 TextEncodeMOSSImageEdit 的 images.image_1 / images.image_2 ...（官方模板最多 4 张；每个节点按输入尺寸当参考 latent，不先缩放会占显存甚至变形）
  UNETLoader(moss_image_sft_int8_convrot, weight_dtype=default)
    → LoraLoaderModelOnly(moss_image_edit_lora_rank_64_bf16.safetensors, strength_model=1.0)
    → SkipLayerGuidanceDiTSimple(double_layers="", single_layers="22", start_percent=0.0, end_percent=1.0)
    → KSampler
  CLIPLoader(qwen3.5_9b_w4a8_gptq, type=moss_image) → 正、负 TextEncodeMOSSImageEdit.clip
  VAELoader(flux2-vae_small) → 正、负 TextEncodeMOSSImageEdit.vae（**必须接**，否则参考图只进文本编码器、不进 edit latent）与 VAEDecode.vae
  TextEncodeMOSSImageEdit 正/负 → KSampler.positive / negative；EmptyFlux2LatentImage → KSampler.latent_image；KSampler → VAEDecode → SaveImage
  ```
  - API 图里 autogrow 槽位字段名是字面量 `images.image_0`、`images.image_1`…（不是 `images` 数组）；正/负两个 `TextEncodeMOSSImageEdit` 必须接同一组参考图；`prompt` 给正/负两节点，`edit_format` 必须一致。
  - 本机 `TextEncodeMOSSImageEdit` 可选 `vae`（接口标 optional、`image_strength` 默认 1.0），但本编辑 LoRA 必须接 `vae`；`images` 前级必须接缩放后的 `IMAGE`。
- **固定参数（别改）**：

  | 项目 | 值 | 说明 |
  |---|---|---|
  | `edit_format` | `Moss-Image-Edit` | 两个编码节点必须一致；选错仍出图但脸和构图会漂。另两个值是给 ai-toolkit 训练的 LoRA 用的 |
  | `LoraLoaderModelOnly.strength_model` | `1.0` | 官方模板值 |
  | `KSampler.cfg` | `4.0` | 低了会凭空多出项链、耳环等；负向分支很重要 |
  | `steps` / `sampler_name` / `scheduler` / `denoise` | `30` / `euler` / `normal` / `1.0` | 不要套用普通 MOSS 文生图的 25 步 / CFG 2.5 / er_sde |
  | `SkipLayerGuidanceDiTSimple` | `double_layers=""`、`single_layers="22"`、`start_percent=0`、`end_percent=1.0` | 官方模板默认保持开启 |
  | `ImageScaleToTotalPixels` | `lanczos`、`megapixels=1.0`、`resolution_steps=16` | 每张参考图都过；降到约 0.26 MP 会变便宜但更松、容易重新构图 |
  | `negative` | `nsfw, worst quality, bad anatomy, watermark, jpeg artifact` | 官方模板给的；负向节点也看同一张参考图 |
  | `image_strength` | `1.0` | 节点默认 |
- **三种用法与官方措辞**：
  1. **同帧锁脸（最稳）**：`images.image_0` = 要改的生成图；`images.image_1` = 权威正脸参考图（官方/实机截图/可信解包建模，同样先 `ImageScaleToTotalPixels`）。指令只要求换脸，其余逐项写保持不变：
     `Picture 1 is the image to edit. Picture 2 is the face reference. Replace only the woman's face in Picture 1 with the face in Picture 2. Keep her hair style, hair color, outfit, pose, lighting, background and composition exactly the same as Picture 1.`
  2. **参考图适配（换装 / 换背景 / 换光 / 换季 / 换风格）**：`image_0` = 角色原图或定妆照；`image_1` = 服装/道具/风格参考图，每张先缩放。Prompt 必须写明 `Picture N is ...` 干什么：
     - 换装：`Change only the outfit to the garment in Picture 2. Keep the character, face, hair, pose, background and composition unchanged.`
     - 换背景：`Change only the background to a rainy neon street at night. Keep the character, face, hair, outfit, pose and composition unchanged.`
     - 通用句式：`Change only the X to Y. Keep the character, face, ... unchanged.`；官方模板最多 4 张参考（脸/衣服/道具各一张）。
  3. **角色一致性生产工作流（推荐实际生产用）**：
     - 先做一张“角色定妆母版”：普通 MOSS 文生图，固定一段完整外貌描述（发型发色、瞳色、脸型、体型、常服），`batch_size=2` 同 seed 挑脸最好的一张留作角色母版——这一步只是“同一设定”，不是锁脸（6GB 可逐张换 seed 抽 2–4 张挑最像）。
     - 新场景：先用普通 MOSS 出场景图（或把 `05-母版_MOSS深度控制` 当姿势/深度底图生成一张）→ Edit LoRA：`image_0` = 新场景图，`image_1` = 定妆母版脸；指令 `Use the face of the woman in Picture 2 for the woman in Picture 1. Keep the pose, framing, clothing, lighting and background of Picture 1 unchanged.` 抽 2–4 张挑最像的。
     - 定妆照直接改：同一张母版用 Edit LoRA 换装/换背景/换光，脸基本不会被改动；再放大时 `UltimateSDUpscale` 的 `denoise` 压到约 `0.2`（先单格验证别把脸重绘歪；不重绘更稳用 `ImageUpscaleWithModel`）。
     - 写实 / 2.5D 兜底：最后可接 ReActor 换脸（MOSS 偏写实 CG 的脸能检测；纯动漫脸会报 `Cannot detect any Target`）。
- **能配合 / 不能接**：
  - 姿势/轮廓：`LoraLoaderModelOnly(moss_image_color_depth_control.safetensors)` + `MOSSImageControl(positive, negative, vae, strength=1.0, start_percent=0.0, end_percent=0.6–1.0, color_map?, depth_map?)`；只固定姿势、轮廓、构图，**不锁脸**。`depth_map` 必须输出尺寸、近白远黑；`DepthAnythingV2Preprocessor` 的深度图理论上可缩放后接；OpenPose 骨架 MOSS 不认。本机用户工作流 `05-母版_MOSS深度控制.json` 已搭好（MoGe 3 出深度图），可优先参考。
  - 普通 `04-母版_MOSS-图生图` 只是 `denoise=0.6` 的普通 img2img，能保构图色调，保不了同一张脸，不当锁脸用。
  - 第三方 `7err4/MOSS-Image-CharRef v2` 参考角色 LoRA 需 `ComfyUI-MOSS-Image-Ostris-Edit` 节点包（本机未装；偏动漫，写实/3D 脸会漂）；2.5D/写实优先官方 Edit LoRA，**该第三方包默认不装（确需安装先与用户确认）**。
- **使用规则**：每格用 edit LoRA 前先单格验证（换脸是否只改脸、服装/背景是否被误改）；用于成图时，记录 `enhancements` 中包含 `moss_edit`、用的参考图文件名与指令，失败旧图移 `_work/<会话主体>/discards/<类别>/<成品名>/`。如果一次需要多个角色同框 → 优先分别做角色母版或分镜拆开，不要把多个角色的脸混塞进一张图导致串脸。

## 4. 姿势参考库 `ai-pose-gallery.anhao.app`

- **已确认有人做了原生 ComfyUI 节点**：`github.com/anhao/ai-pose-gallery-zh`（MIT，v2.0），克隆到 `ComfyUI/custom_nodes/ai-pose-gallery-zh` 后提供 4 个节点：
  - `PoseGalleryNode`：输入 `image_id / resize_mode(原图尺寸|指定尺寸居中裁剪|指定尺寸留白填充) / width / height / flip_horizontal`，可选 `use_depth`；输出 `姿势图(IMAGE)`、`图片ID`、`姿势提示词`。`image_id` 即图库 id（如 `full_single_P017_front`）。
  - `CostumeGalleryNode`：输出服装图 + id + 中文描述 + 英文 Prompt，可选 `costume_view`。
  - `PortraitGalleryNode`：输出人像图 + id + 发型描述。
  - `CharacterRecipeNode`：一次输出人像图/服装图/姿势图/三合一拼图 + 中英文合成 Prompt；内置 6,162 条中文选图弹窗。
  - 服装/发型覆盖：`CostumeGalleryNode` 对应 3,224 套服装（含发箍、蝴蝶结、配饰等具体套装，可用 `costume_view=front/diag/side/back`），没有独立“发饰”库；`PortraitGalleryNode` 对应 1,499 位人像、51 种发型，只描述发长/发型/正脸，不含发饰分类。需要精确发饰时优先用权威角色立绘/实机建模 anchor 或挑选自带发饰的服装条目，不把图库套装当角色默认服装。
- **安装方式**：克隆 `https://github.com/anhao/ai-pose-gallery-zh.git` 到 `<ComfyUI>/custom_nodes/ai-pose-gallery-zh`（约 1.12GB），重启 ComfyUI 后 `models` 应检测到 4 个节点；本地路由 `/pose_character_atlas/catalogue` 提供 pose / costume / portrait 数据（约 1,439 / 3,224 / 1,499 条）。换环境若检测不到节点，优先用在线站点或 `scripts/pose_gallery.py` 兜底，也可按通用规则（手动/半自动先列候选 + 卡片让用户选，选中才下）安装。仓库自带 `skills/pose-reference-*`、`costume-reference-*`、`portrait-reference` 原始技能；装好后优先用它们。
- **节点未装时的现成路径**：在线站点 `https://ai-pose-gallery.anhao.app/`（`/poses /costumes /portraits`）浏览或本 skill 的 `scripts/pose_gallery.py` 查库并下载：
  ```bash
  py scripts/pose_gallery.py search 坐姿 单手支撑 --angle 正面 --limit 5
  py scripts/pose_gallery.py fetch full_single_P017_front --out _work/<会话主体>/考据/pose_refs
  py scripts/pose_gallery.py fetch full_single_P017_front --out _work/<会话主体>/考据/pose_refs --depth
  ```
  默认包含全部条目（含 NSFW，`--sfw-only` 只保留标准系/可爱系）；脚本只是读官方仓库 `data/pose-zh.json` 的轻量胶水，原仓库 skills 仍优先。官方网页/节点选图器默认开启安全模式隐藏 NSFW，需手动关闭。
- 使用规则：只把姿势图当**姿势/构图参考**，不参考它的服装/发型/画风；角色外观仍用官方考据 anchor。查到的 `id/姿势名称/角度/URL/本地文件` 写进 `_work/<会话主体>/考据/pose_refs.md` 和对应 job（`pose_ref`）；下载的参考图只作流程资料，不放进成品页/ZIP。NSFW 条目默认可用，但同人角色涉及未成年/少年外观时不使用任何成人向参考。

## 5. 推荐启用顺序与记录

1. 先纯文本 anchor + 官方推荐参数出 1 张示意图；角色脸/服装不稳时，SDXL 优先加 `IPAdapter Plus Face`（保画风）或 `InstantID`（强身份）；MOSS 先做“角色定妆母版”，需要锁脸/换装/参考图适配时用 3.6 的 `moss_image_edit_lora_rank_64_bf16 + TextEncodeMOSSImageEdit`（先单格验证），纯动漫脸 ReActor 检测失败时不要硬套；必要时再用 ReActor 单格修脸。
2. 分镜需要明确动作/双人互动：先用 `pose_gallery.py`/站点找最近姿势，SDXL 用 ControlNet Union 锁骨架；MOSS 把姿势描述转成画面动作文字或人工参考，或用 `MOSSImageControl` + `moss_image_color_depth_control` 锁深度/轮廓（不锁脸），不硬接 SDXL ControlNet。
3. 小脸/崩眼：SDXL 试 `FaceDetailer`（denoise 0.35–0.45）；脸错但画面其余正确：ReActor 单格修；两者都不理想则回退重抽/改 prompt/改 seed。
4. 选定面板后放大：二次元优先 `RealESRGAN_x4plus_anime_6B` + `ImageUpscaleWithModel`（快、稳）；SDXL 可试 `UltimateSDUpscale`（tile 512，denoise 0.2–0.25）；MOSS 编辑图若用 `UltimateSDUpscale` 重绘须先单格验证，denoise≈0.2 别把脸重绘歪；放大后目检并记录。
5. 任何增强都写进 `_work/<会话主体>/model_profile.json`（用的节点/模型/权重）、对应 job 的 `enhancements` 字段和 `_work/<会话主体>/rework.md`（返工时）；示意图阶段要在 `_work/<会话主体>/qa/示意图核对.md`（自动）或用户确认（手动/半自动）里说明是否用了增强及是否符合角色/画风。