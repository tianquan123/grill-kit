# 好测试与坏测试

示例按 Java 21 / JUnit 5 / Mockito / AssertJ 写；Spring Boot 3.x 与 4.x（JUnit 6）下注解包名仍是 `org.junit.jupiter.api`，`@Mock` / `given` 的用法不变，差异只在切片测试的 starter 和包名，不在本技能的单测路径上。`spring-boot-starter-test` 已包含 JUnit（Jupiter）、Mockito、AssertJ，不需要额外加测试库。

## 好测试

**面向行为**：通过 Service 的公开方法验证业务结果，不验证它内部调了谁。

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

    @Test
    @DisplayName("支付成功后订单状态为 PAID")
    void shouldMarkOrderPaid() {
        given(orderMapper.selectById(1L)).willReturn(OrderFixtures.pendingOrder());
        given(paymentClient.charge(1000L)).willReturn(PaymentResult.success("pay-1"));

        Order paid = service.pay(1L, 1000L);

        assertThat(paid.status()).isEqualTo("PAID");
    }
}
```

特征：

- 测的是调用方关心的行为
- 只用公开 API
- 内部重构后依然存活
- 描述 **WHAT**（是什么），而不是 HOW（怎么做）
- 每个测试一个逻辑断言

`@Mock` 的 `OrderMapper` 只负责提供输入数据；断言的是 Service 基于这些数据做出的业务决策。SQL 对不对不在这个测试里。

## 坏测试

**实现细节测试**：与内部结构耦合。

```java
// 坏：只证明 update 被调用，没证明写进去的是 PAID 订单
@Test
void payUpdatesOrder() {
    given(orderMapper.selectById(1L)).willReturn(OrderFixtures.pendingOrder());
    given(paymentClient.charge(1000L)).willReturn(PaymentResult.success("pay-1"));

    service.pay(1L, 1000L);

    then(orderMapper).should().update(any(Order.class));
}
```

危险信号：

- mock 被测类本身，或把它内部步骤抽出来单独 mock
- 测试私有方法
- 断言查询或内部步骤的调用次数 / 调用顺序
- 行为没变、只是重构，测试就挂
- 测试名描述的是 HOW 而不是 WHAT
- 绕过返回值，用反射或库表等外部手段验证

```java
// 坏：方法有返回值，却去抓 Mapper 入参来推断结果
ArgumentCaptor<Order> captor = ArgumentCaptor.forClass(Order.class);
then(orderMapper).should().update(captor.capture());
assertThat(captor.getValue().status()).isEqualTo("PAID");

// 好：直接断言返回值
Order paid = service.pay(1L, 1000L);
assertThat(paid.status()).isEqualTo("PAID");
```

方法没有返回值、落库内容就是契约时，`ArgumentCaptor` 可以接受；有返回值时先断言返回值。不要用 captor 绕过接口去验证内部实现。

**同义反复的测试**：期望值把实现重述了一遍，于是测试按构造就通过。

```java
// 坏：期望值用与实现相同的算法重算
long amount = 1000L;
int percent = 10;
long expected = amount - amount * percent / 100;
assertThat(new DiscountPolicy().apply(amount, percent)).isEqualTo(expected);

// 好：期望值是独立算出的字面量
assertThat(new DiscountPolicy().apply(1000L, 10)).isEqualTo(900L);
```

mock 的返回值是**输入**，不是期望值：不要让 `given(...)` 返回什么，就直接断言 Service 返回同一个东西；优先断言方法加工后的结果。

## 断言与命名

**项目已有测试风格优先。** 邻居用 JUnit `assertEquals`、AssertJ、别的 Mockito 写法，就跟邻居；不要为了换断言库去重写既有测试。没有邻居时，按下面的默认。

- 测试类放 `src/test/java`，包名与被测类一致；类名 `<被测类>Test`。
- 测试方法用行为命名：`shouldMarkOrderPaid`、`shouldRejectAlreadyPaidOrder`；`@DisplayName` 写业务规则，不写实现步骤。
- 类和测试方法用包级可见即可，JUnit 5 不要求 `public`。
- 默认用 AssertJ，不用 JUnit 的 `assertEquals`：失败信息更清楚，集合断言更直接。
- 一个测试一个逻辑断言。同一行为的多个字段可以合成一个断言：`assertThat(paid).extracting(Order::status, Order::amount).containsExactly("PAID", 1000L);`
- 集合用 `containsExactly` / `containsExactlyInAnyOrder`，不要用 `assertEquals` 比 `List`。
- 金额用 `BigDecimal` 时用 `isEqualByComparingTo`，不要用 `isEqualTo`（对 scale 敏感）。
- 不要断言日志文本；日志是运维信息，不是业务契约。

## 异常与边界

```java
@Test
@DisplayName("订单不存在时抛出 OrderNotFoundException")
void shouldRejectMissingOrder() {
    given(orderMapper.selectById(99L)).willReturn(null);

    assertThatThrownBy(() -> service.pay(99L, 1000L))
        .isInstanceOf(OrderNotFoundException.class)
        .hasMessageContaining("99");
}
```

异常测试要断言具体异常类型和业务消息，不要只写 `assertThrows(Exception.class, ...)`。

纯规则用参数化测试，零 mock：

```java
@ParameterizedTest
@CsvSource({"1000, 10, 900", "1000, 0, 1000", "0, 10, 0"})
@DisplayName("折扣按百分比计算")
void shouldApplyDiscount(long amount, int percent, long expected) {
    assertThat(new DiscountPolicy().apply(amount, percent)).isEqualTo(expected);
}
```

## 测试数据

- 3 个以上字段的对象用工厂方法或 Builder，不在每个测试里重复长构造器：

```java
final class OrderFixtures {

    private OrderFixtures() {
    }

    static Order pendingOrder() {
        return new Order(1L, 10L, "PENDING", 1000L, "SKU-1");
    }
}
```

- 每个测试自建数据，不共享可变静态集合；测试之间不要靠执行顺序。
- 时间用 `Clock.fixed(...)` 注入，不用 `Thread.sleep`，也不要 `LocalDate.now()`。
- 一个方法要 5 个以上测试才覆盖得住，先回 `spring-boot-conventions` 看是不是职责太多；拆设计比堆测试便宜。

## 写作顺序

一个方法的测试按这个顺序写，先主流程，再分支，最后异常：

1. 主流程：最常见、最该成功的路径。
2. 其他合法分支：不同状态、不同参数、边界值。
3. 异常与失败：非法输入、依赖失败、状态冲突。
