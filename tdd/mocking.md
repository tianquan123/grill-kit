# 什么时候该 mock（以及 Mockito 怎么用）

## 只 mock 被测单元之外的东西

默认边界：

- Mapper / Repository（数据访问）
- 外部 Client / Gateway（支付、短信、邮件、第三方 API）
- 消息发布器、缓存
- 时间 / 随机性（`Clock`、`RandomGenerator`）
- 文件系统（少；优先 `@TempDir`）

**本技能的单测不连数据库。** Mapper / Repository 的 mock 只负责提供输入数据，断言的是 Service 基于这些数据做出的业务决策；SQL 是否正确不在这个测试里。数据库语义（SQL、事务、约束）属于另一个测试层，需要时单独定档。

不要 mock：

- 被测 Service 本身
- record / 值对象 / DTO
- 纯 policy / 纯函数
- `List`、`Optional`、`BigDecimal` 这类 JDK 类型

判据不是“它是不是你自己的类”，而是“**它是不是这次要验证的逻辑的一部分**”：属于被测逻辑的，用真实对象；在被测逻辑之外、又碰了 I/O 或外部世界的，才 mock。

## Mockito 基本形态

```java
@ExtendWith(MockitoExtension.class)
class OrderPayServiceTest {

    @Mock
    OrderMapper orderMapper;

    @Mock
    PaymentClient paymentClient;

    OrderPayService service;

    @BeforeEach
    void setUp() {
        service = new OrderPayService(orderMapper, paymentClient);
    }
}
```

- 默认用 `@ExtendWith(MockitoExtension.class)` 启用 Mockito；不需要 Spring 上下文。项目已有 Mockito 用法优先：邻居用 static `mock()` / `when()` 就跟邻居，新测试按这个默认。
- 优先显式 `new` 调构造器：依赖关系一眼可见，构造器一变测试就编译失败。字段多时可以用 `@InjectMocks` 作简写，但它会在构造器不匹配时悄悄留下 null，不如显式 `new` 稳。
- 打桩用 BDD 风格 `given(...).willReturn(...)` / `willThrow(...)`；团队用 `when(...).thenReturn(...)` 也可以，跟着项目走。
- `@Mock` 是纯单测用的；`@MockitoBean` 是给已经加载 Spring 上下文的切片测试用的（例如 `@WebMvcTest`）。本技能默认路径只有 `@Mock`。
- `MockitoExtension` 默认严格 stub：写了没被用到的 stub 会报 `UnnecessaryStubbingException`。即使不用扩展，也不要 stub 当前路径用不到的方法；删掉多余的 stub，不要用 `lenient()` 静音。
- 受限环境里如果 Mockito 报 `Could not initialize inline Byte Buddy mock maker` / self-attach 失败，在 `src/test/resources/mockito-extensions/org.mockito.plugins.MockMaker` 里写 `mock-maker-subclass`，或给测试 JVM 加 `-javaagent`；这是 JVM 附加权限问题，不是测试逻辑问题。

### 参数匹配

```java
given(orderMapper.selectById(1L)).willReturn(order);
given(paymentClient.charge(anyLong())).willThrow(new PaymentException("余额不足"));
given(orderMapper.selectById(argThat(id -> id > 0))).willReturn(order);
```

优先用精确值；需要灵活匹配时用 `anyLong()`、`eq(...)`、`argThat(...)`。同一个调用里不要混用原始值和 matcher——要么全用 matcher，要么全用值。

## verify 的边界

先断言返回值：调用方看得到的结果，才是业务行为。只有当副作用无法从返回值观察时，才用 `verify`：

```java
// 可以：失败时不能写库，这是契约的一部分
then(orderMapper).should(never()).update(any());

// 可以：写接口没有返回值，落库就是它的结果
then(orderMapper).should().update(any(Order.class));
```

不要：

- `verify` 查询调用（`selectById` 被调了几次不是业务结果）
- 断言查询或内部步骤的调用次数 / 调用顺序（除非顺序本身是业务契约）
- 用 `verifyNoMoreInteractions` 把实现钉死
- 用 `InOrder` 验证内部步骤

`verify` 是观察副作用的手段，不是证明逻辑正确的手段；逻辑正确性优先由返回值断言承担。

## 为可 mock 而设计

**1. 依赖从构造器进来，不要在内部创建**

```java
// 容易 mock：依赖从构造器进来
public OrderPayService(OrderMapper orderMapper, PaymentClient paymentClient) {
    this.orderMapper = orderMapper;
    this.paymentClient = paymentClient;
}

// 难以 mock：内部创建 + 读环境变量
public OrderPayService() {
    this.paymentClient = new StripePaymentClient(System.getenv("STRIPE_KEY"));
}
```

**2. 用 SDK 风格的专用 Client，而不是通用 fetcher**

```java
// 好：每个方法形状确定，mock 时不用写条件分支
public interface PaymentClient {
    PaymentResult charge(long amount);
    RefundResult refund(String paymentId);
}

// 坏：一个通用方法，mock 时要在 answer 里按 operation 分支
public interface RemoteClient {
    Map<String, Object> call(String operation, Map<String, Object> params);
}
```

SDK 风格意味着：

- 每个 mock 只返回一种确定的形状
- 测试准备阶段里没有条件逻辑
- 更容易看出一个测试覆盖了哪些端点
- 每个端点各自类型安全

**3. 时间与静态调用**

```java
// 好：Clock 从构造器进来，测试用 Clock.fixed(...)
var clock = Clock.fixed(Instant.parse("2026-01-01T00:00:00Z"), ZoneOffset.UTC);
var service = new OrderService(orderMapper, clock);

// 坏：业务代码里 LocalDate.now()，测试只能 mockStatic
LocalDate today = LocalDate.now();
```

事件用注入的 `ApplicationEventPublisher`，不要 `SpringUtils.publishEvent(...)`；格式化 / 计算走注入的无状态组件，不要 `XxxUtils.xxx()`。`mockStatic` 是设计信号，不是测试技巧。

**4. 第三方 SDK 用适配器包一层**

不要让业务单测去 mock 第三方 SDK 的内部调用链。写一个自己的端口（`PaymentClient`），生产适配器调 Stripe，测试 mock 端口。

## mock 数量是设计信号

- 纯规则（状态判定、阈值、封顶、百分比）：0 个 mock，直接 `new`，参数化覆盖边界。
- 用例编排（校验 → 取数 → 写 → 组装）：≤ 5 个 mock；超过说明这个方法承担了多个用例，按 `spring-boot-conventions` 的 `TESTABILITY.md` 拆。
- 需要 `@SpringBootTest`、真实数据库或 `mockStatic` 才能测：不是“测试难写”，是规则、取数、写库揉在了一起；先拆设计，再写测试。
- mock 数不是越多越安全；mock 越多，测试越像在验证接线，而不是验证业务逻辑。
