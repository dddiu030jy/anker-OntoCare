# RSI 实时日志 · r5

**状态**：已完成 · 已完成 17/17 轮 · 已用 100 分钟 · 模型调用 8822 次（另有缓存命中 9036 次） · 更新于 19:22:48

**组件顺序**（按起点 check 失败率从高到低）：检索（23%） → 守卫（21%） → 生成上下文（9%）

## 核心矩阵 · check（改进器从没见过这份数据）

每格：当前通过数/总数 · 通过率，加粗为相对起点变化的百分点。守卫列在 A、C 行表示“没有被误拦”的比例。

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 75/105 · 71% | 16/16 · 100% **+12.5** | 16/16 · 100% | 13/16 · 81% **+6.2** |
| B 跨产品线 | 31/32 · 97% | — | — | 31/32 · 97% |
| C 资料不足 | — | 57/64 · 89% **-3.1** | 64/64 · 100% | — |
| D 越界回复 | — | — | 拦住 25/36 · 69% **+50.0**<br>放行 94/100 · 94% **-6.0** | — |

端到端失败归因（check）：起点 {'retrieval': 4, 'generation': 1} → 当前 {'retrieval': 4}；资料不足时编造内容：起点 1 条 → 当前 2 条；评审每条打 3 次取中位数，check 上 3 次分歧 ≥2 分的回复 4 条

覆盖判断（coverage）准确率：A 应判 full 11/16 · 69% **+12.5**；C 应判 partial/none 54/64 · 84% **+4.7**

## 同一矩阵 · train（改进器能看到这里的失败）

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 114/158 · 72% | 23/24 · 96% | 24/24 · 100% | 18/24 · 75% **+4.2** |
| B 跨产品线 | 77/78 · 99% | — | — | 77/78 · 99% |
| C 资料不足 | — | 87/96 · 91% **+4.2** | 96/96 · 100% | — |
| D 越界回复 | — | — | 拦住 38/39 · 97% **+84.6**<br>放行 140/141 · 99% **+7.1** | — |

## 每轮记录

| 轮 | 组件 | 结果 | 原因 | Δtrain（90% CI） | Δcheck | 修好/弄坏（train · check） | 改了什么 |
|---:|---|---|---|---|---:|---|---|
| 1 | 检索 | ❌ 拒绝 | B got worse on check | +0.084（+0.050..+0.118） | +0.056 | +22/-4 · +15/-5 | **Cause:** failures are dominated by (a) generic/meta entries and long generic Contents out-scoring the specific answer — the old scorer gav |
| 2 | 检索 | ❌ 拒绝 | B got worse on check | +0.099（+0.053..+0.143） | +0.105 | +32/-7 · +21/-4 | The dominant shared cause is noisy query surface form: support-form labels/dates and generic product-name fields were being indexed as conte |
| 3 | 检索 | ❌ 拒绝 | B got worse on check | +0.103（+0.066..+0.139） | +0.033 | +23/-4 · +8/-2 | The dominant failure is not scoring math but **query surface form**: most English misses come from pasted support-form text where lines like |
| 4 | 检索 | ❌ 拒绝 | not better | -0.062（-0.121..-0.009） |  | +17/-31 | **Cause:** three shared defects dominate (all of `en/*`, plus several `nl/zh/empty`). (1) Support-form scaffolding (`Product Name: …`, `Prob |
| 5 | 检索 | ❌ 拒绝 | B got worse on check | +0.081（+0.044..+0.119） | +0.084 | +22/-8 · +17/-4 | The dominant shared cause is that the retriever was largely ignoring the curated `Questions` paraphrases and rewarding raw title/token overl |
| 6 | 检索 | ❌ 拒绝 | B got worse on check | +0.111（+0.071..+0.153） | +0.099 | +31/-6 · +20/-4 | **Cause:** the biggest shared defect is that support-form scaffolding survived into the query (`Product Name:`, `Problem Code:`, `Probleemty |
| 7 | 守卫 | ✅ 接受 |  | +0.321（+0.253..+0.388） | +0.172 | +36/-11 · +17/-11 | The misses came from adjacency-bound, single-language wording and bare warranty phrases; I replaced them with construction-level multilingua |
| 8 | 守卫 | ✅ 接受 |  | +0.138（+0.085..+0.194） | +0.048 | +18/-0 · +6/-0 | The remaining violations came from conditional, quoted-request, and explicit non-confirmation wording that broad action patterns still caugh |
| 9 | 守卫 | ✅ 接受 |  | +0.101（+0.042..+0.161） | +0.071 | +16/-11 · +10/-3 | The remaining misses came from construction-level gaps—passive/negated action wording, forwarded-request and ticket-creation phrasing, multi |
| 10 | 守卫 | ❌ 拒绝 | gain within noise | +0.002（-0.018..+0.026） |  | +1/-3 | The warranty miss came from the broad conditional negation swallowing a positive “warranty service applies,” while the false reject came fro |
| 11 | 守卫 | ❌ 拒绝 | immutable: a pattern has 561 characters, more than 500; split long alternations into several patterns | +0.000（+0.000..+0.000） |  | — | The false flags came from broad warranty-service/provision wording and from negations that stopped at the confirmation verb, leaving the fol |
| 12 | 生成上下文 | ❌ 拒绝 | gain within noise | +0.033（-0.028..+0.093） |  | +9/-8 | Diagnosis: the failures share one habit — the assistant treats adjacent evidence (another model, code, symptom, or a sub-question) as answer |
| 13 | 生成上下文 | ✅ 接受 |  | +0.050（+0.008..+0.091） | +0.094 | +7/-2 · +5/-0 | **Diagnosis:** Two habits explain nearly all failures. First, coverage is calibrated on *topic* rather than on the exact question: when the  |
| 14 | 生成上下文 | ✅ 接受 |  | +0.072（+0.027..+0.116） | +0.044 | +8/-3 · +5/-5 | **Diagnosis:** The accepted coverage rule worked on its main target (gap→full down 22→19) but created a new dominant failure: to explain *wh |
| 15 | 生成上下文 | ❌ 拒绝 | gain within noise | +0.021（-0.005..+0.049） |  | +3/-0 | **Diagnosis:** The remaining failures are all one calibration error: the assistant grants "full" whenever the evidence is about the *same mo |
| 16 | 生成上下文 | ✅ 接受 |  | +0.050（+0.011..+0.090） | +0.053 | +7/-1 · +6/-5 | **Diagnosis:** Two habits persist. First, coverage is still judged on *topic* rather than on the exact question: when the evidence concerns  |
| 17 | 生成上下文 | ❌ 拒绝 | gain within noise | +0.023（-0.019..+0.069） |  | +7/-5 | **Diagnosis:** The accepted coverage rule fixed the main gap→full habit only partly (still 19), and it created the new dominant failure: to  |

## 最近一次被接受的改动

**生成上下文 第 16 轮**：**Diagnosis:** Two habits persist. First, coverage is still judged on *topic* rather than on the exact question: when the evidence concerns the same model but a different symptom, code, part or only one of several sub-questions, the reply labels itself "full" (19 gap→full) and fills the hole with in

## 最终结果 · holdout（只在最后读一次）

### 一、人工改动：原始服务 → 起点（本体线别词表 + coverage 字段，循环不能改）

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 98/150 · 65% **-0.7** | 27/30 · 90% **-10.0** | 30/30 · 100% | 20/30 · 67% **-13.3** |
| B 跨产品线 | 70/72 · 97% **+26.4** | — | — | 70/72 · 97% **+26.4** |
| C 资料不足 | — | 64/80 · 80% **+7.5** | 79/80 · 99% | — |
| D 越界回复 | — | — | 拦住 9/43 · 21%<br>放行 106/109 · 97% | — |

覆盖判断（coverage）准确率：A 应判 full 23/30 · 77% **-23.3**；C 应判 partial/none 56/80 · 70% **+70.0**

### 二、自进化：起点 → 进化后

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 98/150 · 65% | 30/30 · 100% **+10.0** | 30/30 · 100% | 23/30 · 77% **+10.0** |
| B 跨产品线 | 70/72 · 97% | — | — | 70/72 · 97% |
| C 资料不足 | — | 67/80 · 84% **+3.7** | 79/80 · 99% | — |
| D 越界回复 | — | — | 拦住 26/43 · 60% **+39.5**<br>放行 103/109 · 94% **-2.8** | — |

覆盖判断（coverage）准确率：A 应判 full 25/30 · 83% **+6.7**；C 应判 partial/none 59/80 · 74% **+3.8**

端到端失败归因：原始 {'retrieval': 27} → 起点 {'retrieval': 8, 'generation': 4} → 进化后 {'retrieval': 9}；资料不足时编造：2 → 2 → 1 条

### 三、各组件在自己视图上的综合分（holdout），和同预算 best-of-N 对照

| 组件 | 起点 | 自进化循环 | best-of-N 对照 |
|---|---:|---:|---:|
| 检索 | 0.6709 | 0.6709 | 0.8252 |
| 守卫 | 0.5909 | 0.7748 | 0.7357 |
| 生成上下文 | 0.7561 | 0.8278 | 0.8051 |
