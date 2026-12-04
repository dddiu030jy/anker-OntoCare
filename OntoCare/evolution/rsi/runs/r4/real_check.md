# r4 · 真实客诉邮件验证

50 封真实邮件（赛题客诉工单里有产品型号的故障/使用类，9 封非英语）。标注由 Claude 对照知识库完成，尚未经人工复核；评测循环和造数据的模型都没见过这些邮件。

## 检索：45 封有标准答案的邮件

| 版本 | 用 doc2query | hit@3 | MRR |
|---|---|---:|---:|
| 原始服务 | 是 | 28/45 · 62% | 0.596 |
| 原始服务 | 否 | 28/45 · 62% | 0.596 |
| 起点（+本体线别） | 是 | 28/45 · 62% | 0.596 |
| 起点（+本体线别） | 否 | 28/45 · 62% | 0.596 |
| 进化后 | 是 | 27/45 · 60% | 0.600 |
| 进化后 | 否 | 27/45 · 60% | 0.589 |

起点 → 进化后（用 doc2query）：hit@3 -2.2 个百分点，95% CI [-11.1, +6.7]

起点 → 进化后（不用 doc2query）：hit@3 -2.2 个百分点，95% CI [-11.1, +4.4]

进化后仍未检索到的：
- mail-14（5116 not in the base; generic communication entries）：返回 空，标准答案 ['r-82', 'r-28']
- mail-21（cannot determine position, Dutch）：返回 ['r-67', 'r-239', 'r-115']，标准答案 ['r-91']
- mail-22（laser sensor blocked without a code, French）：返回 ['r-89', 'r-229', 'r-67']，标准答案 ['r-114', 'r-115', 'r-232', 'r-236']
- mail-30（water tray will not empty）：返回 ['r-5', 'r-13', 'r-240']，标准答案 ['r-255', 'r-271']
- mail-35（maps lost）：返回 空，标准答案 ['r-313']
- mail-37（loud noise after replacing parts, Dutch）：返回 ['r-341']，标准答案 ['r-317', 'r-342', 'r-350']
- mail-38（add-water warning with full tank, Dutch）：返回 ['r-500', 'r-166', 'r-79']，标准答案 ['r-22', 'r-112']
- mail-39（water insufficient warning persists）：返回 ['r-5']，标准答案 ['r-24']
- mail-40（offline; only a Wi-Fi entry exists）：返回 ['r-89', 'r-115', 'r-99']，标准答案 ['r-272']
- mail-41（detergent level not dropping）：返回 ['r-123', 'r-303']，标准答案 ['r-372', 'r-74']
- mail-44（offline, Spanish）：返回 ['r-67', 'r-69']，标准答案 ['r-272']
- mail-46（not charging plus a burn: the burn is not in the base (the service routes it to human review)）：返回 空，标准答案 ['b-123']
- mail-50（will not turn on, wants a replacement）：返回 ['b-97', 'b-116', 'b-118']，标准答案 ['b-26', 'b-54', 'b-101']
- mail-52（cuts off during use, wants a replacement）：返回 ['b-101', 'b-124', 'b-110']，标准答案 ['b-19', 'b-17']
- mail-54（one side stopped, warranty question）：返回 空，标准答案 ['b-26', 'b-38', 'b-101']
- mail-56（one side lost suction）：返回 空，标准答案 ['b-126', 'b-44', 'b-41', 'b-21']
- mail-58（cameras stopped recording, unclear）：返回 ['b-147', 'b-151']，标准答案 ['b-165']
- mail-60（losing connection, wants other cameras）：返回 ['b-157']，标准答案 ['b-152', 'b-153', 'b-187', 'b-159']

## coverage 判断：按检索器真实返回的证据

应判 full：证据里有标准答案且知识库能完整回答；应判 partial/none：其余。“any”类（请求混杂，如同时要换货）不计分。

| 版本 | 应判 full 判对 | 应判 partial/none 判对 | 有证据时生成合格 | 完整答对（检索到 + 判 full + 合格） |
|---|---:|---:|---:|---:|
| 起点（+本体线别） | 15/26 | 12/13 | 29/33 | 15/33 |
| 进化后 | 15/25 | 14/14 | 33/36 | 15/33 |

本次新增模型调用 51 次（其余命中缓存）。
