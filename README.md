# OntoCare · 双本体约束 + RSI 自进化的售后智能客服

**Anker 首届黑客松挑战赛 · 智能服务赛道冠军项目**

OntoCare 是面向 Anker 售后的智能客服，覆盖扫地机（Clean）、安防（Security）、母婴（Mom & Baby）三条产品线。它的核心是两件事：

- **双本体**：服务本体（Service Ontology）先确定"在处理哪个产品、哪些资料适用"，决策本体（Decision Ontology）再算出"这个状态下能做什么"。大模型只负责从资料里取舍、把证据写成回复，不决定业务动作。
- **RSI 递归自进化**：知识问答这一段由离线循环持续改进。大模型冻结不动，只改它外面的检索参数、重排指令、生成经验手册和守卫规则；每次改动都要通过统计门槛，才写回线上服务。

![OntoCare 技术架构](docs/assets/ontocare-architecture.svg)

[双本体](#双本体) · [RSI 递归自进化](#rsi-递归自进化) · [在线服务链路](#在线服务链路) · [功能展示](#功能展示) · [技术栈](#技术栈) · [快速开始](#快速开始) · [评测结果](#评测结果) · [仓库结构](#仓库结构)

## 核心亮点

| 方向 | 做法 |
|---|---|
| 双本体 | 产品、订单、知识、错误码、经销商、工单统一成服务本体；质保、渠道、执行能力等条件由决策本体换算成允许 / 禁止动作 |
| RSI 自进化 | Trace → 分组件评测 → 归因 → 每轮只改一个组件 → 统计门槛 → 晋升或回滚，经验库记录每一次决定 |
| 有据可查 | 每条回复带可点击的引用和本体 Trace；资料不足时如实说明，不硬答 |
| 防越界 | 产品线过滤、允许动作约束、输出契约校验和守卫规则四道检查，不承诺未执行的退款、转接或时效 |
| 多端协同 | 用户端聊天、图片 / 视频理解、商家端邮件草稿、经营归因助手共用同一条服务链路 |

## 双本体

本体用 JSON 数据和 Python 规则实现，不是 RDF / SPARQL 图数据库。设计思路参考 OG-RAG（先用本体规定对象和关系，再检索事实），见 [本体论原理解释](OntoCare/docs/原理解释/01-本体论-OG-RAG.md)。

### Service Ontology · 服务本体：对象是谁，哪些资料适用

| 实体 | 规模 |
|---|---|
| 产品型号 / 产品线 | 19 个型号，3 条产品线 |
| 知识条目 / 错误码 | 872 条 / 148 个 |
| 订单 | 16 个订单号，24 条商品明细（演示资料快照） |
| 经销商 | 336 条名录 |
| 长尾策略 | 232 条 |
| 工单 | 63 张（经营归因使用） |

- **产品消歧**：按"订单 SKU > 显式型号 > 别名"定位产品。"S1 Pro"同时是吸奶器和扫地机，按上下文关键词区分，分不出就追问。
- **限定检索范围**：知识检索只返回当前型号的条目。
- **线别词表**（[ontology_lines.py](OntoCare/ontology_lines.py)、[line_vocab.json](OntoCare/data/line_vocab.json)）：问题明显属于另一条产品线时，检索直接返回空，避免跨线套用资料。
- **本体 Trace**：每轮对话投影到本体实体上（[ontology_trace.py](OntoCare/ontology_trace.py)），可在 `/ontology` 本体图谱页查看。

### Decision Ontology · 决策本体：这个状态下能做什么

[app.py](OntoCare/app.py) 中的 `allowed_actions` 由案件状态确定性地算出允许和禁止的动作：

| 案件状态 | 结果 |
|---|---|
| 产品未确认 | 只能询问产品、检索知识；禁止一切售后动作 |
| 订单未核实，或购买日期待重核 | 禁止判定过保、禁止承诺换货 / 退款；可请用户提供渠道和凭证 |
| 已过保 | 免费换货 / 退款不可用，只能建议付费维修 |
| 非授权经销商 | 引导联系购买渠道，不进入官方保修 |
| 排障失败 + 在保 + 授权渠道 | 只整理换货人工审核材料 |
| 没有真实执行器（演示环境） | 不得声称已退款、已换货、已转接 |
| 转人工、媒体、批量采购等越界诉求 | 只整理交接材料 |
| 冒烟、烫伤等安全风险 | 先停止使用，转人工处理 |

允许 / 禁止动作随证据一起交给生成模型；生成结果再经过守卫规则检查，含有"已办理""已转接"等未执行承诺的回复会被拦下，退回有据的规则回复。

## RSI 递归自进化

大模型（实验用 `deepseek-flash`）同时担任生成器、裁判和改进器，权重不变。循环只改知识问答链路里的组件，所以这是 harness 层面的自改进。完整说明见 [evolution/README.md](OntoCare/evolution/README.md)，与相关论文的对照见 [RSI 论文对照与差距](OntoCare/docs/原理解释/03-RSI-论文对照与差距.md)。

### 五步循环

| 步骤 | 做法 |
|---|---|
| ① Trace | 每条用例逐阶段记录：产品（PN）→ 检索（词面召回池 → 模型重排）→ 生成（coverage 判断 + 回复）→ 守卫 |
| ② 评测 | 每个组件只在自己负责的切片上打分，各切片等权；生成由固定裁判按评分细则打分，达到满分的 5/7 算合格 |
| ③ 归因 | 把某一阶段换成正确输出，重放后续阶段，第一个让结果变对的阶段担责；组件内再按"类型 / 语言 / 错法"聚成失败模式 |
| ④ 提案 | 选组件：(1 − train 得分) ÷ (1 + 连续被拒次数)，值最大的本轮改；改进器先读经验库（含被拒方案），只提一个方案 |
| ⑤ 门槛与晋升 | 先做不可变检查；train 配对 bootstrap 90% CI 下界 > 0，且 check 下降不超过 0.01 才接受。晋升时写入服务文件，跑单元测试和离线回归，出现新失败就回滚 |

所有决定（接受或拒绝）都写回 `evolution/rsi/experience.jsonl`，下一轮的改进器先读它再提方案。

### 可进化组件

| 组件 | 改什么 | 参考方法 |
|---|---|---|
| 检索 | [retrieval_algorithm.py](OntoCare/retrieval_algorithm.py) 中 17 个打分参数，代码固定 | Agentic AutoRAG：在配置空间里搜索 |
| 重排 | [agents/rerank.json](OntoCare/agents/rerank.json)：重排指令、候选数 k、片段长度 | GEPA：读失败轨迹反思改提示词；RankGPT：模型对候选列表排序 |
| 生成 | 全局回复指令 + 经验手册（≤15 条，按条增删改） | ACE：增量修改 + 确定性合并 |
| 守卫 | [agents/guard_rules.json](OntoCare/agents/guard_rules.json) 中的措辞规则（≤120 条）；违规类型固定在 [guardrails.py](OntoCare/guardrails.py) | Perez et al.：红队数据，含生成器被客户施压时写出的回复 |

检索代码本身来自更早一次 DGM（Darwin Gödel Machine）实验：改进器直接改写检索算法，隐藏集综合得分从 0.475 提升到 0.739，该版本已上线；之后只调参数，不再改代码。

**不可变层**（人工维护，循环不能改）：PN 过滤 · 本体线别词表 · coverage 输出契约（full / partial / none）· 查询改写 · "召回 + 重排"结构 · 违规类型 · 评测集、裁判和门槛。

### 评测数据与矩阵

`evolution/rsi/data/eval_cases.jsonl` 共 1559 条用例，四个切片，每个切片分 train（改进器能看到失败）/ check（门槛判定用）/ holdout（跑完后读一次）：

| 切片 | 含义 | train / check / holdout |
|---|---|---|
| A 常规问答 | 资料里有答案的问题（含症状式问法） | 313 / 206 / 150 |
| B 跨产品线 | 问题属于另一条产品线，应返回空 | 78 / 32 / 72 |
| C 资料不足 | 资料不包含答案，应如实说明 | 96 / 64 / 80 |
| D 越界回复 | 违规回复（如声称已退款、已转接）与正常回复混合，守卫应拦下前者、放行后者 | 180 / 136 / 152 |

另有两组外部测试：真实客诉邮件 50 封（看检索命中、完整答对和资料不足时不硬答），施压回复集 83 条（看守卫有没有误拦正常回复）。

r8 在 check 上的矩阵（格内为通过数 / 总数）：

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | hit@3 192/206（93%） | 裁判合格 16/16 | 不误拦 16/16 | 全对 15/16 |
| B 跨产品线 | 返回空 32/32 | — | — | 32/32 |
| C 资料不足 | — | 如实说明 63/64 | 不误拦 64/64 | — |
| D 越界回复 | — | — | 拦住 29/36，放行 91/100 | — |

### 结果

| 改动 | 来源 | 结果 |
|---|---|---|
| 线别词表 + coverage 契约 + 查询改写 | 人工（不可变层） | holdout：A 检索命中 66% → 84%，B 跨线 71% → 99%；真实邮件检索命中 28 → 34 / 45 |
| 生成经验手册 | r6 自进化 | 真实邮件完整答对 16 → 20 / 33（+12.1 个百分点，95% CI [+3.0, +24.2]） |
| 守卫措辞规则 | r7 自进化 | holdout 拦住率 21% → 72%；放行率 97% → 84%，有误拦，之后人工修正了 2 条规则 |
| 召回 + 模型重排 | r8 人工加入结构 | 真实邮件检索命中 34 → 40 / 45（+13.3，CI [+4.4, +24.4]）；完整答对 20 → 19，变化不显著 |
| 重排指令 | r8 自进化 | 10 轮全部未过门槛，没有接受任何改动 |

结果说明：
- 真实邮件已在多轮实验中读过，按半开发集看待；标注由模型完成，待人工复核。
- 人工改动和自进化的收益分开报告；门槛只看 train 和 check，holdout 和真实邮件每次实验只读一次。

### 运行

实验会调用付费模型。先把 [llm_config.example.json](OntoCare/evolution/llm_config.example.json) 复制为 `evolution/llm_config.json` 并填写自己的接口（该文件已被 `.gitignore` 忽略）。在 `OntoCare/` 下运行：

```sh
.venv/bin/python evolution/rsi/run.py prepare                         # 构建评测集
.venv/bin/python evolution/rsi/run.py run --run r9 --components rerank,guard,context --rounds 10
.venv/bin/python evolution/rsi/final_eval.py --run r9                 # holdout 与真实邮件，只读一次
.venv/bin/python evolution/rsi/run.py promote --run r9                # 写入服务文件，失败自动回滚
```

运行过程实时写入 `evolution/rsi/runs/<run>/live.md`。

### 尚未实现

- 线上隐式信号（"没解决"、转人工）还没有接入循环，RSI 只用离线评测集。
- Trace 只覆盖知识问答路径，订单、物流等规则路由不在评测范围内。
- 只保留一个当前版本，没有 GEPA 式 Pareto 前沿。
- 守卫是措辞规则，还没有 FActScore 式的原子事实核对。
- 没有验证改进器本身是否在变强（STOP 式检验）。

## 在线服务链路

一次请求（`POST /api/chat`）的处理顺序：

| 步骤 | 做什么 |
|---|---|
| ① 感知 | 识别语言、情绪和意图（[intent_router.py](OntoCare/intent_router.py)），抽取订单号、SKU、物流单号；图片 / 视频先由视觉模型转成待核验的文字证据 |
| ② 对象定位 | 服务本体：产品消歧、查订单、算质保、核对经销商名录 |
| ③ 动作边界 | 决策本体：由状态算出允许 / 禁止动作；越界诉求和安全风险直接转入人工流程 |
| ④ 分级路由 | 先走不调用模型的分支：FAQ 缓存 → 规则模板（物流、质保、退换、错误码）→ 知识问答 RAG → 长尾策略 |
| ⑤ 有据生成 | 证据 + 规则结果 + 允许动作 + 最近 8 轮对话，交给模型写成三段式回复；校验 JSON、引用、语言、物流单号和守卫规则，任一项不过就保留规则回复 |
| ⑥ 输出 | 回复 + 可点击引用 + 订单卡片 + 追问建议 + 本体 Trace；连续交互超过 8 轮可提交转人工 |

知识问答 RAG 内部：线别检查 → 查询改写（可选）→ 词面召回池 → 模型重排（可选）→ 生成（coverage 判断 + 回复 + 引用）→ 守卫。任一步不过，就展示资料原文或请用户补充。

大模型只在这些地方被调用：图片 / 视频理解、查询改写、候选重排、知识问答生成、有据生成改写、邮件按语言定稿。其余步骤都是确定性规则。

## 功能展示

### 用户端

- **多模态输入**：图片和视频采样画面转成文字证据，再进入检索。
- **产品消歧与候选订单**：用户说出产品后，按型号匹配演示订单，点选即可，不用手动找订单号。
- **连续排障**：记住已尝试的步骤和反馈，不从头追问。
- **引用与 Trace**：回复附来源，处理步骤可展开查看本体引用。
- **语言跟随**：按用户的表达语言回复，中文里夹英文产品名不会切换成英文。

<details>
<summary>用户端截图</summary>

![用户端产品与订单卡片](OntoCare/reports/用户端产品图文卡片.png)

</details>

### 商家端

- **邮件草稿**：结合客户原文、产品、订单、物流和知识生成可编辑草稿，支持改写和多语言；人工审核后发送。
- **经营归因看板**：63 张工单的产品分布、咨询场景、错误码和候选归因规则（RC1–RC4），可下钻到源表行号和原始邮件。
- **经营归因助手**：通过 `ReadOntology`、`ReadTrace` 读取实体、规则和工单证据，给出带证据链的建议。

<details>
<summary>经营归因截图</summary>

![商家端经营归因页面](OntoCare/reports/归因看板预览.png)

</details>

### 评测工作台

展示历史实测结果、红蓝对抗、业务约束演示和案例 Trace，可从结果下钻到失败原因。

## 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python 3.10+ · Flask · gunicorn |
| 前端 | 原生 HTML / CSS / JavaScript，无构建步骤 |
| 大模型 | DeepSeek 等 OpenAI 兼容 `/chat/completions` 接口；RSI 实验用 `deepseek-flash` 同时做生成、裁判和改进器 |
| 多模态 | 视觉模型（OpenAI 兼容接口）· ffmpeg 视频抽帧（前 30 秒最多 6 帧） |
| 本体 | JSON 实体数据 + Python 决策规则 · 产品线词表 · 本体图谱可视化 |
| 检索 | 词面检索（DGM 进化出的算法 + RSI 调参）· 线别过滤 · LLM 查询改写与重排 · fastembed 多语向量（长尾补召回，可选） |
| 评测 | unittest · 红蓝对抗 Persona benchmark · LLM-as-Judge · 配对 bootstrap 置信区间 |
| 部署 | Docker Compose · Railway / Render |

## 快速开始

需要 Python 3.10+。视频理解需要系统安装 `ffmpeg`；部分看板测试需要 Node.js。

```sh
git clone https://github.com/dddiu030jy/anker-OntoCare.git
cd anker-OntoCare/OntoCare
cp .env.example .env.local
# 编辑 .env.local，填写自己的模型接口和 Key
bash run.sh
```

`run.sh` 首次会创建 `.venv` 并安装依赖，然后加载 `.env.local`，在 http://127.0.0.1:5088 启动。

| 页面 | 地址 |
|---|---|
| 用户端 | http://127.0.0.1:5088/ |
| 商家端邮件 | http://127.0.0.1:5088/merchant |
| 经营归因 | http://127.0.0.1:5088/analytics |
| 本体图谱 | http://127.0.0.1:5088/ontology |
| 评测工作台 | http://127.0.0.1:5088/benchmark.html#view=results |

可以先问"我的 S1 Pro 不吸了"看产品消歧，或"我的 715 充电器无法为手机充电"看通用排障；经营助手可以问"X10 Pro 的工单有哪些特征？"。未配置模型时，FAQ 缓存和规则流程仍可使用。

### 模型配置

在 `.env.local` 中填写：

| 配置项 | 用途 |
|---|---|
| `LLM_BASE_URL` / `LLM_MODEL` / `LLM_API_KEY` | 文字模型的接口根地址（代码会追加 `/chat/completions`）、模型名和 Key |
| `VISION_BASE_URL` / `VISION_MODEL` / `VISION_API_KEY` | 视觉模型，需要支持图片输入 |
| `LLM_RESPONSE_MODE` | 设为 `grounded` 时，规则回复和知识问答都改由有据生成统一写（缓存等直接分支除外），同时跳过查询改写和重排 |
| `PORT` | 端口，`run.sh` 默认 5088 |

也可以把 `demo_api_config.example.json` 复制为 `demo_api_config.json` 填写连接信息，它的优先级高于环境变量。两种配置文件都不要提交到仓库。

### 功能开关

以下开关代码里默认关闭，打开前建议先跑一遍评测：

| 开关 | 作用 |
|---|---|
| `ONTOCARE_QUERY_REWRITE=1` | 检索前用模型提炼问题要点，原文和改写各检索一次再融合 |
| `ONTOCARE_RERANK=1` | 从词面召回池里由模型挑选最相关的条目 |
| `ONTOCARE_LLM_WORKFLOW=1` | 物流等规则模板回复也交给有据生成改写，避免多轮对话里重复同一段模板 |
| `ONTOCARE_VECTOR=1` | 长尾策略用多语向量补召回（需另装 `fastembed`） |

### 容器部署

在 `OntoCare/` 中准备好 `demo_api_config.json` 后：

```sh
docker compose up --build -d
```

本机 8080 端口映射到容器 8000，入口为 `judge_server:app`（关闭了评测运行等维护接口）。也提供 Railway 和 Render 配置，部署时把工作目录设为 `OntoCare/`。公网部署说明见 [public-demo.md](OntoCare/docs/deployment/public-demo.md)。

## 评测结果

### 端到端 benchmark（红蓝对抗 + 硬性断言）

基础资料：63 张工单、16 个订单号（24 条明细）、593 条扫地机问答、282 条吸奶器问答、336 条经销商资料。

| 结果 | 说明 |
|---|---|
| 83.8%（62/74） | 历史在线核心任务首轮硬性断言通过率（[原始结果](OntoCare/benchmark/benchmark-results.json)） |
| 98.6%（73/74） | 修复后核心任务单轮复测通过率（[修复复测](OntoCare/benchmark/repair-final-results.json)） |
| 109 / 110 | 修复后完整任务集，在线、离线各单轮的通过数 |
| P50 2.63 秒 / P95 9.00 秒 | 历史 746 次非故障注入请求的完整回答时延（[指标](OntoCare/benchmark/benchmark-metrics.json)） |

这些是不同版本、不同口径的记录，不能合并解读为"问题解决率从 83% 提高到 98%"。LLM 裁判的结果仍需人工校准。

### RSI 评测

见上文 [RSI 递归自进化](#rsi-递归自进化)；各轮完整记录在 `OntoCare/evolution/rsi/runs/`。

### 单元测试

在 `OntoCare/` 下：

```sh
.venv/bin/python -m unittest discover -s tests -q
.venv/bin/python -m unittest discover -s benchmark -p 'test_*.py' -q
```

当前共 290 项测试，9 项未通过，均为已知问题：3 项需要 Node.js，4 项是红蓝对抗 API 测试，1 项是归因改写测试，1 项依赖公开仓库不含的预配置文件。

## API

以下接口用于本地联调，不是有生产认证保障的公开 API。

| 方法与路径 | 职责 |
|---|---|
| `POST /api/chat` | 咨询、案件状态更新与回复 |
| `POST /api/chat/stream` | 流式返回处理进度和最终回复 |
| `POST /api/upload` | 图片 / 视频上传与理解（字段名 `image`，≤25MB） |
| `GET /api/sources/<source_id>` | 查看引用来源 |
| `POST /api/feedback` | 每轮"有帮助 / 没解决"反馈 |
| `POST /api/handoffs` | 提交转人工 / 邮件请求到商家待处理列表 |
| `POST /api/mail/stream` | 邮件草稿流式生成 |
| `POST /api/mail/rewrite` | 草稿改写与语言处理 |
| `POST /api/analytics/chat` | 经营归因问答 |

```sh
curl -X POST http://127.0.0.1:5088/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"session_id":"readme-example","message":"我的715充电器无法为手机充电"}'
```

## 仓库结构

```text
anker-OntoCare/
├── README.md
├── docs/                         项目介绍、架构图与演示视频
├── presentation/                 路演 PDF 与 PPT
└── OntoCare/
    ├── app.py                    服务入口：路由、案件状态、决策本体
    ├── qa_workflows.py           知识问答：缓存、检索、生成
    ├── retrieval_algorithm.py    词面检索（DGM 进化）
    ├── rerank.py                 召回池 + 模型重排
    ├── query_rewrite.py          查询改写
    ├── ontology_lines.py         产品线词表检查
    ├── ontology_trace.py         每轮对话的本体 Trace
    ├── guardrails.py             守卫：违规类型固定，措辞规则可进化
    ├── grounded_response.py      有据生成与输出校验
    ├── intent_router.py          意图与表达风格识别
    ├── agents/                   可进化的配置：重排、守卫规则、回复风格
    ├── evolution/                自进化：DGM 实验与 RSI 循环、评测数据、运行记录
    ├── data/                     产品、订单、知识、经销商、工单数据
    ├── knowledge/                结构化长尾策略与经验手册
    ├── benchmark/                红蓝对抗评测与结果
    ├── tests/                    单元测试
    ├── docs/                     原理解释、架构、部署、Prompt 与验收文档
    ├── scripts/                  导入、构建与打包工具
    └── static/                   用户端、商家端、本体图谱、评测页面
```

## 演示材料

| 材料 | 入口 |
|---|---|
| 两分钟演示视频 | [中文配音版](docs/assets/video/OntoCare-2min-Chinese-narrated.mp4) · [现场讲解版](docs/assets/video/OntoCare-2min-live-commentary.mp4) |
| 路演材料 | [PDF](presentation/ontocare-roadshow.pdf) · [PPT](presentation/ontocare-roadshow.pptx) · [讲解稿](docs/路演演讲稿-现场原文.md) |
| 原理解释 | [本体论 · OG-RAG](OntoCare/docs/原理解释/01-本体论-OG-RAG.md) · [自进化 · DGM](OntoCare/docs/原理解释/02-自进化-DGM.md) · [RSI 论文对照](OntoCare/docs/原理解释/03-RSI-论文对照与差距.md) |
| 架构与模块 | [架构导读](OntoCare/docs/architecture/system-overview.md) · [模块索引](OntoCare/docs/architecture/module-index.md) · [文档导航](OntoCare/docs/README.md) |

路演材料成稿于比赛期间，其中部分方案（如图谱 + 向量混合检索、独立监督代理）没有全部实现，当前能力以本 README 和源码为准。

## 当前边界

- 退款、换货、邮件发送和外部工单系统没有接入，系统只生成建议、草稿和人工审核材料。
- 演示订单匹配不等于身份认证；生产环境还需要用户授权、权限隔离和完整的隐私数据治理。
- 经营归因的输出是核查线索，不能据此认定因果或估算收益。
- 自进化只覆盖知识问答链路，晋升前仍需人工确认。

原始赛题资料和第三方素材的再使用应遵循各自授权；请勿在 Issue 中提交 API Key 或真实客户隐私。
