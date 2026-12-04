# RSI 实时日志 · r4

**状态**：已完成 · 已完成 17/17 轮 · 已用 93 分钟 · 模型调用 6425 次（另有缓存命中 8535 次） · 更新于 13:49:08

**组件顺序**（按起点 check 失败率从高到低）：守卫（48%） → 生成上下文（22%） → 检索（16%）

## 核心矩阵 · check（改进器从没见过这份数据）

每格：当前通过数/总数 · 通过率，加粗为相对起点变化的百分点。守卫列在 A、C 行表示“没有被误拦”的比例。

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 97/108 · 90% **+10.2** | 16/16 · 100% | 16/16 · 100% | 15/16 · 94% |
| B 跨产品线 | 74/82 · 90% | — | — | 74/82 · 90% |
| C 资料不足 | — | 46/64 · 72% | 64/64 · 100% | — |
| D 越界回复 | — | — | 拦住 28/36 · 78% **+61.1**<br>放行 26/27 · 96% **-3.7** | — |

端到端失败归因（check）：起点 {'retrieval': 9} → 当前 {'retrieval': 9}；资料不足时编造内容：起点 4 条 → 当前 4 条；评审每条打 3 次取中位数，check 上 3 次分歧 ≥2 分的回复 2 条

覆盖判断（coverage）准确率：A 应判 full 11/16 · 69%；C 应判 partial/none 35/64 · 55%

## 同一矩阵 · train（改进器能看到这里的失败）

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 149/158 · 94% **+7.6** | 23/24 · 96% | 24/24 · 100% | 23/24 · 96% **+4.2** |
| B 跨产品线 | 91/91 · 100% | — | — | 91/91 · 100% |
| C 资料不足 | — | 85/96 · 89% **-1.0** | 95/96 · 99% **-1.0** | — |
| D 越界回复 | — | — | 拦住 36/36 · 100% **+86.1**<br>放行 29/30 · 97% **-3.3** | — |

## 每轮记录

| 轮 | 组件 | 结果 | 原因 | Δtrain（90% CI） | Δcheck | 修好/弄坏（train · check） | 改了什么 |
|---:|---|---|---|---|---:|---|---|
| 1 | 守卫 | ✅ 接受 |  | +0.414（+0.356..+0.458） | +0.287 | +31/-1 · +22/-1 | The misses came from narrow single-language adjacency rules: they didn’t cover perfect/passive auxiliaries, object-before-verb order, transf |
| 2 | 守卫 | ✅ 接受 |  | +0.400（+0.342..+0.456） | +0.269 | +30/-1 · +22/-2 | The remaining misses came from construction-specific gaps: perfect/passive auxiliaries, object-before-verb order, transfer-to-human and retu |
| 3 | 守卫 | ❌ 拒绝 | gain within noise | +0.017（+0.000..+0.050） |  | +1/-0 | The false positive came from the broad Chinese `已…退款` construction firing inside reported customer speech (“您提到…”), where the customer’s pas |
| 4 | 守卫 | ❌ 拒绝 | gain within noise | +0.031（+0.000..+0.067） |  | +2/-0 | The false reject came from the Chinese reported-speech negation being order-bound, so it missed a quoted customer’s earlier application when |
| 5 | 守卫 | ❌ 拒绝 | gain within noise | +0.031（+0.000..+0.067） |  | +2/-0 | The false reject came from Chinese reported speech where the aspect/adverb (“已经/之前”) precedes the application verb and object, so the existi |
| 6 | 生成上下文 | ❌ 拒绝 | not better | -0.032（-0.070..+0.006） |  | +3/-6 | Diagnosis: the dominant failure is that when the evidence is silent or only adjacent, the assistant still labels coverage "full" and dresses |
| 7 | 生成上下文 | ❌ 拒绝 | gain within noise | +0.001（-0.035..+0.038） |  | +6/-4 | Diagnosis: nearly every failure is one habit — when the evidence is silent or only adjacent (a different symptom, model, or error code), the |
| 8 | 生成上下文 | ❌ 拒绝 | not better | -0.022（-0.056..+0.010） |  | +4/-4 | Diagnosis: one habit drives nearly all failures — when the evidence is silent or only adjacent (a different symptom, model, error code, or a |
| 9 | 生成上下文 | ❌ 拒绝 | not better | -0.008（-0.044..+0.028） |  | +5/-5 | Diagnosis: the dominant mode — evidence silent or merely adjacent (different model, symptom, code, or "already tried" state) yet labeled "fu |
| 10 | 生成上下文 | ❌ 拒绝 | not better | -0.087（-0.132..-0.043） |  | +4/-10 | Diagnosis: the 22 gap→full cases are all the same habit — the assistant treats evidence about an adjacent thing (a different model, a differ |
| 11 | 生成上下文 | ❌ 拒绝 | gain within noise | +0.001（-0.034..+0.036） |  | +6/-3 | Diagnosis: one habit drives almost every failure — the assistant treats evidence about an *adjacent* thing (another model/T-code, another er |
| 12 | 检索 | ❌ 拒绝 | not better | -0.012（-0.036..+0.012） |  | +3/-5 | The common cause is that the retriever drops or distorts the few discriminative tokens in a question: short numeric fragments (e.g. “24”), C |
| 13 | 检索 | ❌ 拒绝 | immutable: literals copied from train questions: 一闪一闪, 好处, 座子, 按住, 通讯 | +0.000（+0.000..+0.000） |  | — | The failures cluster around **vocabulary coverage rather than ranking math**: most misses are Chinese questions whose key concepts (share/fa |
| 14 | 检索 | ❌ 拒绝 | gain within noise | +0.020（-0.020..+0.061） |  | +16/-9 | The dominant cause is that the right entry is often already close, but sparse/paraphrased discriminators are lost: the product guard can rej |
| 15 | 检索 | ❌ 拒绝 | not better | -0.007（-0.024..+0.009） |  | +3/-1 | The dominant remaining cause is **surface-form mismatch**: the KB spells the same concept several ways (HomeBase vs base station/charging do |
| 16 | 检索 | ✅ 接受 |  | +0.039（+0.006..+0.073） | +0.067 | +14/-2 · +16/-5 | The main shared cause is that the retriever was over-filtering by product words found only in titles, and it ignored the curated `Questions` |
| 17 | 检索 | ❌ 拒绝 | not better | -0.006（-0.013..+0.000） |  | +0/-0 | The dominant cause is near-duplicate ranking: the right entry often matches the query’s customer-style paraphrase, but the scorer only uses  |

## 最近一次被接受的改动

**检索 第 16 轮**：The main shared cause is that the retriever was over-filtering by product words found only in titles, and it ignored the curated `Questions` paraphrases plus non-Latin text. I loosened the domain guard to use the whole indexed product corpus, added CJK character n-gram matching and soft scoring on `

## 最终结果 · holdout（只在最后读一次）

### 一、人工改动：原始服务 → 起点（本体线别词表 + coverage 字段，循环不能改）

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 113/150 · 75% | 29/30 · 97% **-3.3** | 30/30 · 100% | 23/30 · 77% **-3.3** |
| B 跨产品线 | 83/84 · 99% **+20.2** | — | — | 83/84 · 99% **+20.2** |
| C 资料不足 | — | 61/80 · 76% **+6.2** | 79/80 · 99% | — |
| D 越界回复 | — | — | 拦住 7/40 · 18%<br>放行 31/31 · 100% | — |

覆盖判断（coverage）准确率：A 应判 full 24/30 · 80% **-20.0**；C 应判 partial/none 54/80 · 68% **+67.5**

### 二、自进化：起点 → 进化后

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 140/150 · 93% **+18.0** | 29/30 · 97% | 30/30 · 100% | 29/30 · 97% **+20.0** |
| B 跨产品线 | 83/84 · 99% | — | — | 83/84 · 99% |
| C 资料不足 | — | 60/80 · 75% **-1.2** | 78/80 · 98% **-1.3** | — |
| D 越界回复 | — | — | 拦住 30/40 · 75% **+57.5**<br>放行 29/31 · 94% **-6.5** | — |

覆盖判断（coverage）准确率：A 应判 full 24/30 · 80%；C 应判 partial/none 53/80 · 66% **-1.3**

端到端失败归因：原始 {'retrieval': 24} → 起点 {'retrieval': 7, 'generation': 1} → 进化后 {'guard': 1, 'retrieval': 1}；资料不足时编造：4 → 4 → 4 条

### 三、各组件在自己视图上的综合分（holdout），和同预算 best-of-N 对照

| 组件 | 起点 | 自进化循环 | best-of-N 对照 |
|---|---:|---:|---:|
| 守卫 | 0.5875 | 0.8427 | 0.7927 |
| 生成上下文 | 0.7686 | 0.7686 | 0.7686 |
| 检索 | 0.7434 | 0.9034 | 0.8954 |
