import client from './client'
import type { ApiResponse, ProjectProfile } from '../types'

export interface CreateProjectPayload {
  project_name: string
  bidder_name: string
  tender_org: string
  project_type: string
  budget?: string
  deadline?: string
  requirements?: string
}

export async function createProject(payload: CreateProjectPayload): Promise<ProjectProfile> {
  const res = await client.post<ApiResponse<ProjectProfile>>('/projects', payload)
  return res.data.data
}

export async function listProjects(): Promise<ProjectProfile[]> {
  const res = await client.get<ApiResponse<ProjectProfile[]>>('/projects')
  return res.data.data
}

export async function getProject(projectId: string): Promise<ProjectProfile> {
  const res = await client.get<ApiResponse<ProjectProfile>>(`/projects/${projectId}`)
  return res.data.data
}
