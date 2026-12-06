# 对象转换：收进 Converter

对象转换是把数据换个形状：Command → Entity、Entity → VO、字段改名、单位换算、枚举 ↔ 文案。它是搬运，不是业务规则；留在业务方法里，方法会被一屏 `set` 撑满，顺序和规则反而看不见。默认把转换收进 `XxxConverter`，业务方法里只留一行 `convert`。

转换器固定叫 `XxxConverter`：不叫 Assembler，也不建同职责的第二套。新代码手写 static 方法；`BeanUtils` 之类只能做辅助，命名不跟。

## 什么该进 Converter

- Command / DTO → Entity / Domain；Entity / Domain → VO / DTO / Response。
- 跨边界需要的字段改名、单位（分 ↔ 元）、时间格式、枚举 ↔ 文案。
- 列表转换：`convert(List<Order>)` 放在对应源对象的 Converter 里。
- 同一份数据在多个入口重复拼装的映射。

不进的：不跨对象的简单表达式（拼 key、传字面量）就地内联；依赖当前状态、查库、外呼的「组装」不算转换，属于查询用例或规则（见 [READ-PATH.md](READ-PATH.md)、[TESTABILITY.md](TESTABILITY.md)）。

## 形态

- **一个源对象一个转换器**：`OrderConverter`、`PaymentConverter`；按被转换的对象命名，不建 `CommonConverter`、`BeanUtils` 这类万能入口。
- **只有 Converter**：转换器一律叫 `XxxConverter`，不再另设 Assembler 层；多源取数的组装不是转换，归查询用例（[READ-PATH.md](READ-PATH.md)）。
- **接口 + 全部 static 方法**：接口只承载无状态转换，不写字段；方法名统一 `convert`，靠入参类型区分重载。它是转换方法的**静态名字空间**，不是可替换的接缝，不受 [DEFAULTS.md](DEFAULTS.md) 第 11 条「没有两个实现不要抽接口」约束。
- **调用点写 `OrderConverter.convert(order)`**：类名直接点方法，没有 `new`、没有注入、没有 bean。
- **不注入、不查库、不取时间**：转换器没有实例，也就拿不到任何依赖；需要外部数据（字典、当前时间、配置）就从参数传进来。`convert` 里出现 Mapper 调用，说明它其实是查询用例。
- **组合靠静态调用，不靠继承**：Java 的静态方法不被继承，`OrderDetailConverter` 不能 `extends OrderConverter` 来复用转换。复用就是在方法体里直接调 `OrderConverter.convert(order)`；要拆的是映射本身，不是类型层次。
- **一个入参多个目标就拆转换器**：`OrderVoConverter`、`OrderSummaryConverter`，而不是在同一个接口里发明 `toVo` / `toSummary`。泛型擦除会让 `convert(List<A>)` 与 `convert(List<B>)` 撞名，列表转换跟着源对象走。
- **逐字段 set 是本职**：转换方法写多长都不算臃肿；只有映射内部出现取数或业务判断，才需要拆出去。

## 怎么调用

- **直接写类名**：`OrderConverter.convert(order)`，不声明注入字段、不 `new` 实现类、不注册 bean。静态方法不参与构造器注入，也不需要出现 `@Component`。
- **项目已有实例式转换器时按项目**：MapStruct / `@Mapper` 生成的转换器是 bean，只能注入后调用；已存量在用 `@Component` + 实例方法的项目同理。新代码仍按上面的静态形态写，不要在一个仓库里同时新增两套。
- **测试里不要 `mockStatic` 转换器**：转换是纯函数，用真实方法断言输出即可；需要 `mockStatic` 说明被转换的东西依赖了外部状态，先拆参数。

## 放哪

跟着被转换对象所在的模块走（如 `order/converter/OrderConverter.java`），不新建全局 `convert` 包；项目已有目录结构优先（见 [RESPONSIBILITY.md](RESPONSIBILITY.md) 的「先读项目：四个问题」）。

## 示例（仅示意形态，命名与结构以项目邻居为准）

```java
public interface OrderConverter {

    static OrderVO convert(Order order) {
        OrderVO vo = new OrderVO();
        vo.setId(order.getId());
        vo.setStatusText(OrderStatus.textOf(order.getStatus()));
        vo.setAmountYuan(order.getAmount() / 100L);
        return vo;
    }

    static List<OrderVO> convert(List<Order> orders) {
        return orders.stream().map(OrderConverter::convert).toList();
    }
}
```

```java
// Service 只留一行转换，不出现 set，也不持有转换器字段
public OrderVO detail(Long id) {
    Order order = orderMapper.selectById(id);
    return OrderConverter.convert(order);
}
```

## 不做

- 业务方法里一屏 `set`，或 set 一半、剩下几个字段在别的步骤补——转换被拆成两处。
- `BeanUtils.copyProperties` 一把梭：同名同类型的纯拷贝可以，遇到改名、单位、枚举会静默错，跨边界转换必须显式写。
- Converter 里查库、调 Service、取 `LocalDateTime.now()`。
- 建 `XxxConverterImpl` 只为转发 static 方法（生成器或项目惯例要求时除外）。
- 把转换器写成 bean 再注入：它没有实例状态，注入只会给构造器加一个没必要的依赖。

## 完成标准

- 业务方法里没有成段的字段映射或 `set`，转换以一行 `convert` 出现。
- 每个转换器是接口 + static 方法，方法名 `convert`，按源对象命名。
- 调用点是 `XxxConverter.convert(...)`：没有转换器字段、没有注入、没有 bean。
- Converter 无字段、无注入、无查库、无 `now()`；需要的数据从参数进来。
- 同一入参多个目标时拆了转换器，而不是加 `toXxx` 方法。
- Converter 能零 mock 单测。

## 常见偏差

| 念头 | 更稳妥的判断 |
|---|---|
| 「就几个字段，直接在 Service 里 set 更快」 | 字段会随接口一起长；业务方法被 set 占满后，规则和顺序就看不见了 |
| 「建个 `XxxConverterImpl` 更规范」 | static 方法已经承载逻辑，没有实现类可建；只有生成器或项目惯例需要 Impl 时才建 |
| 「注入转换器更符合 Spring 习惯」 | 转换器没有实例状态，注入只增加一个构造器依赖；直接 `XxxConverter.convert(...)` |
| 「转换里顺手查一下用户名 / 当前时间」 | 那是一次取数；放进取数步骤，转换只接收已取好的数据 |
| 「方法名都叫 convert，同一入参两种返回怎么办」 | 拆两个 Converter，按目标命名；不要发明 `toXxx` |
| 「所有转换塞进一个 CommonConverter，省得找」 | 转换器按源对象拆；万能转换器会重新长成杂物间，列表重载还会撞名 |
| 「项目里已经有 Assembler，顺便再加个 Converter」 | 新代码固定用 Converter，不再新增 Assembler；存量按项目自己的重构节奏处理，不在这条新增代码的范围里 |
| 「Converter 里注入一个 Service 查字典」 | Converter 保持无状态；字典由调用方取好传进来，或者它就不是转换 |
