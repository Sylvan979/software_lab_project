# 实验四：软件分析、测试与修复

在实验三已完成的“城市外卖点餐与配送平台”上做质量分析：两种静态工具 +
大语言模型审计、植入缺陷评估、单元/集成/模糊测试、GitHub Actions 持续集成，
并修复 6 个可复现缺陷。

## 目录

```
project/                 修复后的完整工程（app、tests、run.py、CI 副本）
analyze/                 分析记录
  pylint/                Pylint 原始输出与 TP/FP
  bandit/                Bandit 原始输出与 TP/FP
  llm/                   Prompt、模型结论与 TP/FP
  planted/               5 个植入缺陷的补丁与检出矩阵
test/                    按类型归档的测试脚本、覆盖率与模糊测试反例
screenshots/             GitHub Actions 运行成功截图
report/                  报告 Markdown、LaTeX 头与 PDF 渲染脚本
实验报告.pdf             最终报告
```

## 关键结果

| 项目 | 结果 |
| --- | --- |
| 单元测试 | 19 条购物车用例，模块覆盖率 96% |
| 全部测试 | 134 条通过（107 条原有 + 27 条新增） |
| 集成测试 | 1 组，跨 8 个服务模块 + 调度器 |
| 模糊测试 | Hypothesis 发现 1 个编解码崩溃并修复 |
| 静态分析 | Pylint 10.00/10；Bandit 11 条均为已复核误报 |
| 缺陷修复 | 6 个，均有回归用例或复扫确认 |

## 运行

```powershell
cd project
python -m pytest -q
python run.py
```

无第三方运行时依赖；测试依赖见 `project/requirements-dev.txt`。
