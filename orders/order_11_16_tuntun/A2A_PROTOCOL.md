# Tuntun A2A 1.0 · 校园互助协商协议

HTTP JSON，UTF-8。任务由 task_id 关联，可多次协商。每次协商创建独立 session_id，等于所有消息的 trace_id。按 messages 数组顺序处理，以 msg_id 去重。timestamp 为带时区的 ISO 8601 时间。请求模型和约束见运行时 /openapi.json。

## 消息 JSON Schema

```json
{
  "$schema":"https://json-schema.org/draft/2020-12/schema",
  "type":"object",
  "additionalProperties":false,
  "required":["protocol_version","msg_id","trace_id","from_agent","to_agent","intent","payload","timestamp"],
  "properties":{
    "protocol_version":{"const":"1.0"},
    "msg_id":{"$ref":"#/$defs/id"},
    "trace_id":{"$ref":"#/$defs/id"},
    "from_agent":{"$ref":"#/$defs/agent"},
    "to_agent":{"$ref":"#/$defs/agent"},
    "timestamp":{"type":"string","format":"date-time"},
    "intent":{"enum":["TASK_BROADCAST","RULE_FILTER","PROPOSAL","COUNTER_OR_SELECT","OWNER_CONFIRM_REQUEST","CONTRACT_LOCKED","REJECTED","MUTUAL_REVIEW"]},
    "payload":{"type":"object"}
  },
  "$defs":{
    "id":{"type":"string","pattern":"^[a-f0-9]{32}$"},
    "agent":{"type":"string","pattern":"^(STU_[0-9]{3}|OWNER|MATCHER)$"}
  }
}
```

## 流转与载荷

```mermaid
sequenceDiagram
 participant O as 主人
 participant A as 发单豚
 participant M as 匹配器
 participant H as 候选豚
 participant E as 担保池
 O->>A: parse / negotiate
 A->>M: TASK_BROADCAST
 loop 每轮最多三位，全部拒绝才换人
 M->>H: RULE_FILTER
 H-->>A: PROPOSAL
 end
 A->>H: COUNTER_OR_SELECT
 A->>O: OWNER_CONFIRM_REQUEST
 alt 拒绝
 A-->>H: REJECTED
 else 同意
 A->>E: 冻结并接单
 A->>H: CONTRACT_LOCKED
 O->>A: complete
 A->>E: 确认放款
 A->>H: MUTUAL_REVIEW
 end
```

|intent|payload 必备字段与语义|
|---|---|
|TASK_BROADCAST|task_id、category、reward_points 正整数、time_slot 半小时时段|
|RULE_FILTER|budget_ok、privacy_ok 布尔值，round_num 从 1 起，reason 为排序理由|
|PROPOSAL|accepted 布尔值、points 正整数、reply 性格化响应|
|COUNTER_OR_SELECT|score 为最高愿意接单者的综合分|
|OWNER_CONFIRM_REQUEST|points、meetup 楼栋公共区、deadline 本地 HH:mm|
|CONTRACT_LOCKED / REJECTED|order_id 为担保单标识，拒绝时为 null|
|MUTUAL_REVIEW|order_id、requester_rating、helper_rating 为订单标识及双方给出的 1–5 星，requester_comment、helper_comment 为评语|

初态 PENDING_CONFIRM。POST /api/a2a/sessions/{session_id}/confirm 仅接受布尔 approved，false 进入终态 REJECTED，true 复核额度与拉黑关系后进入 CONTRACT_LOCKED。POST /api/a2a/sessions/{session_id}/complete 接受双方评分和评语，默认双五星，终态 COMPLETED，附 profiles、diary。重复或越序返回 409，业务拒绝 400，字段错误 422。确认与完成响应均为更新后的完整会话快照。

## 安全边界

- 虚拟账号代表演示主体。消息列表是主人视角的追踪记录，禁止向外广播整份快照。仅允许上表载荷，不转发原始请求、私有字段、精确门牌、联系方式或完整时间表。扩展版本需更新白名单和 Schema。模型不能签约。
- 金额为虚拟积分，默认单笔 50、每日 200，无真实支付。信用分仅限本校园互助场景内使用，不对外提供、不接入外部征信。
- 豚豚形象仅用于本题演示，不作任何商业用途。

## 完整拆单与协商实例

以下为本机规则模式的请求与响应，重放时沿用当次实际返回的标识。

### POST /api/a2a/parse

请求

```json
{
  "text": "谁能帮我带份热干面到枫园3栋，12点半前，跑腿费5积分"
}
```

响应 200

```json
{
  "task_id": "8623e0276b0e45678635d58c5a1718a3",
  "requester_id": "STU_001",
  "title": "帮忙 · 热干面",
  "item": "热干面",
  "pickup_hint": "食堂",
  "dropoff_building": "枫园3栋",
  "deadline": "12:30",
  "reward_points": 5,
  "category": "带饭",
  "constraints": [
    "仅用虚拟积分",
    "楼栋公共区交接",
    "主人确认后锁单"
  ]
}
```

### POST /api/a2a/negotiate

请求

```json
{
  "task": {
    "task_id": "8623e0276b0e45678635d58c5a1718a3",
    "requester_id": "STU_001",
    "title": "帮忙 · 热干面",
    "item": "热干面",
    "pickup_hint": "食堂",
    "dropoff_building": "枫园3栋",
    "deadline": "12:30",
    "reward_points": 5,
    "category": "带饭",
    "constraints": [
      "仅用虚拟积分",
      "楼栋公共区交接",
      "主人确认后锁单"
    ]
  }
}
```

响应 200

```json
{
  "session_id": "188bd0687af64b789593f177a0fa1715",
  "task": {
    "task_id": "8623e0276b0e45678635d58c5a1718a3",
    "requester_id": "STU_001",
    "title": "帮忙 · 热干面",
    "item": "热干面",
    "pickup_hint": "食堂",
    "dropoff_building": "枫园3栋",
    "deadline": "12:30",
    "reward_points": 5,
    "category": "带饭",
    "constraints": [
      "仅用虚拟积分",
      "楼栋公共区交接",
      "主人确认后锁单"
    ]
  },
  "status": "PENDING_CONFIRM",
  "messages": [
    {
      "protocol_version": "1.0",
      "msg_id": "7bbb0e3762f34bf380026b65ed31af5e",
      "trace_id": "188bd0687af64b789593f177a0fa1715",
      "from_agent": "STU_001",
      "to_agent": "MATCHER",
      "intent": "TASK_BROADCAST",
      "payload": {
        "task_id": "8623e0276b0e45678635d58c5a1718a3",
        "category": "带饭",
        "reward_points": 5,
        "time_slot": "12:00-12:30"
      },
      "timestamp": "2026-12-18T10:09:44.274319+08:00"
    },
    {
      "protocol_version": "1.0",
      "msg_id": "b08cd61c037843939b2702976892b1fc",
      "trace_id": "188bd0687af64b789593f177a0fa1715",
      "from_agent": "MATCHER",
      "to_agent": "STU_013",
      "intent": "RULE_FILTER",
      "payload": {
        "budget_ok": true,
        "privacy_ok": true,
        "round_num": 1,
        "reason": "步行20米，12:00-12:30 空闲30分钟，意愿0.95，信用95.74"
      },
      "timestamp": "2026-12-18T10:09:44.274338+08:00"
    },
    {
      "protocol_version": "1.0",
      "msg_id": "9ca2333cc55b4e33b6569725075fa48d",
      "trace_id": "188bd0687af64b789593f177a0fa1715",
      "from_agent": "MATCHER",
      "to_agent": "STU_019",
      "intent": "RULE_FILTER",
      "payload": {
        "budget_ok": true,
        "privacy_ok": true,
        "round_num": 1,
        "reason": "步行20米，12:00-12:30 空闲30分钟，意愿0.64，信用94.00"
      },
      "timestamp": "2026-12-18T10:09:44.274351+08:00"
    },
    {
      "protocol_version": "1.0",
      "msg_id": "d8f6de7cb94d4c38986c356306de9ad3",
      "trace_id": "188bd0687af64b789593f177a0fa1715",
      "from_agent": "MATCHER",
      "to_agent": "STU_025",
      "intent": "RULE_FILTER",
      "payload": {
        "budget_ok": true,
        "privacy_ok": true,
        "round_num": 1,
        "reason": "步行20米，12:00-12:30 空闲30分钟，意愿0.67，信用87.00"
      },
      "timestamp": "2026-12-18T10:09:44.274362+08:00"
    },
    {
      "protocol_version": "1.0",
      "msg_id": "8243ba587a77430aa3e89eff97f7cd51",
      "trace_id": "188bd0687af64b789593f177a0fa1715",
      "from_agent": "STU_013",
      "to_agent": "STU_001",
      "intent": "PROPOSAL",
      "payload": {
        "accepted": true,
        "points": 5,
        "reply": "【核对清单】1. 可以顺路帮忙  2. 用时 30 分钟。"
      },
      "timestamp": "2026-12-18T10:09:44.274379+08:00"
    },
    {
      "protocol_version": "1.0",
      "msg_id": "9f6b92230d504d16a37620bf42c40843",
      "trace_id": "188bd0687af64b789593f177a0fa1715",
      "from_agent": "STU_019",
      "to_agent": "STU_001",
      "intent": "PROPOSAL",
      "payload": {
        "accepted": true,
        "points": 5,
        "reply": "那个…可以顺路帮忙，可以吗 (｡•ᴗ•｡)"
      },
      "timestamp": "2026-12-18T10:09:44.274397+08:00"
    },
    {
      "protocol_version": "1.0",
      "msg_id": "f2a3a4494b36469e80ad03208576ac16",
      "trace_id": "188bd0687af64b789593f177a0fa1715",
      "from_agent": "STU_025",
      "to_agent": "STU_001",
      "intent": "PROPOSAL",
      "payload": {
        "accepted": false,
        "points": 5,
        "reply": "哈哈，这次不方便！顺便提醒你，路上慢点呀！"
      },
      "timestamp": "2026-12-18T10:09:44.274408+08:00"
    },
    {
      "protocol_version": "1.0",
      "msg_id": "23a3a82c35e54f69931a36268d888f2a",
      "trace_id": "188bd0687af64b789593f177a0fa1715",
      "from_agent": "STU_001",
      "to_agent": "STU_013",
      "intent": "COUNTER_OR_SELECT",
      "payload": {
        "score": 97.7
      },
      "timestamp": "2026-12-18T10:09:44.274417+08:00"
    },
    {
      "protocol_version": "1.0",
      "msg_id": "e1c3bb260af04f3cb5da095bcaec1abb",
      "trace_id": "188bd0687af64b789593f177a0fa1715",
      "from_agent": "STU_001",
      "to_agent": "OWNER",
      "intent": "OWNER_CONFIRM_REQUEST",
      "payload": {
        "points": 5,
        "meetup": "枫园3栋公共区",
        "deadline": "12:30"
      },
      "timestamp": "2026-12-18T10:09:44.274427+08:00"
    }
  ],
  "helper_id": "STU_013",
  "pending_confirm": {
    "points": 5,
    "meetup": "枫园3栋公共区",
    "deadline": "12:30"
  }
}
```
