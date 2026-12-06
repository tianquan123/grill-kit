# 可测性与单测预算

写 Service 方法之前先问一句：**这个方法的单测要 mock 几个协作者？** 答不上来或者超过预算，说明职责还没拆对，先拆再写。测试难写是设计问题的输出，不是测试的锅：一个只能靠 `@SpringBootTest` + 真实数据库才能验证的方法，通常意味着规则、取数、写库、组装被揉在了同一个方法里。

这个方法里的 mock 数，就是 `codebase-design` 所谓「**深度**」在 Spring 里的可观测代理：接口够深，调用方和测试要学的表面就小，必须 mock 掉的协作者自然就少。预算表、拆法和十条红线是这条判断的可执行版本；来源在那边，这里只管怎么查。

## 三档预算

| 代码性质 | 目标形态 | 单测预算 |
|---|---|---|
| 纯规则：状态判定、阈值、封顶、周期键、百分比 | 无状态 policy / 纯函数，`now` 从参数传入 | **0 个 mock**，参数化覆盖边界 |
| 用例编排：校验 → 取数 → 写 → 组装 | 每步一个明确协作者 | **≤ 5 个 mock**；超过说明方法承担了多个用例 |
| 必须有基础设施：SQL 语义、事务回滚、Redis 幂等 | 单独一层，公开方法保持薄 | 交给集成测试，不硬塞单测 |

## 怎么数 mock

只数**这个方法直接调用的协作者**，参数和返回值不算：

- 算：Mapper / Repository、Client / Gateway、消息发送器、缓存、注入的事件发布器。
- 不算：Command / Query / VO / DO 等数据对象、纯函数、纯转换器（`OrderConverter.convert(...)`）。
- 同一个协作者在一个方法里出现多次，也只算一个。
- 规则优先用真对象：policy 直接 `new`，不 mock；`Clock` 用 `Clock.fixed(...)` 注入，不算 mock。

如果单测里出现 `@SpringBootTest`、真实数据库或 `mockStatic`，已经不是 mock 数的问题：要么那一层放错了，要么规则和取数没拆开。

## 超过 5 个怎么拆

| 症状 | 拆法 | 拆完的 mock 数 |
|---|---|---|
| 规则判断和取数混在一起 | 规则抽成 policy，`now` 与配置从参数传入 | 规则 0 个，用例少 1~2 个 |
| 组装里又查库 | 转换拆成 Converter，取数交给 QueryService，输入是已取好的数据 | 转换 0 个，查询 1 个 |
| 一个方法承担两个用例（读 + 推进、支付 + 通知） | 拆成两个公开用例，各自的事务边界 | 每个 ≤ 3 个 |
| 外部依赖太多（渠道、缓存、消息都在一个用例里） | 主链路留同步调用，旁路改由事件或异步任务触发 | 主用例 ≤ 3 个 |

拆完仍然超过 5 个，通常不是拆得不够，是这个用例本来就不该在一个事务里完成：先回 [ORCHESTRATION.md](ORCHESTRATION.md) 判断它是不是两个用例。

## 十条红线

这十条默认按硬规则执行；项目已有相反成文规范时按项目走，并在说明里点名依据。

1. **时间从参数或 `Clock` 取**：业务方法不出现 `new Date()`、`LocalDate.now()`、
   `System.currentTimeMillis()`；“今天”“当前季度”由入口算好传进来。
2. **业务路径不直接调静态工具**：事件用注入的 `ApplicationEventPublisher`；格式化与
   计算走注入的无状态组件。`XxxUtils.xxx()` 只允许出现在转换器或纯函数里。
3. **禁止 public 可变静态状态**：常量用 `private static final List.of(...)`，对外只暴露
   不可变视图；测试之间共享的全局可变集合会让用例顺序敏感、互相污染。
4. **构造器注入 + `private final`**：字段 `@Autowired` 只作为旧代码豁免，新代码不写。
5. **读方法不写库**：查询接口里出现 INSERT / UPDATE，就是“读 + 推进”两件事，拆成
   `xxxQuery(...)` 与 `xxxAdvance(...)`，由编排层决定何时调用；不靠“顺手建一行”省请求。
6. **一个公开方法 = 一个用例，一个类 = 一个变化原因**。软上限：类 > 500 行、
   构造依赖 > 7、入口方法 > 40 行、单方法 if/else 分支 > 5 —— 命中任意两条先拆再写。
7. **规则抽成 policy**：`resolveStatus(term, record, now)`、`threshold(i, total)`、
   `cap(value, delta, max)` 这类判定独立成类，编排层只调用；条件不复制、不内联两遍。
8. **配置只在一处解析**：入口把 JSON / Map 解析成强类型并校验，业务方法只接收对象；
   不把“字符串 → 对象 → 逐字段判空兜底”散在多个 private 方法里。
9. **null 不承担多种业务含义**：用 `Optional`、结果对象或具体异常表达“为什么不可用”；
   同一个 `return null` 对应三种原因时，调用方和测试都无从分辨。
10. **事务边界写在用例入口**：`@Transactional` 或显式 `TransactionTemplate` 放在公开
    用例方法上，不藏在私有步骤的 lambda 里；“每步独立事务”就把它变成独立的公开小用例。

## 组装与取数分离

VO 组装、字段映射、百分比换算抽成 `XxxConverter`（接口 + static 方法）：输入是已取好的数据，输出是 VO。转换器没有实例与依赖，可以零 mock 单测，也不用注入；取数失败也不会污染转换逻辑。转换方法里出现第二次 Mapper 调用，说明它其实是一个查询用例，而不是转换器（形态见 [CONVERSION.md](CONVERSION.md)）。

## 改法示意

```java
// 反例：读方法里写库，规则、取数、组装揉在一起，单测要 mock 六个协作者
public VO detail(Long id) {
    Machine m = machineMapper.selectById(id);                 // 取数
    if (!m.isCoin()) return null;                             // 规则，还用 null 表达原因
    Slam s = slamMapper.selectByDay(m.id(), playerId);
    if (s == null) { s = new Slam(); slamMapper.insert(s); }  // 读方法里写库
    return copyAndFill(s);                                    // 组装里又查配置、算百分比
}

// 正例：规则零 mock、写库单独一层、入口只做编排
public VO detail(Long id) {
    Machine m = machineQueryService.requireCoinMachine(id); // 取数 + 明确异常，归 QueryService
    long award = awardPolicy.price(m.gamePrice());       // 纯规则，可参数化测试
    Slam s = dailyRecord.getOrCreate(m, playerId);       // 唯一写点，单独测
    return DetailConverter.convert(s, award);            // 纯转换，零 mock
}
```

## 场景示例

支付回调里按活动周期算返点。`now`、活动配置、订单状态、渠道响应、mapper 全在一个方法里时，写单测要先 mock 五个协作者，而且每个用例都要重新摆一遍。

先问三件事：返点规则能不能只用「周期 + 金额」独立算？活动配置从哪里来？订单状态是谁的责任？

答案决定拆法：返点规则抽成 `RebatePolicy`，`now` 与配置从参数传入，零 mock 参数化测试；活动配置在入口解析成对象；订单状态流转留在用例入口。用例的 mock 降到 2 个，规则边界用参数化覆盖。拆法不是按类数量分的，是按「谁需要被单测」分的：规则要能独立跑，用例要能被人读懂。

## 不是「该加测试」的证据

- 方法长、if-else 多：这是拆设计的信号，不是加测试的理由。
- 邻居都这么测：邻居是证据，不是免检。
- “规则依赖数据库里的当前状态”：通常是规则和取数没分开。把状态对象取出来传给规则，而不是给规则 mock 一个 Mapper。
- “时间不好控制”：`Clock` 或参数注入就能控制，不构成放宽预算的理由。
- “私有方法测不到”：说明该抽成 policy 或独立组件，而不是反射、放宽可见性或只测入口。

## 完成标准

- 新增纯规则类：有覆盖边界的单测，测试文件里没有任何 `@Mock`。
- 新增用例方法：单测里 `given` 不超过 5 个；超了按「超过 5 个怎么拆」处理，而不是硬堆 mock。
- 任何新增业务方法：不允许“必须 `mockStatic` 才能测”的写法。
- 评审时把这条当硬指标：单测文件里 stub 行数超过用例行数一半，先回头拆设计。

## 常见偏差

| 念头 | 更稳妥的判断 |
|---|---|
| “用 `new Date()` 就行，测试自己控制不了时间” | 时间不可注入，跨天、跨年、窗口边界就永远测不到；从参数或 `Clock` 取（红线 1） |
| “发个事件而已，`SpringUtils.publishEvent` 最快” | 静态发布无法 mock、无法断言副作用；注入 `ApplicationEventPublisher` 同样一行（红线 2） |
| “配置 JSON 在 Service 里解析，省一个类” | 解析散落会让每个方法都要逐字段判空兜底；入口解析成强类型，业务只认对象（红线 8） |
| “测试写不动就先上集成测试兜底” | 集成测试兜的是 SQL 与事务语义；规则和编排写不动，先按本文件拆设计 |
