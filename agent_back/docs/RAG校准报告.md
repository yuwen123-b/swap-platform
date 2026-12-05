# RAG 阈值校准报告（第 7 步）

## 1. 背景与方法

- **检索器**：`app/services/rag_service.py`，keyword 模式（jieba 不可用，走 char_ngram 2-gram 降级）。
- **知识库**：`rag_knowledge_chunk` 共 24 条（每类 5/5/5/4/5），每条一块。
- **问题集**：24 个正样本（从知识条目的 title/content 人工提炼，见 `scripts/probe_rag.py` 的 `QUESTIONS`）+ 6 个负样本（知识库无答案的问题），共 30 问。
- **方法**：先把阈值临时降到 0.0 采集每问的 Top-3（`chunk_id` / `normalized_score` / `raw_score`），再按 7 档阈值重放过滤。分词与 BM25 打分只依赖问题与文档，与阈值无关，故重放等价于在各阈值下重跑 `retrieve(top_k=3)`。
- **指标**：命中=正样本 Top-1 的 knowledge_key 等于期望；未命中=正样本 Top-1 不等于期望或为空；误命中=负样本返回的 hits 非空（即无答案的问题却返回了知识块）。

## 2. 30 问清单

| # | 类型 | 问题 | 期望 knowledge_key | 采集状态 | Top-1 块(key) | Top-1 n / raw | Top-1 命中 |
|---|------|------|--------------------|----------|---------------|---------------|-----------|
| 1 | 正 | 在这个平台积分有哪些赚取途径 | points_earn_channels | hit | points_earn_channels | 1.00 / 5.88 | ✓ |
| 2 | 正 | 为什么我发布物品了积分还没到账 | points_audit_timing | hit | points_audit_timing | 1.00 / 3.55 | ✓ |
| 3 | 正 | 兑换的核销码过期了积分会退吗 | points_deduct_and_expire | hit | points_deduct_and_expire | 1.00 / 6.84 | ✓ |
| 4 | 正 | 我怎么查看自己的积分余额和等级 | points_level_and_balance | hit | faq_my_item_not_visible | 1.00 / 9.63 | ✗ |
| 5 | 正 | 交给平台回收的积分什么时候到账 | points_recycle_instant | hit | points_recycle_instant | 1.00 / 11.60 | ✓ |
| 6 | 正 | 平台总共有哪几个物品分类 | category_taxonomy_8 | hit | category_taxonomy_8 | 1.00 / 2.86 | ✓ |
| 7 | 正 | 物品成色五级代表什么意思 | condition_level_0_to_5 | hit | condition_level_0_to_5 | 1.00 / 5.48 | ✓ |
| 8 | 正 | 我怎么判断自己的物品是几成新 | condition_self_check | hit | faq_my_item_not_visible | 1.00 / 10.28 | ✗ |
| 9 | 正 | 发布的物品要符合什么审核标准 | publish_audit_rules | hit | publish_audit_rules | 1.00 / 11.42 | ✓ |
| 10 | 正 | 拍照识别功能怎么帮我自动填表 | photo_recognition_usage | hit | photo_recognition_usage | 1.00 / 9.47 | ✓ |
| 11 | 正 | 碳减排量能换算成积分吗 | carbon_two_ledgers | hit | carbon_two_ledgers | 1.00 / 7.53 | ✓ |
| 12 | 正 | 碳减排是在什么时候记录的 | carbon_when_recorded | hit | carbon_view_and_rule | 1.00 / 7.99 | ✗ |
| 13 | 正 | 旧物循环为什么可以减少碳排放 | carbon_meaning | hit | carbon_meaning | 1.00 / 15.14 | ✓ |
| 14 | 正 | 我在哪里能看到碳减排的数据 | carbon_view_and_rule | hit | merchant_verify_flow | 1.00 / 4.24 | ✗ |
| 15 | 正 | 平台支持哪几种交接方式 | faq_handover_methods | hit | faq_handover_methods | 1.00 / 16.93 | ✓ |
| 16 | 正 | 收到的物品和描述成色不符怎么办 | faq_condition_dispute | hit | faq_my_item_not_visible | 1.00 / 7.64 | ✗ |
| 17 | 正 | 交换进行到一半想取消怎么办 | faq_cancel_exchange | hit | faq_cancel_exchange | 1.00 / 6.26 | ✓ |
| 18 | 正 | 我的物品审核没通过是什么原因 | faq_item_not_approved | hit | faq_my_item_not_visible | 1.00 / 7.77 | ✗ |
| 19 | 正 | 物品审核通过了为什么别人看不到 | faq_my_item_not_visible | hit | faq_item_not_approved | 1.00 / 6.31 | ✗ |
| 20 | 正 | 商家想要入驻平台流程是怎样的 | merchant_onboarding | hit | merchant_onboarding | 1.00 / 5.94 | ✓ |
| 21 | 正 | 商家怎么上下架商品和管理库存 | merchant_product_management | hit | merchant_product_management | 1.00 / 12.35 | ✓ |
| 22 | 正 | 商家怎么核销用户出示的核销码 | merchant_verify_flow | hit | merchant_verify_flow | 1.00 / 7.66 | ✓ |
| 23 | 正 | 商家经营看板统计的是哪段时间的数据 | merchant_dashboard | hit | merchant_dashboard | 1.00 / 13.79 | ✓ |
| 24 | 正 | 平台和商家之间的佣金怎么结算 | merchant_settlement | hit | points_deduct_and_expire | 1.00 / 8.14 | ✗ |
| 25 | 负 | 今天天气怎么样 | （应 miss） | hit | merchant_dashboard | 1.00 / 3.35 | — |
| 26 | 负 | 股票的走势如何 | （应 miss） | miss | - | - | — |
| 27 | 负 | 帮我订一张去北京的机票 | （应 miss） | miss | - | - | — |
| 28 | 负 | 附近的快递网点在哪 | （应 miss） | hit | faq_my_item_not_visible | 1.00 / 2.64 | — |
| 29 | 负 |  today 的汇率是多少 | （应 miss） | miss | - | - | — |
| 30 | 负 | 讲一个笑话 | （应 miss） | miss | - | - | — |

## 3. 七个阈值对比表

| 阈值 | 命中(正 Top-1 对) | 未命中(正) | 误命中(负返回 hit) | Top-3 命中(正) | 平均保留块数/问 |
|------|-------------------|-----------|--------------------|----------------|----------------|
| 0.45 | 16/24 | 8/24 | 2/6 | 23/24 | 2.46 |
| 0.50 | 16/24 | 8/24 | 2/6 | 23/24 | 2.38 |
| 0.55 | 16/24 | 8/24 | 2/6 | 22/24 | 2.33 |
| 0.60 | 16/24 | 8/24 | 2/6 | 22/24 | 2.25 |
| 0.65 | 16/24 | 8/24 | 2/6 | 22/24 | 2.08 |
| 0.70 | 16/24 | 8/24 | 2/6 | 20/24 | 1.83 |
| 0.75 | 16/24 | 8/24 | 2/6 | 19/24 | 1.71 |

### 关键发现：阈值对 Top-1 与误命中零区分度

7 档阈值的「命中 16/24、未命中 8/24、误命中 2/6」**完全相同**。根因是归一化采用 `normalized = raw / max(raw_candidates)`：
- Top-1 恒为 `max/max = 1.0`，任何 ≤1.0 的阈值都不会过滤掉 Top-1，因此正样本 Top-1 的判定与阈值无关；
- 两个误命中的负样本（「今天天气怎么样」→ merchant_dashboard、「附近的快递网点在哪」→ faq_my_item_not_visible）Top-1 同样为 1.0，阈值也无法剔除。
因此**当前阈值只能调节注入的 Top-2/3 数量**（平均保留块数从 0.45 的 2.46 降到 0.75 的 1.71），对「Top-1 是否正确」「负样本是否误命中」两个核心指标无能为力。这是归一化定义的结构性限制，不是调参能解决的。

## 4. 推荐阈值：0.50

**推荐理由**：
1. **Top-3 召回最高**：0.45/0.50 均为 23/24，优于 0.65 的 22/24 与 0.75 的 19/24；0.50 在相同召回下比 0.45 少注入约 0.08 块/问的噪声。
2. **不增加误命中**：负样本误命中在所有档位恒为 2/6（阈值对此无效），降低阈值不会让误命中更严重——那 2 条负样本的 Top-1 本来就是 1.0，与阈值无关。
3. **保留边际正确答案**：8 个未命中正样本中，6 个的正确答案排在 Top-2/3（normalized 0.54–0.89）。例如「平台和商家之间的佣金怎么结算」的正确答案 `merchant_settlement` normalized=0.66，「收到的物品和描述成色不符怎么办」的 `faq_condition_dispute` normalized=0.69——0.65 的阈值会把前者卡在边缘，0.50 能稳定保留。
4. **prompt 预算可控**：Top-K 仍为 3，单块截断 300 字、总长截断 1000 字，0.50 下平均注入 2.38 块，不会撑爆 system prompt。

**已写入 `.env`**：`RAG_SCORE_THRESHOLD=0.50`（config.py 默认值 0.55 未改）。

## 5. 已知限制

1. **Top-1 恒定 1.0**：`raw/max` 归一化使 Top-1 的 normalized_score 永远是 1.0，阈值失效；若需真正按阈值剔除不相关 Top-1，需改用绝对分阈值或引入相关性下限（超出本轮范围）。
2. **char_ngram 2-gram 噪声**：当前 jieba 不可用，中文按字符二元组切分，「怎么」「在哪」等高频二元组在多文档碰撞，导致负样本误命中及 FAQ 之间互相抢 Top-1（如「物品审核通过了为什么别人看不到」Top-1 错抢 `faq_item_not_approved`）。安装 jieba 后可明显改善。
3. **8/24 的 Top-1 错配**：其中 6 条正确答案在 Top-2/3（召回成功但排序靠后），说明 BM25 排序质量不足；提升需引入查询改写、同义词扩展或重排模型（超出本轮范围）。
4. **负样本集偏小**：仅 6 条人工构造的负样本，误命中率 2/6 的统计意义有限；更稳健的评估需扩充到 30+ 负样本并覆盖真实用户问法。
5. **校准问题集由人工从 title/content 提炼**：与真实用户表述存在分布差异；建议在积累真实问答日志后重新校准。

---

生成方式：`scripts/calibrate_rag.py`（只读库、不改配置；数据见 `docs/rag_calibration_data.json`）。