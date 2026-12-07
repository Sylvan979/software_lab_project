# 软件分析记录

项目语言为 Python 3.14（兼容 3.11+），界面为 Tkinter 单进程桌面应用。
按实验要求选择“静态工具 + 大语言模型 + 形式化工具（不可用时改用另一静态工具）”：

| 类别 | 本次选择 | 版本 | 说明 |
| --- | --- | --- | --- |
| 静态分析 | Pylint | 4.1.3 | 使用项目 `.pylintrc`；另跑默认设计规则作对照 |
| 大语言模型 | DeepSeek-V3.2 | 代码审计会话 | Prompt 见 `llm/prompt.md` |
| 形式化/替代 | Bandit | 1.9.4 | ESBMC 面向 C/C++，无法处理 Tkinter/JSON 程序，按实验说明改选静态安全工具 |

## 目录

```
pylint/
  report.txt            项目配置下的完整输出（10.00/10，0 条）
  design_profile.json   默认设计规则输出（51 条，用于误报分析）
  true_positive.json    1 条（植入 P2）
  false_positive.json   5 条抽样
bandit/
  report.json           修复后扫描（11 条 B101）
  scan_before_fix.json  修复前扫描（14 条，含 B110 真实缺陷）
  true_positive.json    3 条
  false_positive.json   2 条
llm/
  prompt.md             实际使用的提示词
  true_positive.json    5 条
  false_positive.json   4 条
planted/
  planted_defects.patch 5 个植入缺陷的补丁
  planted_results.md    检出矩阵与误报原因
```

## 复现命令

```powershell
# Pylint（项目内）
python -m pylint app
python -m pylint app --rcfile=NUL --disable=C,W --output-format=json

# Bandit（项目内）
python -m bandit -r app -f json -o ../analyze/bandit/report.json

# 植入缺陷副本
python .local/plant_defects.py
python -m pylint .local/planted/app
python -m bandit -r .local/planted/app -f json
```

## 结果摘要

- Pylint 在项目配置下 0 条告警、10.00/10；默认设计规则 51 条，全部属于结构
  度量，人工复核均为误报。植入副本中命中 1 条资源泄漏。
- Bandit 修复前 14 条：1 条 B110（真实）、2 条生产代码 B101（真实但低危）、
  11 条演示/界面断言（误报）；植入副本命中 1 条命令注入。修复后剩 11 条 B101。
- 大模型提出 5 条可复现缺陷与 4 条被否定的结论，覆盖金额一致性、异常吞噬、
  地址默认标志、校验绕过与反序列化健壮性。
