<script setup lang="ts">
// 过程页：实时盯生产线（旧壳 process.html 全量语义过继）
// 单流时间线（思考/工具/质检/正文/提问五类）+ 章节泳道（六阶段）+ 质检抽屉 + 提问面板
// 事件归约：boot 先历史回放（terminal 判定分流静态/实时）→ useEventStream 订阅
// partial 帧是 composable 的 150ms 合流累积快照——页面直接替换渲染（打字机效果天然形成）
import { computed, nextTick, onMounted, ref, shallowRef, triggerRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { NButton, NCard, NInput, NTag } from 'naive-ui'
import { answerQuestion, fetchEvents, fetchQuestions, type AskQuestion } from '../api/events'
import { useEventStream, type StreamEvent } from '../sse/useEventStream'
import { errorText, isHandledAuth } from '../auth/fetch'
import { tokens } from '../theme/tokens'

// 六阶段（泳道消费；与旧壳 PHASES 一致）
const PHASES = ['写正文', '代码实测', 'Humanizer', 'phase-1', 'phase-2', 'phase-3']
const KIND_META: Record<string, { icon: string; label: string; color?: string }> = {
  thinking: { icon: '💭', label: '思考', color: '#c8a6ff' },
  tool: { icon: '🔧', label: '工具', color: '#6fd0e8' },
  quality: { icon: '✔', label: '质检', color: tokens.ok },
  text: { icon: '📝', label: '正文' },
  ask: { icon: '❓', label: '提问' },
}
const FILTERS = [
  { key: 'all', label: '全部' },
  { key: 'thinking', label: '💭 思考' },
  { key: 'tool', label: '🔧 工具' },
  { key: 'quality', label: '✔ 质检' },
  { key: 'text', label: '📝 正文' },
]

const route = useRoute()
const taskId = computed(() => route.params.id as string)

// ── 事件归约（页面职责：seq 去重跨历史/流两路；partial 快照替换）──
// shallowRef：真实生产单任务事件可达 9 万+ 条，深响应式化会拖垮 boot——
// 数组只做替换/尾部 push + triggerRef，事件对象不进 proxy
const events = shallowRef<StreamEvent[]>([])
const live = ref<{ kind: string; text: string } | null>(null)
let lastSeq = 0

const connBadge = ref('…')
const connTone = ref<'live' | 'ok' | 'warn'>('live')
const statusText = ref('加载中…')
const filter = ref('all')
const feedEl = ref<HTMLElement | null>(null)

function setConn(text: string, tone: 'live' | 'ok' | 'warn'): void {
  connBadge.value = text
  connTone.value = tone
}

function acceptEvent(e: StreamEvent): void {
  if (e.payload?.partial) {
    // composable 合流快照：直接替换（非拼接）
    live.value = { kind: e.kind, text: e.payload.text ?? '' }
    return
  }
  if (e.seq <= lastSeq && e.seq !== 0) return // 去重（历史与流可能短暂重叠）
  if (e.seq > lastSeq) lastSeq = e.seq
  live.value = null // 完整帧顶掉打字机尾巴（composable 已保序 flush）
  events.value.push(e)
  triggerRef(events) // shallowRef：手动触发依赖（lanes/qcPanel/时间线重算）
  if (e.kind === 'ask') void loadQuestions() // 新提问到达 → 拉表单（事件驱动，无每帧风暴）
}

// ── 提问面板（门控拉取：boot 兜底一次 + ask 事件触发 + 答题后不再拉）──
const askOpen = ref<{ id: string; payload?: AskQuestion[] } | null>(null)
const askAnsweredJustNow = ref(false)
const askPicks = ref<Record<number, string | null>>({})
const askFrees = ref<Record<number, string>>({})
const askSubmitting = ref(false)
const askHint = ref('')

async function loadQuestions(): Promise<void> {
  try {
    const body = await fetchQuestions(taskId.value)
    askOpen.value = body.open ?? null
  } catch (e) {
    if (!isHandledAuth(e)) askHint.value = '提问加载失败，下轮再试'
  }
}

async function submitAsk(): Promise<void> {
  const open = askOpen.value
  if (!open) return
  const qs = open.payload ?? []
  const answers = qs.map((_, i) => askPicks.value[i] ?? askFrees.value[i]?.trim() ?? null)
  askSubmitting.value = true
  askHint.value = ''
  try {
    await answerQuestion(taskId.value, open.id, answers)
    askOpen.value = null
    askAnsweredJustNow.value = true
  } catch (e) {
    const msg = errorText(e)
    if (msg) askHint.value = msg
  } finally {
    askSubmitting.value = false
  }
}

function optionLabel(o: string | { label?: string }): string {
  return typeof o === 'string' ? o : (o.label ?? '')
}
function showFreeInput(q: AskQuestion): boolean {
  return Boolean(q.allow_free ?? q.allowFree ?? !q.options?.length)
}

// ── 泳道（ch 归组；当前章 = 最后带 ch 的事件所在章）──
const laneData = computed(() => {
  const byCh = new Map<string, { idx: number; count: number }>()
  let curCh: string | null = null
  for (const e of events.value) {
    const ch = e.payload?.ch
    if (!ch) continue
    const idx = PHASES.indexOf((e.payload.phase as string) ?? '')
    const rec = byCh.get(ch) ?? { idx: -1, count: 0 }
    rec.count += 1
    if (idx > rec.idx) rec.idx = idx
    byCh.set(ch, rec)
    curCh = ch
  }
  return { lanes: [...byCh.entries()], curCh }
})

// ── 质检抽屉（只采当前章质检事件，phase 取最近一条）──
const qcPanel = computed(() => {
  let curCh: string | null = null
  for (const e of events.value) {
    if (e.payload?.ch) curCh = e.payload.ch as string
  }
  const last: Record<string, StreamEvent['payload']> = {}
  for (const e of events.value) {
    if (e.kind !== 'quality' || !e.payload?.phase) continue
    if (curCh && e.payload.ch !== curCh) continue
    last[e.payload.phase as string] = e.payload
  }
  return { curCh, last }
})

function qcText(p?: StreamEvent['payload']): string {
  if (!p) return ''
  if (p.phase === 'phase-1') return `phase-1：${p.errors ?? '?'} error / ${p.warnings ?? '?'} warning`
  if (p.phase === 'phase-2') return `phase-2：${p.score ?? '?'}`
  if (p.phase === 'phase-3') return `phase-3：${p.passed ? '体验通过' : '未通过'}`
  return JSON.stringify(p).slice(0, 80)
}
function qcTone(phase: string, p?: StreamEvent['payload']): 'ok' | 'warn' {
  if (!p) return 'warn'
  if (phase === 'phase-1') return ((p.errors as number) ?? 0) === 0 ? 'ok' : 'warn'
  if (phase === 'phase-3') return p.passed ? 'ok' : 'warn'
  return 'ok'
}
function sixDims(p?: StreamEvent['payload']): [string, string][] {
  if (!p || !Array.isArray(p.dims)) return []
  return p.dims as [string, string][]
}

// ── 时间线过滤与滚动 ──
const shown = computed(() =>
  filter.value === 'all' ? events.value : events.value.filter((e) => e.kind === filter.value),
)

watch(
  () => [events.value.length, live.value?.text?.length, filter.value],
  async () => {
    await nextTick()
    if (feedEl.value) feedEl.value.scrollTop = feedEl.value.scrollHeight
  },
)

// 事件泳道标签：「第 N 章 · 阶段」（无 ch 的事件不属于任何泳道，返回空不渲染）
function chapterPhase(e: StreamEvent): string {
  const ch = e.payload?.ch
  if (!ch) return ''
  return `第 ${ch} 章 · ${(e.payload.phase as string) ?? ''}`
}

function fmtInput(input: unknown): string {
  if (!input) return ''
  const s = JSON.stringify(input)
  return s.length > 90 ? `${s.slice(0, 90)}…` : s
}

function jumpToChapter(ch: string): void {
  filter.value = 'all'
  void nextTick(() => {
    feedEl.value
      ?.querySelector(`[data-ch="${CSS.escape(ch)}"]`)
      ?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  })
}

// ── 流订阅（composable 装配：页面只供归约回调）──
const stream = useEventStream(taskId.value, {
  onEvent: acceptEvent,
  onEnd: (status) => {
    live.value = null
    setConn(`回放 · ${status}`, 'ok')
    statusText.value = `任务已 ${status}，流关闭；刷新本页即为静态回放。`
  },
  onError: (err) => {
    setConn('流中断', 'warn')
    statusText.value = String(err)
  },
})

// ── boot：先历史，活的再订阅（终态判定以服务端 terminal 字段为唯一真相源）──
onMounted(async () => {
  try {
    const body = await fetchEvents(taskId.value)
    for (const e of body.events) acceptEvent(e)
    void loadQuestions() // 回放兜底拉一次
    const status = body.task?.status ?? ''
    if (body.terminal) {
      setConn(`回放 · ${status}`, 'ok')
      statusText.value = `静态回放（任务已 ${status}）：共 ${events.value.length} 条事件，不再等推送。`
    } else {
      setConn('实时中', 'live')
      statusText.value = '已连接实时流，等待新事件…'
      void stream.start()
    }
  } catch (err) {
    if (!isHandledAuth(err)) {
      setConn('加载失败', 'warn')
      statusText.value = String(err)
    }
  }
})
</script>

<template>
  <div class="process-page">
    <div class="pagebar">
      <span class="task-echo mini">任务 {{ taskId }}</span>
      <n-tag size="small" round bordered :class="`tone-${connTone}`">{{ connBadge }}</n-tag>
    </div>

    <n-card size="small" class="card">
      <h3>章节泳道</h3>
      <p class="sub">每章六阶段进度（写正文 → 代码实测 → Humanizer → phase-1 → phase-2 → phase-3）；当前章高亮。</p>
      <div v-if="!laneData.lanes.length" class="mini">暂无章节信号（事件未带 ch 元数据）。</div>
      <div v-else class="lanes">
        <div
          v-for="[ch, rec] in laneData.lanes"
          :key="ch"
          class="lane"
          :class="{ cur: ch === laneData.curCh }"
          title="点章跳到该章事件"
          @click="jumpToChapter(ch)"
        >
          <div class="ch"><span>第 {{ ch }} 章</span><span class="mini">{{ rec.count }} 条</span></div>
          <div class="ph">{{ rec.idx >= 0 ? PHASES[rec.idx] : '—' }}</div>
          <div class="dots">
            <span
              v-for="(p, i) in PHASES"
              :key="p"
              class="dot-s"
              :class="i < rec.idx ? 'done' : i === rec.idx ? 'cur' : 'wait'"
              :title="p"
            />
          </div>
        </div>
      </div>
    </n-card>

    <n-card size="small" class="card">
      <h3>事件时间线</h3>
      <p class="sub">agent 的思考摘要 / 工具调用 / 质检跑分 / 正文增量单流滚动；右侧为当前批次质检态势。</p>
      <div class="board">
        <div>
          <div class="filterchips">
            <button
              v-for="f in FILTERS"
              :key="f.key"
              :class="{ on: filter === f.key }"
              :data-label="f.label"
              @click="filter = f.key"
            >
              {{ f.label }}
            </button>
          </div>
          <div ref="feedEl" class="feed">
            <div v-if="!shown.length && !live" class="empty">该类暂无事件</div>
            <div
              v-for="(e, i) in shown"
              :key="`${e.seq}-${i}`"
              class="streamline"
              :data-ch="e.payload?.ch"
            >
              <span class="k">{{ KIND_META[e.kind]?.icon ?? '·' }}</span>
              <div class="tx" :style="KIND_META[e.kind]?.color ? `color:${KIND_META[e.kind].color}` : ''">
                <template v-if="e.kind === 'tool'">
                  调用 <b>{{ (e.payload?.name as string) ?? '?' }}</b>
                  <span class="mono">{{ fmtInput(e.payload?.input) }}</span>
                </template>
                <template v-else-if="e.kind === 'quality'">
                  {{ qcText(e.payload) }}
                  <div v-if="sixDims(e.payload).length" class="meta">
                    <template v-for="d in sixDims(e.payload)" :key="d[0]">{{ d[0] }} <b>{{ d[1] }}</b> · </template>
                  </div>
                </template>
                <template v-else-if="e.kind === 'ask'">
                  <b>中途提问（agent 挂起等待回答）</b>
                  <div v-for="(q, qi) in ((e.payload?.questions as AskQuestion[]) ?? [])" :key="qi" class="meta">
                    ❓ {{ q.question ?? q }}
                  </div>
                </template>
                <template v-else>{{ e.payload?.text ?? '' }}</template>
                <div v-if="chapterPhase(e)" class="meta">{{ chapterPhase(e) }}</div>
              </div>
            </div>
            <div v-if="live" class="streamline">
              <span class="k">{{ KIND_META[live.kind]?.icon ?? '·' }}</span>
              <div class="tx" :style="KIND_META[live.kind]?.color ? `color:${KIND_META[live.kind].color}` : ''">
                {{ live.text }}<span class="mini">（进行中…）</span>
              </div>
            </div>
          </div>
        </div>

        <div class="aside">
          <div class="panel">
            <h4>当前批次质检</h4>
            <dl class="dl">
              <dt>当前章</dt>
              <dd class="mini">{{ qcPanel.curCh ? `第 ${qcPanel.curCh} 章` : '—' }}</dd>
              <template v-for="ph in ['phase-1', 'phase-2', 'phase-3']" :key="ph">
                <dt>{{ ph }}</dt>
                <dd>
                  <n-tag v-if="qcPanel.last[ph]" size="small" round bordered :class="`qc-${qcTone(ph, qcPanel.last[ph])}`">
                    {{ qcText(qcPanel.last[ph]) }}
                  </n-tag>
                  <span v-else class="mini">未到</span>
                  <div v-if="ph === 'phase-2' && sixDims(qcPanel.last[ph]).length" class="meta">
                    <template v-for="d in sixDims(qcPanel.last[ph])" :key="d[0]">{{ d[0] }} <b>{{ d[1] }}</b> · </template>
                  </div>
                </dd>
              </template>
            </dl>
          </div>

          <div class="panel">
            <h4>待你回答</h4>
            <div v-if="askOpen">
              <div v-for="(q, i) in askOpen.payload ?? []" :key="i" class="askq">
                <div class="q">{{ q.question ?? q }}</div>
                <div class="opts">
                  <button
                    v-for="o in q.options ?? []"
                    :key="optionLabel(o)"
                    class="askopt"
                    :class="{ sel: askPicks[i] === optionLabel(o) }"
                    :data-label="optionLabel(o)"
                    @click="askPicks[i] = optionLabel(o)"
                  >
                    {{ optionLabel(o) }}
                  </button>
                </div>
                <n-input
                  v-if="showFreeInput(q)"
                  v-model:value="askFrees[i]"
                  size="small"
                  placeholder="或自由作答…"
                  class="askfree"
                  @update:value="askPicks[i] = null"
                />
              </div>
              <n-button type="primary" size="small" block :loading="askSubmitting" @click="submitAsk">
                提交答案 → 恢复生成
              </n-button>
              <div v-if="askHint" class="mini warn-text">{{ askHint }}</div>
            </div>
            <div v-else-if="askAnsweredJustNow" class="mini ok-text">
              ✔ 已回答，agent 已恢复——时间线继续滚动。
            </div>
            <div v-else class="mini">暂无——agent 缺信息时会在这里挂起提问。</div>
          </div>
        </div>
      </div>
      <div class="statusbar"><span class="mini">{{ statusText }}</span></div>
    </n-card>
  </div>
</template>

<style scoped>
.pagebar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}
.card h3 {
  margin: 0 0 4px;
  font-size: 16px;
}
.sub {
  color: var(--tz-muted);
  font-size: 13px;
  margin: 0 0 14px;
}
.mini {
  font-size: 12px;
  color: var(--tz-muted);
}
.tone-live { color: var(--tz-accent); border-color: var(--tz-line-strong); }
.tone-ok { color: var(--tz-ok); border-color: rgba(126, 224, 168, 0.4); }
.tone-warn { color: var(--tz-warn); border-color: rgba(242, 198, 107, 0.4); }

/* 章节泳道 */
.lanes { display: flex; gap: 10px; overflow-x: auto; padding-bottom: 4px; }
.lane {
  flex: none; min-width: 158px; border: 1px solid var(--tz-line); border-radius: 12px;
  padding: 10px 12px; background: var(--tz-surface-soft); font-size: 12.5px; cursor: pointer;
}
.lane.cur { border-color: var(--tz-line-strong); background: rgba(143, 177, 255, 0.1); }
.lane .ch { font-weight: 600; display: flex; justify-content: space-between; gap: 8px; align-items: center; }
.lane .ph { color: var(--tz-muted); font-size: 11px; margin: 4px 0 6px; }
.dots { display: flex; gap: 5px; align-items: center; }
.dot-s { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
.dot-s.done { background: var(--tz-ok); }
.dot-s.cur { background: var(--tz-accent); box-shadow: 0 0 6px var(--tz-accent); }
.dot-s.wait { background: var(--tz-muted); opacity: 0.45; }

/* 主体：单流 + 右侧抽屉 */
.board { display: grid; grid-template-columns: 1fr 300px; gap: 16px; }
.filterchips { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 8px; }
.filterchips button {
  font-size: 11.5px; padding: 4px 12px; border-radius: 999px; border: 1px solid var(--tz-line);
  background: transparent; color: var(--tz-muted-strong); cursor: pointer;
}
/* 隐形粗体副本占位：按钮宽度按激活态提前预留，切换不撑宽抖动（process 页前科） */
.filterchips button::before {
  content: attr(data-label); display: block; height: 0; overflow: hidden; visibility: hidden; font-weight: 600;
}
.filterchips button.on { background: var(--tz-accent); border-color: var(--tz-accent); color: #000; font-weight: 600; }
.feed {
  border: 1px solid var(--tz-line); border-radius: 16px; padding: 8px 18px;
  max-height: 520px; overflow: auto; scrollbar-gutter: stable;
}
.streamline {
  display: flex; gap: 10px; padding: 7px 0; border-bottom: 1px solid rgba(255, 255, 255, 0.075);
  font-size: 13.5px; align-items: flex-start;
}
.streamline:last-child { border-bottom: none; }
.streamline .k { flex: none; margin-top: 1px; }
.tx { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.tx .meta { font-size: 11px; color: var(--tz-muted); margin-top: 2px; }
.mono { font-family: var(--tz-font-mono); opacity: 0.85; }
.empty { padding: 26px 10px; text-align: center; color: var(--tz-muted); }

.aside { display: flex; flex-direction: column; gap: 14px; }
.panel { border: 1px solid var(--tz-line); border-radius: 16px; padding: 14px 16px; background: var(--tz-surface-soft); }
.panel h4 { margin: 0 0 10px; font-size: 13px; color: var(--tz-muted-strong); }
.dl { margin: 0; font-size: 13px; }
.dl dt { float: left; clear: left; width: 64px; color: var(--tz-muted); }
.dl dd { margin: 0 0 6px 74px; }
.qc-ok { color: var(--tz-ok); border-color: rgba(126, 224, 168, 0.4); }
.qc-warn { color: var(--tz-warn); border-color: rgba(242, 198, 107, 0.4); }
.meta { font-size: 11px; color: var(--tz-muted); margin-top: 2px; }

/* 提问面板 */
.askq { margin-bottom: 12px; }
.askq .q { font-size: 13.5px; margin-bottom: 8px; }
.askq .opts { display: flex; gap: 6px; flex-wrap: wrap; }
.askopt {
  background: var(--tz-surface-raised); border: 1px solid var(--tz-line); color: var(--tz-ink);
  padding: 7px 13px; border-radius: 10px; font-size: 13px; cursor: pointer;
}
.askopt::before {
  content: attr(data-label); display: block; height: 0; overflow: hidden; visibility: hidden; font-weight: 600;
}
.askopt.sel { background: var(--tz-accent); border-color: var(--tz-accent); color: #000; font-weight: 600; }
.askfree { margin-top: 8px; }
.ok-text { color: var(--tz-ok); }
.warn-text { color: var(--tz-warn); margin-top: 8px; }
.statusbar { display: flex; gap: 10px; align-items: center; margin-top: 6px; }

@media (max-width: 860px) {
  .board { grid-template-columns: 1fr; }
}
</style>
