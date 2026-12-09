/** Calls to /api/v1/projects. One function per backend endpoint - no UI logic here. */
import { http } from '@/api/http'
import type { Page } from '@/api/types'

import type { Project, ProjectInput, ProjectQuery } from './types'

/** Drop empty filters so the URL stays clean (?search=&status= would be sent otherwise). */
function cleanParams(query: ProjectQuery): ProjectQuery {
  return Object.fromEntries(
    Object.entries(query).filter(
      ([, value]) => value !== undefined && value !== null && value !== '',
    ),
  ) as ProjectQuery
}

export async function listProjects(query: ProjectQuery = {}): Promise<Page<Project>> {
  const { data } = await http.get<Page<Project>>('/projects', { params: cleanParams(query) })
  return data
}

export async function getProject(id: string): Promise<Project> {
  const { data } = await http.get<Project>(`/projects/${id}`)
  return data
}

export async function createProject(input: ProjectInput): Promise<Project> {
  const { data } = await http.post<Project>('/projects', input)
  return data
}

export async function updateProject(id: string, changes: Partial<ProjectInput>): Promise<Project> {
  const { data } = await http.patch<Project>(`/projects/${id}`, changes)
  return data
}

export async function archiveProject(id: string): Promise<void> {
  await http.delete(`/projects/${id}`)
}
