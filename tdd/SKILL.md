---
name: tdd
description: 测试驱动开发。当用户想以测试先行方式构建功能、修 bug 或给业务逻辑补单测时使用。默认 Spring Boot 业务逻辑单测：JUnit 5 + Mockito + AssertJ，不启 Spring 上下文、不连数据库。循环是红 → 绿；重构是独立任务，不属于这个循环。修 bug 前先走 debugging 定位根因。
---

# 测试驱动开发

TDD 就是红 → 绿循环。本技能是让这个循环产出**值得留下的测试**的参考：什么算好测试、测试放在哪里、有哪些反模式、以及循环的规则。每一节在**每个循环**都适用：在循环之前和循环之中查阅，而不是事后再看。

本技能示例按 **Java + Spring Boot** 写：JUnit 5（Jupiter）、Mockito、AssertJ。默认只测**业务逻辑**——用 Mockito 把 Mapper / Repository / 外部 Client 换成替身，不启动 Spring 上下文、不连数据库。Controller 的 HTTP 语义、SQL 与事务语义属于别的测试层；需要时单独定接缝、单独定档，不要拖进红 → 绿单测循环。非 Java 项目按同一套原则换成对应测试框架即可。

测试风格不是本技能要强行统一的：**项目已有测试风格优先**（`spring-boot-conventions` 的决策优先级同样适用）。项目已有 AssertJ / JUnit / Mockito 写法时跟着项目；没有邻居时，新测试默认 **AssertJ + `@ExtendWith(MockitoExtension.class)` + BDD `given`**。

探查代码库时，读 `.docs/CONTEXT.md`（多上下文仓库按 `.docs/CONTEXT-MAP.md` 找；不存在就跳过），让测试命名和接口词汇与项目的领域语言一致，并尊重你触碰区域的 ADR。后端任务再对照 `spring-boot-conventions` 的 `TESTABILITY.md` 数一遍 mock 预算：单测里出现 `@SpringBootTest`、真实数据库或 `mockStatic`，说明那一层放错了，先拆设计再写测试。

## 什么算好测试

测试通过公开接口验证行为，而不是实现细节。代码可以整个换掉，测试不该跟着换。好测试读起来像一份规格说明：`shouldMarkOrderPaid` + `@DisplayName("支付成功后订单状态为 PAID")` 明确告诉你存在什么能力，而且它能在重构后存活，因为它不关心内部结构。

写第一个测试之前读 [tests.md](tests.md)（什么算好测试）；要用 Mockito 替身之前读 [mocking.md](mocking.md)。

## 接缝：测试写在哪一层

**接缝（seam）**是你做测试的公开边界：在这个接口上你能观察行为，而不必伸手进去。测试住在接缝上，永远不针对内部实现。

后端默认接缝是**承载业务规则的公开方法**：Service 的用例入口，或 domain object / policy 的规则方法。Service 用例的协作者从构造器进来，测试只 mock 这个用例之外的边界（Mapper / Repository、外部 Client、Clock）；被测 Service 用真实对象。纯规则对象直接 `new`，零 mock。

Controller 的 HTTP 契约、Mapper 的 SQL 语义是另外的接缝；需要测时单独定，不要混进业务逻辑单测，更不要为了拿到依赖去启动 `@SpringBootTest`。

**只在事先商定的接缝上写测试。** 在写任何测试之前，先把要测的接缝写下来。走 `use-grill` 的链时，接缝应在设计文档或计划里先写下来；计划没写就按当前档位自行裁决，有记录文件就记进去，局部档记在对话里的短设计里。单独使用本技能时，先跟用户确认再写。你不可能测所有东西，所以事先商定接缝，正是把测试精力投在关键路径和复杂逻辑上、而不是每个边界情况上的办法。

问："这次要测的 Service 公开方法有哪些？哪些分支值得单独一个测试？"

当接口本身的形状还在讨论中（模块有多深、接缝该放哪里、接口该暴露什么）时，调用 Skill 工具加载 "codebase-design" 取词汇。它是模块（module）、接口（interface）、深度（depth）、接缝（seam）、适配器（adapter）、杠杆（leverage）、局部性（locality）这些术语的共享来源，是一份随时查阅的参考，不是一场要跑的会话。

## 反模式

- **与实现耦合**：断言查询或内部步骤的调用次数 / 顺序、用反射读私有字段、方法有返回值时绕过返回值去抓 Mapper 入参或查库、mock 被测类本身。特征：重构时行为没变，测试却挂了。
- **把 mock 当被测对象**：连 record / 值对象 / `List` / `Optional` 都 mock，或者把业务规则在 mock 里再实现一遍；测试只验证了接线，没验证逻辑。mock 数超过 `spring-boot-conventions` 的预算，先拆设计，不是加 mock。
- **同义反复**：断言用与实现相同的方式重算期望值（`expected = amount - amount * percent / 100`、手工用同样方式推出来的快照、把常量断言为它自己），于是它按构造就通过，永远不可能与代码产生分歧。期望值必须来自独立的事实来源：一个已知正确的字面量、一个手工算过的例子、或者规格说明。
- **横向切片**：先把测试全写完，再写全部实现。批量测试验证的是**想象中**的行为：你测的是东西的**形状**而不是面向用户的行为，测试对真实变化变得迟钝，而且你在还没理解实现之前就锁定了测试结构。改用**纵向切片**：一个测试 → 一个实现 → 重复，每个测试都是**曳光弹（tracer bullet）**，根据上一轮教会你的东西调整。

## 循环的规则

- **先红后绿。** 先写失败的测试，然后只写足够让它通过的最少代码。不要预判未来的测试，也不要加投机性的功能。红必须是**断言红**：方法还不存在时，先补最薄的签名让测试编译，再确认它按预期断言失败；环境、依赖或编译错误不算红。
- **一次一个切片。** 每个循环：一个接缝、一个测试、一份最小的实现。
- **修 bug 先走 `debugging`。** 根因没落地之前不进入红 → 绿：红是复现根因，不是复现症状。红测试就是回归测试，修完保留。
- **重构不属于这个循环。** 重构是独立任务，需要单独定档并取得批准（见 `use-grill`）；本技能只覆盖红 → 绿。
- **绿了就停。** 当前测试通过后，不顺手加下一个功能、不顺手优化结构；下一个切片重新从测试开始。

## 一个循环长什么样

以「支付成功后订单变 PAID」为例：

1. 在 `OrderPayServiceTest` 写 `shouldMarkOrderPaid`：用 `@Mock OrderMapper` 返回一张 PENDING 订单，断言 `paid.status()` 是 `PAID`。
2. 先补一个最薄的 `pay`，直接返回 `orderMapper.selectById(orderId)`，让测试编译；跑 `./mvnw -Dtest=OrderPayServiceTest#shouldMarkOrderPaid test`，看到 `expected "PAID" but was "PENDING"`。
3. 补最少实现：校验订单、调支付、返回 PAID 订单。
4. 再跑同一条命令，确认绿。下一轮再写「支付失败不写库」。

## 与 `ponytail` 的分工

两个技能并存的边界：**`ponytail` 决定验证写不写、写多大；本技能决定需要验证时怎么走（红 → 绿）。**

- `ponytail` 判据：平凡逻辑不需要测试（YAGNI 也适用于测试）；非平凡逻辑（分支、循环、解析、金额/安全路径）留**一个**可运行检查即可，测试数量以能表达意图的最小为准。
- 本技能判据：需要写验证时，先红后绿，一次一个切片，测试写在商定的接缝上；先看到失败再写实现，是红→绿的核心价值，不为有测试而多写。
- `spring-boot-conventions` 判据：一个用例方法的单测预算 ≤ 5 个 mock，纯规则 0 个；超过预算先拆设计，不是加测试。
- **免测 ≠ 没验证。** 不为一次平凡改动新增自动化测试，不等于交付时跳过验证——任务验证项与验收清单照走，交付前仍过 `verification`。

## 测试放哪儿、怎么跑

- 测试类放 `src/test/java`，包名与被测类一致；类名 `<被测类>Test`，Maven Surefire 默认会跑。
- 一个测试类对应一个被测类；测试方法按行为命名（`shouldRejectAlreadyPaidOrder`），`@DisplayName` 写业务规则。
- 全量跑 `./mvnw test`（没有 wrapper 就 `mvn test`），单条跑 `./mvnw -Dtest=OrderPayServiceTest#shouldMarkOrderPaid test`；Gradle 用 `./gradlew test --tests "com.example.order.service.OrderPayServiceTest"`。
- 不用为了跑单测加 `@SpringBootTest`；Spring 上下文启动慢，还会把数据库、配置和外部依赖一起拖进来。

## 没有测试基建的时候

有些仓库里测试跑不起来，或者根本没有测试（没有 `src/test/java`、`mvn test` 没有测试依赖、环境不在手上）。这不等于可以跳过验证，只等于换一条路：

- **先确认是不是真的没有。** Spring Boot 项目的 `spring-boot-starter-test` 通常已经带 JUnit（Jupiter）、Mockito 和 AssertJ；先跑一次 `./mvnw test`（没有 wrapper 就 `mvn test`），不要因为没看到测试类就判断没有基建。
- **不要发明测试基建。** 给一个没有测试的项目第一次搭测试框架（加依赖、配构建、建目录），是另一个任务，得单独定档，不能顺手做。
- **不要为了「有测试」而写一个跑不了、或者断言不了任何东西的测试。** 那比没有测试更糟：它会让 `verification` 误以为手里有证据。
- **换替代验证**：走 `verification` 里的降级路径——逐条对着验收清单静态核对、核对必须两处同步的定义、检查分层与命名约定、走查没处理到的路径。
- **如实标注**：报告里写明「这块没有自动化验证」，以及建议由谁、在什么环境里跑。

**红绿循环依然是纪律**，只是自动化不可用时：「看它失败」退化成「改动之前先确认问题确实存在」，「看它通过」退化成「改动之后按可观察的行为逐条核对」。
