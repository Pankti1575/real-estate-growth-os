/**
 * Mirrors backend app/modules/projects/schemas.py. Keep the two in sync.
 * Status-like values are UPPER_SNAKE_CASE on the wire (SRS 2.4); labels are for the screen only.
 */
import type { PageQuery } from '@/api/types'

export type ProjectType = 'RESIDENTIAL' | 'COMMERCIAL' | 'PLOTTED' | 'MIXED_USE'
export type ProjectStatus = 'UPCOMING' | 'UNDER_CONSTRUCTION' | 'READY_TO_MOVE' | 'COMPLETED'

export interface Project {
  id: string
  name: string
  code: string
  project_type: ProjectType
  status: ProjectStatus
  rera_number: string
  description: string | null
  address_line: string | null
  city: string
  state: string
  pincode: string | null
  latitude: string | null
  longitude: string | null
  total_land_area_acres: string | null
  amenities: string[]
  launch_date: string | null
  possession_date: string | null
  is_archived: boolean
  created_at: string
  updated_at: string
}

export type ProjectInput = Omit<Project, 'id' | 'is_archived' | 'created_at' | 'updated_at'>

export interface ProjectQuery extends PageQuery {
  search?: string
  project_type?: ProjectType
  status?: ProjectStatus
  city?: string
  include_archived?: boolean
}

export const PROJECT_TYPE_OPTIONS: { value: ProjectType; label: string }[] = [
  { value: 'RESIDENTIAL', label: 'Residential' },
  { value: 'COMMERCIAL', label: 'Commercial' },
  { value: 'PLOTTED', label: 'Plotted development' },
  { value: 'MIXED_USE', label: 'Mixed use' },
]

export const PROJECT_STATUS_OPTIONS: { value: ProjectStatus; label: string }[] = [
  { value: 'UPCOMING', label: 'Upcoming' },
  { value: 'UNDER_CONSTRUCTION', label: 'Under construction' },
  { value: 'READY_TO_MOVE', label: 'Ready to move' },
  { value: 'COMPLETED', label: 'Completed' },
]

export const STATUS_SEVERITY: Record<ProjectStatus, 'info' | 'warn' | 'success' | 'secondary'> = {
  UPCOMING: 'info',
  UNDER_CONSTRUCTION: 'warn',
  READY_TO_MOVE: 'success',
  COMPLETED: 'secondary',
}
