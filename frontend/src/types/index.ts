export interface ProjectProfile {
  project_id: string
  project_name: string
  bidder_name: string
  tender_org: string
  project_type: string
  budget?: string
  deadline?: string
  requirements?: string
}

export interface TaskRecord {
  task_id: string
  project_id: string
  workflow: string
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled'
  progress: number
  current_step?: string
  error?: string
  result?: Record<string, unknown>
  created_at: string
  updated_at: string
}

export interface ReviewIssue {
  issue_id: string
  section_id: string
  checker: string
  severity: 'fatal' | 'major' | 'minor'
  description: string
  suggestion: string
}

export interface ReviewReport {
  report_id: string
  task_id: string
  project_id: string
  total_issues: number
  fatal_count: number
  major_count: number
  minor_count: number
  issues: ReviewIssue[]
  created_at: string
}

export interface SlideSpec {
  slide_index: number
  layout_name: string
  title: string
  body_points: string[]
  has_table: boolean
  table_data: string[][] | null
  speaker_notes: string
  source_section_id: string
}

export interface ApiResponse<T> {
  success: boolean
  data: T
  message?: string
}

export interface TaskProgress {
  task_id: string
  status: TaskRecord['status']
  progress: number
  current_step?: string
  error?: string
  result?: Record<string, unknown>
}
