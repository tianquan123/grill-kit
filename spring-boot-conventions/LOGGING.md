# 写路径日志留痕

日志要回答的是「这个请求为什么得到这个结果」，不是「执行了哪些 SQL」。打点落在关键决策上，不是每次数据访问。凡是会改动用户数据的写接口（领取奖励、扣余额、发道具、确认操作），必须留下能事后复原过程的日志。

## 必须打的四类点

| 位置 | 打什么 | 说明 |
|---|---|---|
| 入口 | 操作名 + 主业务键（playerId、单号、目标 id、金额） | 一次请求一条，不打整个请求体 |
| 决定分支的取数 | 查询键 + 命中/未命中 + 关键值 | 例：「记录不存在」「庆典值 95，档位 100」 |
| 状态变更 | 影响行数 + 实际变更量 | CAS 更新行数为 0 必须打，这是并发丢单的唯一线索 |
| 拒绝与降级 | 原因 + 业务键 | 业务拒绝用 info；降级、配置缺失、被吞掉的异常用 warn |

「关键取数」的判定，命中任意一条就值得打：结果决定分支；涉及钱或权益；条件来自外部输入且可能查不到（单号、玩家、场次），查不到本身就是业务结论。

## 不打

辅助查询（查昵称、查图片）；每个 Mapper 调用前后各一条；循环内逐条（循环外汇总一条：总数/成功数/失败数）；实体 `toString()`。

## 按接口性质分预算

- 用户主动触发的写接口：正常路径 2~4 条 info，拒绝路径 1 条；
- 事件驱动 / MQ / 结算类写路径：不逐条打入口，只打状态变更、异常与批量汇总一条。

## 级别与格式

级别贴合本仓库 logback：info = 业务决策与结果（**业务拒绝也用 info**）；warn = 降级、配置缺失、数据不一致、被 catch 吞掉的异常；error 只留给全局兜底或需人工介入。默认级别是 info，**debug 线上不输出，不能承载关键日志**。业务异常经全局处理器返回时不写日志，所以拒绝原因必须在业务代码里自己留痕。

格式沿用「中文动作 + key=value 占位符」，异常对象放最后一个参数，不拼字符串；token、密码、完整手机号/身份证、支付密钥禁止入日志，订单号要打全；traceId 由 MDC 统一注入（含 `@Async` 线程），日志里不手写。

## 示例（仅示意形态，命名以项目邻居为准）

```java
public ReceiveResult receiveReward(Long playerId, Long rewardId) {
    log.info("领取奖励开始 playerId={}, rewardId={}", playerId, rewardId);
    // 1.决定分支的取数，未命中也要留原因
    RewardRow row = rewardMapper.selectByPlayer(playerId, rewardId);
    if (row == null) {
        log.info("领取奖励拒绝 playerId={}, rewardId={}, reason=记录不存在", playerId, rewardId);
        throw new BusinessException("奖励记录不存在");
    }
    // 2.CAS 变更，行数与实际发放量是排查丢单的唯一线索
    int updated = rewardMapper.markReceived(row.getId());
    if (updated == 0) {
        log.info("领取奖励拒绝 playerId={}, rewardId={}, reason=CAS 已领", playerId, rewardId);
        throw new BusinessException("奖励已领取");
    }
    log.info("领取奖励完成 playerId={}, rewardId={}, updated={}, rewards={}",
            playerId, rewardId, updated, rewards.size());
    return result;
}
```

## 完成标准

- 用户主动触发的写接口：正常路径 2~4 条 info，拒绝路径 1 条，不多不少。
- CAS 更新行数为 0 时有一条日志，带业务键和原因。
- 每条拒绝都能在日志里找到原因，且带得回业务键。
- 没有 token、密码、完整手机号 / 身份证、支付密钥入日志。
