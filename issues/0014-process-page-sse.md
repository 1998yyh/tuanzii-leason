---
id: 14
title: 过程页——useEventStream + 六阶段泳道 + 提问面板
status: closed
labels: [ready-for-agent]
parent: 8
blocked_by: [10]
assignee: laowang（2026-08-24 认领）
---

## Resolution（2026-08-24 关闭）

- `useEventStream` TDD 落地，**8 条 vitest 全绿**：`\n\n` 拆帧（多帧一 chunk / 一帧跨 chunk）/ partial 分流与 150ms 合流（窗口合并、kind 取新）/ 完整帧到达 pending partial 先 flush 保序 / end 帧 onEnd / 坏帧丢弃 / 掐流静默 / 重复 start 掐旧流。**生产级修复**：stop 在 abort 外补 `reader.cancel()`（流层确定性收尾，挂起 read 立即收场）；组件外调用用 `getCurrentScope()` 守卫
- 页面归约：boot 历史回放 → terminal 判定（服务端唯一真相源）→ 静态回放或流订阅；seq 去重跨两路；partial 合流快照直接替换渲染（打字机）；五类事件行（思考/工具/质检/正文/提问）+ 六阶段泳道（ch 归组、点章跳转）+ 当前章质检抽屉 + 提问面板（选项单选/自由作答/提交恢复）
- **旧壳死代码摘除**：`renderStats` 定义了从未被 render 调用，不带进新页（YAGNI）
- **真实数据情报**：现网 deferred 任务事件 94393 条（thinking 69758）——events 用 shallowRef + triggerRef 防九万深响应式拖垮 boot；**全量渲染 9 万条 DOM 新旧壳都扛不住**（旧壳 innerHTML 同病，非本重建回归）——建议另立案虚拟滚动，本票不范围蔓延
- 24/24 绿 + typecheck 干净；UI 手感留站长亲手核对（找个活任务盯流）

**Blocked by**：`issues/0010-login-shell-router.md`

## 要构建什么

站长从任务页进过程页，实时盯生产线每一拍：事件流按六阶段泳道滚动（`ch`/`phase` 字段），长文本打字机效果不卡主线程，Agent 提问弹出面板、站长作答后生成继续，任务到终态流自动关闭，刷新/崩溃重进能接着看，离开页面连接自动掐断不泄漏。

## 验收标准

- [ ] `useEventStream(taskId, { onEvent, onEnd, onError })` 对外签名按 `issues/0008` 决策 6 锁定；内部 fetchAuth 起流（**禁用 EventSource**——不能带 Authorization 头）、getReader + TextDecoder 按 `\n\n` 拆帧、partial 增量帧与完整帧分流、AbortController 绑 `onScopeDispose`（等价现 sseAbort）、150ms 帧合流（现 scheduleRender 语义）
- [ ] 六阶段泳道消费 `ch`/`phase` 字段；终态以服务端 `terminal` 字段 / end 帧为唯一真相源——前端不自带词表
- [ ] 提问面板：`GET .../questions` 展示、`POST .../questions/{qid}/answer` 作答、生成继续——提问应答闭环
- [ ] 离开页面自动掐流；重进续看（resume 语义）
- [ ] vitest：`\n\n` 拆帧 / partial 分流 / 终态 onEnd / 卸载掐流 / 帧合流 单测全绿（mock fetch 返回手工构造的 ReadableStream 喂帧，断言回调序列）
- [ ] 对照旧壳 process 页功能清单逐条人工核对通过（含打字机、质检抽屉）
- [ ] 迷雾区（spec 决策 14）：允许拆 ProcessTimeline / LaneBar / AskPanel / QcPanel 子组件，边界实现时定
