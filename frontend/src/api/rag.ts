import client from './client'
import type { ApiResponse } from '../types'

export async function buildIndex(projectId: string): Promise<string> {
  const res = await client.post<ApiResponse<{ task_id: string }>>(`/rag/build/${projectId}`)
  return res.data.data.task_id
}

export async function queryIndex(
  projectId: string,
  query: string,
  topK = 5
): Promise<Array<{ text: string; score: number; source: string }>> {
  const res = await client.post<
    ApiResponse<Array<{ text: string; score: number; source: string }>>
  >(`/rag/query/${projectId}`, { query, top_k: topK })
  return res.data.data
}
