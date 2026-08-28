import { Routes, Route, Navigate } from 'react-router-dom'
import Dashboard from './pages/Dashboard.jsx'
import Documents from './pages/Documents.jsx'
import Query from './pages/Query.jsx'
import KnowledgeGraph from './pages/KnowledgeGraph.jsx'
import Evaluation from './pages/Evaluation.jsx'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Dashboard />} />
      <Route path="/documents" element={<Documents />} />
      <Route path="/query" element={<Query />} />
      <Route path="/graph" element={<KnowledgeGraph />} />
      <Route path="/evaluation" element={<Evaluation />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
