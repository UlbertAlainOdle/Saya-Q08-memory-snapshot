# Saya Q08 连续记忆系统：源码阅读备份

**版本：r206-v4（冻结、禁用候选）+ r207 冷态调度改进（纯离线）。Q08 尚未验收；不是生产部署包。**

这是独立、去敏、单版本的代码阅读快照。保留一个代表性 Web 候选源码树，不重复复制五套候选。未包含用户记忆、聊天记录、任何真实或盲测样本及标签、数据库、模型权重、环境配置文件、凭据、实际日志、生产数据或原仓库 Git 历史。原始冻结候选仍在原环境中独立保存，本备份不修改它。

## 首先读哪个文件？

建议先读 `docs/ARCHITECTURE.md`，再按下表查看实现，不必从所有文件开始逐行读。

| 模块 | 路径 | 看什么 |
| --- | --- | --- |
| 记忆主线／写入总控 | `framework/saya_app/services/owner_memory.py` | 用户记忆、证据绑定、候选保存与读取协调 |
| 九阶段入口／任务流 | `framework/saya_app/services/owner_memory_native_host_strict_v1.py` | 阶段请求准备、严格输出结构、阶段绑定 |
| 九阶段状态推进 | `framework/saya_app/services/owner_memory_native_settled_prefix_v1.py` | 实际结算后的前序状态和继续资格 |
| 独立原生校验 | `framework/saya_app/services/owner_memory_native_host_strict_guard_v1.py` | 阶段校验，不接受模型自证 |
| 源文本与审查协议 | `framework/saya_app/services/owner_memory_source_scope_scalar_auto_provider_v3.py`、`owner_memory_scalar_reference_free_review_v3.py`（同目录） | 来源定位、候选事实及独立审查 |
| 重要性、线性审查 | `framework/saya_app/services/owner_memory_importance_compact.py`、`owner_memory_linear_review.py`（同目录） | 初筛及次阶段资格 |
| 事实性与条件 | `framework/saya_app/services/owner_memory_actuality_anchor_v2.py`、`owner_memory_conditional_roles_v1.py`、`owner_memory_conditional_render.py`（同目录） | 区分真实事件、假设、计划；保留必要/充分限制 |
| 长期写入及证据重建 | `framework/saya_app/services/owner_memory_native_evidence_v1.py`、`memory_v4/write_pipeline.py`、`memory_v4/store.py`（同目录） | 独立证据重建、写入管线和持久存储 |
| 近期写入 | `framework/saya_app/services/native_recent_authority_v3_DISABLED.py`、`recent_event_wire_contract_v2_DISABLED.py`（同目录） | 独立近期许可、日期/来源约束、短期限及一次使用 |
| 检索 | `framework/saya_app/services/owner_memory_retrieval.py`、`memory_v4/retrieval.py`、`memory_recall_contract.py`、`memory_v4/prompt_compiler.py`（同目录） | 记忆检索、检索协议与上下文编译 |
| 真实验收源代码入口 | `native_acceptance/run-batch.py`、`native_acceptance/host/typed_native_nine_host_DISABLED.py` | 单行隔离的原生链、根验收；仅阅读，不运行 |
| 根端物理核验 | `native_acceptance/root_native_job_receipts_v1.py`、`native_acceptance/root_disk_native_readback_v1.py`、`native_acceptance/root_recent_scope_independent_v1.py` | 独立重建、实际物理读回 |
| 冷态调度 | `scheduler/precold_policy.py` | r207 预等待安全裕度；原 60 秒冷态核验仍独立 |
| 安全离线检查 | `tests/test_snapshot.py` | 无网络/模型/服务调用，代码语法和通用调度守护测试 |

检索文件来自同一冻结候选源码，但这里没有生产部署配置、完整应用入口和实例化环境，不能据此宣称当前线上检索已与本快照完全一致。

## 安全复现与差异

使用 Python 3.12（或兼容版本）在仓库根目录运行：`python -B tests/test_snapshot.py`。这是纯语法及独立通用调度逻辑测试，不会连接模型、打开真实数据库或启动服务。这不是原 Q08 实际验收。

为保护私人内容，移除了冻结样本白名单及其中摘要、特定案例编号、绑定用户身份、本机绝对用户路径、精确运行时散列值及一个本地测试 API key 占位。精确运行时哈希链因此已失效；原有真实激活开关维持禁用。未附带任何实际激活清单、配置、数据或前序结果。请勿运行 `native_acceptance` 中的真实入口。定向 Q08 验收应使用原环境的新独立审核与新授权。
