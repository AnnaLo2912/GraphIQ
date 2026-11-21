import { X, Database, Tag, Link2, FileText, ArrowRight } from 'lucide-react'
import { Badge } from '@/components/ui/badge'

const TYPE_BADGES = {
  Entity: 'bg-[#F5A384] text-[#2D1810]',
  Chunk: 'bg-[#E066A6] text-white',
  Document: 'bg-[#4DD0E1] text-[#004D40]',
}

export default function Neo4jInspector({ selected, onClose }) {
  if (!selected) return null

  const { type, data } = selected
  const isNode = type === 'node'

  return (
    <div className="absolute right-4 top-4 bottom-4 w-80 md:w-96 rounded-xl border border-slate-700/80 bg-[#161b22]/95 backdrop-blur-md p-4 shadow-2xl z-20 flex flex-col overflow-hidden text-slate-200 animate-in fade-in slide-in-from-right-4 duration-200">
      {/* Header */}
      <div className="flex items-center justify-between pb-3 border-b border-slate-700/60">
        <div className="flex items-center gap-2">
          {isNode ? (
            <Database className="size-4 text-sky-400" />
          ) : (
            <Link2 className="size-4 text-emerald-400" />
          )}
          <span className="text-xs font-bold uppercase tracking-wider text-slate-300">
            {isNode ? 'Node Details' : 'Relationship'}
          </span>
        </div>
        <button
          onClick={onClose}
          className="rounded-lg p-1 text-slate-400 hover:text-white hover:bg-slate-700/50 transition-colors"
        >
          <X className="size-4" />
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto py-3 space-y-4 text-xs">
        {isNode ? (
          <>
            {/* Label & Type */}
            <div>
              <span className="text-[10px] uppercase font-bold tracking-wider text-slate-400">
                Label / Name
              </span>
              <p className="mt-1 text-sm font-semibold text-white break-words">
                {data.label}
              </p>
              <div className="mt-2">
                <span
                  className={`inline-block rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                    TYPE_BADGES[data.type] || 'bg-slate-700 text-slate-200'
                  }`}
                >
                  :{data.type}
                </span>
              </div>
            </div>

            {/* Element ID */}
            {data.id && (
              <div>
                <span className="text-[10px] uppercase font-bold tracking-wider text-slate-400">
                  Element ID
                </span>
                <p className="mt-0.5 font-mono text-[11px] text-slate-300 break-all bg-slate-900/60 p-1.5 rounded border border-slate-800">
                  {data.id}
                </p>
              </div>
            )}

            {/* Properties */}
            {data.properties && Object.keys(data.properties).length > 0 && (
              <div>
                <span className="text-[10px] uppercase font-bold tracking-wider text-slate-400">
                  Properties
                </span>
                <div className="mt-1 space-y-1.5 bg-slate-900/80 p-2.5 rounded-lg border border-slate-800">
                  {Object.entries(data.properties).map(([k, v]) => (
                    <div key={k} className="flex flex-col gap-0.5">
                      <span className="text-[10px] text-slate-400 font-mono">{k}:</span>
                      <span className="text-slate-200 font-mono text-[11px] break-words">
                        {typeof v === 'object' ? JSON.stringify(v) : String(v)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        ) : (
          /* Edge Details */
          <>
            <div>
              <span className="text-[10px] uppercase font-bold tracking-wider text-slate-400">
                Type
              </span>
              <p className="mt-1 font-mono text-sm font-bold text-amber-300">
                [:{data.relation}]
              </p>
            </div>

            <div className="space-y-3 bg-slate-900/80 p-3 rounded-lg border border-slate-800">
              <div>
                <span className="text-[10px] text-slate-400">Source:</span>
                <p className="font-semibold text-slate-200 text-xs mt-0.5">
                  {data.sourceLabel || 'Source Node'}
                </p>
              </div>

              <div className="flex justify-center text-slate-500">
                <ArrowRight className="size-4 text-emerald-400" />
              </div>

              <div>
                <span className="text-[10px] text-slate-400">Target:</span>
                <p className="font-semibold text-slate-200 text-xs mt-0.5">
                  {data.targetLabel || 'Target Node'}
                </p>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Footer Info */}
      <div className="pt-2 border-t border-slate-700/60 flex items-center justify-between text-[10px] text-slate-400">
        <span>Neo4j AuraDB</span>
        <span className="font-mono">Seminar_GraphRag</span>
      </div>
    </div>
  )
}
