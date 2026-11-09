import { useRef, useState } from 'react'
import {
  CheckCircle2,
  FileText,
  RefreshCw,
  ScanLine,
  Upload,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import {
  EmptyState,
  ErrorAlert,
  NotReadyAlert,
} from '@/components/common/EmptyState.jsx'
import useAsync from '@/hooks/useAsync.js'
import { ingestDocuments, listDocuments, uploadDocument } from '@/services/api.js'

function UploadDialog({ open, onOpenChange, onUploaded }) {
  const inputRef = useRef(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [done, setDone] = useState(null)

  const submit = async (file) => {
    if (!file) return
    setBusy(true)
    setError(null)
    setDone(null)
    try {
      const res = await uploadDocument(file)
      setDone(res?.filename ?? file.name)
      onUploaded?.()
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Upload paper</DialogTitle>
          <DialogDescription>
            PDFs are stored under <span className="font-mono">data/raw/</span> and
            processed by the Stage&nbsp;0 pipeline until Phase 11 ingestion lands.
          </DialogDescription>
        </DialogHeader>

        <div
          className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-card/40 px-6 py-10 text-center"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault()
            submit(e.dataTransfer.files?.[0])
          }}
        >
          <Upload className="size-6 text-muted-foreground" />
          <p className="mt-3 text-sm font-medium">Drag &amp; drop a PDF here</p>
          <p className="mt-1 text-xs text-muted-foreground">or</p>
          <Button
            variant="outline"
            size="sm"
            className="mt-3"
            disabled={busy}
            onClick={() => inputRef.current?.click()}
          >
            {busy ? 'Uploading…' : 'Browse files'}
          </Button>
          <input
            ref={inputRef}
            type="file"
            accept="application/pdf"
            className="hidden"
            onChange={(e) => submit(e.target.files?.[0])}
          />
        </div>

        {done && (
          <Alert className="border-emerald-500/30 bg-emerald-500/10">
            <CheckCircle2 className="size-4 text-emerald-400" />
            <AlertTitle>Uploaded {done}</AlertTitle>
            <AlertDescription>
              Run extraction, then graph building, from{' '}
              <span className="font-mono">backend/scripts/</span> to index it.
            </AlertDescription>
          </Alert>
        )}
        <ErrorAlert error={error} title="Upload failed" />

        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            Close
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export default function Documents() {
  const [uploadOpen, setUploadOpen] = useState(false)
  const [ingestBusy, setIngestBusy] = useState(false)
  const [ingestResult, setIngestResult] = useState(null)
  const [ingestError, setIngestError] = useState(null)
  const docsQuery = useAsync(listDocuments, [])

  const runIngest = async () => {
    setIngestBusy(true)
    setIngestError(null)
    setIngestResult(null)
    try {
      setIngestResult(await ingestDocuments())
      docsQuery.run()
    } catch (err) {
      setIngestError(err)
    } finally {
      setIngestBusy(false)
    }
  }

  const docs = docsQuery.data?.documents ?? []

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold tracking-tight">Documents</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Research papers in the corpus, their chunking and indexing state.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={runIngest} disabled={ingestBusy}>
            <RefreshCw className={ingestBusy ? 'size-4 animate-spin' : 'size-4'} />
            {ingestBusy ? 'Ingesting…' : 'Re-run pipeline'}
          </Button>
          <Button onClick={() => setUploadOpen(true)}>
            <Upload className="size-4" /> Upload PDF
          </Button>
        </div>
      </div>

      <ErrorAlert error={docsQuery.error} title="Couldn’t load documents" />
      <NotReadyAlert error={docsQuery.error} feature="Document listing" />
      <ErrorAlert error={ingestError} title="Ingestion failed" />
      {ingestResult && (
        <Alert className="border-emerald-500/30 bg-emerald-500/10">
          <CheckCircle2 className="size-4 text-emerald-400" />
          <AlertTitle>Ingestion complete</AlertTitle>
          <AlertDescription>{JSON.stringify(ingestResult)}</AlertDescription>
        </Alert>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <FileText className="size-4" /> Corpus
          </CardTitle>
          <CardDescription>
            Loaded from <span className="font-mono">data/raw/</span> · list via{' '}
            <span className="font-mono">GET /api/documents</span> (Phase 11)
          </CardDescription>
        </CardHeader>
        <CardContent>
          {docsQuery.loading ? (
            <div className="space-y-2">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-9 w-full" />
              ))}
            </div>
          ) : docsQuery.data ? (
            docs.length === 0 ? (
              <EmptyState
                icon={FileText}
                title="No documents indexed yet"
                description="Upload a PDF or drop papers into data/raw/, then run the extraction and graph-building scripts."
              >
                <Button size="sm" onClick={() => setUploadOpen(true)}>
                  <Upload className="size-4" /> Upload PDF
                </Button>
              </EmptyState>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Filename</TableHead>
                    <TableHead className="text-right">Pages</TableHead>
                    <TableHead className="text-right">Chunks</TableHead>
                    <TableHead>Status</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {docs.map((d) => (
                    <TableRow key={d.document_id ?? d.filename}>
                      <TableCell className="font-medium">{d.filename}</TableCell>
                      <TableCell className="text-right tabular-nums">
                        {d.pages ?? '—'}
                      </TableCell>
                      <TableCell className="text-right tabular-nums">
                        {d.chunks ?? '—'}
                      </TableCell>
                      <TableCell>
                        <Badge
                          variant="outline"
                          className={
                            d.status === 'indexed'
                              ? 'border-emerald-500/40 text-emerald-400'
                              : 'border-border text-muted-foreground'
                          }
                        >
                          {d.status ?? 'ingested'}
                        </Badge>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )
          ) : (
            <EmptyState
              icon={ScanLine}
              title="Waiting on the backend"
              description="Start FastAPI so the document list can load."
            />
          )}
        </CardContent>
      </Card>

      <Alert>
        <ScanLine className="size-4" />
        <AlertTitle>Pipeline reminder (Stage 0)</AlertTitle>
        <AlertDescription className="font-mono text-xs leading-relaxed">
          python scripts/extract_entities.py → python scripts/build_knowledge_graph.py
        </AlertDescription>
      </Alert>

      <UploadDialog
        open={uploadOpen}
        onOpenChange={setUploadOpen}
        onUploaded={() => docsQuery.run()}
      />
    </div>
  )
}
