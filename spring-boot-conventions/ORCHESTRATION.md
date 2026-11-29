# 写路径：用例编排

写一个业务用例时，把 Service 的入口方法写成一段**任务编排定义**：先说第一步做什么、第二步做什么，每步一句注释，重活交给别人，入口方法本身保持短、可整段读完。

## 形态

- **入口方法体 = 编号注释 + 每步一条委托调用**；方法内保留事务、步骤顺序、分支和返回组装。方法本身不写大段业务逻辑。
- **每步一句注释**：写出这一步做什么，必要时写为什么放在这一步。
- **三类委托目标**：
    - 其它业务 Service：承载业务规则、状态流转、跨能力协作的步骤；
    - 无状态助手 / 装配 / 校验类：纯数据转换、格式整理、规则判断；不碰数据库、不持有状态；
    - Client / Gateway：远程调用、缓存、消息等外部依赖。
- **数据处理**：一行装得下的转换（如把领域对象装配成渠道请求、字段映射）就地内联在对应步骤下；逻辑复杂或跨处复用的转换，抽到装配器或无状态工具类。
- **步骤粒度**：一步对应一个有明确意图的独立小任务。既不把一个步骤拆成一行转发的空壳方法，也不在一步里堆多条互不相关的操作。
- **例外**：项目既有风格优先；极简单的单表 CRUD 或只读查询不必强行编排。分步本身不是价值，顺序、事务、分支、失败处理和清晰意图才是；没有这些值的「转发」依然是无意义转发，不是编排。读路径的形态见 [READ-PATH.md](READ-PATH.md)。

## 示例（仅示意形态，命名和结构以项目邻居为准）

```java
@Transactional
public PayResult pay(OrderPayCommand cmd) {
    // 1.校验订单状态与支付金额 —— 委托校验 Service
    Order order = orderValidator.validatePayable(cmd.orderId(), cmd.amount());
    // 2.幂等判重，防止重复支付 —— 委托无状态助手
    idempotentGuard.check(order.id(), cmd.txId());
    // 3.装配渠道请求 —— 本地数据转换
    ChannelPayRequest req = ChannelPayAssembler.from(order, cmd);
    // 4.远程调用支付渠道 —— 委托 Client
    ChannelPayResponse resp = payChannelClient.prePay(req);
    // 5.落库并返回 —— 委托 Repository
    paymentMapper.insert(resp.toPayment(order.id()));
    return PayResult.ok(resp.paymentNo());
}
```

## 完成标准

- 入口方法能整段读完，不跳读、不需要展开其它类才能看懂顺序。
- 每一步都说得出一句意图，且落在明确的 Service / 工具类 / Client 上。
- 事务、步骤顺序、分支和失败处理留在入口，不下沉，也不散落到各步。
- 没有一行转发的空壳方法，也没有一步塞进多条互不相关的操作。

## 常见偏差

见 [PITFALLS.md](PITFALLS.md) 的「Service 与路径形态」一节。
