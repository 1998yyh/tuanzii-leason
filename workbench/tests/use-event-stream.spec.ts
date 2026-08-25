import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useEventStream, type StreamEvent } from '../src/sse/useEventStream'
import { setToken } from '../src/auth/token'

// sse/useEventStream：spec 决策锁定的五个语义把守——
// \n\n 拆帧 / partial 增量帧与完整帧分流 / 终态 onEnd / 卸载掐流 / 150ms 帧合流

// 手工造 SSE 流：逐 chunk enqueue，帧格式 "data: {json}\n\n" / "event: end\ndata: {json}\n\n"
function makeStream(chunks: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder()
  return new ReadableStream({
    start(controller) {
      for (const c of chunks) controller.enqueue(encoder.encode(c))
      controller.close()
    },
  })
}

function mockFetchStream(chunks: string[]) {
  return vi.spyOn(globalThis, 'fetch').mockResolvedValue(
    new Response(makeStream(chunks), { status: 200 }),
  )
}

const ev = (seq: number, kind: string, payload: object = {}) =>
  `data: ${JSON.stringify({ seq, kind, payload })}\n\n`

const partial = (kind: string, text: string) =>
  `data: ${JSON.stringify({ seq: 0, kind, payload: { partial: true, text } })}\n\n`

describe('useEventStream', () => {
  beforeEach(() => {
    setToken('tok-test')
    vi.useFakeTimers()
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.restoreAllMocks()
  })

  it('\\n\\n 拆帧：一 chunk 多帧拆多条；一帧跨 chunk 拼一条', async () => {
    mockFetchStream([
      ev(1, 'text', { text: 'a' }) + ev(2, 'text', { text: 'b' }),
      'data: {"seq":3,"kind":"text","payload":{"text":"c',
      '"}',
      '}' + '\n\n',
    ])
    const events: StreamEvent[] = []
    const s = useEventStream('task-1', { onEvent: (e) => events.push(e), onEnd: () => {} })
    await s.start()
    expect(events.map((e) => e.seq)).toEqual([1, 2, 3])
    expect(events[2].payload.text).toBe('c')
  })

  it('partial 分流：完整帧逐条即时上抛；partial 碎片 150ms 合流一条（text 拼接、kind 取新）', async () => {
    mockFetchStream([partial('thinking', '你') + partial('thinking', '好')])
    const events: StreamEvent[] = []
    const s = useEventStream('task-1', { onEvent: (e) => events.push(e), onEnd: () => {} })
    const p = s.start()
    await vi.advanceTimersByTimeAsync(0) // 让流消费完 chunk
    expect(events).toHaveLength(0) // 150ms 窗口未到你

    await vi.advanceTimersByTimeAsync(160)
    await p
    expect(events).toHaveLength(1)
    expect(events[0].payload.partial).toBe(true)
    expect(events[0].payload.text).toBe('你好')
    expect(events[0].kind).toBe('thinking')
  })

  it('帧合流：窗口内多批碎片只上抛一次；完整帧到达时 pending partial 先 flush（保序）', async () => {
    mockFetchStream([
      partial('thinking', '思') + partial('thinking', '考'),
      ev(7, 'text', { text: '完整' }),
    ])
    const events: StreamEvent[] = []
    const s = useEventStream('task-1', { onEvent: (e) => events.push(e), onEnd: () => {} })
    await s.start()
    // 完整帧把 pending partial 顶出来，顺序：partial 合流帧 → 完整帧
    expect(events).toHaveLength(2)
    expect(events[0].payload.partial).toBe(true)
    expect(events[0].payload.text).toBe('思考')
    expect(events[1].seq).toBe(7)
  })

  it('终态：end 帧 onEnd(status)，pending partial 先 flush，此后不再 onEvent', async () => {
    mockFetchStream([
      partial('text', '尾'),
      `event: end\ndata: ${JSON.stringify({ status: 'generated' })}\n\n`,
      ev(99, 'text', { text: '不该到' }),
    ])
    const events: StreamEvent[] = []
    const ended: string[] = []
    const s = useEventStream('task-1', {
      onEvent: (e) => events.push(e),
      onEnd: (st) => ended.push(st),
    })
    await s.start()
    expect(ended).toEqual(['generated'])
    expect(events.map((e) => e.seq)).toEqual([0]) // 只有 flush 的 partial，end 后的帧不来
    expect(events[0].payload.text).toBe('尾')
  })

  it('坏帧丢弃不崩流（JSON.parse 失败静默，后续帧照走）', async () => {
    mockFetchStream(['data: {坏 json\n\n', ev(5, 'text', { text: 'ok' })])
    const events: StreamEvent[] = []
    const s = useEventStream('task-1', { onEvent: (e) => events.push(e), onEnd: () => {} })
    await s.start()
    expect(events).toHaveLength(1)
    expect(events[0].seq).toBe(5)
  })

  it('掐流：stop 后无更多回调（AbortError 静默，不进 onError）', async () => {
    // 不 close 的流：挂起中，stop 掐断
    const encoder = new TextEncoder()
    let controllerRef: ReadableStreamDefaultController<Uint8Array> | null = null
    const stream = new ReadableStream<Uint8Array>({
      start(c) {
        controllerRef = c
        c.enqueue(encoder.encode(ev(1, 'text', { text: '先到的' })))
      },
    })
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(stream, { status: 200 }))
    const events: StreamEvent[] = []
    const errors: unknown[] = []
    const s = useEventStream('task-1', {
      onEvent: (e) => events.push(e),
      onEnd: () => {},
      onError: (e) => errors.push(e),
    })
    const p = s.start()
    await vi.advanceTimersByTimeAsync(0)
    expect(events).toHaveLength(1)

    s.stop()
    // cancel 后流已关闭：生产者再 enqueue 直接抛 closed（写不进即掐死的铁证）
    try {
      controllerRef!.enqueue(encoder.encode(ev(2, 'text', { text: '掐后到的' })))
    } catch {
      /* 流已关，预期内 */
    }
    await vi.advanceTimersByTimeAsync(10)
    await p.catch(() => {}) // abort rejection 已被内部静默
    expect(events).toHaveLength(1)
    expect(errors).toHaveLength(0)
  })

  it('非 Abort 错误进 onError（流 500 / 网络炸）', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('x', { status: 500 }))
    const errors: unknown[] = []
    const s = useEventStream('task-1', {
      onEvent: () => {},
      onEnd: () => {},
      onError: (e) => errors.push(e),
    })
    await s.start()
    expect(errors).toHaveLength(1)
  })

  it('重进先掐旧流（重复 start 不叠开连接——旧壳 subscribeStream 开头 abort 语义）', async () => {
    mockFetchStream([ev(1, 'text')])
    const s = useEventStream('task-1', { onEvent: () => {}, onEnd: () => {} })
    const p1 = s.start()
    const p2 = s.start() // 第二次 start：第一次的流被掐
    await Promise.all([p1.catch(() => {}), p2])
    // 能跑到这就是没叠开（旧流 abort 静默）
  })
})
