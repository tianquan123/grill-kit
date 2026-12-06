# 类名：业务对象 + 角色后缀

编排方法可读性的一半在类名：`orderValidator.validatePayable(...)` 说清了这一步校验什么、由谁校验；`orderCheckService.check(...)` 只说了「检查」。默认按「业务对象 + 角色后缀」命名，后缀只从下表选；存量命名按项目，新代码不新增同义词。

## 后缀表

| 角色 | 后缀 | 默认方法名 | 职责 |
|---|---|---|---|
| 写用例编排 | `CommandService` | 业务动词（`pay` / `cancel` / `refund`） | 顺序、事务、分支、失败处理；按用例建类 |
| 读用例 | `QueryService` | `detail` / `list` / `requireById` | 取数 + Converter；取数 + 明确异常也归这里 |
| 前置校验 | `Validator` | `validateXxx` | 数据 / 状态是否合法；不合法抛业务异常；只接收已取好的对象 |
| 前置防护 | `Guard` | `check` / `checkXxx` | 幂等、权限、并发、限额；不允许执行时抛异常或返回明确结果；按被防护对象建类 |
| 纯规则 | `Policy` | `decide` / `calculate` / `resolve` | 无 IO、零 mock；`now` 与配置从参数进来 |
| 转换 | `Converter` | `convert` | 无状态、不查库；按源对象建类（见 [CONVERSION.md](CONVERSION.md)） |
| 外部调用 | `Client` | 业务动词（`prePay`） | 单实现的外部系统；协议与错误转换 |
| 协议接缝 | `Gateway` | 业务动词 | 两个以上实现或需要替换时才用（见 `codebase-design` 的接缝纪律） |
| 持久化 | `Mapper` / `Repository` | `select*` / `insert` / `update` | 单表 / 聚合；不写业务判断 |
| 事件消息 | `Publisher` / `Notifier` | `publish` / `notify` | 用注入的发布器，不调静态工具 |
| 缓存 / 锁 | `Cache` / `Lock` | `get` / `put`、`tryLock` | 不承载业务规则，通常被 Guard 包一层 |
| 横切入口 | `Listener` / `Scheduler` / `Aspect` | 框架方法 | 框架入口，不写编排 |

## 前置检查：Validator 与 Guard

- **Validator 校验数据与状态**：订单能不能付、金额是否匹配、状态是否合法。输入是已取好的对象，不查库、不取 `now()`；不合法抛业务异常。方法名带条件：`validatePayable(order, amount)`。
- **Guard 守执行门槛**：幂等、重复提交、权限、并发、限额。可以依赖缓存、锁等基础设施，但只回答「准不准做」，不校验业务数据、不做转换。方法名 `check(orderId, txId)`。
- **取数 + 断言存在归 QueryService**：`requireById` / `requireCoinMachine` 这类「取不到就抛」的方法属于读用例，归 `QueryService`。不要写成 `Validator`（会查库），也不要写成 `Guard`（会做业务校验）。
- **不用 Checker / Verifier / Gate / Precondition**：它们与 Validator / Guard 同义，多一个名字就多一种写法。需要返回 boolean 让编排分叉的判断，放 `Policy`（纯判断）或 `QueryService`（查库判断）。
- **一个 Validator 一个业务对象**：用例专属的校验先加方法；一个用例的校验超过三四个方法、或依赖不同协作者时，才拆 `OrderPayValidator`。Guard 按被防护对象拆（`PaymentIdempotentGuard`、`RefundAmountGuard`），不建 `CommonGuard`。

## 写读入口：CommandService / QueryService

- **写用例按用例建 `XxxCommandService`**：`OrderPayCommandService`、`OrderCancelCommandService`；不要把 pay / cancel / ship 都塞进一个 `OrderCommandService`。一个 CommandService 对应一个事务边界。
- **读用例按聚合 / 读模型建 `XxxQueryService`**：`OrderQueryService`，方法表达查询（`detail` / `list`）。单表单条件、按 id 查一条的极简查询不必造 QueryService（见 [READ-PATH.md](READ-PATH.md)）。
- **新代码不再新建裸 `XxxService` 承载用例编排**：写用 CommandService，读用 QueryService。存量 `XxxService` 按项目，不强制改名或拆分。
- **存量类里新增方法不触发拆分**：已有 `OrderService` 同时有读和写方法时，新方法跟着这个类走；只有新建类才按写读分（简单查询例外见 [READ-PATH.md](READ-PATH.md)）。
- **一个类只做写或只做读（新代码）**：写用例需要取数时调 QueryService / Mapper，不把查询逻辑抄进来。

## 禁用名单

- 新代码不新建 `XxxManager` / `XxxHelper` / `XxxUtils` 承担编排、业务规则或数据操作。它们不携带角色信息，最后都会变成杂物间。
- `Utils` 只放纯静态函数：无状态、无 IO、不抛业务异常（[TESTABILITY.md](TESTABILITY.md) 红线 2）；`XxxUtils.xxx()` 只允许出现在转换器或纯函数里。
- `Handler` 只用于框架入口（HTTP / 事件 / 消息监听）；`Processor` / `Support` 这类同义后缀按 Helper 处理，不新增。
- 存量 `Manager` / `Helper` / `Utils` 按项目，不为了改名单独重构；新方法能放进已有可归位的类就放，不再新开第二套。
- 不建 `CommonXxx` / `BaseXxx` 万能类。

## 命名粒度

- 按被操作对象命名，不按动作命名：`OrderValidator`、`OrderConverter`、`OrderQueryService`，不是 `PayCheck`、`HandleUtil`。
- 用例专属时把用例放进类名：`OrderPayCommandService`；`OrderPayValidator` 只在从对象级 Validator 拆出来时用。
- 同一对象有多个角色时，用角色后缀区分：`OrderValidator` 校验、`OrderConverter` 转换、`OrderQueryService` 取数；不合并成一个 `OrderService`。

## 示例（仅示意形态，命名与结构以项目邻居为准）

```java
public class OrderPayCommandService {

    private final OrderQueryService orderQueryService;
    private final OrderValidator orderValidator;
    private final PaymentIdempotentGuard paymentIdempotentGuard;
    private final ChannelPayConverter channelPayConverter;
    private final PaymentConverter paymentConverter;
    private final PayChannelClient payChannelClient;
    private final PaymentMapper paymentMapper;

    @Transactional
    public PayResult pay(OrderPayCommand cmd) {
        // 1.取订单：金额与状态以库里的为准，不存在抛业务异常 —— QueryService
        Order order = orderQueryService.requireById(cmd.orderId());
        // 2.校验可支付：状态与金额必须匹配 —— Validator
        orderValidator.validatePayable(order, cmd.amount());
        // 3.幂等判重，防止重复支付 —— Guard
        paymentIdempotentGuard.check(order.id(), cmd.txId());
        // 4.转换渠道请求 —— Converter
        ChannelPayRequest req = channelPayConverter.convert(order, cmd);
        // 5.远程预支付 —— Client
        ChannelPayResponse resp = payChannelClient.prePay(req);
        // 6.转换并落库支付流水 —— Converter + Mapper
        PaymentRecord record = paymentConverter.convert(resp, order.id());
        paymentMapper.insert(record);
        return PayResult.ok(resp.paymentNo());
    }
}
```

## 完成标准

- 每个新增类名说得出「业务对象 + 角色」，后缀在表里。
- 前置检查落在 `Validator`（数据 / 状态）或 `Guard`（执行门槛），没有 Checker / Verifier / Gate / Precondition。
- 写用例 `CommandService`、读用例 `QueryService`；没有新建裸 `XxxService`。
- 没有新增 `Manager` / `Helper` / `Utils` 承担编排或业务逻辑；`Utils` 里只有纯函数。
- 存量类没有被为了命名而改名。

## 常见偏差

| 念头 | 更稳妥的判断 |
|---|---|
| 「叫 `XxxManager` 更通用，以后什么都能放」 | 通用名字会变成杂物间；按角色后缀，一步一个协作者 |
| 「一个 `OrderService` 里 pay 和 detail 都放，省一个类」 | 新代码写读分开；存量混合 Service 不强制拆，但新方法跟路径走 |
| 「取数和校验都塞进 Validator，编排少一步」 | Validator 不查库；取数归 QueryService / Mapper，取数 + 断言用 `requireXxx` |
| 「再建个 Helper 放公共逻辑」 | Helper 没有角色；公共逻辑归 Policy / Converter / Validator / Guard 或已有协作者 |
| 「Utils 里顺手写个业务判断」 | Utils 只放纯函数；业务判断回 Validator / Policy |
| 「Guard 里把订单状态也校验了吧」 | Guard 只守执行门槛；数据 / 状态校验归 Validator |
| 「Gateway 和 Client 差不多，随便叫」 | 单实现用 Client；需要替换或多实现才用 Gateway |
