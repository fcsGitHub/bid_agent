import client from './client'
import type { ApiResponse, TaskRecord } from '../types'

export async function triggerGenerate(
  projectId: string,
  options: { template_file?: string; outline_file?: string } = {}
): Promise<string> {
  const res = await client.post<ApiResponse<{ task_id: string }>>(
    `/tasks/generate/${projectId}`,
    options
  )
  return res.data.data.task_id
}

export async function triggerReview(
  projectId: string,
  options: { bid_file?: string; review_rules_file?: string } = {}
): Promise<string> {
  const res = await client.post<ApiResponse<{ task_id: string }>>(
    `/tasks/review/${projectId}`,
    options
  )
  return res.data.data.task_id
}

export async function triggerPpt(
  projectId: string,
  options: { bid_file?: string; ppt_template_file?: string; page_limit?: number } = {}
): Promise<string> {
  const res = await client.post<ApiResponse<{ task_id: string }>>(
    `/tasks/ppt/${projectId}`,
    options
  )
  return res.data.data.task_id
}

export async function getTask(taskId: string): Promise<TaskRecord> {
  const res = await client.get<ApiResponse<TaskRecord>>(`/tasks/${taskId}`)
  return res.data.data
}

export async function listTasks(projectId: string): Promise<TaskRecord[]> {
  const res = await client.get<ApiResponse<TaskRecord[]>>(`/tasks/project/${projectId}`)
  return res.data.data
}
