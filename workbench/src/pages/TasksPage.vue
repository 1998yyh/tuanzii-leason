<script setup lang="ts">
// 📋 任务页：筛选、回收站切换与动作后的路由编排；表格展示拆到 components/tasks。
import { computed, shallowRef, watch } from 'vue'
import { useRouter } from 'vue-router'
import { NInput, NTab, NTabs } from 'naive-ui'
import TaskTable from '../components/tasks/TaskTable.vue'
import { statusMeta } from '../domain/status'
import { useTaskList } from '../tasks/useTaskList'

const router = useRouter()
const { tasks, loading, error, activeTaskId, load, runAction } = useTaskList()
const tab = shallowRef('all')
const keyword = shallowRef('')

// 状态分组 Tab（十二态按徽章调性归四组 + 全部）
const GROUP_TABS = [
  { key: 'running', label: '进行中' },
  { key: 'deferred', label: '待站长办' },
  { key: 'done', label: '已就绪' },
  { key: 'bad', label: '异常' },
  { key: 'trash', label: '回收站' },
] as const

watch(
  tab,
  (selected) => void load(selected === 'trash'),
  { immediate: true },
)

const filtered = computed(() =>
  tasks.value.filter((t) => {
    if (tab.value === 'trash') return t.status === 'deleted'
    if (t.status === 'deleted') return false
    if (tab.value !== 'all' && statusMeta(t.status).tone !== tab.value) return false
    const kw = keyword.value.trim()
    if (kw && !t.id.includes(kw)) return false
    return true
  }),
)

async function refresh(): Promise<void> {
  await load(tab.value === 'trash')
}

async function onRetry(taskId: string): Promise<void> {
  const result = await runAction(taskId, 'retry')
  if (!result) return
  await refresh()
  if (result.action === 'draft' && result.form_url) {
    await router.push(result.form_url)
  } else if (result.process_url) {
    await router.push(result.process_url)
  }
}

async function onTrash(taskId: string): Promise<void> {
  if (await runAction(taskId, 'trash')) await refresh()
}

async function onRestore(taskId: string): Promise<void> {
  if (await runAction(taskId, 'restore')) await refresh()
}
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
    <TaskTable
      v-else
      :tasks="filtered"
      :loading="loading"
      :active-task-id="activeTaskId"
      @retry="onRetry"
      @trash="onTrash"
      @restore="onRestore"
    />
    <div v-if="!loading && !error && filtered.length === 0" class="empty">
      {{ tab === 'trash' ? '回收站为空。' : '还没有任务——去「✚ 新建课程」开一门课。' }}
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
