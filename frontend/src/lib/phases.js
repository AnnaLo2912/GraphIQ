export const PHASES = [
  { id: 0, title: 'Project setup (frontend/backend split)', status: 'done' },
  { id: 1, title: 'Knowledge graphs in Neo4j (schema + traversal)', status: 'done' },
  { id: 2, title: 'PDF ingestion with page provenance', status: 'done' },
  { id: 3, title: 'Word-based chunking with overlap', status: 'done' },
  { id: 4, title: 'Entity + relationship extraction (Gemma)', status: 'done' },
  { id: 5, title: 'Build knowledge graph in Neo4j', status: 'done' },
  { id: 6, title: 'Graph retrieval', status: 'done' },
  { id: 7, title: 'GraphRAG generation', status: 'done' },
  { id: 8, title: 'Embeddings + Chroma', status: 'done' },
  { id: 9, title: 'Traditional vector RAG', status: 'done' },
  { id: 10, title: 'Hybrid RAG', status: 'done' },
  { id: 11, title: 'FastAPI routes', status: 'done' },
  { id: 12, title: 'Complete React frontend', status: 'done' },
  { id: 13, title: 'Evaluation / benchmarking', status: 'done' },
]

export const doneCount = PHASES.filter((p) => p.status === 'done').length
