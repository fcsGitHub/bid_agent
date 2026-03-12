import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import AppLayout from './components/AppLayout'
import ProjectCreate from './pages/ProjectCreate'
import FileUpload from './pages/FileUpload'
import TaskExecute from './pages/TaskExecute'
import ResultDownload from './pages/ResultDownload'
import ReviewReport from './pages/ReviewReport'

export default function App() {
  return (
    <BrowserRouter>
      <AppLayout>
        <Routes>
          <Route path="/" element={<ProjectCreate />} />
          <Route path="/files" element={<FileUpload />} />
          <Route path="/tasks" element={<TaskExecute />} />
          <Route path="/results" element={<ResultDownload />} />
          <Route path="/review" element={<ReviewReport />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppLayout>
    </BrowserRouter>
  )
}
