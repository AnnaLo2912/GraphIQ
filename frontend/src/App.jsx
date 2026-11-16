import { Routes, Route, Navigate } from 'react-router-dom'
import AppShell from '@/components/layout/AppShell.jsx'
import Dashboard from '@/pages/Dashboard.jsx'
import Documents from '@/pages/Documents.jsx'
import Query from '@/pages/Query.jsx'
import KnowledgeGraph from '@/pages/KnowledgeGraph.jsx'
import Benchmark from '@/pages/Benchmark.jsx'

export default function App() {
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/documents" element={<Documents />} />
        <Route path="/query" element={<Query />} />
        <Route path="/graph" element={<KnowledgeGraph />} />
        <Route path="/benchmark" element={<Benchmark />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  )
}
