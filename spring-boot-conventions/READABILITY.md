# 可读性：注释与语句形状

代码首先是写给下一个改它的人看的。判断标准只有一条：**读者不展开被调方，能不能看懂这段在干什么、为什么这么做。** 本文件管两件事：哪里必须留注释、一个语句里能塞多少东西。注释语言、Javadoc 格式、命名风格跟着项目邻居走（见 [RESPONSIBILITY.md](RESPONSIBILITY.md) 的「先读项目：四个问题」）。

编排入口的编号注释见 [ORCHESTRATION.md](ORCHESTRATION.md)；本文件补的是「编排之外，哪些地方同样要写」以及怎么写。

## 注释：四个必须留的位置

默认按硬规则执行；项目已有相反的成文约定时按项目走，并在说明里点名依据。

| 位置 | 写什么 | 反例 |
|---|---|---|
| 入口编排的每一步 | 这一步做什么、为什么排在这个位置、失败会怎样 | 把方法名翻译成中文 |
| 连续多个数据操作 | 每次取数 / 写库 / 外呼：按什么键取、结果意味着什么 | 「调用 xxxMapper」 |
| 不显然的决策与分支 | 为什么走这条、阈值与边界值从哪来 | 复述 `if` 条件 |
| 看起来能删但不能删的写法 | 并发、幂等、框架行为、兼容遗留的约束 | 「暂时这样」「先这么写」 |

只靠方法名不够：读者要展开被调方，才知道为什么这么排、失败会怎样。密度按动作算——一个动作一句，不逐行注释。

### 连续多个数据操作

一个方法里连着调三个或更多协作者（Mapper / 其它 Service / Client）时，每次调用前一句注释，说明**这次数据操作的业务含义**：

```java
// 反例：读者要自己从方法名和表名还原业务含义
Order order = orderMapper.selectById(cmd.orderId());
PaymentRecord record = paymentMapper.selectLatest(order.id());
boolean duplicated = record != null && record.txId().equals(cmd.txId());

// 正例：每次取数说明是什么、为什么取
// 取订单：金额与状态以库里的为准，不接受请求体里的
Order order = orderMapper.selectById(cmd.orderId());
// 取最近一次支付流水：渠道回调可能重放，靠它判重
PaymentRecord record = paymentMapper.selectLatest(order.id());
// 同一渠道流水号已落库，本次是重放，直接判重
boolean duplicated = record != null && record.txId().equals(cmd.txId());
```

判据：把注释换成方法名的直译，如果它和代码逐字对应，说明注释没提供信息；如果它回答了「为什么取这个、意味着什么」，就是该留的。

### 看起来能删但不能删

这类注释解释的是**约束**，不是行为：为什么先判空再更新、为什么要多查一次、为什么不用现成的工具方法。缺了它，下一个人会「顺手简化」掉并发保护或幂等判断。写清「不这么写会怎样」，一句话。

### 不写

- 死代码、被注释掉的旧实现：删掉，git 里有。
- 变更记录（作者、日期、工单号）：项目没有此约定就不写。
- 复述签名与类型：`// 查询订单列表` 对着 `listOrders()` 没有信息。
- 与日志重复的内容：注释解释**代码意图**，日志记录**运行事实**（见 [LOGGING.md](LOGGING.md)）。
- 情绪化、追责式注释。

### 跟着代码改

改了行为就改注释；过期注释比没有注释更糟，因为它会被当作事实。评审时把「注释与代码不一致」当缺陷，不当作小瑕疵。写完这个方法时是唯一还知道「为什么」的时刻——补注释不像补测试，事后没有新信息可依。

## 语句形状：一行一件事

默认按硬规则执行；项目有格式化工具或成文风格时，换行与行宽以工具为准（见下文「与工具的关系」）。

判据：**一个语句里出现两个或更多动作，或两个或更多没名字的中间结果，就拆开。** 动作包括调用、条件加工、构造、判空兜底。

| 情况 | 反例 | 改法 |
|---|---|---|
| 入参是另一次调用的返回值 | `client.prePay(ChannelPayConverter.convert(mapper.selectById(id), cmd))` | 先取数、再转换、再调用，每步一个具名局部变量 |
| 一行里两次调用 | `if (mapper.updateStatus(id, PAID) > 0) publisher.publish(e)` | 更新、判断、发布各占一句 |
| 入参是三元或长链 | `send(user.getProfile().getPhone(), flag ? A : B)` | 取值、判定各自一句 |

理由不是审美：断点、断言行号、日志和异常栈都指向具名语句。中间结果没有名字，读者只能从里往外倒着读，评审也只能对着整行猜。行数不是目标——`ponytail` 压的是实现规模与依赖，不压可读性；拆出来的那两三行换的是断点和断言能落在具体一行上。

### 什么时候可以一行

- 单次调用直接返回或直接赋值（`return orderMapper.selectById(id);`）。
- 简单 getter、构造、对象装配。
- 常量、字面量、日志、断言。
- 一次成型的数据结构（折行交给项目 formatter）。

### 参数与链式调用

- **参数不超过 3 个**：业务方法参数超过 3 个时，把相关参数合并成参数对象（`Command` / `Query` / `XxxParams`，普通类，不用 `record`，见 [NAMING.md](NAMING.md)）；构造器和项目既有风格除外。
- 合并后参数仍多、超过项目行宽时：每个参数一行；有 formatter 就交给 formatter。日志语句是例外，一条日志必须是一行（见 [LOGGING.md](LOGGING.md)）。
- Builder / Stream：项目里怎么写就怎么写；一次流式处理能读完就别拆，中间夹了业务判断就抽成一个具名步骤。

### 与工具的关系

项目有 spotless / checkstyle / prettier / IDE 格式化时，**换行、缩进、行宽以工具输出为准**，本文件只管「一句话里塞了几件事」。不要为了行宽和 formatter 打架；工具能管的一律跳过。

### 例外

极小的私有 helper、测试里的 `given` 装配可以紧凑。判断依据仍是那一条：读的人要不要倒着读。

## 示例（仅示意形态，命名与结构以项目邻居为准）

```java
// 反例：一行里取数、转换、外呼；异常栈指向整行，读的人要从里往外拆
ChannelPayResponse resp = payChannelClient.prePay(ChannelPayConverter.convert(orderMapper.selectById(cmd.orderId()), cmd));

// 正例：每步一个具名结果，注释写业务含义
// 取订单：支付金额与状态以库里的为准
Order order = orderMapper.selectById(cmd.orderId());
// 转换渠道请求：渠道字段名与库字段不同，映射只在这里出现一次
ChannelPayRequest req = ChannelPayConverter.convert(order, cmd);
// 远程预支付：失败由 Client 翻译成业务异常，入口不吞
ChannelPayResponse resp = payChannelClient.prePay(req);
```

## 完成标准

- 入口方法每一步有一句注释，写的是意图与顺序，不是方法名直译。
- 连续调三个或更多协作者的方法，每次数据操作都有注释说明取的是什么、意味着什么。
- 看起来能删的写法（判空、重查、锁、幂等判断）旁边有一句话说明不这么写会怎样。
- diff 里没有「调用套调用」的入参、没有一行两次调用、没有把三元或长链塞进参数。
- 业务方法参数不超过 3 个，超过的已合并成参数对象；没有新增 `record` 类（见 [NAMING.md](NAMING.md)）。
- 注释与代码一致：本次改了行为的地方，注释同步改了。

