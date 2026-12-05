# OntoCare · 双本体约束 + RSI 自进化的售后智能客服

**Anker 首届黑客松挑战赛 · 智能服务赛道冠军项目**

OntoCare 是面向 Anker 售后的智能客服，覆盖扫地机（Clean）、安防（Security）、母婴（Mom & Baby）三条产品线。系统由**双本体**约束业务边界，大模型只负责把证据写成回复；知识问答链路再由 **RSI 递归自进化**离线循环持续改进。

![OntoCare 技术架构](docs/assets/ontocare-architecture.svg)

[核心技术架构](#核心技术架构) · [快速开始](#快速开始) · [模型配置](#模型配置) · [功能开关](#功能开关) · [运行-rsi](#运行-rsi) · [容器部署](#容器部署)

## 核心技术架构

### 双本体

本体用 JSON 数据和 Python 规则实现，设计思路参考 OG-RAG（先用本体规定对象和关系，再检索事实），见 [原理解释](OntoCare/docs/原理解释/01-本体论-OG-RAG.md)。

- **Service Ontology · 服务本体**：产品、订单、知识、错误码、经销商、长尾策略和工单统一建模，负责确定"在处理哪个产品、哪些资料适用"。
  - 产品消歧：按"订单 SKU > 显式型号 > 别名"定位产品，分不出就追问。
  - 线别过滤（[ontology_lines.py](OntoCare/ontology_lines.py)）：检索只返回当前产品线的资料，跨线问题直接返回空。
  - 本体 Trace（[ontology_trace.py](OntoCare/ontology_trace.py)）：每轮对话投影到本体实体上，可在 `/ontology` 页查看。
- **Decision Ontology · 决策本体**：[app.py](OntoCare/app.py) 中的 `allowed_actions` 由质保、渠道、排障进度、执行能力等案件状态，确定性地算出允许 / 禁止的动作。大模型拿到的是"能做什么"，而不是自己决定做什么。

### 在线服务链路

```text
感知（语言 / 意图 / 实体，图片视频转文字证据）
 → 对象定位（服务本体：产品、订单、质保、经销商）
 → 动作边界（决策本体：允许 / 禁止动作，越界与安全风险转人工）
 → 分级路由（FAQ 缓存 → 规则模板 → 知识问答 RAG → 长尾策略）
 → 有据生成（证据 + 允许动作 + 对话历史 → 回复，经输出校验与守卫）
 → 输出（回复 + 可点击引用 + 订单卡片 + 本体 Trace）
```

知识问答 RAG 内部为：线别检查 → 查询改写 → 词面召回 → 模型重排 → 生成（coverage 判断 + 引用）→ 守卫。任一步不过，就退回资料原文或请用户补充。

### RSI 递归自进化

大模型权重冻结，同时担任生成器、裁判和改进器；循环只改它外面的检索参数、重排指令、生成经验手册和守卫规则，属于 harness 层的自改进。完整说明见 [evolution/README.md](OntoCare/evolution/README.md)。

1. **Trace**：每条用例逐阶段记录 产品 → 检索 → 重排 → 生成 → 守卫。
2. **评测**：每个组件只在自己负责的评测切片上打分。
3. **归因**：把某一阶段换成正确输出并重放后续阶段，定位第一个出错的组件。
4. **提案**：每轮只选一个组件，改进器先读经验库（含被拒方案）再提一个改动。
5. **门槛与晋升**：train 配对 bootstrap 90% CI 下界 > 0 且 check 不下降才接受；晋升时跑回归测试，有新失败就回滚。所有决定写入经验库。

| 可进化组件 | 改什么 | 参考方法 |
|---|---|---|
| 检索 | [retrieval_algorithm.py](OntoCare/retrieval_algorithm.py) 中的打分参数 | Agentic AutoRAG |
| 重排 | [agents/rerank.json](OntoCare/agents/rerank.json) 中的重排指令与候选数 | GEPA · RankGPT |
| 生成 | 回复指令 + 经验手册（按条增删改） | ACE |
| 守卫 | [agents/guard_rules.json](OntoCare/agents/guard_rules.json) 中的措辞规则 | Perez et al. 红队 |

产品线过滤、本体词表、输出契约、违规类型、评测集与门槛属于不可变层，由人工维护，循环不能修改。

### 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python 3.10+ · Flask · gunicorn |
| 前端 | 原生 HTML / CSS / JavaScript，无构建步骤 |
| 大模型 | DeepSeek 等 OpenAI 兼容 `/chat/completions` 接口 |
| 多模态 | 视觉模型（OpenAI 兼容接口）· ffmpeg 视频抽帧 |
| 本体 | JSON 实体数据 + Python 决策规则 · 产品线词表 · 本体图谱可视化 |
| 检索 | 词面检索 · 线别过滤 · LLM 查询改写与重排 · fastembed 多语向量（可选） |
| 评测 | unittest · LLM-as-Judge · 配对 bootstrap 置信区间 |
| 部署 | Docker Compose · Railway / Render |

## 快速开始

需要 Python 3.10+。视频理解需要系统安装 `ffmpeg`。

```sh
git clone https://github.com/dddiu030jy/anker-OntoCare.git
cd anker-OntoCare/OntoCare
cp .env.example .env.local
# 编辑 .env.local，填写自己的模型接口和 Key
bash run.sh
```

`run.sh` 首次会创建 `.venv` 并安装依赖，然后加载 `.env.local`，在 http://127.0.0.1:5088 启动。未配置模型时，FAQ 缓存和规则流程仍可使用。

| 页面 | 地址 |
|---|---|
| 用户端 | http://127.0.0.1:5088/ |
| 商家端邮件 | http://127.0.0.1:5088/merchant |
| 经营归因 | http://127.0.0.1:5088/analytics |
| 本体图谱 | http://127.0.0.1:5088/ontology |
| 评测工作台 | http://127.0.0.1:5088/benchmark.html#view=results |

## 模型配置

在 `.env.local` 中填写：

| 配置项 | 用途 |
|---|---|
| `LLM_BASE_URL` / `LLM_MODEL` / `LLM_API_KEY` | 文字模型的接口根地址（代码会追加 `/chat/completions`）、模型名和 Key |
| `VISION_BASE_URL` / `VISION_MODEL` / `VISION_API_KEY` | 视觉模型，需要支持图片输入 |
| `LLM_RESPONSE_MODE` | 设为 `grounded` 时，回复统一由有据生成撰写，并跳过查询改写和重排 |
| `PORT` | 端口，`run.sh` 默认 5088 |

也可以把 `demo_api_config.example.json` 复制为 `demo_api_config.json` 填写连接信息，它的优先级高于环境变量。两种配置文件都不要提交到仓库。

## 功能开关

以下开关默认关闭，按需在环境变量中打开：

| 开关 | 作用 |
|---|---|
| `ONTOCARE_QUERY_REWRITE=1` | 检索前用模型提炼问题要点，原文和改写各检索一次再融合 |
| `ONTOCARE_RERANK=1` | 从词面召回池里由模型挑选最相关的条目 |
| `ONTOCARE_LLM_WORKFLOW=1` | 物流等规则模板回复也交给有据生成改写 |
| `ONTOCARE_VECTOR=1` | 长尾策略用多语向量补召回（需另装 `fastembed`） |

## 运行 RSI

实验会调用付费模型。先把 [llm_config.example.json](OntoCare/evolution/llm_config.example.json) 复制为 `evolution/llm_config.json` 并填写接口（该文件已被 `.gitignore` 忽略），然后在 `OntoCare/` 下运行：

```sh
.venv/bin/python evolution/rsi/run.py prepare                         # 构建评测集
.venv/bin/python evolution/rsi/run.py run --run r9 --components rerank,guard,context --rounds 10
.venv/bin/python evolution/rsi/final_eval.py --run r9                 # 最终评测，只读一次 holdout
.venv/bin/python evolution/rsi/run.py promote --run r9                # 写入服务文件，失败自动回滚
```

运行过程实时写入 `evolution/rsi/runs/<run>/live.md`。

## 容器部署

在 `OntoCare/` 中准备好 `demo_api_config.json` 后：

```sh
docker compose up --build -d
```

本机 8080 端口映射到容器 8000，入口为 `judge_server:app`。也提供 Railway 和 Render 配置，部署时把工作目录设为 `OntoCare/`，详见 [public-demo.md](OntoCare/docs/deployment/public-demo.md)。

## 运行测试

在 `OntoCare/` 下：

```sh
.venv/bin/python -m unittest discover -s tests -q
.venv/bin/python -m unittest discover -s benchmark -p 'test_*.py' -q
```

部分看板测试需要 Node.js。
