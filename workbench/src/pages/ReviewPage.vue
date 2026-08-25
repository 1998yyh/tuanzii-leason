<script setup lang="ts">
// 批次验收页：批次报告（质检/章节/NOTES 衔接约束）+ 站长拍板（放行续跑 / 带评语打回）
// 语义对齐旧壳 review.html：deferred 才出拍板卡；打回评语必填；操作后 1.5s 重载
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NCard, NInput, NTag } from 'naive-ui'
import { actOnBatch, fetchBatches, type BatchesBody } from '../api/batches'
import { errorText } from '../auth/fetch'
import { tokens } from '../theme/tokens'

const route = useRoute()
const router = useRouter()
const taskId = computed(() => route.params.id as string)

const body = ref<BatchesBody | null>(null)
const loading = ref(true)
const error = ref('')
const comment = ref('')
const hint = ref('')
const acting = ref(false)

// deferred = 有批待拍板（旧壳 pendingReview 同语义）
const pendingReview = computed(() => body.value?.status === 'deferred')

onMounted(load)

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    body.value = await fetchBatches(taskId.value)
  } catch (e) {
    const msg = errorText(e)
    if (msg) error.value = msg
  } finally {
    loading.value = false
  }
}

async function act(kind: 'approve' | 'reject'): Promise<void> {
  hint.value = ''
  if (kind === 'reject' && !comment.value.trim()) {
    hint.value = '打回必须写评语。'
    return
  }
  acting.value = true
  try {
    await actOnBatch(taskId.value, kind, kind === 'reject' ? comment.value.trim() : undefined)
    hint.value = kind === 'approve' ? '已放行，续跑中…' : '已打回，重做中…'
    setTimeout(load, 1500) // 旧壳同节奏：1.5s 后重载看新状态
  } catch (e) {
    const msg = errorText(e)
    if (msg) hint.value = msg
  } finally {
    acting.value = false
  }
}
</script>

<template>
  <div class="review-page">
    <div class="pagebar">
      <span class="mini">任务 {{ taskId }}</span>
      <n-tag v-if="body" size="small" round bordered :class="body.status === 'deferred' ? 'warn' : 'ok'">
        {{ body.status }}{{ body.gate_mode ? ` · ${body.gate_mode}` : '' }}
      </n-tag>
    </div>

    <div v-if="loading" class="empty">加载中…</div>
    <div v-else-if="error" class="empty">{{ error }}</div>

    <template v-else-if="body">
      <n-card v-for="b in body.batches" :key="b.batch" size="small" class="batch">
        <h3>
          第 {{ b.batch + 1 }} 批
          <n-tag v-if="b.quality?.verdict" size="small" round bordered :class="b.quality.verdict === 'pass' ? 'ok' : 'bad'">
            {{ b.quality.verdict }}
          </n-tag>
          <n-tag size="small" round bordered :class="b.state === 'done' ? 'ok' : ''">
            {{ b.state === 'done' ? '已完成' : '待生产' }}
          </n-tag>
        </h3>
        <div class="chs">
          {{ b.chapters.map((c) => `第 ${c.num} 章 · ${c.title}`).join('　｜　') }}
        </div>
        <div v-if="b.quality?.verdict" class="qc">
          phase-1：{{ b.quality.verdict }} · contentHash
          <span class="mini mono">{{ (b.quality.content_hash ?? '').slice(0, 12) }}</span>
        </div>
        <div v-else class="qc mini">尚无质检结果</div>
      </n-card>

      <n-card size="small" class="batch">
        <h3>NOTES 尾部（未决衔接约束 / 验收评语）</h3>
        <div class="notes">{{ body.notes_tail || '（空）' }}</div>
      </n-card>

      <n-card v-if="pendingReview" size="small" class="batch">
        <h3>站长拍板</h3>
        <p class="sub">放行 = 从 checkpoint 续跑下批（全批完成则收尾 generated）；打回 = 评语写入 NOTES.md、该批带反馈重做。</p>
        <n-input
          v-model:value="comment"
          type="textarea"
          :autosize="{ minRows: 3 }"
          placeholder="打回评语（必填，写入 NOTES 供重做读取）：例——第 3 章示例缺 Windows 说明，补一段。"
        />
        <div class="btnrow">
          <n-button type="primary" :loading="acting" @click="act('approve')">✔ 通过，开下一批</n-button>
          <n-button :color="tokens.warn" :loading="acting" @click="act('reject')">↩ 带评语打回</n-button>
          <n-button quaternary @click="router.push(`/process/${taskId}`)">看过程页 →</n-button>
          <span class="mini">{{ hint }}</span>
        </div>
      </n-card>

      <n-card v-else size="small" class="batch">
        <span class="mini">
          当前状态 {{ body.status }}——无待验收批（生成中/已收尾/转人工）。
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
.batch {
  margin-bottom: 12px;
}
.batch h3 {
  margin: 0 0 8px;
  font-size: 15px;
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}
.chs {
  font-size: 13px;
  color: var(--tz-muted-strong);
  margin-bottom: 6px;
}
.qc {
  font-size: 12.5px;
  margin-bottom: 4px;
}
.sub {
  color: var(--tz-muted);
  font-size: 13px;
  margin: 0 0 12px;
}
.notes {
  border: 1px dashed var(--tz-line);
  border-radius: 12px;
  padding: 12px 14px;
  font-size: 12.5px;
  color: var(--tz-muted-strong);
  white-space: pre-wrap;
  max-height: 200px;
  overflow: auto;
}
.btnrow {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
  margin-top: 10px;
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
