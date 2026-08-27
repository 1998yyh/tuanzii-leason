// 任务状态展示映射（与旧壳 home STATUS_META 十二态逐条一致：label / 徽章调性 / 操作链接）
// 红线：终态判定以服务端 terminal 字段/end 帧为唯一真相源——本表只做展示，不做终态判断
export type BadgeTone = 'running' | 'deferred' | 'done' | 'bad'

export interface StatusMeta {
  label: string
  tone: BadgeTone
  links: readonly string[]
}

export const STATUS_META: Record<string, StatusMeta> = {
  drafting: { label: '收敛任务定义中', tone: 'running', links: [] },
  session_done: { label: '草案就绪·待锁定', tone: 'deferred', links: ['edit'] },
  locked: { label: '已锁定', tone: 'deferred', links: ['process'] },
  generating: { label: '生成中', tone: 'running', links: ['process'] },
  deferred: { label: '等站长验收/答题', tone: 'deferred', links: ['process', 'review'] },
  generated: { label: '已生成·待过闸门', tone: 'done', links: ['gate', 'preview'] },
  gated: { label: '闸门已放行·可发布', tone: 'done', links: ['gate', 'preview'] },
  published: { label: '已发布上线', tone: 'done', links: ['process', 'preview'] },
  needs_human: { label: '转人工介入', tone: 'bad', links: ['process'] },
  failed: { label: '失败', tone: 'bad', links: ['process'] },
  deleted: { label: '回收站', tone: 'bad', links: [] },
  running: { label: '会话进行中', tone: 'running', links: ['process'] },
  completed: { label: '完成', tone: 'done', links: ['process'] },
}

// 未知状态防御（旧壳 fallback：[t.status, "", ["process"]]）——归 running：未进词表即当还活着
export const statusMeta = (status: string): StatusMeta =>
  STATUS_META[status] ?? { label: status, tone: 'running', links: ['process'] }

// 操作链接显示名（旧壳 NAMES 一致）
export const LINK_NAMES: Record<string, string> = {
  process: '过程页',
  review: '批次验收',
  gate: '发布闸门',
  edit: '去锁定',
  preview: '预览课程',
}

// 链接目标：preview 新窗口外链不进 SPA；edit 带参回新建页；其余进详情页
export function linkTarget(kind: string, taskId: string): { to: string; external: boolean } {
  if (kind === 'preview') return { to: `/preview/${taskId}/`, external: true }
  if (kind === 'edit') return { to: `/course/new?task=${taskId}`, external: false }
  return { to: `/${kind}/${taskId}`, external: false }
}
