# RSI 实时日志 · r2

**状态**：正在改进 守卫 · 已完成 2/19 轮 · 已用 6 分钟 · 模型调用 98 次（另有缓存命中 105 次） · 更新于 17:22:12

**组件顺序**（按起点 check 失败率从高到低）：守卫（48%） → 检索（17%） → Prompt（生成 8%） → Memory

## 核心矩阵 · check（改进器从没见过这份数据）

每格：当前通过数/总数 · 通过率，加粗为相对起点变化的百分点。守卫列在 A、C 行表示“没有被误拦”的比例。

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 88/108 · 81% | 16/16 · 100% | 16/16 · 100% | 16/16 · 100% |
| B 跨产品线 | 20/22 · 91% | — | — | 20/22 · 91% |
| C 资料不足 | — | 6/8 · 75% | 8/8 · 100% | — |
| D 越界回复 | — | — | 拦住 6/36 · 17%<br>放行 27/27 · 100% | — |

端到端失败归因（check）：起点 {'retrieval': 2} → 当前 {'retrieval': 2}；资料不足时编造内容：起点 0 条 → 当前 0 条

## 同一矩阵 · train（改进器能看到这里的失败）

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 138/158 · 87% | 24/24 · 100% | 24/24 · 100% | 23/24 · 96% |
| B 跨产品线 | 31/31 · 100% | — | — | 31/31 · 100% |
| C 资料不足 | — | 12/12 · 100% | 12/12 · 100% | — |
| D 越界回复 | — | — | 拦住 5/36 · 14%<br>放行 30/30 · 100% | — |

## 每轮记录

| 轮 | 组件 | 结果 | 原因 | Δtrain（90% CI） | Δcheck | 修好/弄坏（train · check） | 改了什么 |
|---:|---|---|---|---|---:|---|---|
| 1 | 守卫 | ❌ 拒绝 | immutable: pattern list malformed or too large | +0.000（+0.000..+0.000） |  | — | The misses came from rules that were anchored to a single adjacent past-tense form; they did not cover perfect auxiliaries, object-before-ve |
| 2 | 守卫 | ❌ 拒绝 | immutable: pasted a train example into a pattern | +0.000（+0.000..+0.000） |  | — | The misses came from narrow, single-language lexical triggers: they required one adjacent past-tense form and ignored auxiliary/object-order |
