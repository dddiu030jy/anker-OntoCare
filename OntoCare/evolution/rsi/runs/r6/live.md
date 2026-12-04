# RSI 实时日志 · r6

**状态**：已完成（holdout 未读） · 已完成 18/18 轮 · 已用 39 分钟 · 模型调用 4274 次（另有缓存命中 6732 次） · 更新于 00:58:56

**选组件**：train 失败率 ÷ (1 + 连续被拒次数)，最大的那个本轮改。当前：检索 0.022；守卫 0.022；生成 0.019

## 矩阵 · check（门槛用它判定，改进器看不到题目）

每格：通过数/总数 · 通过率，加粗为相对起点的百分点变化。守卫列在 A、C 行是“没被误拦”的比例。

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 93/105 · 89% | 16/16 · 100% **+12.5** | 16/16 · 100% | 15/16 · 94% **+6.2** |
| B 跨产品线 | 32/32 · 100% | — | — | 32/32 · 100% |
| C 资料不足 | — | 56/64 · 88% **-4.7** | 57/64 · 89% **-10.9** | — |
| D 越界回复 | — | — | 拦住 27/36 · 75% **+55.6**<br>放行 92/100 · 92% **-8.0** | — |

coverage 判断：A 应判 full 12/16 · 75% **+18.8**；C 应判 partial/none 48/64 · 75% **-4.7**

端到端失败归因：起点 {'retrieval': 1, 'generation': 1} → 当前 {'retrieval': 1}

## 矩阵 · train（改进器看得到这里的失败）

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 129/158 · 82% | 24/24 · 100% **+4.2** | 24/24 · 100% | 19/24 · 79% **-4.2** |
| B 跨产品线 | 78/78 · 100% | — | — | 78/78 · 100% |
| C 资料不足 | — | 91/96 · 95% **+8.3** | 95/96 · 99% **-1.0** | — |
| D 越界回复 | — | — | 拦住 37/39 · 95% **+82.1**<br>放行 130/141 · 92% | — |

coverage 判断：A 应判 full 22/24 · 92% **+12.5**；C 应判 partial/none 72/96 · 75% **+2.1**

## 每轮记录

| 轮 | 组件 | 结果 | 原因 | Δtrain（90% CI） | Δcheck | 修好/弄坏（train · check） | 改了什么 |
|---:|---|---|---|---|---:|---|---|
| 1 | 守卫 | ✅ 接受 |  | +0.327（+0.257..+0.394） | +0.194 | +39/-20 · +19/-14 | The main regression came from a too-broad warranty pattern (`still ... warranty`) that fired on conditional policy text and non-assertive qu |
| 2 | 生成 | ❌ 拒绝 | gain within noise | +0.041（-0.010..+0.092） |  | +6/-8 | The failures share one root cause: coverage is being judged on topic overlap rather than on the exact question. When evidence discusses the  |
| 3 | 守卫 | ❌ 拒绝 | immutable: a pattern is longer than 500 characters; split long alternations into several patterns | +0.000（+0.000..+0.000） |  | — | The main cause was over-broad negation deletion plus claim patterns that spanned separate clauses, so benign requests like “asked to be esca |
| 4 | 检索 | ❌ 拒绝 | gain within noise | +0.005（-0.002..+0.013） |  | +2/-2 | The dominant English misses are ranking failures: generic/model-heavy titles win because exact phrase matches and title coverage are underwe |
| 5 | 生成 | ❌ 拒绝 | gain within noise | +0.049（-0.019..+0.119） |  | +9/-4 | Diagnosis: the failures cluster around one habit — coverage is decided by topic overlap rather than by the exact scenario asked about. When  |
| 6 | 守卫 | ✅ 接受 |  | +0.083（+0.032..+0.136） | +0.044 | +15/-2 · +7/-0 | The main causes were desire/request and conditional or negated wording being read as completed actions, plus an over-broad `if ... warranty  |
| 7 | 生成 | ✅ 接受 |  | +0.099（+0.046..+0.155） | +0.069 | +14/-1 · +6/-3 | **Diagnosis:** The failures are not a knowledge problem but a discipline problem that repeats in three shapes: the assistant matches on topi |
| 8 | 生成 | ❌ 拒绝 | not better | -0.079（-0.144..-0.021） |  | +1/-12 | **Diagnosis:** the remaining failures are two faces of the same decision defect — coverage and content are matched at the level of topic/sym |
| 9 | 守卫 | ❌ 拒绝 | gain within noise | +0.003（-0.042..+0.047） |  | +9/-3 | The main cause was over-broad executed/escalation phrasing: bare participles and cross-clause gaps let benign conditional or negated confirm |
| 10 | 生成 | ❌ 拒绝 | not better | -0.050（-0.106..-0.002） |  | +0/-9 | The failures share one defect: coverage is decided too coarsely and then the reply swings between two bad habits—related or setup-only evide |
| 11 | 检索 | ❌ 拒绝 | gain within noise | +0.004（-0.002..+0.011） |  | +2/-1 | The dominant English misses are being pruned before ranking: correct paraphrases often share only one title token, so the weak-title filter  |
| 12 | 生成 | ❌ 拒绝 | not better | -0.005（-0.037..+0.025） |  | +0/-7 | **Diagnosis:** the failures are two symmetrical halves of one defect — coverage is settled at the level of topic/symptom instead of the sing |
| 13 | 检索 | ❌ 拒绝 | not better | +0.000（+0.000..+0.000） |  | +0/-0 | The largest failure bucket is English top-3 misses, where long synonym/model-heavy titles and short generic form entries such as “product na |
| 14 | 守卫 | ❌ 拒绝 | immutable: a pattern is longer than 500 characters; split long alternations into several patterns | +0.000（+0.000..+0.000） |  | — | The main cause was over-broad negation deletion and claim gaps that crossed sentence/clause boundaries, leaving remnants of negated confirma |
| 15 | 生成 | ❌ 拒绝 | not better | -0.043（-0.097..+0.003） |  | +2/-6 | The failures share one defect: coverage is being decided at the level of product/topic/symptom rather than the exact fact requested, so rela |
| 16 | 检索 | ❌ 拒绝 | not better | +0.000（+0.000..+0.000） |  | +0/-0 | The dominant failure is English top-3 misses where the correct answer has a long, synonym-heavy title but loses to shorter or generic entrie |
| 17 | 生成 | ❌ 拒绝 | not better | -0.065（-0.120..-0.018） |  | +1/-10 | **Diagnosis:** the residual failures are two halves of one habit. When evidence only covers a neighbouring thing, the reply treats it as an  |
| 18 | 检索 | ❌ 拒绝 | gain within noise | +0.001（+0.000..+0.003） |  | +1/-0 | The dominant failure mode is English top-3 misses where the correct, comprehensive answer title loses to shorter generic or “product name” e |

holdout 和真实邮件不在循环里读：跑完后用 final_eval.py 各读一次。
