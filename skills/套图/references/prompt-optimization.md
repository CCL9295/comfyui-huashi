# 模型感知提示词优化（Model-Aware Prompt Engineering）

> 生效日期：2026-12-21（2026-12-26 内联化）。模型感知提示词工程已内联进本 skill 的 `references/prompt-engineer/`；本文件固定 OneObsession 官方页面/样图元数据核验结果与本机落地规则。
> 写任何生图 prompt 前先读本文件与 `references/prompt-engineer/guide.md`；正式写词按其中的 **Route first. Write second.** 流程执行。

## 1. 写词前必须先加载（全部已内联在本 skill）

按顺序读取（只读需要的参考，不整包塞上下文）：

1. `references/prompt-engineer/guide.md`（模型感知提示词工程总纲）
2. `references/prompt-engineer/model-cards-open-local.md`：Illustrious / NoobAI / Pony / SDXL / Flux / MOSS 等本地模型卡；云端/闭源模型另读 `references/prompt-engineer/model-cards-commercial.md`。
3. 需要格式/负向/参数模板时读 `references/prompt-engineer/prompt-formats.md`；评估/对比测试读 `references/prompt-engineer/evaluation-and-iteration.md`；路由细节读 `model-router.md`；审核误杀读 `safety-and-false-positives.md`。

写词前先明确 8 件事：目标模型/家族、目标平台（ComfyUI API/UI）、任务类型（文生图/参考转绘/编辑/特写）、输入图角色、是否支持负向、参数是否外置、是否要精确文字、是否可能误触发审核。缺省时先选安全默认并一句话说明假设。

## 2. 模型路由与顺序

| 目标模型 | 写法 | 顺序要点 |
|---|---|---|
| **OneObsession v16**（NoobAI 1.5 混合）、**OneObsession v24**（Illustrious 系） | Danbooru tag 为主 + 简短自然语言混合；不用 `score_9`；不写 Pony 的 `@画师` 语法 | 主体/人数 → 角色身份与固定外观 → 服装/配饰/关键道具 → 本格动作/表情 → 场景/光照/镜头 → 材质/肤质（按物件分组）→ 简短画风词 → 质量词 |
| **Pony** | `score_9, score_8_up...` 前缀 + tag；不直接搬到光辉系 | 按 Pony 模板，开头评分/质量词 |
| **Animagine / 其它 SDXL 动漫** | 强 tag、弱自然语言 | 角色/作品/安全 tag 靠前；质量词按模型卡 |
| **Flux / MOSS / 自然语言模型** | 自然语言指令；输入图用 `Image 1/2` 标角色 | 任务 → 参考图角色 → 保留/修改项 → 镜头/光照/材质 |
| **通用 SDXL 写实** | 自然语言 + 摄影关键词 | 主体 → 镜头/光线 → 材质 → 参数 |

**词序原则**：先主体、人数、核心动作、关键服饰；背景/光照/相机其后；画风/画师词与质量词后置，避免稀释主体。  
**但不要一刀切**：OneObsession 官方例图很多仍把 `masterpiece...` 放最前；我们把“质量词后置”当 A/B 项验证，而不是唯一真理。与官方模型设置冲突时优先官方 + 实测。

## 3. 强调与防泄漏规则

- **关键动作/服饰用括号加权**：`(hand on knee:1.2)`、`(glowing purple gems in silver wing frames:1.25)`；常用 1.1–1.3，尽量不超过 1.4；同一概念只写一次同义词。
- **按物件分组写材质**，不要让材质词乱串：先写“服装/配饰”，再写“皮肤/丝袜/羽毛/金属”；避免整段长 prose 把某材质泛化到全图。
- **画风/画师词**放在主体与锚点之后，最多 1–2 个，权重 0.6–1.0；官方作者明确提醒：不要同时堆多个画师标签，容易打架。
- **已知词面泄漏**：
  - `rose pink hair` → 可能长出紫玫瑰；改 `pastel pink bob hair`。
  - `wing rings` → 可能给手指加戒指；改 `silver wing housings / silver mechanical wing frames`。
  - `glowing circular lens lights` + v24 → 容易出头顶光环；改用 `purple glowing gems set in silver wing frames` 并把 `halo, floating halo, head halo` 写进负向。
  - 不要写 `hands empty` / `open palms` 除非确实要张开手，容易变张掌。
- **参考图转绘**（IPAdapter/ControlNet/img2img）：提示词只补参考图无法表达的内容（固定配色、瞳色、翼光核、材质、光照），不要堆大段画风词或矛盾的人设；IPAdapter 0.20 左右可保留服饰配色；高权重容易锁死姿态/巨脚/僵直。
- **不要把提示词写成超长散文**：光辉系吃 tag，长句过多会互相稀释；每句尽量落到可验证的 tag。

## 4. 负向与官方 OneObsession 参数（v16 / v24 共用同一模型页）

来源：Civitai model 1318945（One obsession，作者 maxfeifei8），2026-12-21 读取。

- **官方推荐设置**：Steps **25–35**；CFG **3–6**；Sampler **Euler / Euler a**；推荐分辨率 **1024×1536、832×1216、896×1152、768×1344、640×1536**。
- **官方正向模板**：`masterpiece, best quality, amazing quality, very awa, absurdres, newest, very aesthetic, depth of field, highres,`
- **官方负向模板**：`worst quality, normal quality, anatomical nonsense, bad anatomy, interlocked fingers, extra fingers, watermark, simple background, transparent, low quality, logo, text, signature, face backlighting, backlighting,`
- **官方画风补充标签**（作者原文）：
  - 强化光影：`(chiaroscuro, high contrast:0.5), (sunbeam)`
  - 变暗：`(dark, chiaroscuro, high contrast:1.7)`
  - 半写实：`(realistic, photorealistic, realistic shading)`
  - **2.5D 半写实**：`(photorealistic, realistic, 3d, photography)`
  - **2D**：`(flat color:1.8)` + `(anime screenshot), (anime coloring)`
  - v24 说明：“V24 2.5D makes v24 more textured… redraw range 0.2 makes hands/feet more complete”（低重绘精修手脚）。
- **负向不要无脑加 `shiny skin`**：它可能连同自然皮肤高光一起杀掉；需要反塑料/反油光时改用 `plastic skin, greasy skin, airbrushed, porcelain skin, doll, figurine` 等更具体词，并配合正向自然高光/毛孔/次表面散射。

### 官方推荐 LoRA 结论（重要）

- **v16 / v24 官方都不推荐任何 LoRA**。作者在模型页明确写：“不用 lora 也能出好图”“例图未加任何 lora”“绘画标签都藏在图片提示词中，找画师串也是乐趣”；官方靠**提示词/画师串/ADetailer/Hires**，不靠 LoRA 堆叠。因此本 Skill 的新场景/常规漫画图默认**不挂 LoRA**。
- **2B 人物图核验**：v24 官方样图 `off_07`（`2b (nier:automata)`，粉色背景/渔网袜/泰迪熊）元数据里**没有任何 `<lora:...>`**，只有画师名/权重（`reoen`、`wanke:betabeet`、`quasarcake`、`wlop`、`honjou raita`、`lack`、`rella` 等）以及 ADetailer/Hires 设置；v16 的 2B 风格机械少女样图 `v16_02` 也无 LoRA。**结论：2B 图没有写实 LoRA，不安装。**
- **社区样图元数据里出现过 LoRA，但不是官方推荐**，仅记录备查，不默认启用：
  - `v16_01`（龙猫翼兽，社区图）：`AddMicroDetails_Illustrious:0.4` + `HyperdetailedRealismMJ7:0.35` + `Luminescent_impasto:0.65`，Clip skip 2、CFG 6、33 步、Hires 1.9× `4x_foolhardy_Remacri`。
  - `v16_04`（墓地黑发少女）：`Hyperrealistic_illustrious:1.0` + `Mikako_Kurokawa_Illustrious:1.0`，CFG 5、30 步。
  - `v16_05`（墨镜写实特写，Civitai image 95388836）：5 个 LoRA（ExpressiveH 0.5、NoobAI-XL Detailer 0.3、Pony People's Works 0.3、748cm 1.0、lighting 1.0），CFG 5、38 步、Clip skip 2。
  - 这些只说明“社区作者会叠 LoRA”，**不改变官方推荐=无 LoRA、常规图默认不挂的结论**；遇到角色还原/画风/姿势确实缺 LoRA，或用户明确要求做 LoRA 对比时，可搜索下载并启用（记录来源、版本、触发词与权重），写入 jobs/报告说明来源。

## 5. ComfyUI-Scene-Compiler 节点（可选）

- 安装位置：`<ComfyUI>/custom_nodes/ComfyUI-Scene-Compiler`（来源 `https://github.com/kunail0804/ComfyUI-Scene-Compiler`，v2.1.0；缺失时按 SKILL 底线第 3 条处理（手动/半自动先列候选 + 卡片让用户选，选中才下））。
- 5 个节点（category `Scene Compiler`）：
  - `SceneCompilerConfiguration`（显示名 Configuration）→ 输出 `COMPILER_CONFIG`、`KNOWLEDGE_BASE`、warnings、errors；必填含 `analyzer_model`（默认 `llama3`）、`analyzer_temperature`、`analyzer_max_retries`、`analyzer_timeout`、`resolver_strict_mode`、`resolver_allow_aliases`、`resolver_expansion_enabled`、`resolver_max_expansion_depth`、`resolver_include_nsfw`、`validator_allow_unknown_fields`、`prompt_remove_duplicate_tags`、`debug_enabled`、`debug_level`；可选 `knowledge_base_reload`、`semantic_enabled` 等。
  - `SceneCompilerAnalyzer`（Scene Analyzer）：`natural_language` + 可选 `config` → `scene`、warnings、errors、raw。
  - `SceneCompilerValidator`（Scene Validator）：`scene` + 可选 `config` → `scene`、warnings、errors、raw。
  - `SceneCompilerResolver`（Resolver）：`scene` + `knowledge_base` + 可选 `config` → `prompt`、warnings、errors、json。
  - `SceneCompilerDebugViewer`（Debug Viewer）：可接 scene/warnings/errors → report。
- 接线：`Configuration → Analyzer → Validator → Resolver → 生图 workflow`；Configuration 的 `config` 接 Analyzer/Validator/Resolver，`knowledge_base` 接 Resolver。完整示例见节点包 `examples/workflows/scene_compiler_pipeline.json`。
- Ollama 默认地址：`http://127.0.0.1:11434`（按本机实际安装路径启动）；Configuration 的 `analyzer_model` 必须改成你本机实际可用的 LLM（默认 `llama3` 通常不可用，例如使用本机已拉取的 `qwen4b-uncensored:latest` 或其它模型）。`analyzer_temperature=0.0`；`resolver_strict_mode=true`；默认 `resolver_include_nsfw=false`，成人类项目用户明确要求时才开。
- 安装后重启 ComfyUI，在 `/object_info` 确认 5 个节点已加载；未做生图实测时先按可选节点验证。
- **使用范围**：只用于“纯文生图新场景 → 干净的 Illustrious tag 草稿”，它只让 LLM 理解场景，再查自带 Danbooru 知识库把概念解析成合法 tag，**不发明服饰/姿势/光照**；输出所有 tag 可追溯，适合做新场景初稿或把剧本句子编译成 tag 序列。
- **不用于**：参考图转绘（不能替代 anchors/参考图/IPAdapter）、角色一致性锁脸、精确保留已确认服饰的批量 jobs 主链路；不要自动启用，只有用户明确要求或在示意图阶段人工尝试后才用；Scene Analyzer 依赖 Ollama 且模型能力一般，输出后仍要按第 2–4 节人工/Agent 复核（补齐角色 anchor、禁画项、检查遗漏/误加）。

## 6. 写作自检清单（每格/每轮 prompt 后必过）

1. 是否先路由到正确模型家族？是否读了 `references/prompt-engineer/` 对应模型卡？
2. 主体/人数/核心动作是否在最前？角色 anchor 是否逐字复制？
3. 服饰/关键道具/光核/瞳色/发色是否明确且不被画风词/质量词稀释？
4. 关键动作是否用 1.1–1.3 括号加权？是否写了一个概念多个同义词？
5. 负向是否含官方模板 + 角色禁画项 + 防泄漏项（`speech bubble, text, watermark, signature, extra people` 等）？
6. 是否避免已知泄漏词（`rose pink`、`wing rings`、`circular lens lights`、`hands empty`）？
7. 是否默认不挂 LoRA？如挂 LoRA 是否记录来源与“非官方推荐”？
8. 输出后是否按“生图 → 看图分析 → 元数据/官方样图对比 → 优化 → 再生图”留痕？