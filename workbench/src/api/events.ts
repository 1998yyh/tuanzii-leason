import { fetchAuth } from '../auth/fetch'
import type { StreamEvent } from '../sse/useEventStream'

// 过程页数据域 API 薄封装（纯 fetchAuth 调用，无状态；契约对齐旧壳 process.html）
export interface EventsHistory {
  events: StreamEvent[]
  terminal: boolean // 终态判定以服务端此字段为唯一真相源（前端不自带词表）
  task?: { status?: string }
}

export async function fetchEvents(taskId: string): Promise<EventsHistory> {
  const resp = await fetchAuth(`/api/tasks/${encodeURIComponent(taskId)}/events`)
  if (!resp.ok) throw new Error(`加载事件失败（${resp.status}）`)
  return (await resp.json()) as EventsHistory
}

// ── 站长提问（agent 挂起等待回答）──
export interface AskOption {
  label?: string
}
export interface AskQuestion {
  question?: string
  options?: (string | AskOption)[]
  allow_free?: boolean
  allowFree?: boolean
}
export interface QuestionsBody {
  open?: { id: string; payload?: AskQuestion[] } | null
}

export async function fetchQuestions(taskId: string): Promise<QuestionsBody> {
  const resp = await fetchAuth(`/api/tasks/${encodeURIComponent(taskId)}/questions`)
  if (!resp.ok) throw new Error(`加载提问失败（${resp.status}）`)
  return (await resp.json()) as QuestionsBody
}

// 提交答案：answers 与问题按下标对齐（选中项 / 自由文本 / null 三态）
export async function answerQuestion(taskId: string, questionId: string, answers: (string | null)[]): Promise<void> {
  const resp = await fetchAuth(
    `/api/tasks/${encodeURIComponent(taskId)}/questions/${encodeURIComponent(questionId)}/answer`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ answers }),
    },
  )
  if (!resp.ok) throw new Error(`提交失败（${resp.status}）`)
}
