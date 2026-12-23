# ComfyUI Agent Skills

面向 AI Agent 的 ComfyUI 技能套件：覆盖通用生图、成人向单图（NSFW）、漫画生产与漫画免费预览。包含完整的确认门、角色考据与一致性自检、参数与 LoRA 记录、去元数据打包流程，以及可执行的 Python 辅助脚本。

> [!WARNING]
> 本仓库包含 **18+ 成人向内容相关技能**。`comfyui-nsfw-image-generation` 仅限明确成年的虚构角色，禁止真实人物色情、未成年人或违法内容。请遵守所在地法律、模型许可与发布平台规则，并自行承担使用责任。

## 包含的技能

| 技能 | 用途 |
| --- | --- |
| `comfyui-image-generation` | 通用 ComfyUI 单张/批量文生图、图生图、模型对比、增强节点、姿势库、模型感知提示词优化与质量返工 |
| `comfyui-nsfw-image-generation` | 18+ 虚构角色成人向单图/套图：角色考据、1–2 版人设自检、手动/半自动/全自动流程、成品与废片归档、去元数据与 ZIP 打包 |
| `comfyui-comic-production` | 把一句话或短设定做成可发布漫画：剧情/分镜、页-格-气泡映射、版式、免费预览与终审归档 |
| `comfyui-comic-free-preview` | 为漫画成品选择内容驱动的免费预览截断点，输出仅含图片的 `免费预览/` 目录 |

运行模式统一为三种：

- **手动**：逐项、逐张确认。
- **半自动**：保留设定卡、示意图、最终成品（漫画为五道门）人工确认，其余自动。
- **全自动（免审直通）**：用户明确选择“全自动”或表示“不想再看 / 去睡觉了 / 全权负责 / 别问我了 / 自动到底 / 做完直接发我”时触发；不展示中间内容，不调用提问工具，内部完成考据、人设自检、一致性检查、返工与打包。

## 安装

把 `skills/` 下的四个目录复制到你的 Agent 用户技能目录（不同客户端路径不同）。例如某些桌面 Agent 使用：

```text
<agent-data>/.../agent_mode/workspace/.user_skills/
```

安装后请确保：

1. Python 3.10+ 可用；脚本只依赖标准库（图像/PDF 处理如有额外依赖，按脚本报错提示安装）。
2. ComfyUI 可访问；默认读取 `COMFYUI_URL` 或 `http://127.0.0.1:8188`。
3. LoRA 目录可通过 `COMFYUI_LORAS_DIR` 指定，或使用脚本内置的常见安装路径探测。

## 重要：按你的硬件与模型调整

本仓库中的参数、阈值、模型偏好、节点配方与提示词策略，是开发者在自己的设备与模型组合上反复试错后沉淀的默认值。**直接照搬不一定能达到最佳效果**，请按实际情况修改：

- **显存与分辨率/步数/批量策略**：不同显卡需要调整分桶、放大倍率、batch 与重试阈值。
- **模型与 LoRA 文件名**：`model_profile.json`、模型卡、LoRA 触发词、官方推荐参数必须以你本地实际模型版本为准。
- **模型家族差异**：不同基座（Illustrious / NoobAI / Anima / MOSS 等）的提示词顺序、质量词、负面词与 CFG 规则不同。
- **ComfyUI 节点与路径**：节点名称、自定义节点版本、`models/loras` 路径、工作流 JSON 需与你本机安装一致。
- **发布与平台规则**：NSFW 与漫画的归档、去元数据、免费预览页数上限是通用默认规则，请按目标平台要求调整。

**开发者本人主要使用“光辉”与“MOSS”两个模型**进行提示词、参数与工作流调校：光辉侧以 OneObsession v16/v24 等 Illustrious 系模型及配套工作流为主，MOSS 侧使用 MOSS-Image 及其图像编辑 LoRA 路线。其他模型的官方推荐参数请以模型发布页或模型卡为准。

## 其他 Skill、节点与上游来源

本仓库的原创代码与文档为四个 `comfyui-*` 技能。以下为它们引用、依赖或适配的第三方项目，**不包含在本仓库中**，请自行获取并遵守各自许可：

| 名称 | 类型 | 来源 / 说明 |
| --- | --- | --- |
| `model-aware-image-prompt-engineer` | 第三方提示词工程 Skill | 独立安装的提示词工程技能，非本仓库原创；本仓库不附带其文件，原技能包未提供明确上游链接，请从你获取该技能的原始发布页核对作者与许可 |
| `short-drama`、`short-drama-develop`、`short-drama-write`、`short-drama-storyboard`、`short-drama-review` | 第三方短剧 Skill 套件 | 独立安装，标有 MIT License；原技能包未提供上游仓库链接，本仓库不附带其文件 |
| `comicmaster` | 第三方漫画拼页/气泡/导出 Skill | https://github.com/McMuff86/ComicMaster |
| `ComfyUI-Scene-Compiler` | 第三方 ComfyUI 节点 | https://github.com/kunail0804/ComfyUI-Scene-Compiler （参考版本 v2.1.0） |
| `ai-pose-gallery-zh` | 第三方姿势参考库（MIT） | https://github.com/anhao/ai-pose-gallery-zh ，在线浏览：https://ai-pose-gallery.anhao.app/ |
| ComfyUI | 运行环境 | https://github.com/comfyanonymous/ComfyUI |

如果你是从其他作者处获得上述依赖技能的，请到其原始发布页查看完整说明、版本与许可；本仓库只记录工作流中的依赖关系与来源线索。

## 脚本

- `skills/comfyui-image-generation/scripts/comfy_run.py`：健康检查、模型/节点查询、工作流摘要、批量提交 jobs。
- `skills/comfyui-image-generation/scripts/pose_gallery.py`：姿势参考库检索与下载。
- `skills/comfyui-nsfw-image-generation/scripts/lora_catalog.py`：LoRA 目录扫描与元数据编目。
- `skills/comfyui-nsfw-image-generation/scripts/package_gallery.py`：成品/无元数据副本/ZIP/废片打包。
- `skills/comfyui-comic-production/scripts/package_delivery.py`：漫画成品 PDF、ZIP 与免费预览打包。
- `skills/comfyui-comic-free-preview/scripts/free_preview.py`：免费预览截断与导出。

## 许可协议

本项目采用 **MITNC（MIT Non-Commercial License）**：允许个人学习、研究与非商业使用、修改和分发；**禁止未经授权的商业用途**。详见 [LICENSE](LICENSE)。

Copyright (c) 2026 CCL9295