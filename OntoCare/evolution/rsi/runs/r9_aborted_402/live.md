# RSI 实时日志 · r9

**状态**：第 4 轮：改进重排 · 已完成 3/10 轮 · 已用 3 分钟 · 模型调用 378 次（另有缓存命中 1687 次） · 更新于 17:35:35

**选组件**：train 失败率 ÷ (1 + 连续被拒次数)，最大的那个本轮改。当前：重排 0.016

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
| 1 | 重排 | ❌ 拒绝 | not better | -0.014（-0.025..-0.004） |  | +3/-13 | The two misses share one cause: the reranker matched on topic words and preferred the most detailed-looking candidates, ignoring whether the |
| 2 | 重排 | ❌ 拒绝 | not better | -0.051（-0.066..-0.037） |  | +0/-31 | configuration step: k=30 snippet=300 (was k=20 snippet=300); 28 misses had the answer outside the candidates |
| 3 | 重排 | ❌ 拒绝 | model call failed: model call failed: HTTPError: HTTP Error 402: Payment Required | +0.000（+0.000..+0.000） |  | — |  |

holdout 和真实邮件不在循环里读：跑完后用 final_eval.py 各读一次。
