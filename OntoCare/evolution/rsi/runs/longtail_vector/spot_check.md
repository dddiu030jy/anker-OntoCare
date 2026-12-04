# 长尾向量旁路：合成问题人工抽检（测试集难例 20 条）

“难例”指问题里不含目标策略任何匹配词。请判断：问题是否像真实客户说法？目标策略是否确实是正确答案？

| # | 问题 | 目标策略 | 关键词 top1 | 关键词+向量 top1 | 命中 |
|---|---|---|---|---|---|
| 1 | 我这边没有发票，只有经销商给的购买凭证，可以吗？ | 用户只有保险或经销商凭证怎么办？ | “发票怎么开？我需要报销” | “发票怎么开？我需要报销” | ✗ |
| 2 | The warming feature on my pump won't work—I press it and nothing happens, the milk stays cold. | 加热功能不工作 | — | — | ✗ |
| 3 | 设好的定时清扫到点没执行，机器好像没电了，是电量不够才不启动吗？ | 低电量无法启动定时任务 | — | 低电量无法启动定时任务 (0.746) | ✓ |
| 4 | My order shipped as two packages; I got one but the other shows no movement—can you check on it? | 同一订单拆成两个包裹，一个签收一个丢失 | — | 同一订单拆成两个包裹，一个签收一个丢 (0.674) | ✓ |
| 5 | 上次已经给我换过一台了，现在又出现同样的毛病，这该怎么办？ | “我换过一次了，又坏了，怎么办？” | — | — | ✗ |
| 6 | My breast pump sounds weird now, much louder than before. Is something broken? | 有异常噪音 | — | — | ✗ |
| 7 | There are two devices in the photo I sent—can you tell which one has the problem? | 一张照片里有两台设备，应该匹配哪台？ | — | 一张照片里有两台设备，应该匹配哪台？ (0.781) | ✓ |
| 8 | 这个位置我已经反复擦过三遍了，还是老样子，接下来该怎么办？ | 客户已经清理三次，还需要再发清洁教程吗？ | — | 客户已经清理三次，还需要再发清洁教程 (0.691) | ✓ |
| 9 | The replacement takes way too long, I can't wait that long. Can it be sped up, or can you send a new one first? | “换货周期太长了，我等不了” | — | — | ✗ |
| 10 | 每次用吸奶器乳头都疼得厉害，今天还出血了，我该怎么办？ | 导致乳头疼痛或出血 | — | 导致乳头疼痛或出血 (0.72) | ✓ |
| 11 | The firmware update got stuck halfway, and now it's still on the old version. How can I fix it? | “固件升级失败了，怎么办？” | — | — | ✗ |
| 12 | The tracking says my package was sent back to you, but I never got any money back. What's going on? | 物流显示 Return to sender， | — | 物流显示 Return to sen (0.69) | ✓ |
| 13 | 基站报电压异常，是不是我家电压不对？还能继续用吗？ | 基站输入电压不匹配 | — | 基站输入电压不匹配 (0.801) | ✓ |
| 14 | 我这会儿不太方便拍照片或录视频，能用文字描述故障吗？ | 用户不方便拍照或录视频怎么办？ | — | 用户不方便拍照或录视频怎么办？ (0.703) | ✓ |
| 15 | I think my device is past its warranty now. What are my options from here? | 过保后下一步不明确 | — | — | ✗ |
| 16 | 吸奶器的充电盒有点脏了，能直接用水冲或者放洗碗机吗？ | 充电盒如何清洁 | — | 充电盒如何清洁 (0.808) | ✓ |
| 17 | 我说的是 E25，但订单截图上写的是 E28，我也不确定是哪个，能帮我看看吗？ | 用户说E25，但照片或票据写E28怎么办？ | — | 用户说E25，但照片或票据写E28怎 (0.811) | ✓ |
| 18 | My robot keeps getting stuck right when it tries to come off the dock, and I don't see anything blocking it. | 无法离开基站 | — | — | ✗ |
| 19 | 我要退货的话，寄回去的运费是你们出还是我自己掏？ | “退货运费谁承担？” | “我要退货，怎么操作？” | “我要退货，怎么操作？” | ✗ |
| 20 | I thought mine was the E25, but the receipt shows E28—I'm not sure which one I have. Can you help me figure it out? | 用户说E25，但照片或票据写E28怎么办？ | — | 用户说E25，但照片或票据写E28怎 (0.721) | ✓ |
