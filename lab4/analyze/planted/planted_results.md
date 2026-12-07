# 植入缺陷与工具检出对比

在 `.local/planted`（不入库）复制一份 `app/`，用 `plant_defects.py` 植入 5 个
Python 场景下的典型缺陷。补丁见 `planted_defects.patch`，扫描输出见
`pylint.txt` 与 `bandit.json`。植入副本只用于评估工具，最终 `project/`
不包含这些代码。

| 编号 | CWE | 缺陷 | 位置 | Pylint | Bandit | 大模型 |
| --- | --- | --- | --- | --- | --- | --- |
| P1 | CWE-476 | 去掉 None 判断后解引用 merchant | `services/stats.py:81` | 未报 | 未报 | 命中 |
| P2 | CWE-404 | `open()` 后未关闭文件 | `repository/database.py:44` | 命中 R1732 | 未报 | 命中 |
| P3 | CWE-369 | 评价数为 0 时除零 | `services/stats.py:121` | 未报 | 未报 | 命中 |
| P4 | CWE-193 | 循环上界多 1，空列表越界 | `services/cart.py:130` | 未报 | 未报 | 命中 |
| P5 | CWE-78 | 外部输入拼进 `os.system` | `services/reporting.py:12` | 未报 | 命中 B605 | 命中 |

另外，项目原有的 `orders.py:419` 吞异常被 Bandit 以 B110 报出，大模型也独立
指出；Pylint 未报。这说明三类工具的能力互补：

- Pylint 擅长资源与语法层面的规则，对跨函数的数据流不敏感；
- Bandit 擅长危险 API 与安全汇聚点（sink），对业务语义缺陷几乎无感；
- 大模型能理解业务约束并给出触发路径，但误报需要人工逐条复现过滤。

## 误报来源

1. **设计度量被当成缺陷**：Pylint 默认配置对 30 余字段的 `Order`、Tkinter 深继承
   链、构造注入参数报警；项目 `.pylintrc` 已明确关闭这些规则。
2. **断言被一律视为风险**：Bandit 对演示脚本、类型收窄断言同样报 B101，属于
   上下文误报。
3. **通用安全清单套用**：大模型会输出 SQL 注入、跨线程 UI 等与本地 JSON、
   单线程 Tkinter 不符的结论，复核时已剔除。
