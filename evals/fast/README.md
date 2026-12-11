# 快速回归门

这是改技能文本时的**确定性层**：不调用 LLM，只读文件、跑状态机，单次 <1 秒。它证明的是「规则文本与模型自洽」，不是「模型会照做」；后者只能由 `evals/cases/` 的 LLM 会话抽样。

## 命令

```bash
python3 evals/fast/run.py              # 全部通过才 exit 0
python3 evals/fast/run.py --expect-red # 建账时的 9 条已知红，逐条对上才 exit 0
python3 evals/fast/run.py --list
python3 evals/fast/test_model.py       # 档位/关卡模型的性质测试
```

## 两层的边界

| 层 | 载体 | 能抓什么 | 抓不到什么 |
|---|---|---|---|
| deterministic | `checks.py` + `model.py` | 文本互相矛盾、加载条件不一致、悬空引用、关卡顺序 | 模型是否遵守 |
| llm-only | `evals/cases/` | 实际会话行为（档位行、同回合、结论拆分） | 稳定性、可重复性 |

`bugs.py` 的 20 条账本逐条标了层；12 条 deterministic 必须有对应检查，8 条 llm-only 不在这里跑。

## 加一条

- 先判断值不值得加：一次翻车只记进 `bugs.py` 或用例，不写规则；同一类错误第二次出现，才抽成确定性检查或技能条文。
- 新的文本不变量：在 `checks.py` 加函数、登记到 `CHECKS`，再在 `bugs.py` 加一条 deterministic。
- 新的行为回归：加到 `bugs.py` 标 `llm-only`，在 `evals/cases/` 补 checkpoint；不要写成确定性检查。
- 改了 `model.py` 的转移：同步改 `evals/INVARIANTS.md` 的证明，再跑 `test_model.py`。

## 建账时的红

当前树上 9 条预期红在 `expected-failures.md`；它们对应 8 条指令冲突 + 1 处悬空引用。修完后默认命令应 exit 0，`--expect-red` 会故意失败——这是预期，不是回归。
