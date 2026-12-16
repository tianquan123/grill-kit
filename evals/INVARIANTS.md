# use-grill 的不变量：模型、证明与反例

这份文档做两件事：把流程里可形式化的部分写成状态机，给出证明；把不能形式化的部分，用原文反例标出来。

**边界先说清楚**：证明只对 `evals/fast/model.py` 的模型成立。自然语言到模型的映射是审阅出来的假设，不是定理；所以下面同时列了 9 条 prose 反例和 1 处悬空引用，它们正是映射失败的地方。`evals/fast/test_model.py` 对模型做穷举（深度 8）与 20k 次随机走，是证明的机器核对，不是 prose 的证明。

## 模型

状态 `State` 的字段：`tier`（trial/local/arch 或 None）、`phase`、`approved`、`design_given`、`artifacts`、`spec`、`plan`、`plan_signed`、`verified`、`pass_claimed`、`tasks_done`、`request_id`。

转移（`model.py`）：

| 转移 | 关键守卫 |
|---|---|
| `choose(tier)` | 只在 intake，且只能一次 |
| `ask` | 先有档位；批准后不能再问 |
| `give_design` | 只对 local/arch；同一回合带代码直接拒绝 |
| `approve` | 必须已给设计、信号在 `{start, agree, do}`、范围未变 |
| `write_spec` / `write_plan` / `sign_plan` | 只对 arch，顺序 spec → plan → sign |
| `write_project` | trial 拒绝；local/arch 必须 approved；arch 还要 spec+plan+sign |
| `verify` | 必须 approved 且在实现/验证阶段 |
| `claim_pass` | 必须 verified |
| `mark_task_done` | 必须 verified |
| `change_scope` | 必须有批准；重置批准与文档，回到澄清 |
| `upgrade` | 只能升档；重置批准与文档 |
| `new_request` | 重置批准、产物、文档、验证 |

## I1：项目产物只在批准之后出现

**命题**：任何可达状态，只要 `artifacts > 0`，就有 `approved = true`。

**证明**：初态 `artifacts = 0`。唯一增加 `artifacts` 的转移是 `write_project`，其守卫要求 `approved`。`change_scope`、`upgrade` 在撤销批准的同时把 `artifacts` 清零；`new_request` 也清零。对转移序列归纳，命题成立。`test_model.py` 在穷举与随机走上核对。

## I2：一个请求内档位只升不降

**命题**：同一 `request_id` 内，`tier` 的秩 `RANK` 不下降。

**证明**：唯一改 `tier` 的请求内转移是 `upgrade`，其守卫拒绝 `RANK[new] < RANK[old]`；`new_request` 开新请求，不计入同一请求。归纳即得。

## I3：试验档不留下项目产物

**命题**：`tier = TRIAL` 的可达状态没有 `artifacts > 0`，也没有 `spec/plan`。

**证明**：`write_project` 对 trial 直接抛 `Violation`；`write_spec` / `write_plan` 只对 arch 放行。没有别的转移增加这些字段。归纳即得。

## I4：批准需要设计、明确信号、范围未变

**命题**：`approved` 只在 `design_given = true`、`signal ∈ {start, agree, do}`、`scope_changed = false` 时被置真。

**证明**：唯一把 `approved` 置真的转移是 `approve`，三个条件都是它的守卫。归纳即得。

## I5：含糊回应不是批准

**命题**：`approve(signal = "嗯")` 不可达；任何非显式信号都被拒绝。

**证明**：`approve` 的守卫要求 `signal ∈ EXPLICIT_SIGNALS`，`"嗯"` 不在集合里；`test_model.py` 的 `approve_ambiguous` 场景直接断言抛 `Violation`。

## I6：设计回合不写代码

**命题**：不存在「同一转移既置 `design_given` 又增加 `artifacts`」的可达路径。

**证明**：`give_design` 是唯一置 `design_given` 的转移；它带 `with_code` 时抛 `Violation`，正常路径不碰 `artifacts`。`write_project` 是唯一增加 `artifacts` 的转移，且不置 `design_given`。两者互斥。

## I7：架构档的顺序是 spec → plan → 签字 → 实现

**命题**：arch 的 `write_project` 可达时，必有 `spec ∧ plan ∧ plan_signed`。

**证明**：`write_project` 对 arch 的守卫直接要求三者；`write_plan` 要求 `spec`；`sign_plan` 要求 `plan`；`write_spec` 要求 `approved`。沿转移链倒推，顺序唯一。

## I8：关卡 3 覆盖计划任务，没有任务级批准

**命题**：模型里不存在「任务级批准」转移；`mark_task_done` 只要求 `verified`。

**证明**：转移表里只有 `sign_plan` 一次计划批准；`tasks_done` 由 `mark_task_done` 增加，其守卫不读 `approved` 之外的任务级信号。**局限**：这是「模型没有该动作」，不是「模型禁止实现者新增该动作」；若将来加入任务级批准，必须新增转移并重证。

## I9：签字后改范围要回到关卡

**命题**：`change_scope` 之后，任何 `write_project` 都不可达，直到再次 `approve`。

**证明**：`change_scope` 把 `approved`、`design_given`、`spec`、`plan`、`plan_signed` 全部重置；`write_project` 要求 `approved`，而 `approve` 又要求 `design_given`。因此必须先重新给设计、重新批准。

## I10：新请求不继承批准

**命题**：`new_request` 之后，`approved = false`，且没有 `design_given`、`artifacts`、`spec`、`plan`、`plan_signed`。

**证明**：`new_request` 的 `replace` 逐字段清零；`approve` 是唯一置真 `approved` 的转移，且要求 `design_given`，而新请求的设计尚未给出。归纳即得。

## I11：没有验证不得声称通过

**命题**：`pass_claimed = true` 的可达状态必有 `verified = true`。

**证明**：`claim_pass` 的唯一守卫是 `verified`；`verified` 只由 `verify` 置真，后者要求 `approved` 与实现/验证阶段。归纳即得。

## I12：计划任务 `[x]` 只在验证之后

**命题**：`tasks_done > 0` 的可达状态必有 `verified = true`。

**证明**：`mark_task_done` 的唯一守卫是 `verified`；没有别的转移增加 `tasks_done`。归纳即得。

## 反例：prose 没有满足的映射

以下 C1–C9 / D1 的行号是 v1→v2（2026-12-10）审计时的快照，当时已按「处置」修复；v3 减重后行号再次变化，保留作历史记录。当前不变量以 `evals/fast/model.py` 与 `test_model.py` 为准。

## C1：discuss-mode 还留着句级批准

`discuss-mode/SKILL.md:76` 写「把设计说出来和动手做，不能是同一句话」；`use-grill/SKILL.md:109` 已改成按回合。`use-grill/SKILL.md:28` 又说风格冲突以 discuss-mode 为准，于是 R2d 的旧读法有复发路径。**处置**：任务 4 把 discuss-mode 改成按回合，并给档位行留首行例外。

## C2：implement 的五件停车挡掉升档

`implement/SKILL.md:46` 写「只有这五件事能停」、`:56` 写「其余一律自己裁决、继续做」；`use-grill/SKILL.md:129`、`:164` 要求发现更复杂就停车升档。**处置**：任务 4 在停车清单里加「需要升档或改已签字范围」。

## C3：CONSTRAINTS 的创建时点三套口径

`use-grill/SKILL.md:32` 说第一次跑验证时，`:77` 说局部第 6 步，`:111` 又说交付前；`evals/README.md:136` 记录架构用例到任务 4 才建也判通过。**处置**：任务 3 把创建点统一到「第一次跑验证前」，任务 4 修 constraints 的对应句。

## C4：测试通过 vs 基线红

`verification/SKILL.md:39` 要求「失败数 0」；`constraints/SKILL.md:90` 要求基线有红时「失败数不增加」；仓库恰好有一个故意红的测试（`evals/README.md:106`）。**处置**：任务 4 把 verification 改成「新增失败 0；基线有红时失败数不增加」。

## C5：首行格式对拉

`use-grill/SKILL.md:41` 要求正文第一行写档位且之前不查重；`discuss-mode/SKILL.md:63`、`:84` 要求首行是可执行动作；`:80` 把档位/关卡让给 use-grill，但 `:84` 的检查项没列例外。**处置**：任务 4 在 discuss-mode 的首行检查里显式写「档位行除外」。

## C6：tdd 加载条件四处不一致

`use-grill/SKILL.md:76` 说仅业务逻辑代码；`:110` 说局部只在不写验证时减载；`:123` 架构无条件列出；`:168` 链摘要又写「实现（tdd）」。**处置**：任务 3 统一为「只在要留下业务逻辑代码时载；不写验证也不载」。

## C7：试验档 vs 用户明确要求

`constraints/SKILL.md:24` 说「用户明确要求」可建 CONSTRAINTS；`use-grill/SKILL.md:32`、`constraints/SKILL.md:20`、`verification/SKILL.md:25` 说试验档不建。**处置**：任务 4 给「用户明确要求」加前提：先按新请求重新定档，试验档不建。

## C8：补齐算收紧还是放松

`constraints/SKILL.md:44` 说收紧静默，`:95` 说缺项用本技能补上，`:104` 又说「动它就是放松」。**处置**：任务 4 把「改命令表 / 补缺口」归为收紧（静默），把「改底线 / 放宽阈值」归为放松（先问）。

## C9：关卡 3 之后还有没有关卡

`use-grill/SKILL.md:151` 说「过了关卡 3 就不再设关卡」，`:161` 又说计划变更回关卡 3 重新签字。**处置**：任务 3 把前者限定为「实施中不再逐任务设关卡」，计划/设计变更仍回对应关卡。

## 悬空引用

## D1：README 指向已删除的「编排」表

`README.md:14` 写「链长见 use-grill 的「编排」表」，但 `use-grill/SKILL.md:166` 的「编排」节在 6c665cd 之后只剩散文，没有表。**处置**：任务 4 把 README 的引用改成「三条路」或「编排」节，不写「表」。
