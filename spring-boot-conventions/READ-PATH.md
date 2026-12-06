# 读路径：查询形态

读路径是后端日常的大头，但它和编排风格是两回事：查询大多线性——取数、按需转换、返回，不需要「第 1 步、第 2 步」式的分步编排。只读查询不必强行编排，但归属依然要清楚。

## 形态

- **Controller 只做协议**：接收参数、调用查询用例、转换响应；不注入 Mapper 拼查询，不把持久化对象直接交给表现层。
- **查询用例 = 取数 + 组装**：取数下沉到 Mapper / Repository（或专门的读模型）；字段裁剪与转 VO 由 Service 调 `XxxConverter` 完成，Controller 不负责拼装。转换器的形态见 [CONVERSION.md](CONVERSION.md)。
- **Entity 不直接成为返回契约**：默认返回 VO / DTO，把持久化结构挡在表现层之外（见 [DEFAULTS.md](DEFAULTS.md) 第 8 条）；分页返回 `Page` / `List<VO>`，不把 `Page<Entity>` 直接暴露。项目直接把 Entity 当契约时，按项目惯例。
- **取数一次到位**：要展示的字段、关联数据在查询时就取齐，不在循环里逐条查（见 [DEFAULTS.md](DEFAULTS.md) 第 7 条），也不在表现层 / 序列化时才触发懒加载。
- **纯读通常不加事务**：需要跨多次查询保证一致视角，或项目惯例是 `@Transactional(readOnly = true)` 时，按项目实践加。
- **极简单的单查单回不必为每个 GET 造一个 Service**，先看邻居怎么做；只有明显越界（Controller 查库、Entity 裸奔）才需要收拢到 QueryService。

## 什么时候需要 QueryService

| 条件 | 判断 |
|---|---|
| Controller 要查库、拼 SQL、拼 VO | 需要：取数与组装收拢到一处 |
| 要屏蔽 DO、组装 VO、跨两个数据源拼装 | 需要 |
| 查询有业务分支（按状态拼不同结构、按权限裁字段） | 需要：分支属于业务，不属于协议 |
| 单表单条件，按 id 查一条原样返回 | 不需要：Controller 调 mapper 或薄 Service 都行，按邻居 |
| 只是把 mapper 结果原样转发 | 不需要：转发不产生价值 |

判据是「谁需要知道持久化结构」：Controller 知道得越少，这个查询越值一个 Service。

## 查不到时返回什么

- 列表：返回空集合，不返回 null。
- 单条：返回明确的失败语义（业务异常 → 404 / 错误码），不返回 null，也不用 null 同时表达“不存在”“无权限”“已删除”。
- 分页：返回空页而不是 null，`total=0` 与“没查到”是两件事。

同一个返回值对应三种原因时，调用方和测试都没法区分。这是 [TESTABILITY.md](TESTABILITY.md) 红线 9 在读路径上的落法。

## 场景示例

订单详情页要展示状态文案、金额（分转元）、商品名，三个值来自三个地方：订单表、商品表、状态枚举。

组装放在 Controller，就会在列表页、详情页、导出接口各写一遍；放在 QueryService 里，取数一次、转换一次，三个入口共用。组装里如果还要再查一次商品表，那说明它其实是一个查询用例，不是转换器：把第二次取数挪进取数语句，而不是让转换器持有 Mapper。

## 示例（仅示意形态，命名和结构以项目邻居为准）

```java
@Service
public class OrderQueryService {
    public OrderDetailView detail(Long orderId) {
        // 一次取数：明细与行项查齐（不在循环里逐条查）
        OrderDetailData data = orderMapper.selectDetail(orderId);
        // 组装 VO：转换交给 Converter 的静态方法，查询方法只做取数与调用
        return OrderDetailConverter.convert(data);
    }
}
```

## 完成标准

- Controller 里没有 SQL、没有 Mapper 注入、也没有实体拼装。
- 返回值是 VO / DTO 或项目约定的响应类型，不是裸 Entity。
- 循环里没有逐条查询；要展示的字段在查询时就取齐。
- 这个查询走独立的 QueryService，还是按邻居直接透传，说得出理由。

## 常见偏差

| 念头 | 更稳妥的判断 |
|---|---|
| “查询 Service 没用，Controller 直接查 Mapper 就好” | 查库与暴露 Entity 进 Controller 是越界；需要组装 VO、屏蔽持久化结构、跨源拼装时，薄 QueryService 正当；纯透传按邻居定 |
| “读接口里顺手建行、推进进度，省一次请求” | 读接口写库会把查询用例变成写用例；拆成显式推进步骤，由编排层决定何时调用（见 [TESTABILITY.md](TESTABILITY.md) 红线 5） |
