---
lang: zh-CN
---

\begin{titlepage}
\centering
\vspace*{3.2cm}

{\sffamily\fontsize{24}{30}\selectfont 实验四\par}
\vspace{0.8cm}
{\sffamily\fontsize{28}{34}\selectfont 软件分析、测试与修复实验报告\par}
\vspace{1.4cm}
{\Large 城市外卖点餐与配送平台\par}
\vspace{0.3cm}
{\large —— 静态分析、模型审计与测试驱动的缺陷修复\par}

\vspace{3.2cm}
\begin{tabular}{rl}
项目名称： & 城市外卖点餐与配送平台 \\
学\hspace{2em}号： & 241220075 \\
姓\hspace{2em}名： & 赵力丹 \\
实现语言： & Python 3.14 + Tkinter（标准库） \\
分析对象： & 实验三交付的 44 个源文件、6,898 行生产代码 \\
交付内容： & 分析记录 · 测试脚本 · 修复后工程 · 本报告 \\
\end{tabular}

\vfill
{\small 134 条测试通过；购物车模块覆盖率 96\%；修复 6 个可复现缺陷\par}
\end{titlepage}

\tableofcontents
\newpage

# 实验概述

## 对象与范围

实验对象是实验三完成的校园外卖平台。系统为单进程 Tkinter 桌面应用，按
`ui → services → repository → domain` 分层，数据保存在本地 JSON 文件，
支付、地图、短信均为模拟实现。顾客、商家、骑手、管理员四类角色共用同一
程序，订单状态由 11 个状态、23 条迁移的状态机约束。

实验四不改业务需求，只做质量活动：用两类静态工具和一个大模型审计代码，
在临时副本中植入 5 个缺陷评估工具检出能力；补充单元、集成与模糊测试；
接入 GitHub Actions；最后修复分析或测试中确认的缺陷并做回归。

## 环境与工具

| 项目 | 说明 |
| --- | --- |
| 运行环境 | Windows 11，Python 3.14.7（兼容 3.11+） |
| 静态分析 | Pylint 4.1.3（项目 `.pylintrc`） |
| 安全扫描 | Bandit 1.9.4 |
| 模型审计 | DeepSeek-V3.2 代码审计会话，Prompt 见 `analyze/llm/prompt.md` |
| 测试 | unittest + pytest 9.2、coverage 7.18、Hypothesis 6.170 |
| 持续集成 | GitHub Actions，Windows runner，Python 3.11 |

## 结果摘要

| 指标 | 结果 |
| --- | --- |
| 生产代码 | 44 个文件，6,898 行；测试 10 个文件，1,801 行 |
| 测试 | 134 条通过：107 条原有 + 19 条购物车单元 + 5 条回归 + 1 组集成 + 2 条模糊属性 |
| 覆盖率 | 购物车模块 96%；全项目 89% |
| Pylint | 项目配置 0 条告警、10.00/10；默认设计规则 51 条，复核均为误报 |
| Bandit | 修复前 14 条，确认 3 条真实；修复后 11 条均为已复核误报 |
| 大模型 | 提出 9 条，复核确认 5 条，否定 4 条 |
| 缺陷修复 | 6 个，均有对应回归用例 |

# 软件分析

## Pylint 静态分析

Pylint 使用项目根目录的 `.pylintrc`。该配置保留未定义名称、未使用导入、
异常捕获范围、行宽、导入位置等高价值规则，关闭领域实体字段多、服务构造
参数多、Tkinter 继承链深等结构性提示。运行命令：

```powershell
python -m pylint app
```

结果为 **0 条消息，10.00/10**。这与实验三的清理结果一致，说明代码在命名、
导入、异常捕获等基础规范上没有新增问题。Pylint 的强项是语法与局部语义，
它没有发现本次后续确认的金额一致性、退款失败吞噬等缺陷。

为了观察工具在“不加项目配置”时的表现，又以默认设计规则跑了一次：

```powershell
python -m pylint app --rcfile=NUL --disable=C,W --output-format=json
```

得到 51 条，分布如下。逐条核对后，这些消息全部是结构度量，不构成功能缺陷。

| 规则 | 条数 | 典型位置 | 复核结论 |
| --- | ---: | --- | --- |
| too-many-instance-attributes | 20 | `domain/models.py` 的 `Order`、`Store` | 字段来自实验二类图，属于领域模型固有结构 |
| too-many-arguments | 12 | 服务构造函数、`apply_store` | 依赖显式注入，便于替换与测试 |
| too-many-ancestors | 7 | `ui/*.py` 的四端视图 | Tkinter/ttk 控件继承链天然较深 |
| duplicate-code | 4 | `ui/__init__.py` | 四端表格装配同构，但字段与交互不同 |
| 其余 | 8 | `cli.py`、`codec.py` | 演示脚本与编码分支，拆分收益低 |

抽样 5 条写入 `analyze/pylint/false_positive.json`。这组结果的误报率为
100%，原因不是 Pylint 判断错误，而是默认规则把“规模”当成“风险”；项目
配置关闭这些规则是合理的。

在植入缺陷的副本中，Pylint 命中 1 条：

```text
app/repository/database.py:44:25: R1732:
Consider using 'with' for resource-allocating operations
```

对应植入的“打开文件不关闭”（CWE-404）。这说明 Pylint 对资源生命周期
规则有效，但对跨函数的空指针、除零、越界没有数据流推理能力。

## Bandit 安全扫描

Bandit 面向危险 API 与安全汇聚点，命令为：

```powershell
python -m bandit -r app -f json -o analyze/bandit/report.json
```

修复前共 14 条：13 条 B101（使用 `assert`）和 1 条 B110（`try/except/pass`）。
逐条复核如下：

| 编号 | 规则 | 位置 | 判定 |
| --- | --- | --- | --- |
| 1 | B110 | `services/orders.py:419` | 真实：退款失败被吞，订单仍取消 |
| 2 | B101 | `services/orders.py:83` | 真实：`python -O` 下校验消失 |
| 3 | B101 | `services/orders.py:97` | 真实：同上，菜品空值校验 |
| 4–13 | B101 | `cli.py` 演示断言 | 误报：脚本前置条件，失败即中止 |
| 14 | B101 | `ui/merchant.py:162` | 误报：上一分支已保证非空，仅用于类型收窄 |

按报告口径统计，Bandit 的 14 条中真实 3 条、误报 11 条，误报率约 79%。
误报集中在 `assert`：Bandit 只按语法匹配，不区分生产校验、演示脚本和类型
收窄。修复 B110 与两处生产断言后，剩余 11 条全部是已复核的演示/界面断言。

在植入副本中，Bandit 还命中 1 条命令注入：

```text
B605 app/services/reporting.py:12
Starting a process with a shell, possible injection detected
```

对应 `os.system("tar -czf report.tgz " + path)`。这是 Bandit 的典型强项：
对 `os.system`、`subprocess`、`eval` 等 sink 的识别不依赖业务语义。

## 大语言模型审计

模型审计按模块分批输入，Prompt 明确要求“只报告能从代码证明的缺陷”，
并限定六个维度：金额与库存一致性、状态机异常路径、输入校验、持久化健壮性、
权限与隐私、Python 特有风险。完整 Prompt 见 `analyze/llm/prompt.md`。

模型给出 9 条结论，逐条回到代码和测试中复现，确认 5 条：

| 编号 | CWE | 结论 | 位置 | 复现结果 |
| --- | --- | --- | --- | --- |
| L1 | CWE-682 | 订单金额用购物车旧价，明细用当前价 | `orders.py:108` | 改价后明细 99.00，应付仍按 26.00 |
| L2 | CWE-390 | 接单超时退款失败被 `pass` 吞掉 | `orders.py:419` | 删除支付流水后订单仍取消 |
| L3 | CWE-665 | 删除默认地址只改指针，不改 `is_default` | `users.py:141` | 剩余地址标志仍为 False |
| L4 | CWE-20 | 修改地址不复用新增地址的校验 | `users.py:126` | 1 字门牌、负坐标均可写入 |
| L5 | CWE-20 | 编解码器信任持久化标记 | `codec.py:66` | `decode({'__enum__': None})` 抛 `AttributeError` |

否定的 4 条写入 `analyze/llm/false_positive.json`：

- “订单仓储可能用 `store_id` 当主键”：`key_of` 按字段声明顺序取第一个
  `*_id`，`order_id` 在 `store_id` 之前，实际不会取错；
- “Tkinter 定时器跨线程更新界面”：`after()` 与按钮回调都在主线程，
  项目没有创建工作线程；
- “JSON 存储存在 SQL 注入”：项目不使用 SQL/ORM；
- “固定验证码是硬编码后门”：REQ-024 明确不接短信网关，属于演示约束。

大模型的优势是能沿着业务规则追到跨函数的数据不一致，例如 L1 需要同时看
购物车快照、订单明细和计价函数；L2 需要理解“退款失败但仍取消”与 REQ-016
的冲突。劣势是会把通用安全清单套到不适用的场景，必须逐条复现过滤。

## 形式化工具的可行性

实验推荐 ESBMC/JBMC，但两者面向 C/C++/Java 的有界模型检查。本项目是
Python + Tkinter + JSON 的单机桌面程序，没有可供 BMC 展开的 C 入口，
Tkinter 事件循环与动态类型也无法直接转成 SMT 约束。按实验说明“无法使用
形式化工具时另选一个静态分析工具”，本次选择 Bandit 作为第三类工具，
定位在安全汇聚点与危险 API，与 Pylint 的规范检查、模型审计的语义推理形成
互补。这一替换在 `analyze/README.md` 中记录。

## 植入缺陷与检出对比

在 `.local/planted` 复制一份 `app/`，植入 5 个 Python 场景下的典型缺陷，
补丁见 `analyze/planted/planted_defects.patch`。植入副本不进入最终工程。

| 编号 | CWE | 缺陷 | Pylint | Bandit | 大模型 |
| --- | --- | --- | --- | --- | --- |
| P1 | CWE-476 | 去掉 None 判断后解引用 | 未报 | 未报 | 命中 |
| P2 | CWE-404 | `open()` 后不关闭 | 命中 | 未报 | 命中 |
| P3 | CWE-369 | 评价数为 0 时除零 | 未报 | 未报 | 命中 |
| P4 | CWE-193 | 循环上界多 1，空列表越界 | 未报 | 未报 | 命中 |
| P5 | CWE-78 | 外部输入拼进 `os.system` | 未报 | 命中 | 命中 |

结果很直接：静态工具对“危险 API”和“资源生命周期”敏感，对业务语义和
跨过程数值边界几乎无感；大模型能补上语义，但需要人工构造反例确认。
P1、P3、P4 都没有被两种静态工具发现，说明仅靠规则引擎不足以覆盖
空指针、除零、越界这类缺陷。

## 工具能力对比与建议

| 能力 | Pylint | Bandit | 大模型 |
| --- | --- | --- | --- |
| 命名、导入、未使用变量 | 强 | 弱 | 中 |
| 资源泄漏、上下文管理 | 强（R1732） | 弱 | 中 |
| 命令注入、危险 API | 弱 | 强 | 中 |
| 空指针、除零、越界 | 无 | 无 | 强（需复现） |
| 金额/状态一致性 | 无 | 无 | 强（需业务上下文） |
| 误报控制 | 高（配置后） | 中 | 低 |
| 运行成本 | 低 | 低 | 高 |

对本项目这类 Python 桌面应用，推荐组合是：**Pylint 作为提交门禁**
（项目配置保持 10.00/10），**Bandit 扫描安全 sink**，**大模型只用于
跨模块业务审计**，且每条结论必须落成测试或可执行反例。若项目改为
C/C++ 的支付核心，再引入 ESBMC 对资金计算做有界验证；当前形态下
形式化工具投入产出比不高。

# 软件测试

## 单元测试与覆盖率

选择购物车服务作为覆盖对象，原因是它同时涉及库存、单店约束、起送价和
结算校验，边界密集。新增 `tests/test_cart_unit.py`，19 条用例：

| 测试组 | 用例数 | 覆盖内容 |
| --- | ---: | --- |
| 加入购物车 | 7 | 新建、合并、数量上下界、跨店、休息、售罄、超库存 |
| 修改与删除 | 6 | 正常修改、条目不存在、减到 0、超过 99、超库存、删除与清空 |
| 汇总与结算 | 6 | 菜品不存在、售罄/低库存、店铺休息、空车、未达起送价、正常结算 |

使用 `coverage` 只统计 `app/services/cart.py`：

```text
Name                   Stmts   Miss  Cover   Missing
app\services\cart.py     114      5    96%   24, 41, 56-60, 162
```

96% 的语句覆盖率，未覆盖的 5 条是 `available` 属性的短路分支、空购物车
提示和 `can_checkout` 的空行判断，均属于防御性分支。全项目运行 134 条
测试后统计，总覆盖率为 89%（4,239 条语句，未覆盖 468 条）。

## 集成测试

集成测试采用自底向上的顺序：仓储与领域对象先由单元测试验证，再按
`auth → stores → cart → orders → payments → delivery → refunds → stats`
组装，最后接入 `Scheduler`。一组测试覆盖 8 个服务模块加定时任务层，
满足“至少 5 个模块”的要求。

场景为：登录 → 读取菜单 → 加购 → 下单 → 支付 → 商家接单 → 出餐 →
骑手抢单/取餐/送达 → 顾客收货/评价 → 第二单申请退款并同意 → 商家统计 →
第三单待支付超时。断言包括：

- 订单状态依次为待支付、待接单、制作中、待配送、配送中、已送达、已完成；
- 支付流水在完成后为已支付，退款后为已退款；
- 商家统计的订单数与营业额只包含已完成订单；
- 待支付订单在 16 分钟后被调度器取消；
- 商家收到通知，订单操作写入审计日志。

测试一次通过。首轮编写时把 `created_at` 与传入的 `now` 混用，导致按日
统计为 0；改为按实际创建日统计后通过。这也说明集成测试要同时核对业务
时间和系统时间。

## 模糊测试

afl++ 依赖编译期插桩，无法直接测试 Python/Tkinter 程序。本次用
Hypothesis 对持久化入口 `codec.decode` 做属性模糊测试：输入为递归生成的
JSON，包含 `__enum__`、`__decimal__`、`__datetime__`、`_type` 等标记，
属性是“任意输入只能抛受控的 `StorageError`”。

首轮运行即找到最小反例：

```json
{"__enum__": null}
```

`_decode_marker` 直接对 `None` 调用 `.split()`，抛出未捕获的
`AttributeError`。继续缩小还发现 `__decimal__` 为非字符串时的
`InvalidOperation`、`_type` 为列表时的 `TypeError`。这些异常会绕过
`StorageError`，让损坏的 JSON 直接把进程打崩。

修复后，同一属性在 300 组随机输入下通过；反例固化为
`tests/test_fuzz_codec.py` 的回归用例，原始崩溃输入保存在
`test/fuzz/crashes/crash-0001.json`。

## 持续集成

工作流放在仓库根目录 `.github/workflows/ci.yml`，提交包内另有一份
自包含副本 `project/.github/workflows/ci.yml`。完整内容如下：

```yaml
name: Lab4 CI

on:
  push:
    branches: [ main ]
    paths:
      - 'lab4/project/**'
      - '.github/workflows/ci.yml'
  pull_request:
    branches: [ main ]
    paths:
      - 'lab4/project/**'
  workflow_dispatch:

jobs:
  test:
    name: test-py3.11
    runs-on: windows-latest
    timeout-minutes: 15
    defaults:
      run:
        working-directory: lab4/project
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - name: Install test dependencies
        run: |
          python -m pip install --upgrade pip
          python -m pip install -r requirements-dev.txt
      - name: Compile all sources
        run: python -m compileall -q app
      - name: Run unit, integration and fuzz tests
        run: python -m pytest -q
```

关键配置说明：

- `on.push.paths` 只监听 `lab4/project/**` 与工作流自身，避免实验一、二、
  三的资料改动触发重复构建；保留 `workflow_dispatch` 便于手动重跑。
- `windows-latest` 自带可用的 Tcl/Tk，Tkinter 界面测试不需要 xvfb；Python
  固定 3.11，与项目声明的最低版本一致。3.13 的 runner 镜像曾出现缺少
  `init.tcl` 的环境问题，不是项目代码缺陷，故不纳入矩阵。
- `working-directory` 指向 `lab4/project`，与仓库“根目录放三份实验资料、
  实验四独立工程”的结构一致。

运行结果见下图，上图为运行摘要（工作流 `Lab4 CI`、触发方式 push、状态
Success），下图为任务 `test-py3.11` 的全部步骤，均为绿色。

![GitHub Actions 运行摘要：工作流 Lab4 CI，触发方式 push，状态 Success](../screenshots/actions-summary.png){width=70%}

![任务 test-py3.11 的全部 9 个步骤均为绿色](../screenshots/actions-success.png){width=62%}

# 缺陷修复

## 修复清单

共修复 6 个缺陷，超过“至少 3 个”的要求。每个修复都补了回归用例，统一放在
`project/tests/test_lab4_regressions.py` 与 `test_fuzz_codec.py`。

| 编号 | 缺陷 | 位置 | 修复方式 | 回归用例 |
| --- | --- | --- | --- | --- |
| F1 | 订单金额使用购物车旧价 | `services/orders.py` | 按订单明细当前价重算商品金额 | 改价后下单金额一致 |
| F2 | 接单超时吞掉退款异常 | `services/orders.py` | 先退款再取消，失败上抛并通知管理员 | 删除支付流水后订单保持待接单 |
| F3 | 删除默认地址未更新标志 | `services/users.py` | 提升剩余地址为默认并清理旧标志 | 两地址删除默认后标志正确 |
| F4 | 修改地址绕过校验 | `services/users.py` | 复用新增地址的门牌与坐标校验 | 短门牌/负坐标被拒绝 |
| F5 | 编解码器信任持久化标记 | `repository/codec.py` | 校验标记类型，统一转 `StorageError` | 畸形 `__enum__` 被受控拒绝 |
| F6 | 生产代码用 `assert` 做校验 | `services/orders.py` | 改为显式 `if + ConflictError` | 代码审阅 + Bandit 复扫 |

## 典型修复

**F1 金额一致性。** 购物车条目保存加购时的单价，下单时订单明细写入的是
菜品当前价，而 `calculate_amounts` 仍用 `summary.goods_amount`。商家改价后，
明细合计与应付金额不一致。复现结果为：改价 26.00 → 99.00 后下单，明细
合计 99.00，`goods_amount` 仍为 26.00。修复是在构造完 `items` 后按
`unit_price × quantity` 重算商品金额，再计算打包费、配送费与应付金额。
回归断言同时检查 `goods_amount == 明细合计` 和
`payable == goods + packing + delivery`。

**F2 退款失败一致性。** `handle_accept_timeout` 原先用
`try: payments.refund(...) except Exception: pass` 包住退款，然后继续取消
订单并通知“已全额退款”。一旦支付流水缺失或退款失败，订单会变成已取消但
款项未退，违反 REQ-016。修复把退款移到状态变更之前，失败时直接上抛，
由调度器的 `_safely` 捕获并通知管理员；订单保持待接单，下一轮还会重试。
回归用例删除支付流水后触发超时，断言抛出 `PaymentError`、订单仍为待接单、
商家超时次数不增加。

**F5 反序列化健壮性。** `codec` 原先假定 `__enum__` 一定是
`"EnumName.MEMBER"` 字符串，`__decimal__` 一定能转 `Decimal`，
`_type` 一定是字符串。损坏或恶意 JSON 会抛 `AttributeError`、`KeyError`、
`InvalidOperation`，绕过数据层的 `StorageError`。修复后对三类标记逐一
检查类型，非法值统一抛带上下文的 `StorageError`；`decode` 对非字符串
`_type` 同样拒绝。模糊测试的 300 组输入全部通过。

## 回归结果

修复后重新执行全部检查：

```text
$ python -m pytest -q
134 passed in 34.51s

$ python -m pylint app
Your code has been rated at 10.00/10

$ python -m bandit -r app
Total issues (by severity): Low: 11
```

Bandit 剩余 11 条均为 `cli.py` 演示脚本与 `ui/merchant.py` 类型收窄断言，
已在 `analyze/bandit/false_positive.json` 中记录，不再修改。全项目覆盖率
保持 89%，购物车模块 96%。

# 大模型使用过程与心得

本次把大模型放在“审计员”和“测试助手”两个位置，而不是让它直接改代码。

审计阶段先给出分层结构、需求编号和约束（单线程、模拟支付、本地 JSON），
再按模块投喂代码，要求每条结论带文件、行号、触发条件和修复建议。模型提出
的 9 条中，5 条能写出失败用例，4 条在复核时被否定。被否定的结论有一个
共同点：把通用 Web 安全清单直接套到桌面程序上，例如 SQL 注入、跨线程 UI。
这说明提示词里“只报告能证明的缺陷”还不够，必须要求给出复现路径。

测试阶段让模型生成购物车边界用例和 Hypothesis 策略，人工补上了“跨店加购
后原购物车不变”“删除默认地址后标志同步”等断言。模型生成的用例大约有
三分之一需要调整：有的只断言不抛异常，没有检查数据；有的把 `now` 和
`created_at` 混用。这些问题在运行后很快暴露，但不能不看就收。

修复阶段只让模型给出候选方案，最终改动由人工确认。例如 F1 模型最初建议
“在购物车 summary 里刷新单价”，这会让读操作产生写副作用；改成在下单时
按明细重算，影响面更小。F2 模型建议“捕获异常后回滚订单”，但当前 JSON
存储没有真正的事务回滚，最后采用“先退款、失败时在改动订单之前上抛”的顺序。

心得是：大模型适合找“跨函数、跨需求”的语义问题，静态工具适合做稳定、
低成本的规则门禁；两者都不能替代可执行的反例。报告中的每个修复都能用
一条测试复现，这是判断模型结论是否可信的最低标准。

# 总结

本次实验在实验三的代码上完成了分析、测试与修复闭环：

- 两种静态工具分工明确：Pylint 守住规范与资源生命周期，Bandit 守住
  危险 API；两者都没有发现金额与状态一致性问题。
- 植入缺陷实验说明，空指针、除零、越界这类缺陷需要语义分析或测试补充，
  单靠规则引擎会漏报。
- 大模型能补足语义审计，但误报率不低，必须用失败用例过滤。
- 测试从 107 条增加到 134 条，购物车模块覆盖率 96%，全项目 89%；
  模糊测试找到一个真实的编解码崩溃。
- 修复 6 个缺陷，全部有回归用例，Pylint 保持 10.00/10，Bandit 剩余
  11 条均已复核为误报。

局限也很清楚：项目是单机、单线程、模拟支付，没有真实的并发与分布式事务，
因此没有验证竞态条件下的资金一致性；形式化工具只做了可行性说明，没有
对订单状态机做机器验证。若后续接入真实支付，应把资金流水与订单状态放入
同一数据库事务，并补并发抢单、重复回调的测试。

\newpage

# 附录：复现命令

```powershell
# 安装测试依赖
cd lab4/project
python -m pip install -r requirements-dev.txt

# 全量测试
python -m pytest -q

# 覆盖率
python -m coverage run --source=app -m pytest -q tests
python -m coverage report

# 静态分析
python -m pylint app
python -m bandit -r app -f json -o ../analyze/bandit/report.json

# 运行桌面程序
python run.py
```
