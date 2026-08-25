import { getCurrentScope, onScopeDispose } from 'vue'
import { fetchAuth, HandledAuthError } from '../auth/fetch'

// useEventStream：任务事件流订阅 composable（issues/0008 决策 6 签名锁定）
//
// 过继自旧壳 process.html 的五个语义：
// - fetch 流解析（EventSource 不能带 Authorization 头，禁用）→ getReader + TextDecoder 按 \n\n 拆帧
// - partial 增量帧与完整帧分流：完整帧逐条即时上抛；partial 碎片内部累积
// - 150ms 帧合流（现 scheduleRender 语义）：partial 碎片 150ms 窗口合并为一条上抛，防打字机碎片焊死主线程
// - 完整帧/end 帧到达时 pending partial 先 flush（保序：打字机尾巴先于完整块入列）
// - AbortController 绑 onScopeDispose（组件卸载自动掐流，等价现 sseAbort）；重复 start 先掐旧流
//
// 事件契约原样继承：终态以服务端 terminal 字段/end 帧为唯一真相源（前端不自带词表）；
// ch/phase 是泳道消费字段——composable 不解释，原样上抛。

export interface StreamEvent {
  seq: number
  kind: string
  payload: {
    partial?: boolean
    text?: string
    ch?: string
    phase?: string
    [key: string]: unknown
  }
}

export interface StreamCallbacks {
  onEvent: (e: StreamEvent) => void
  onEnd: (status: string) => void
  onError?: (err: unknown) => void
}

export interface EventStream {
  start: () => Promise<void>
  stop: () => void
}

const FLUSH_MS = 150 // 帧合流窗口（旧壳 scheduleRender 同款）

export function useEventStream(taskId: string, cb: StreamCallbacks): EventStream {
  let abort: AbortController | null = null
  let reader: ReadableStreamDefaultReader<Uint8Array> | null = null
  let ended = false

  // pending partial 累积（打字机）：kind 取最新、text 拼接
  let pendingKind = ''
  let pendingText = ''
  let flushTimer: ReturnType<typeof setTimeout> | null = null

  function clearFlushTimer(): void {
    if (flushTimer !== null) {
      clearTimeout(flushTimer)
      flushTimer = null
    }
  }

  // pending partial 作为一条合流帧上抛（seq=0 标记非库序事件）
  function flushPartial(): void {
    clearFlushTimer()
    if (!pendingText) return
    cb.onEvent({ seq: 0, kind: pendingKind, payload: { partial: true, text: pendingText } })
    pendingText = ''
    pendingKind = ''
  }

  function scheduleFlush(): void {
    if (flushTimer !== null) return // 已排队：本批碎片并入同一帧
    flushTimer = setTimeout(flushPartial, FLUSH_MS)
  }

  function handleFrame(frame: string): void {
    if (frame.startsWith('event: end')) {
      const m = frame.match(/data: (.*)$/s)
      let status = 'done'
      if (m) {
        try {
          status = (JSON.parse(m[1]) as { status?: string }).status ?? 'done'
        } catch {
          /* 坏 end 帧按 done 收 */
        }
      }
      flushPartial() // 打字机尾巴先落
      ended = true
      cb.onEnd(status)
      return
    }
    if (!frame.startsWith('data: ') || ended) return
    let e: StreamEvent
    try {
      e = JSON.parse(frame.slice(6)) as StreamEvent
    } catch {
      return // 坏帧丢弃不崩流
    }
    if (e.payload?.partial) {
      // 增量帧：内部累积，150ms 合流上抛
      pendingKind = e.kind
      pendingText += e.payload.text ?? ''
      scheduleFlush()
      return
    }
    flushPartial() // 完整帧保序：先把打字机尾巴顶出去
    cb.onEvent(e)
  }

  async function start(): Promise<void> {
    stop() // 重进先掐旧流，避免叠开连接
    ended = false
    abort = new AbortController()
    const signal = abort.signal
    try {
      const resp = await fetchAuth(`/api/tasks/${encodeURIComponent(taskId)}/events/stream`, { signal })
      if (resp.status !== 200) throw new Error(`流连接失败（${resp.status}）`)
      reader = resp.body!.getReader()
      const decoder = new TextDecoder()
      let buf = ''
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buf += decoder.decode(value, { stream: true })
        let idx: number
        while ((idx = buf.indexOf('\n\n')) >= 0) {
          const frame = buf.slice(0, idx)
          buf = buf.slice(idx + 2)
          if (!signal.aborted) handleFrame(frame)
        }
      }
    } catch (err) {
      // AbortError 与 401 handled 都静默（掐流与跳登录都不是错误）
      const silent =
        (err instanceof DOMException && err.name === 'AbortError') || err instanceof HandledAuthError
      if (!silent) cb.onError?.(err)
    }
  }

  function stop(): void {
    clearFlushTimer()
    pendingText = ''
    pendingKind = ''
    if (abort) {
      abort.abort()
      abort = null
    }
    // 流层确定性收尾（abort 的双保险）：挂起的 read() 立即以 done 收场，start 随之正常完结
    void reader?.cancel().catch(() => {})
    reader = null
  }

  // 组件内调用才绑卸载（测试等无 scope 环境用显式 stop）
  if (getCurrentScope()) onScopeDispose(stop)

  return { start, stop }
}
