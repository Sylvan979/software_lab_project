# 软件测试记录

所有测试脚本同时放在 `project/tests/`，CI 直接执行；本目录保留一份按类型
归档的副本，便于提交包阅读。

## 1. 单元测试

- 对象：购物车服务 `app/services/cart.py`（REQ-006、REQ-007 的子功能）
- 文件：`unit/test_cart_unit.py`，19 条用例
- 覆盖：加购合并、跨店拦截、休息/售罄/库存上限、数量修改、删除清空、
  汇总异常、起送价与结算校验
- 语句覆盖率：**96%**（114 条语句，未覆盖 5 条）
- 运行：

```powershell
python -m coverage run --source=app.services.cart -m pytest tests/test_cart_unit.py
python -m coverage report -m
```

完整报告见 `coverage_cart.txt`；全项目覆盖率为 89%（`coverage_all.txt`）。

回归用例 `unit/test_lab4_regressions.py` 覆盖本次 5 个可测试修复点；
第 6 个修复（用显式校验替换 `assert`）由 Bandit 复扫与代码审阅确认。

## 2. 集成测试

- 文件：`integration/test_integration_lab4.py`
- 方法：自底向上。仓储与领域对象先由单元测试验证，再按
  `auth → stores → cart → orders → payments → delivery → refunds → stats`
  组装，最后接入 `Scheduler`。
- 场景：登录 → 看菜单 → 加购 → 下单 → 支付 → 接单 → 出餐 → 抢单 →
  取餐 → 送达 → 收货 → 评价 → 第二单退款 → 统计 → 待支付超时。
- 断言：订单/支付/退款状态一致、统计金额正确、通知与审计有记录。

## 3. 模糊测试

- 工具：Hypothesis 6.170（Python 原生插桩；afl++ 只适用于 C/C++）
- 目标：`app/repository/codec.py` 的 `decode`，输入为随机 JSON 与畸形标记
- 属性：任意输入只能抛受控的 `StorageError`，不能让进程以未捕获异常退出
- 发现：`{"__enum__": null}` 触发 `AttributeError: 'NoneType' has no
  attribute 'split'`，最小反例见 `fuzz/crashes/crash-0001.json`
- 复现：

```powershell
python -m pytest tests/test_fuzz_codec.py -q
```

修复后 300 组随机输入全部通过；反例已固化为回归用例。

## 4. 持续集成

- 工作流：仓库根目录 `.github/workflows/ci.yml`
- 提交包副本：`project/.github/workflows/ci.yml`
- 触发：push/PR 到 main，且改动 `lab4/project/**`
- 矩阵：Python 3.11、3.13，`windows-latest`（Tkinter 测试无需 xvfb）
- 步骤：checkout → setup-python → 安装 pytest/hypothesis → compileall →
  `pytest -q` 运行 134 条测试
- 结果截图：`../screenshots/actions-success.png`
