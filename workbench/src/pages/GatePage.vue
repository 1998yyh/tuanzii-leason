<script setup lang="ts">
// 发布闸门页：整课回归 + 披露命中逐条裁决（改/删/豁免留证）+ 站长放行
// 语义对齐旧壳 gate.html：waive 留证必填前端先拦、pending>0 禁放行、scan 后 2s 重载、decide/pass 后立即重载
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NCard, NInput, NTag } from 'naive-ui'
import { decideFinding, fetchGate, passGate, scanGate, type GateAction, type GateBody } from '../api/gate'
import { errorText } from '../auth/fetch'
import { tokens } from '../theme/tokens'

const route = useRoute()
const router = useRouter()
const taskId = computed(() => route.params.id as string)

const body = ref<GateBody | null>(null)
const loading = ref(true)
const error = ref('')
// 每条待裁决命中一个留证输入框 + 一个内联红字提示（替代旧壳 alert）
const notes = ref<Record<number, string>>({})
const findingHints = ref<Record<number, string>>({})
const scanHint = ref('')
const passHint = ref('')
const acting = ref(false)

const findings = computed(() => body.value?.findings ?? [])
const decisions = computed(() => body.value?.decisions ?? {})
const pending = computed(() => findings.value.filter((_, i) => !decisions.value[String(i)]).length)

onMounted(load)

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    body.value = await fetchGate(taskId.value)
  } catch (e) {
    const msg = errorText(e)
    if (msg) error.value = msg
  } finally {
    loading.value = false
  }
}

async function rescan(): Promise<void> {
  scanHint.value = '扫描中…'
  const r = await scanGate(taskId.value)
  scanHint.value = r.message
  if (r.ok) setTimeout(load, 2000) // 旧壳同节奏：agent 复核后台跑，2s 后重载看结果
}

function setFindingHint(index: number, msg: string): void {
  findingHints.value = { ...findingHints.value, [index]: msg }
}

async function decide(index: number, action: GateAction): Promise<void> {
  setFindingHint(index, '')
  const note = (notes.value[index] ?? '').trim()
  if (action === 'waive' && !note) {
    setFindingHint(index, '豁免必须留证：写一句豁免理由。')
    return
  }
  acting.value = true
  try {
    await decideFinding(taskId.value, index, action, note)
    await load()
  } catch (e) {
    const msg = errorText(e)
    if (msg) setFindingHint(index, msg)
  } finally {
    acting.value = false
  }
}

async function doPass(): Promise<void> {
  passHint.value = ''
  acting.value = true
  try {
    const next = await passGate(taskId.value)
    passHint.value = `已放行：${next}`
    await load()
  } catch (e) {
    const msg = errorText(e)
    if (msg) passHint.value = msg
  } finally {
    acting.value = false
  }
}
</script>

<template>
  <div class="gate-page">
    <div class="pagebar">
      <span class="mini">发布闸门 · 任务 {{ taskId }}</span>
      <n-tag v-if="body" size="small" round bordered :class="body.status === 'gated' ? 'ok' : body.status === 'generated' ? 'warn' : ''">
        {{ body.status }}
      </n-tag>
    </div>

    <div v-if="loading" class="empty">加载中…</div>
    <div v-else-if="error" class="empty">{{ error }}</div>

    <template v-else-if="body">
      <n-card size="small" class="block">
        <h3>整课回归</h3>
        <p class="sub mono">最后一次批次质检：{{ body.last_quality ? JSON.stringify(body.last_quality) : '无' }}</p>
        <div class="btnrow">
          <n-button tertiary size="small" :disabled="acting" @click="rescan">↻ 重新扫描（两段式）</n-button>
          <span class="mini">{{ scanHint }}</span>
        </div>
      </n-card>

      <n-card size="small" class="block">
        <h3>
          披露命中清单
          <n-tag size="small" round bordered :class="pending ? 'bad' : 'ok'">
            {{ findings.length - pending }}/{{ findings.length }} 已裁决
          </n-tag>
        </h3>
        <p class="sub">黑话 / 内部字段 / 私有路径。改=手动修复后重扫；删=删掉该句；豁免=有理由的放行（必须留证）。</p>
        <div v-if="!findings.length" class="mini">零命中——干净，可直接放行。</div>

        <div v-for="(f, i) in findings" :key="i" class="finding">
          <div class="head">
            <n-tag size="small" round bordered class="bad">#{{ i }}</n-tag>
            <n-tag size="small" round bordered>{{ f.rule }}</n-tag>
            <span class="mini mono">{{ f.file }}:{{ f.line }}</span>
            <n-tag v-if="decisions[String(i)]" size="small" round bordered class="ok">
              已裁决：{{ decisions[String(i)].action }}{{ decisions[String(i)].note ? ` · ${decisions[String(i)].note}` : '' }}
            </n-tag>
            <n-tag v-else size="small" round bordered class="warn">待裁决</n-tag>
          </div>
          <div class="snippet mono">{{ f.snippet }}</div>
          <template v-if="!decisions[String(i)]">
            <n-input
              :value="notes[i] ?? ''"
              type="textarea"
              :autosize="{ minRows: 2 }"
              placeholder="裁决留证（豁免必填）：为何放行这一条"
              @update:value="(v: string) => (notes = { ...notes, [i]: v })"
            />
            <div class="btnrow">
              <n-button tertiary size="small" :disabled="acting" @click="decide(i, 'fix')">✎ 我去改（改完重扫）</n-button>
              <n-button :color="tokens.warn" size="small" :disabled="acting" @click="decide(i, 'remove')">🗑 删除该句</n-button>
              <n-button type="primary" size="small" :disabled="acting" @click="decide(i, 'waive')">⚖ 豁免（留证）</n-button>
              <span v-if="findingHints[i]" class="mini bad-text">{{ findingHints[i] }}</span>
            </div>
          </template>
        </div>
      </n-card>

      <n-card size="small" class="block">
        <h3>agent 语境复核意见</h3>
        <div class="review">{{ body.review_md || '（复核进行中或未开始）' }}</div>
      </n-card>

      <n-card v-if="body.status === 'generated'" size="small" class="block">
        <h3>站长放行</h3>
        <p class="sub">
          {{ pending ? `还有 ${pending} 条未裁决，裁决完才能放行。` : '全部命中已裁决——放行后 course.json status=approved，解锁发布。' }}
        </p>
        <div class="btnrow">
          <n-button type="primary" :disabled="pending > 0 || acting" :loading="acting" @click="doPass">✔ 放行进入发布</n-button>
          <span class="mini">{{ passHint }}</span>
        </div>
      </n-card>
      <n-card v-else-if="body.status === 'gated'" size="small" class="block">
        <span class="mini">
          已放行（gated）——等待发布操作。
          <a class="link" @click="router.push(`/process/${taskId}`)">回过程页 →</a>
        </span>
      </n-card>
      <n-card v-else size="small" class="block">
        <span class="mini">
          当前状态 {{ body.status }}：课程完成（generated）后才有闸门。
          <a class="link" @click="router.push(`/process/${taskId}`)">去过程页 →</a>
        </span>
      </n-card>
    </template>
  </div>
</template>

<style scoped>
.pagebar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}
.block {
  margin-bottom: 12px;
}
.block h3 {
  margin: 0 0 8px;
  font-size: 15px;
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}
.sub {
  color: var(--tz-muted);
  font-size: 13px;
  margin: 0 0 12px;
}
.finding {
  border: 1px solid var(--tz-line);
  border-radius: 14px;
  padding: 14px 16px;
  margin-bottom: 10px;
  background: var(--tz-surface-soft);
}
.head {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 6px;
}
.snippet {
  font-size: 12px;
  color: var(--tz-warn);
  background: rgba(242, 198, 107, 0.07);
  border-radius: 8px;
  padding: 6px 10px;
  margin-bottom: 8px;
  overflow-wrap: anywhere;
}
.review {
  border: 1px dashed var(--tz-line);
  border-radius: 12px;
  padding: 12px 14px;
  font-size: 12.5px;
  color: var(--tz-muted-strong);
  white-space: pre-wrap;
  max-height: 260px;
  overflow: auto;
}
.btnrow {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
  margin-top: 8px;
}
.mini {
  font-size: 12px;
  color: var(--tz-muted);
}
.mono {
  font-family: var(--tz-font-mono);
}
.ok {
  color: var(--tz-ok);
  border-color: rgba(126, 224, 168, 0.4);
}
.bad {
  color: var(--tz-bad);
  border-color: rgba(242, 139, 139, 0.4);
}
.warn {
  color: var(--tz-warn);
  border-color: rgba(242, 198, 107, 0.4);
}
.bad-text {
  color: var(--tz-bad);
}
.link {
  color: var(--tz-accent);
  cursor: pointer;
}
.empty {
  padding: 40px;
  text-align: center;
  color: var(--tz-muted);
}
</style>
