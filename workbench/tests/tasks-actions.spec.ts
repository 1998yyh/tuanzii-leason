import { beforeEach, describe, expect, it, vi } from 'vitest'

const { fetchAuthMock } = vi.hoisted(() => ({ fetchAuthMock: vi.fn() }))

vi.mock('../src/auth/fetch', () => ({ fetchAuth: fetchAuthMock }))

import { restoreTask, retryTask, trashTask } from '../src/api/tasks'

describe('任务重试与回收站请求', () => {
  beforeEach(() => fetchAuthMock.mockReset())

  it('将失败任务重试，并返回后端决定的新尝试', async () => {
    fetchAuthMock.mockResolvedValue(new Response(JSON.stringify({ task_id: 'course-new', action: 'draft' })))

    await expect(retryTask('course-old')).resolves.toEqual({ task_id: 'course-new', action: 'draft' })
    expect(fetchAuthMock).toHaveBeenCalledWith('/api/tasks/course-old/retry', { method: 'POST' })
  })

  it('将任务移入回收站或恢复，两个动作都是受保护的 POST', async () => {
    fetchAuthMock.mockResolvedValue(new Response(JSON.stringify({ status: 'deleted' })))
    await expect(trashTask('course-old')).resolves.toEqual({ status: 'deleted' })

    fetchAuthMock.mockResolvedValue(new Response(JSON.stringify({ status: 'failed' })))
    await expect(restoreTask('course-old')).resolves.toEqual({ status: 'failed' })
    expect(fetchAuthMock).toHaveBeenLastCalledWith('/api/tasks/course-old/restore', { method: 'POST' })
  })
})
