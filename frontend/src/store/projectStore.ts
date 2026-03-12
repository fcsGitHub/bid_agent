import { create } from 'zustand'
import type { ProjectProfile } from '../types'

interface ProjectStore {
  currentProject: ProjectProfile | null
  projects: ProjectProfile[]
  setCurrentProject: (project: ProjectProfile | null) => void
  setProjects: (projects: ProjectProfile[]) => void
  addProject: (project: ProjectProfile) => void
}

export const useProjectStore = create<ProjectStore>((set) => ({
  currentProject: null,
  projects: [],
  setCurrentProject: (project) => set({ currentProject: project }),
  setProjects: (projects) => set({ projects }),
  addProject: (project) =>
    set((state) => ({ projects: [...state.projects, project] })),
}))
