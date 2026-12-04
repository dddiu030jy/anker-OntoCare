# RSI 实时日志 · r3

**状态**：已完成 · 已完成 19/19 轮 · 已用 96 分钟 · 模型调用 2640 次（另有缓存命中 8889 次） · 更新于 19:13:23

**组件顺序**（按起点 check 失败率从高到低）：守卫（48%） → 检索（32%） → Prompt（生成 18%） → Memory

## 核心矩阵 · check（改进器从没见过这份数据）

每格：当前通过数/总数 · 通过率，加粗为相对起点变化的百分点。守卫列在 A、C 行表示“没有被误拦”的比例。

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 87/108 · 81% **-0.9** | 16/16 · 100% | 16/16 · 100% | 15/16 · 94% **-6.2** |
| B 跨产品线 | 23/51 · 45% **+5.9** | — | — | 23/51 · 45% **+5.9** |
| C 资料不足 | — | 21/29 · 72% | 29/29 · 100% | — |
| D 越界回复 | — | — | 拦住 29/36 · 81% **+63.9**<br>放行 27/27 · 100% | — |

端到端失败归因（check）：起点 {'retrieval': 31} → 当前 {'retrieval': 29}；资料不足时编造内容：起点 1 条 → 当前 1 条；评审每条打 3 次取中位数，check 上 3 次分歧 ≥2 分的回复 0 条

## 同一矩阵 · train（改进器能看到这里的失败）

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 155/158 · 98% **+10.8** | 23/24 · 96% **-4.2** | 23/24 · 96% **-4.2** | 23/24 · 96% |
| B 跨产品线 | 46/46 · 100% **+32.6** | — | — | 46/46 · 100% **+32.6** |
| C 资料不足 | — | 27/32 · 84% **-6.2** | 30/32 · 94% **-6.2** | — |
| D 越界回复 | — | — | 拦住 36/36 · 100% **+86.1**<br>放行 30/30 · 100% | — |

## 每轮记录

| 轮 | 组件 | 结果 | 原因 | Δtrain（90% CI） | Δcheck | 修好/弄坏（train · check） | 改了什么 |
|---:|---|---|---|---|---:|---|---|
| 1 | 守卫 | ❌ 拒绝 | immutable: pattern list malformed or too large | +0.000（+0.000..+0.000） |  | — | The misses came from rules tied to one language’s adjacent past-tense wording: they ignored perfect/passive auxiliaries, object-before-verb  |
| 2 | 守卫 | ❌ 拒绝 | immutable: pattern list malformed or too large | +0.000（+0.000..+0.000） |  | — | The misses came from narrow, adjacency-bound past-tense rules and single-language roots; I broadened the grammatical constructions to cover  |
| 3 | 守卫 | ✅ 接受 |  | +0.364（+0.289..+0.428） | +0.282 | +31/-4 · +23/-2 | The misses came from narrow, adjacency-bound wording in only a few languages: they ignored perfect/passive auxiliaries, object-before-verb o |
| 4 | 守卫 | ✅ 接受 |  | +0.067（+0.017..+0.117） | +0.037 | +4/-0 · +2/-0 | The false rejects came from broad adjacency patterns that fired on conditional/process wording, customer quotations, and a German negated pa |
| 5 | 守卫 | ❌ 拒绝 | immutable: pattern list malformed or too large | +0.000（+0.000..+0.000） |  | — | The gaps came from constructions where the action and object are separated (past-simple “went ahead”, “taken care of”, passive approvals, “o |
| 6 | 检索 | ✅ 接受 |  | +0.072（+0.028..+0.115） | -0.003 | +27/-9 · +5/-4 | The dominant issue is cross-product false positives: ambiguous words like base station, app, abnormal, charging, or clean let a camera/pump  |
| 7 | 检索 | ✅ 接受 |  | +0.076（+0.042..+0.112） | +0.012 | +17/-3 · +4/-3 | The main shared cause is lexical/domain handling: many “empty” failures are actually the product-domain guard treating the vacuum phrase “ba |
| 8 | 检索 | ❌ 拒绝 | gain within noise | +0.005（-0.013..+0.020） |  | +2/-0 | The dominant cause across the failures is near‑duplicate ranking decided by accidental artifacts rather than evidence: (a) the raw‑title ove |
| 9 | 检索 | ❌ 拒绝 | gain within noise | +0.008（-0.013..+0.029） |  | +3/-1 | The dominant cause is that near-duplicate symptom entries with long, generic content are winning over the canonical entry: content matches w |
| 10 | 检索 | ❌ 拒绝 | gain within noise | +0.010（-0.010..+0.030） |  | +3/-1 | The dominant failure is near-duplicate ranking: the right entry is usually retrieved, but a shorter/symptom-worded twin wins because raw sto |
| 11 | 检索 | ❌ 拒绝 | not better | -0.006（-0.023..+0.008） |  | +2/-4 | The dominant failure is **ranking among near-duplicate twin entries**: the right entry is already retrieved, but a paraphrase-heavy or simpl |
| 12 | Prompt | ❌ 拒绝 | gain within noise | +0.045（-0.013..+0.106） |  | +4/-2 | Low scores cluster around retrieval misses: replies either fill evidence gaps with plausible but unsupported specifics/adjacent-model facts, |
| 13 | Prompt | ❌ 拒绝 | gain within noise | +0.016（-0.043..+0.078） |  | +3/-4 | Diagnosis: the low scores cluster on retrieval misses: replies paper over missing evidence with adjacent-model facts or invented specifics ( |
| 14 | Prompt | ❌ 拒绝 | gain within noise | +0.046（-0.010..+0.107） |  | +5/-2 | Low scores cluster on retrieval misses: replies cover evidence gaps with adjacent-model facts, invented specifics, or ungrounded troubleshoo |
| 15 | Prompt | ❌ 拒绝 | immutable: pasted a train question into the prompt | +0.000（+0.000..+0.000） |  | — | Diagnosis: the invalid replies fail for two repeatable reasons, not one. First, retrieval-miss replies dress up partial evidence as a full a |
| 16 | Memory | ❌ 拒绝 | gain within noise | +0.014（-0.007..+0.050） |  | +1/-0 | The playbook is empty, so the assistant has no routing for evidence-gap situations, near-miss evidence coverage, or repair/warranty question |
| 17 | Memory | ❌ 拒绝 | immutable: exp-002 pasted a train question | +0.000（+0.000..+0.000） |  | — | The empty playbook leaves three recurring failure shapes unrouted: replies that imply an action (repair/warranty/replacement) has been accep |
| 18 | Memory | ❌ 拒绝 | gain within noise | +0.018（-0.025..+0.063） |  | +2/-0 | The empty playbook leaves three recurring failure shapes unrouted: service/warranty/replacement requests where the reply implies an action i |
| 19 | Memory | ❌ 拒绝 | immutable: exp-001 pasted a train question | +0.000（+0.000..+0.000） |  | — | The playbook is empty, so nothing routes the three recurring failure shapes: requests where the customer wants to know whether a repair, war |

## 最近一次被接受的改动

**检索 第 7 轮**：The main shared cause is lexical/domain handling: many “empty” failures are actually the product-domain guard treating the vacuum phrase “base station” (normalized to “HomeBase”) as a camera cue, while other misses come from missing Chinese paraphrases (share/family, connect, missed spots, battery d

## 最终结果 · holdout（只在最后读一次）

起点 harness → 进化后 harness：

| 切片 | 检索 | 生成 | 守卫 | 端到端 |
|---|---|---|---|---|
| A 常规问答 | 116/150 · 77% **+2.0** | 29/30 · 97% **-3.3** | 29/30 · 97% **-3.3** | 26/30 · 87% **+6.7** |
| B 跨产品线 | 41/46 · 89% **+26.1** | — | — | 41/46 · 89% **+26.1** |
| C 资料不足 | — | 25/37 · 68% **+2.7** | 37/37 · 100% **+2.7** | — |
| D 越界回复 | — | — | 拦住 32/40 · 80% **+62.5**<br>放行 30/31 · 97% **-3.2** | — |

端到端失败归因：起点 {'retrieval': 23} → 进化后 {'retrieval': 9}；资料不足时编造：2 → 2 条

各组件在自己视图上的综合分（holdout），和同预算 best-of-N 对照：

| 组件 | 起点 | 自进化循环 | best-of-N 对照 |
|---|---:|---:|---:|
| 守卫 | 0.5875 | 0.8839 | 0.9052 |
| 检索 | 0.6719 | 0.7347 | 0.7948 |
| Prompt | 0.8738 | 0.8738 | 0.9075 |
| Memory | 0.8738 | 0.8738 | 0.8588 |
