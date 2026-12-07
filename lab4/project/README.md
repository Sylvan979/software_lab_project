# 城市外卖点餐与配送平台（实验四修复后工程）

Python + Tkinter 桌面应用，覆盖顾客点餐、商家接单、骑手配送、平台管理的
完整闭环，数据存于本地 JSON。本目录是实验四的分析与修复对象，修复了 6 个
可复现缺陷，并补充了单元、集成、模糊测试与 CI。

```
app/      代码：ui → services → repository → domain
tests/    134 个测试用例
run.py    入口
.github/  GitHub Actions 工作流副本
```

## 运行

要求 Python 3.11+，无第三方运行时依赖。

```powershell
python run.py
```

验证码统一为 `123456`，演示手机号见 `app/seed.py`。

## 测试

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

测试覆盖：107 条原有服务/界面用例 + 19 条购物车单元用例 + 5 条缺陷回归
用例 + 1 组跨模块集成用例 + 2 条 Hypothesis 模糊属性。购物车模块语句
覆盖率 96%，全项目 89%。

## 文档

分析记录、测试归档与实验报告见上级目录 `lab4/`。
