# 写路径：用例编排

写一个业务用例时，把 CommandService 的入口方法写成一段**任务编排定义**：先说第一步做什么、第二步做什么，每步一句注释，重活交给别人，入口方法本身保持短、可整段读完。

## 形态

- **入口方法体 = 编号注释 + 每步一条委托调用**；方法内保留事务、步骤顺序、分支和返回组装。方法本身不写大段业务逻辑。
- **每步一句注释**：写出这一步做什么，必要时写为什么放在这一步；不把方法名翻译成中文。编排之外的注释位置（连续数据操作、非显然决策、看起来能删的写法）见 [READABILITY.md](READABILITY.md)。
- **三类委托目标**：
    - 其它 CommandService / QueryService：承载业务规则、状态流转、跨能力协作的步骤；
    - Validator / Guard / Policy：校验、守门、规则判断；Converter：静态转换（`XxxConverter.convert(...)`，不注入）。这几类都不碰数据库、不持有状态，Guard 可以依赖缓存 / 锁（后缀见 [NAMING.md](NAMING.md)，转换器形态见 [CONVERSION.md](CONVERSION.md)）；
    - Client / Gateway：远程调用、外部依赖。
- **数据处理**：对象转换（Command → Entity、Entity → VO、字段改名、单位换算、枚举 ↔ 文案）交给 `XxxConverter`，业务方法里只出现一行 `convert`（见 [CONVERSION.md](CONVERSION.md)）。不跨对象的简单表达式（拼 key、算百分比）就地内联。入参是另一次调用的返回值时，先落具名局部变量再传，不写成调用套调用（见 [READABILITY.md](READABILITY.md)）。
- **步骤粒度**：一步对应一个有明确意图的独立小任务。既不把一个步骤拆成一行转发的空壳方法，也不在一步里堆多条互不相关的操作。
- **例外**：项目既有风格优先；极简单的单表 CRUD 或只读查询不必强行编排。分步本身不是价值，顺序、事务、分支、失败处理和清晰意图才是；没有这些值的「转发」依然是无意义转发，不是编排。读路径的形态见 [READ-PATH.md](READ-PATH.md)。

## 什么值得编排

| 用例里有 | 编排承载什么 | 写法 |
|---|---|---|
| 多步且有顺序 | 顺序本身是规则（先校验再扣款） | 编号注释 + 每步一条委托 |
| 跨能力的原子性 | 事务边界 | 入口方法上 `@Transactional` |
| 分支与失败处理 | 哪步失败后停、要不要补偿 | 分支留在入口，不下沉 |
| 需要事后复原 | 拒绝与降级留痕 | 每步的异常日志点；成功路径不打（见 [LOGGING.md](LOGGING.md)） |
| 以上都没有 | 没有可承载的信息 | 不编排，直接调用 |

前四行命中任意一条，编号分步才值得写；一行都不命中时，分步只是把调用拆散。

## 什么时候不该编排

| 情况 | 判断依据 | 写法 |
|---|---|---|
| 单表 CRUD，一步一调用 | 没有顺序、事务、分支、失败处理 | 直接调 mapper，不造步骤 |
| 领域对象已有行为 | 编排退化成 load → 领域方法 → save | 薄用例是对的，不算违规 |
| 步骤之间没有决策依赖 | 只是把调用罗列成编号 | 合并成一段，不编号 |
| 拆出来只是改个名字 | 一行转发 | 不拆 |

判据：删掉步骤注释，方法仍然可读且没有歧义，说明编排没承载信息，不该存在。

## 领域对象承载行为时

项目里如果有领域对象这一层（`Order.pay()`、`Order.cancel()` 这类方法），用例入口会自然变薄：取对象 → 调领域方法 → 落库。这不是“没编排”，是行为放在了对象里，编排只剩事务和取数。

两种写法只能选一种：行为放在领域对象里，入口就保持薄；行为放在步骤里，领域对象就只承载状态。两层各写一遍，规则会在两个地方各有一份，改一处漏一处。判断依据是项目有没有领域对象层，不是哪种写法更“规范”。

## 示例（仅示意形态，命名和结构以项目邻居为准）

```java
// OrderPayCommandService：一个写用例一个类，一个事务边界
@Transactional
public PayResult pay(OrderPayCommand cmd) {
    // 1.取订单：金额与状态以库里的为准，不存在抛业务异常 —— 委托 QueryService
    Order order = orderQueryService.requireById(cmd.orderId());
    // 2.校验订单状态与支付金额 —— 委托 Validator，只接收已取好的对象
    orderValidator.validatePayable(order, cmd.amount());
    // 3.幂等判重，防止重复支付 —— 委托 Guard
    paymentIdempotentGuard.check(order.id(), cmd.txId());
    // 4.转换渠道请求 —— Converter，静态调用
    ChannelPayRequest req = ChannelPayConverter.convert(order, cmd);
    // 5.远程调用支付渠道 —— 委托 Client
    ChannelPayResponse resp = payChannelClient.prePay(req);
    // 6.转换并落库支付流水 —— 先转换，再把局部变量交给 Mapper
    PaymentRecord record = PaymentConverter.convert(resp, order.id());
    paymentMapper.insert(record);
    return PayResult.ok(resp.paymentNo());
}
```

## 完成标准

- 入口方法能整段读完，不跳读、不需要展开其它类才能看懂顺序。
- 每一步都说得出一句意图，且落在角色明确的协作者上（CommandService / QueryService / Validator / Guard / Policy / Converter / Client），类名后缀符合 [NAMING.md](NAMING.md)；注释写的是意图与顺序，不是方法名直译。
- 事务、步骤顺序、分支和失败处理留在入口，不下沉，也不散落到各步。
- 没有一行转发的空壳方法，也没有一步塞进多条互不相关的操作；入参不是「调用套调用」。

## 常见偏差

| 念头 | 更稳妥的判断 |
|---|---|
| “每步都要拆成一个 private 方法” | 步骤委托给角色明确的协作者，入口方法内联注释分步；只有单步复杂到影响阅读才抽 helper |
| “一个方法把取数、规则、写库、组装都做了，省得拆” | 编排入口里取数 → 调用 → 组装是常态，不算；看两点：是不是塞了两个互不相关的业务动作，规则、取数、组装能不能各自被单独测（见 [TESTABILITY.md](TESTABILITY.md)） |
