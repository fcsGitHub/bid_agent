import { useEffect } from 'react'
import { useProjectStore } from '../store/projectStore'
import { listProjects } from '../api/projects'

export function useProject() {
  const { currentProject, projects, setCurrentProject, setProjects, addProject } =
    useProjectStore()

  useEffect(() => {
    listProjects().then(setProjects).catch(console.error)
  }, [setProjects])

  return { currentProject, projects, setCurrentProject, addProject }
}
