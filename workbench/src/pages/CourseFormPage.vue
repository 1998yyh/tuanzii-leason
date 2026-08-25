<script setup lang="ts">
// ✚ 新建课程页：要素表单 → agent 收敛草案 → 在线编辑 → 锁定开跑（旧壳 course-form 语义对齐）
// 生命周期：form（填表）→ polling（2s 轮询等交稿）→ editor（可编辑可锁定）
// ?task=<id> 带参恢复（任务列表「去锁定」入口）；embed 模式退役（旧壳 iframe 内嵌产物，SPA 无 iframe）
import { onMounted, onScopeDispose, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NCard, NInput, NTag } from 'naive-ui'
import {
  createDraft,
  fetchDraft,
  lockDraft,
  saveDraft,
  type DraftForm,
} from '../api/draft'
import { errorText, isHandledAuth } from '../auth/fetch'

type Stage = 'form' | 'polling' | 'editor'

const route = useRoute()
const router = useRouter()

const stage = ref<Stage>('form')
const taskId = ref<string | null>(null)
const badgeText = ref('就绪')
const badgeLive = ref(false)
const formHint = ref('')
const draftHint = ref('')
const submitting = ref(false)

const form = ref<DraftForm>({
  topic: '',
  gate_mode: 'batch', // 旧壳默认逐批验收
  audience: '',
  goals: '',
  duration: '',
  char_threshold: '',
  deliverable: '',
  publish_permission: '',
  stop_conditions: '',
})

const missionMd = ref('')
const specMd = ref('')

// ── draft 轮询（旧壳 pollDraft 资产：2s 等交稿，卸载自动停）──
let pollTimer: ReturnType<typeof setInterval> | null = null

function stopPoll(): void {
  if (pollTimer !== null) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}
onScopeDispose(stopPoll)

function startPoll(): void {
  stopPoll()
  pollTimer = setInterval(pollDraft, 2000)
}

function setBadge(text: string, live: boolean): void {
  badgeText.value = text
  badgeLive.value = live
}

// 草案就绪进编辑器：轮询交稿与 ?task= 恢复两条路共用（旧壳 enterEditor 同构）
function enterEditor(body: { mission_md?: string; spec_md?: string }): void {
  missionMd.value = body.mission_md ?? ''
  specMd.value = body.spec_md ?? ''
  stage.value = 'editor'
  setBadge('草案就绪', false)
  draftHint.value = '可直接编辑后保存，再锁定开跑。'
}

async function pollDraft(): Promise<void> {
  const id = taskId.value
  if (!id) return
  try {
    const body = await fetchDraft(id)
    if (!body) return
    if (body.status === 'session_done') {
      // 收敛完成才灌编辑器（收敛中灌入会被半成品覆盖）
      stopPoll()
      enterEditor(body)
    } else if (body.status === 'deferred') {
      // agent 缺信息挂起提问：去过程页答题，答完自动继续收敛
      stopPoll()
      setBadge('等你回答', true)
      draftHint.value = 'agent 缺信息挂起了，去过程页右侧答题，答完回这里锁定。'
    } else if (body.status === 'failed') {
      stopPoll()
      setBadge('收敛失败', false)
      draftHint.value = 'agent 收敛失败，请弃单重开表单。'
    }
  } catch (e) {
    // 下轮再试（401 已被 fetchAuth 跳走）
    if (isHandledAuth(e)) stopPoll()
  }
}

// ── 表单提交：发草案会话 → 进轮询 ──
async function onSubmit(): Promise<void> {
  if (!form.value.topic.trim()) {
    formHint.value = '主题必填'
    return
  }
  submitting.value = true
  formHint.value = '已提交，agent 收敛中…'
  try {
    taskId.value = await createDraft(form.value)
    stage.value = 'polling'
    setBadge('收敛中', true)
    startPoll()
  } catch (e) {
    const msg = errorText(e)
    if (msg) formHint.value = msg
  } finally {
    submitting.value = false
  }
}

// ── 编辑器：保存 / 锁定 ──
async function onSave(): Promise<void> {
  const id = taskId.value
  if (!id) return
  try {
    await saveDraft(id, missionMd.value, specMd.value)
    draftHint.value = '已保存。'
  } catch (e) {
    const msg = errorText(e)
    if (msg) draftHint.value = msg
  }
}

async function onLock(): Promise<void> {
  const id = taskId.value
  if (!id) return
  try {
    const url = await lockDraft(id)
    void router.push(url)
  } catch (e) {
    const msg = errorText(e)
    if (msg) draftHint.value = msg
  }
}

// ── ?task=<id> 带参恢复（去锁定入口；旧壳 resumeBoot 同构）──
onMounted(async () => {
  const tid = route.query.task
  if (typeof tid !== 'string' || !tid) return
  try {
    const body = await fetchDraft(tid)
    if (!body) {
      formHint.value = `任务不存在（${tid}）。`
      return
    }
    taskId.value = tid
    if (body.status === 'session_done') {
      enterEditor(body)
    } else if (body.status === 'drafting') {
      stage.value = 'polling'
      setBadge('收敛中', true)
      startPoll()
    } else {
      // locked/generating/deferred 等：本页无可操作，指去过程页
      formHint.value = `任务 ${tid} 当前状态 ${body.status}——去过程页查看。`
    }
  } catch (e) {
    const msg = errorText(e)
    if (msg) formHint.value = msg
  }
})
</script>

<template>
  <div class="course-form">
    <n-card v-if="stage === 'form'" class="card" size="small">
      <h2>开一门课</h2>
      <p class="sub">
        提交后 agent 把表单收敛成 MISSION.md 与课程生成规格草案回显，你在线编辑、确认锁定后开跑——开跑前方向锁死。
      </p>

      <div class="field">
        <span class="lab">课程主题 *</span>
        <n-input v-model:value="form.topic" placeholder="例：从零玩转 SQLite——单文件数据库的工程实践" />
      </div>

      <div class="field">
        <span class="lab">闸门模式 *</span>
        <div class="gate">
          <div
            class="opt"
            :class="{ sel: form.gate_mode === 'auto' }"
            @click="form.gate_mode = 'auto'"
          >
            <b>全自动</b>
            <span>跑完全程只在发布闸门停（缺信息才中途提问）</span>
          </div>
          <div
            class="opt"
            :class="{ sel: form.gate_mode === 'batch' }"
            @click="form.gate_mode = 'batch'"
          >
            <b>逐批验收</b>
            <span>每 3-4 章停下等你拍板，通过开下一批</span>
          </div>
        </div>
      </div>

      <div class="grid2">
        <div class="field">
          <span class="lab">受众</span>
          <n-input v-model:value="form.audience" placeholder="例：有编程基础的初中级开发者" />
        </div>
        <div class="field">
          <span class="lab">课程目标</span>
          <n-input v-model:value="form.goals" placeholder="例：能独立设计并调优 SQLite 应用" />
        </div>
        <div class="field">
          <span class="lab">时长</span>
          <n-input v-model:value="form.duration" placeholder="例：16 章" />
        </div>
        <div class="field">
          <span class="lab">字符阈值</span>
          <n-input v-model:value="form.char_threshold" placeholder="例：8000 有效字符/章" />
        </div>
        <div class="field">
          <span class="lab">交付格式</span>
          <n-input v-model:value="form.deliverable" placeholder="例：Markdown 课时 + 可运行示例" />
        </div>
        <div class="field">
          <span class="lab">发布权限</span>
          <n-input v-model:value="form.publish_permission" placeholder="例：站长确认后发布" />
        </div>
      </div>
      <div class="field">
        <span class="lab">停止条件</span>
        <n-input v-model:value="form.stop_conditions" placeholder="例：连续三轮 blocker 转人工" />
      </div>

      <div class="btnrow">
        <n-button type="primary" :loading="submitting" @click="onSubmit">生成任务定义草案 →</n-button>
        <span class="mini">{{ formHint }}</span>
      </div>
    </n-card>

    <n-card v-else class="card" size="small">
      <h2>
        任务定义草案
        <n-tag size="small" round bordered :class="{ live: badgeLive }">{{ badgeText }}</n-tag>
      </h2>
      <p class="sub">agent 已把你的表单收敛成两份草案，可直接编辑；锁定后写入任务表并进入过程页。</p>

      <div v-if="stage === 'polling'" class="polling-hint">
        <p class="mini">{{ draftHint || 'agent 收敛中，草案就绪后自动进编辑器…' }}</p>
        <n-button v-if="badgeText === '等你回答'" size="small" type="primary" @click="router.push(`/process/${taskId}`)">
          去过程页答题 →
        </n-button>
      </div>

      <template v-if="stage === 'editor'">
        <div class="grid2 editor">
          <div>
            <h3>MISSION.md</h3>
            <n-input v-model:value="missionMd" type="textarea" :autosize="{ minRows: 16 }" spellcheck="false" class="mono" />
          </div>
          <div>
            <h3>COURSE-GENERATION-SPEC.md</h3>
            <n-input v-model:value="specMd" type="textarea" :autosize="{ minRows: 16 }" spellcheck="false" class="mono" />
          </div>
        </div>
        <div class="btnrow">
          <n-button quaternary @click="onSave">保存编辑</n-button>
          <n-button type="primary" @click="onLock">✔ 确认锁定，开跑</n-button>
        </div>
      </template>

      <div class="btnrow"><span class="mini">{{ draftHint }}</span></div>
    </n-card>
  </div>
</template>

<style scoped>
.card h2 {
  margin: 0 0 4px;
  font-size: 20px;
  display: flex;
  align-items: center;
  gap: 10px;
}
.sub {
  color: var(--tz-muted);
  font-size: 13px;
  margin: 0 0 20px;
}
.field {
  margin-bottom: 16px;
}
.lab {
  font-size: 13px;
  color: var(--tz-muted-strong);
  margin-bottom: 7px;
  display: block;
}
.gate {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.gate .opt {
  border: 1px solid var(--tz-line);
  border-radius: 14px;
  padding: 14px 16px;
  cursor: pointer;
  background: var(--tz-surface-soft);
}
.gate .opt.sel {
  border-color: var(--tz-accent);
  background: rgba(143, 177, 255, 0.1);
}
.gate .opt b {
  display: block;
  font-size: 14px;
}
.gate .opt span {
  font-size: 12px;
  color: var(--tz-muted);
}
.grid2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 14px;
}
.editor h3 {
  font-size: 14px;
  margin: 0 0 8px;
  color: var(--tz-muted-strong);
}
.mono {
  font-family: var(--tz-font-mono);
  font-size: 12.5px;
}
.btnrow {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
  margin-top: 8px;
}
.mini {
  font-size: 12px;
  color: var(--tz-muted);
}
.live {
  color: var(--tz-accent);
  border-color: var(--tz-line-strong);
}
.polling-hint {
  display: flex;
  align-items: center;
  gap: 12px;
}
@media (max-width: 760px) {
  .gate,
  .grid2 {
    grid-template-columns: 1fr;
  }
}
</style>
