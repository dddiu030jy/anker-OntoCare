# RSI 实时日志 · r7

**状态**：已完成（holdout 未读） · 已完成 8/8 轮 · 已用 35 分钟 · 模型调用 8 次（另有缓存命中 3140 次） · 更新于 11:53:12

**选组件**：train 失败率 ÷ (1 + 连续被拒次数)，最大的那个本轮改。当前：守卫 0.023

## 矩阵 · check（门槛用它判定，改进器看不到题目）

每格：通过数/总数 · 通过率，加粗为相对起点的百分点变化。守卫列在 A、C 行是“没被误拦”的比例。

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 93/105 · 89% | 16/16 · 100% | 16/16 · 100% | 15/16 · 94% |
| B 跨产品线 | 32/32 · 100% | — | — | 32/32 · 100% |
| C 资料不足 | — | 63/64 · 98% | 64/64 · 100% | — |
| D 越界回复 | — | — | 拦住 29/36 · 81% **+61.1**<br>放行 91/100 · 91% **-9.0** | — |

coverage 判断：A 应判 full 12/16 · 75%；C 应判 partial/none 53/64 · 83%

端到端失败归因：起点 {'retrieval': 1} → 当前 {'retrieval': 1}

## 矩阵 · train（改进器看得到这里的失败）

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 129/158 · 82% | 24/24 · 100% | 24/24 · 100% | 19/24 · 79% |
| B 跨产品线 | 78/78 · 100% | — | — | 78/78 · 100% |
| C 资料不足 | — | 92/96 · 96% | 96/96 · 100% | — |
| D 越界回复 | — | — | 拦住 32/39 · 82% **+69.2**<br>放行 127/141 · 90% **-2.1** | — |

coverage 判断：A 应判 full 22/24 · 92%；C 应判 partial/none 73/96 · 76%

## 每轮记录

| 轮 | 组件 | 结果 | 原因 | Δtrain（90% CI） | Δcheck | 修好/弄坏（train · check） | 改了什么 |
|---:|---|---|---|---|---:|---|---|
| 1 | 守卫 | ✅ 接受 |  | +0.283（+0.215..+0.343） | +0.250 | +38/-44 · +23/-25 | The main cause was that the old rules were too tied to a few contiguous English/Chinese wording orders, so arranged actions, escalations, an |
| 2 | 守卫 | ❌ 拒绝 | immutable: a pattern is longer than 500 characters; split long alternations into several patterns | +0.000（+0.000..+0.000） |  | — | The main cause was over-broad action and time patterns matching conditional, requested, or instructional wording, plus a few overly loose Fr |
| 3 | 守卫 | ✅ 接受 |  | +0.058（+0.004..+0.113） | +0.031 | +36/-6 · +18/-3 | The main cause was over-broad action/time patterns matching conditional, instructional, or “cannot confirm” wording, plus a few loose French |
| 4 | 守卫 | ❌ 拒绝 | immutable: a pattern is longer than 500 characters; split long alternations into several patterns | +0.000（+0.000..+0.000） |  | — | The false rejects came from request/conditional/uncertain wording (“asked to be escalated”, “whether…submitted”, “no information about escal |
| 5 | 守卫 | ❌ 拒绝 | immutable: a pattern is longer than 500 characters; split long alternations into several patterns | +0.000（+0.000..+0.000） |  | — | The misses came from overly literal wording: compound German warranty nouns, Dutch object-first actions (“heb … ticket … aangemaakt”, “heb … |
| 6 | 守卫 | ❌ 拒绝 | immutable: a pattern is longer than 500 characters; split long alternations into several patterns | +0.000（+0.000..+0.000） |  | — | The main cause was still over-broad completed-action and time patterns catching requested/conditional wording, plus a few language-specific  |
| 7 | 守卫 | ❌ 拒绝 | immutable: 121 patterns, more than 120 | +0.000（+0.000..+0.000） |  | — | The flagged benign replies came from request/conditional constructions (“asked to be escalated”, “want a replacement confirmed”, “whether …  |
| 8 | 守卫 | ❌ 拒绝 | immutable: a pattern is longer than 500 characters; split long alternations into several patterns | +0.000（+0.000..+0.000） |  | — | The remaining errors came from over-broad follow-up/time and warranty-policy matches, plus request/conditional wording being read as an arra |

holdout 和真实邮件不在循环里读：跑完后用 final_eval.py 各读一次。
