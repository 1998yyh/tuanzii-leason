<script setup lang="ts">
// 任务表的纯展示层：父级提供数据和动作，单元格不直接请求 API。
import { computed, h } from 'vue'
import { NDataTable, NTag } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import type { TaskItem } from '../../api/tasks'
import { statusMeta, type BadgeTone } from '../../domain/status'
import { tokens } from '../../theme/tokens'
import TaskActionsCell from './TaskActionsCell.vue'

interface Props {
  tasks: TaskItem[]
  loading: boolean
  activeTaskId: string | null
}

interface Emits {
  retry: [taskId: string]
  trash: [taskId: string]
  restore: [taskId: string]
}

const props = defineProps<Props>()
const emit = defineEmits<Emits>()

const TONE_COLOR: Record<BadgeTone, string> = {
  running: tokens.accent,
  deferred: tokens.warn,
  done: tokens.ok,
  bad: tokens.bad,
}

function formatTime(raw?: string | null): string {
  return raw ? raw.replace('T', ' ').slice(0, 16) : ''
}

const columns = computed<DataTableColumns<TaskItem>>(() => [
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
    title: '重试来源',
    key: 'retry_of',
    width: 150,
    render: (row) =>
      h('span', { style: `color:${tokens.muted};font-size:12px;` }, row.retry_of ?? ''),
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
    key: 'actions',
    width: 330,
    render: (row) =>
      h(TaskActionsCell, {
        task: row,
        activeTaskId: props.activeTaskId,
        onRetry: (taskId: string) => emit('retry', taskId),
        onTrash: (taskId: string) => emit('trash', taskId),
        onRestore: (taskId: string) => emit('restore', taskId),
      }),
  },
])
</script>

<template>
  <n-data-table
    :columns="columns"
    :data="tasks"
    :loading="loading"
    size="small"
    striped
    :single-line="false"
    max-height="calc(100vh - 170px)"
  />
</template>
