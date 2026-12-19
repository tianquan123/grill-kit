---
name: spring-boot-conventions
description: Spring Boot 后端的职责归属、分层与拆分：Controller / Service / Mapper 边界、编排类命名、读写路径、日志、转换、注释与可测性。写设计或改后端代码前先走 use-grill 定档。
---

# Spring Boot 后端设计规范

这是一套**通用判断框架**，不是要求所有项目采用同一种架构。它也是判断依据，不是流程入口：要动手改代码时，先按 `use-grill` 定档并取得批准。

本文件只给原则、规则强度与判断顺序。具体判据、形态与硬规则按需读同目录下的参考文档，不要一次全部读完：它们和本文件在同一个技能目录里，用 read 打开 `spring-boot-conventions/RESPONSIBILITY.md` 这类路径。

## 决策优先级

`用户明确要求 > 项目代码与成文约定 > 项目声明架构的不变量 > 本技能的默认方向 > 示例形状`

新代码首先要与项目已有代码保持一致：先理解邻居如何分层、命名、处理异常和事务，再决定这次代码应住在哪里、承担什么职责。项目现状与目标架构不一致时，按项目现状评审，同时说明更规范的做法和迁移条件。

项目代码优先不等于照抄：邻居是证据，不是免检，照抄明显越界的邻居不是“保持一致”。代码块示例只说明可能的形状，不升级为项目规范。

## 规则强度

| 类别 | 包含 | 怎么偏离 |
|---|---|---|
| 硬规则 | [TESTABILITY.md](TESTABILITY.md) 的十条红线、[LOGGING.md](LOGGING.md) 的打点预算与单行写法、[READABILITY.md](READABILITY.md) 的注释位置与「一句一件事」（行宽、换行交给 formatter，不在硬规则内；日志语句例外，见 LOGGING.md） | 只有项目已有相反成文规范时才偏离，并在说明里点名依据 |
| 默认方向 | [DEFAULTS.md](DEFAULTS.md) 的 11 条原则、[NAMING.md](NAMING.md) 的后缀表与禁用名单、写 / 读路径形态、[CONVERSION.md](CONVERSION.md) 的转换归属、[READABILITY.md](READABILITY.md) 的参数对象与无 `record` | 项目邻居、技术栈特性或用户要求优先；偏离说明依据、替代方案、代价 |
| 判断方法 | [RESPONSIBILITY.md](RESPONSIBILITY.md) 的职责归属与「先读项目：四个问题」 | 方法是用来取证据的，不是默认答案：答案来自项目，不适用时说明项目证据 |

## 判断顺序

动手或给出方案前，按这个顺序过一遍。每步都留下可检查的产出，没有产出就不算走完：

1. **找邻居**——同模块相近代码怎么分层、命名、处理异常和事务。产出：具体的类名或文件路径（[RESPONSIBILITY.md](RESPONSIBILITY.md) 的「先读项目：四个问题」）。
2. **说清职责**——这段代码主要负责什么、输入输出、副作用。产出：一句话职责。
3. **定边界**——归哪个现有边界，还是确有新边界。产出：归属结论与依据（[RESPONSIBILITY.md](RESPONSIBILITY.md)）。
4. **对齐风格**——新增类的命名按 [NAMING.md](NAMING.md) 的后缀表，存量命名跟邻居；异常、事务、映射、测试跟着邻居走。产出：与邻居不一致的地方及其理由。
5. **扫风险**——逐个回答三个是非题：是否有写操作落在本次改动之外；同一副作用在重试时会不会发生两次；是否读到可能不存在的外部键（外部单号、玩家、场次、配置键）。产出：三个问题的答案；任一为「是」，写清由哪一层兜住（幂等 Guard、唯一约束、明确失败语义），并给出对应代码或说明（判据见 [DEFAULTS.md](DEFAULTS.md) 第 6 条）。
6. **看路径与方式**——按这次命中的触发条件只读对应的一份，产出：入口方法形态。
    - 写路径：入口能否读作分步编排，每步是否落在角色明确的协作者上（CommandService / QueryService / Validator / Guard / Policy / Converter / Client）→ [ORCHESTRATION.md](ORCHESTRATION.md)
    - 读路径：Controller 只做协议、QueryService 取数并组装 VO → [READ-PATH.md](READ-PATH.md)
    - 对象转换：业务方法里有没有成段 `set`，转换是否收进 Converter → [CONVERSION.md](CONVERSION.md)
    - 注释与语句形状：连续多个数据操作、看起来能删但不能删的写法、调用套调用、一行两次调用 → [READABILITY.md](READABILITY.md)
    - 命名：新增类的角色后缀是否落在后缀表里 → [NAMING.md](NAMING.md)
7. **算测试账**——规则能不能零 mock 测、用例方法要几个 mock、有没有隐式时间和静态调用挡路。产出：mock 数与是否先拆（[TESTABILITY.md](TESTABILITY.md)）。
8. **偏离要出声**——不改默认原则就先讲清为什么、替代方案、代价。产出：偏离说明。

写路径的拒绝与降级要不要留痕、留几条，读 [LOGGING.md](LOGGING.md)；它与上面各步是并列的触发，不替代任何一步。默认成功路径不打业务日志。

## 机械检查（只报 warning）

改完后端代码后，在仓库根目录运行技能目录里的 [check.py](check.py)：

```bash
python3 <技能目录>/check.py --base HEAD
```

它扫描本次 `git diff` 的变更文件（修改的文件只看新增行，新增和未跟踪文件看全文），只输出 warning、不阻断；逐条看一遍，能改的就改。脚本只是提示，不是质量门。检查项与条文出处：

| 检查项 | 出处 |
|---|---|
| 时间 API、字段注入、public 可变静态字段、`XxxUtils` 调用、测试禁用项与跳过测试 | [TESTABILITY.md](TESTABILITY.md) 红线 1–3；测试禁用项与 `skipTests` 归 `constraints` |
| 单行日志、敏感字段、流水账、字符串拼接 | [LOGGING.md](LOGGING.md) |
| 方法参数超 3 个、新增 `record` 类、参数里嵌套协作者调用 | [READABILITY.md](READABILITY.md)、[NAMING.md](NAMING.md) |
| 新增禁用后缀与裸 `XxxService` | [NAMING.md](NAMING.md) |
| Mapper SQL 的 `${}`、新增 Converter 的形态 | [RESPONSIBILITY.md](RESPONSIBILITY.md)、[CONVERSION.md](CONVERSION.md) |

职责归属、注释有没有写出意图、mock 数量、方法长度这些要读语义的规则不在脚本里。

## 证据不足时

仍然缺少证据且答案会影响设计时，提出一个具体问题，而不是自行发明一套架构。缺的只是实现细节（表名、字段、框架版本、部署形态）时不阻塞：按当前证据给方案，写清这个细节会影响哪一步。

## 相邻技能边界

- `use-grill`：流程入口，管定档与批准；本技能不决定这条流程走多长。
- `codebase-design`：给词汇与原则（模块、接口、深度、接缝、删除检验），本技能给 Spring 里的落点与判据。需要判断接缝放在哪、模块够不够深、某个类该不该删时读它；两边的建议冲突时，以项目邻居为准。
- `tdd` / `verification`：管测试怎么写、什么算证据；本技能只管“这个方法的单测要 mock 几个”这一条设计约束。
- `debugging`：报错先找根因，本技能不提供修复方案。

## 输出契约

新增或明显改造文件时，放置位置的决定要能落成这张表（只改一两个文件时，一句话说明即可）：

| 文件 | 主要职责 / 由谁负责 | 参考邻居或依据 | 边界变化 |
|---|---|---|---|
| `OrderController` | 接入层：接收请求并调用用例 | `OrderQueryController` 的响应和校验方式 | 不承载支付规则 |
| `OrderPayCommandService` | 业务层：编排支付用例 | `OrderQueryService` 的事务和异常风格 | 新增支付业务边界 |
| `OrderPayMapper` | 数据层：支付记录持久化 | 同模块已有 Mapper | 不新增业务判断 |

“邻居”应尽量指向实际类或文件；如果没有直接邻居，写明查过的依据和为什么这样定职责归属。

这条说明的落点：局部档就是对话里短设计的一部分（怎么做、碰哪儿、怎么验证）；架构档写进实施计划（由 `to-plan` 写进任务）。设计文档只写意图与验收，不写文件路径和放置表。

本技能的目标不是让所有代码看起来一样，而是让每个职责归属和拆分决定都有业务依据、项目依据和可解释的边界。
