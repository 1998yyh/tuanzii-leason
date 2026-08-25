<script setup lang="ts">
// 📋 任务页：高密度表格（替代旧壳卡片堆）——状态 Tab 过滤 + 关键词搜索 + 操作列按状态直达
// 功能清单来源：旧壳 home 任务 tab（STATUS_META / 倒序 / 链接规则）；表格化形态经 0006 原型站长验收
import { computed, h, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NDataTable, NInput, NTab, NTag, NTabs } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { fetchTasks, type TaskItem } from '../api/tasks'
import { LINK_NAMES, linkTarget, statusMeta, type BadgeTone } from '../domain/status'
import { tokens } from '../theme/tokens'
import { errorText } from '../auth/fetch'

const router = useRouter()
const tasks = ref<TaskItem[]>([])
const loading = ref(true)
const error = ref('')
const tab = ref('all')
const keyword = ref('')

// 状态分组 Tab（十二态按徽章调性归四组 + 全部）
const GROUP_TABS = [
  { key: 'running', label: '进行中' },
  { key: 'deferred', label: '待站长办' },
  { key: 'done', label: '已就绪' },
  { key: 'bad', label: '异常' },
] as const

const TONE_COLOR: Record<BadgeTone, string> = {
  running: tokens.accent,
  deferred: tokens.warn,
  done: tokens.ok,
  bad: tokens.bad,
}

onMounted(load)

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    // 旧壳语义：倒序展示，新任务在前
    tasks.value = (await fetchTasks()).slice().reverse()
  } catch (e) {
    const msg = errorText(e)
    if (msg) error.value = msg
  } finally {
    loading.value = false
  }
}

const filtered = computed(() =>
  tasks.value.filter((t) => {
    if (tab.value !== 'all' && statusMeta(t.status).tone !== tab.value) return false
    const kw = keyword.value.trim()
    if (kw && !t.id.includes(kw)) return false
    return true
  }),
)

function formatTime(raw?: string | null): string {
  if (!raw) return ''
  // SQLite 时间戳截短到分钟（表格密度优先）
  return raw.replace('T', ' ').slice(0, 16)
}

const columns: DataTableColumns<TaskItem> = [
  {
    title: '状态',
    key: 'status',
    width: 170,
    render: (row) => {
      const meta = statusMeta(row.status)
      const color = TONE_COLOR[meta.tone]
      return h(
        NTag,
        { size: 'small', round: true, bordered: true, style: `color:${color};border-color:${color}66;` },
        () => meta.label,
      )
    },
  },
  {
    title: '任务',
    key: 'id',
    render: (row) =>
      h('span', { style: `font-family:${tokens.fontMono};font-size:12.5px;` }, row.id),
  },
  {
    title: '模式',
    key: 'gate_mode',
    width: 90,
    render: (row) =>
      h('span', { style: `color:${tokens.muted};font-size:12.5px;` }, row.gate_mode ?? ''),
  },
  {
    title: '创建',
    key: 'created_at',
    width: 110,
    render: (row) =>
      h('span', { style: `color:${tokens.muted};font-size:12.5px;` }, formatTime(row.created_at)),
  },
  {
    title: '操作',
    key: 'links',
    width: 230,
    render: (row) =>
      h(
        'div',
        { style: 'display:flex;gap:12px;flex-wrap:wrap;' },
        statusMeta(row.status).links.map((kind) => {
          const { to, external } = linkTarget(kind, row.id)
          return h(
            'a',
            {
              href: to,
              target: external ? '_blank' : undefined,
              rel: external ? 'noopener' : undefined,
              style: `color:${tokens.accent};font-size:12.5px;text-decoration:none;`,
              onClick: (e: MouseEvent) => {
                if (external) return // 外链放行浏览器默认（新窗口）
                e.preventDefault()
                void router.push(to)
              },
            },
            `${LINK_NAMES[kind] ?? kind} →`,
          )
        }),
      ),
  },
]
</script>

<template>
  <div class="tasks-page">
    <div class="toolbar">
      <n-tabs v-model:value="tab" type="line" size="small" style="flex: 1">
        <n-tab name="all" label="全部" />
        <n-tab v-for="g in GROUP_TABS" :key="g.key" :name="g.key" :label="g.label" />
      </n-tabs>
      <n-input
        v-model:value="keyword"
        size="small"
        placeholder="搜任务 ID…"
        style="width: 200px"
        clearable
      />
    </div>

    <div v-if="error" class="empty">{{ error }}</div>
    <n-data-table
      v-else
      :columns="columns"
      :data="filtered"
      :loading="loading"
      size="small"
      striped
      :single-line="false"
      max-height="calc(100vh - 170px)"
    />
    <div v-if="!loading && !error && filtered.length === 0" class="empty">
      还没有任务——去「✚ 新建课程」开一门课。
    </div>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 12px;
}
.empty {
  padding: 30px;
  text-align: center;
  color: var(--tz-muted);
}
</style>
