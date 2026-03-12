import client from './client'
import type { ApiResponse } from '../types'

export type FileType = 'template' | 'outline' | 'knowledge' | 'bid' | 'ppt_template' | 'review_rules'

export async function uploadFile(
  projectId: string,
  file: File,
  fileType: FileType
): Promise<{ filename: string; file_type: string; size: number }> {
  const form = new FormData()
  form.append('file', file)
  form.append('file_type', fileType)
  const res = await client.post<ApiResponse<{ filename: string; file_type: string; size: number }>>(
    `/files/upload/${projectId}`,
    form,
    { headers: { 'Content-Type': 'multipart/form-data' } }
  )
  return res.data.data
}

export async function listFiles(projectId: string): Promise<string[]> {
  const res = await client.get<ApiResponse<string[]>>(`/files/list/${projectId}`)
  return res.data.data
}

export function downloadUrl(projectId: string, filename: string): string {
  return `/api/v1/files/download/${projectId}/${filename}`
}
