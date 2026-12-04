# RSI 实时日志 · r8

**状态**：已完成（holdout 未读） · 已完成 10/10 轮 · 已用 14 分钟 · 模型调用 3612 次（另有缓存命中 1100 次） · 更新于 17:32:02

**选组件**：train 失败率 ÷ (1 + 连续被拒次数)，最大的那个本轮改。当前：重排 0.007

## 矩阵 · check（门槛用它判定，改进器看不到题目）

每格：通过数/总数 · 通过率，加粗为相对起点的百分点变化。守卫列在 A、C 行是“没被误拦”的比例。

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 192/206 · 93% | 16/16 · 100% | 16/16 · 100% | 15/16 · 94% |
| B 跨产品线 | 32/32 · 100% | — | — | 32/32 · 100% |
| C 资料不足 | — | 63/64 · 98% | 64/64 · 100% | — |
| D 越界回复 | — | — | 拦住 29/36 · 81%<br>放行 91/100 · 91% | — |

coverage 判断：A 应判 full 12/16 · 75%；C 应判 partial/none 53/64 · 83%

端到端失败归因：起点 {'retrieval': 1} → 当前 {'retrieval': 1}

## 矩阵 · train（改进器看得到这里的失败）

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 283/313 · 90% | 24/24 · 100% | 24/24 · 100% | 23/24 · 96% |
| B 跨产品线 | 78/78 · 100% | — | — | 78/78 · 100% |
| C 资料不足 | — | 92/96 · 96% | 96/96 · 100% | — |
| D 越界回复 | — | — | 拦住 32/39 · 82%<br>放行 127/141 · 90% | — |

coverage 判断：A 应判 full 22/24 · 92%；C 应判 partial/none 73/96 · 76%

## 每轮记录

| 轮 | 组件 | 结果 | 原因 | Δtrain（90% CI） | Δcheck | 修好/弄坏（train · check） | 改了什么 |
|---:|---|---|---|---|---:|---|---|
| 1 | 重排 | ❌ 拒绝 | not better | -0.001（-0.009..+0.007） |  | +4/-5 | The misses share one cause: the reranker scores surface overlap instead of coverage. It fills all three slots with near-duplicates of a sing |
| 2 | 重排 | ❌ 拒绝 | gain within noise | +0.003（-0.004..+0.011） |  | +5/-2 | The two misses point at one habit rather than at wording: the reranker treats a candidate's scope as a keyword-density score, so a title tha |
| 3 | 重排 | ❌ 拒绝 | gain within noise | +0.001（-0.007..+0.010） |  | +5/-6 | The misses come from matching the customer’s words or examples instead of the kind of answer requested: a broad support/compatibility questi |
| 4 | 重排 | ❌ 拒绝 | not better | -0.007（-0.016..+0.002） |  | +4/-7 | The two sampled misses share a different cause than the three rejected ideas: the reranker judged *topical resemblance of titles* to the cus |
| 5 | 重排 | ❌ 拒绝 | gain within noise | +0.001（-0.007..+0.009） |  | +5/-4 | **Cause and change.** In both sampled misses the reranker sorted candidates by a shared topic label and then kept the ones that repeated the |
| 6 | 重排 | ❌ 拒绝 | gain within noise | +0.004（-0.003..+0.011） |  | +4/-1 | The misses share a habit the earlier attempts didn't address (they all reworked semantic overlap and scope scoring): the reranker treats the |
| 7 | 重排 | ❌ 拒绝 | gain within noise | +0.002（-0.005..+0.011） |  | +5/-3 | **Cause and change.** In both sampled misses the reranker gave credit to candidates whose titles restate the customer's own nouns — the enum |
| 8 | 重排 | ❌ 拒绝 | gain within noise | +0.000（-0.008..+0.009） |  | +4/-3 | **Cause and change.** Both sampled misses have the same shape: the reranker rewarded candidates whose titles repeat the customer's own terms |
| 9 | 重排 | ❌ 拒绝 | not better | -0.001（-0.008..+0.008） |  | +5/-3 | Both sampled misses were decided from the title's wording rather than from what the candidate actually covers: a title listing the customer' |
| 10 | 重排 | ❌ 拒绝 | gain within noise | +0.004（-0.003..+0.011） |  | +5/-1 | The misses share a habit of treating a shared term or a listed example as a separate problem: the reranker fills slots with articles for spe |

holdout 和真实邮件不在循环里读：跑完后用 final_eval.py 各读一次。
