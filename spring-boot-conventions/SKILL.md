---
name: spring-boot-conventions
description: Spring Boot 后端的职责归属、分层与拆分指导：Controller/Service/Mapper 边界、编排类名与角色后缀（CommandService / QueryService / Validator / Guard）、用例编排、读写路径形态、注释与语句形状、对象转换与 Converter、可测性与单测预算。动手改代码前先走 use-grill 定档。
---

# Spring Boot 后端设计规范

这是一套**通用判断框架**，不是要求所有项目采用同一种架构。它也是判断依据，不是流程入口：要动手改代码时，先按 `use-grill` 定档并取得批准。

本文件只给原则、判断顺序和路由。具体判据、形态与硬规则按需读同目录下的参考文档，不要一次全部读完：它们和本文件在同一个技能目录里，用 read 打开 `spring-boot-conventions/RESPONSIBILITY.md` 这类路径。

## 决策优先级

`用户明确要求 > 项目代码与成文约定 > 项目声明架构的不变量 > 本技能的默认方向 > 示例形状`

新代码首先要与项目已有代码保持一致：先理解邻居如何分层、命名、处理异常和事务，再决定这次代码应住在哪里、承担什么职责。项目现状与目标架构不一致时，按项目现状评审，同时说明更规范的做法和迁移条件。

项目代码优先不等于照抄：邻居是证据，不是免检，照抄明显越界的邻居不是“保持一致”。代码块示例只说明可能的形状，不升级为项目规范。

## 规则强度

| 类别 | 包含 | 怎么偏离 |
|---|---|---|
| 硬规则 | [TESTABILITY.md](TESTABILITY.md) 的十条红线、[LOGGING.md](LOGGING.md) 的打点预算、[READABILITY.md](READABILITY.md) 的注释位置与语句形状 | 只有项目已有相反成文规范时才偏离，并在说明里点名依据 |
| 默认方向 | [DEFAULTS.md](DEFAULTS.md) 的 11 条原则、[NAMING.md](NAMING.md) 的后缀表与禁用名单、写 / 读路径形态、[CONVERSION.md](CONVERSION.md) 的转换归属 | 项目邻居、技术栈特性或用户要求优先；偏离说明依据、替代方案、代价 |
| 判断方法 | [PROJECT-FIRST.md](PROJECT-FIRST.md)、[RESPONSIBILITY.md](RESPONSIBILITY.md) | 方法是用来取证据的，不是默认答案：答案来自项目，不适用时说明项目证据 |
| 反例参考 | [PITFALLS.md](PITFALLS.md) | 用来对照，不是禁令清单 |

## 判断顺序

动手或给出方案前，按这个顺序过一遍。每步都留下可检查的产出，没有产出就不算走完：

1. **找邻居**——同模块相近代码怎么分层、命名、处理异常和事务。产出：具体的类名或文件路径（[PROJECT-FIRST.md](PROJECT-FIRST.md)）。
2. **说清职责**——这段代码主要负责什么、输入输出、副作用。产出：一句话职责。
3. **定边界**——归哪个现有边界，还是确有新边界。产出：归属结论与依据（[RESPONSIBILITY.md](RESPONSIBILITY.md)）。
4. **对齐风格**——新增类的命名按 [NAMING.md](NAMING.md) 的后缀表，存量命名跟邻居；异常、事务、映射、测试跟着邻居走。产出：与邻居不一致的地方及其理由。
5. **扫风险**——越界、重复副作用、并发、敏感数据、查询规模。产出：命中的风险项，或“无”。
6. **看路径**——写路径是否可读作分步编排、每步是否落在角色明确的协作者上（CommandService /
   QueryService / Validator / Guard / Policy / Converter / Client）、关键决策点是否留痕；
   对象转换是否收进 Converter、业务方法里有没有成段 `set`；连续多个数据操作、看起来能删但
   不能删的写法有没有注释；有没有把调用套调用、一行两次调用写成一句。读路径 Controller 只做
   协议、QueryService 取数并组装 VO。产出：入口方法形态（[ORCHESTRATION.md](ORCHESTRATION.md)、
   [READ-PATH.md](READ-PATH.md)、[LOGGING.md](LOGGING.md)、[READABILITY.md](READABILITY.md)、
   [CONVERSION.md](CONVERSION.md)、[NAMING.md](NAMING.md)）。
7. **算测试账**——规则能不能零 mock 测、用例方法要几个 `given`、有没有隐式时间和静态调用
   挡路。产出：mock 数与是否先拆（[TESTABILITY.md](TESTABILITY.md)）。
8. **偏离要出声**——不改默认原则就先讲清为什么、替代方案、代价。产出：偏离说明。

## 证据不足时

仍然缺少证据且答案会影响设计时，提出一个具体问题，而不是自行发明一套架构。缺的只是实现细节（表名、字段、框架版本、部署形态）时不阻塞：按当前证据给方案，写清这个细节会影响哪一步。

## 引用路由

按这一步要回答的问题挑一份读。

**先判断**

- 还没摸清项目怎么分层、邻居怎么写 → [PROJECT-FIRST.md](PROJECT-FIRST.md)
- 这段代码该归谁、这个 Service 该不该拆 → [RESPONSIBILITY.md](RESPONSIBILITY.md)
- 写一个业务用例，入口方法该长什么样 → [ORCHESTRATION.md](ORCHESTRATION.md)
- 写查询接口，Controller / QueryService / VO 怎么分 → [READ-PATH.md](READ-PATH.md)
- 写方法之前先算单测账 → [TESTABILITY.md](TESTABILITY.md)

**对齐规范**

- 没有明确邻居，需要默认方向 → [DEFAULTS.md](DEFAULTS.md)
- 编排与协作类该叫什么、后缀怎么选 → [NAMING.md](NAMING.md)
- 判断哪里必须写注释、一行能塞几件事、什么时候拆局部变量 → [READABILITY.md](READABILITY.md)
- 对象转换该住在哪、Converter 怎么命名、方法怎么放 → [CONVERSION.md](CONVERSION.md)
- 写接口需要留日志 → [LOGGING.md](LOGGING.md)
- 核对这次判断有没有踩常见坑 → [PITFALLS.md](PITFALLS.md)

## 相邻技能边界

- `use-grill`：流程入口，管定档与批准；本技能不决定这条流程走多长。
- `codebase-design`：给词汇与原则（模块、接口、深度、接缝、删除检验），本技能给 Spring 里的落点与判据。两边的建议冲突时，以项目邻居为准。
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

这条说明的落点：局部档就是对话里短设计的一部分（怎么做、碰哪儿、怎么验证）；架构档写进设计文档 / 实施计划，`implement` 进入实现后会把放置位置结论记进计划文件。

本技能的目标不是让所有代码看起来一样，而是让每个职责归属和拆分决定都有业务依据、项目依据和可解释的边界。
