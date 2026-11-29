# 可测性与单测预算

写 Service 方法之前先问一句：**这个方法的单测要 mock 几个协作者？** 答不上来或者超过预算，说明职责还没拆对，先拆再写。测试难写是设计问题的输出，不是测试的锅：一个只能靠 `@SpringBootTest` + 真实数据库才能验证的方法，通常意味着规则、取数、写库、组装被揉在了同一个方法里。

这个方法里的 mock 数，就是 `codebase-design` 所谓「**深度**」在 Spring 里的可观测代理：接口够深，调用方和测试要学的表面就小，必须 mock 掉的协作者自然就少。预算表和十条红线是这条判断的可执行版本；来源在那边，这里只管怎么查。

## 三档预算

| 代码性质 | 目标形态 | 单测预算 |
|---|---|---|
| 纯规则：状态判定、阈值、封顶、周期键、百分比 | 无状态 policy / 纯函数，`now` 从参数传入 | **0 个 mock**，参数化覆盖边界 |
| 用例编排：校验 → 取数 → 写 → 组装 | 每步一个明确协作者 | **≤ 5 个 mock**；超过说明方法承担了多个用例 |
| 必须有基础设施：SQL 语义、事务回滚、Redis 幂等 | 单独一层，公开方法保持薄 | 交给集成测试，不硬塞单测 |

## 十条红线

这十条默认按硬规则执行；项目已有相反成文规范时按项目走，并在说明里点名依据。

1. **时间从参数或 `Clock` 取**：业务方法不出现 `new Date()`、`LocalDate.now()`、
   `System.currentTimeMillis()`；“今天”“当前季度”由入口算好传进来。
2. **业务路径不直接调静态工具**：事件用注入的 `ApplicationEventPublisher`；格式化与
   计算走注入的无状态组件。`XxxUtils.xxx()` 只允许出现在装配器或纯函数里。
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

VO 组装、字段映射、百分比换算抽成 Assembler 或无状态助手：输入是已取好的数据，输出是 VO。
组装器可以零 mock 单测；取数失败也不会污染组装逻辑。组装方法里出现第二次 Mapper 调用，
说明它其实是一个查询用例，而不是装配器。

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
    Machine m = machineGate.requireCoinMachine(id);      // 取数 + 明确异常
    long award = awardPolicy.price(m.gamePrice());       // 纯规则，可参数化测试
    Slam s = dailyRecord.getOrCreate(m, playerId);       // 唯一写点，单独测
    return detailAssembler.from(s, award);               // 纯组装，零 mock
}
```

## 完成标准

- 新增纯规则类：有覆盖边界的单测，测试文件里没有任何 `@Mock`。
- 新增用例方法：单测里 `given` 不超过 5 个；超了要么拆步骤，要么把规则抽出去。
- 任何新增业务方法：不允许“必须 `mockStatic` 才能测”的写法。
- 评审时把这条当硬指标：单测文件里 stub 行数超过用例行数一半，先回头拆设计。

## 常见偏差

见 [PITFALLS.md](PITFALLS.md) 的「可测性」一节。
