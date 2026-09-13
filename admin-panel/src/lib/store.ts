import 'server-only'
import { randomUUID } from 'crypto'
import { mkdir, readFile, writeFile } from 'fs/promises'
import path from 'path'

export type EventKind =
  | 'session.start'
  | 'ppt.parse'
  | 'ppt.view'
  | 'ai.call'
  | 'api.error'
  | 'feedback.submit'

export type StoredEvent = {
  id: string
  ts: string
  kind: EventKind
  anonymous_id?: string
  /** 不含敏感大段文本；错误信息会截断 */
  data: Record<string, unknown>
}

type DbShape = {
  events: StoredEvent[]
}

const DATA_DIR = path.join(process.cwd(), 'data')
const DB_FILE = path.join(DATA_DIR, 'store.json')

async function ensureDataDir() {
  await mkdir(DATA_DIR, { recursive: true })
}

async function readDb(): Promise<DbShape> {
  try {
    const raw = await readFile(DB_FILE, 'utf-8')
    const parsed = JSON.parse(raw) as DbShape
    if (!Array.isArray(parsed.events)) return { events: [] }
    return parsed
  } catch {
    return { events: [] }
  }
}

async function writeDb(db: DbShape) {
  await ensureDataDir()
  await writeFile(DB_FILE, JSON.stringify(db, null, 0), 'utf-8')
}

function truncateMessage(msg: string, max = 500): string {
  if (msg.length <= max) return msg
  return msg.slice(0, max) + '…'
}

export async function appendEvent(
  kind: EventKind,
  data: Record<string, unknown>,
  anonymous_id?: string
): Promise<void> {
  const db = await readDb()
  const safeData = { ...data }
  if (typeof safeData.message === 'string') {
    safeData.message = truncateMessage(safeData.message)
  }
  db.events.push({
    id: randomUUID(),
    ts: new Date().toISOString(),
    kind,
    anonymous_id,
    data: safeData,
  })
  await writeDb(db)
}

export async function getAllEvents(): Promise<StoredEvent[]> {
  const db = await readDb()
  return [...db.events].sort((a, b) => (a.ts < b.ts ? 1 : -1))
}

export type DashboardStats = {
  totalEvents: number
  uniqueDevices: number
  pptParseCount: number
  aiByFeature: Record<string, number>
  errorCount: number
  feedbackCount: number
  last24hEvents: number
}

export async function computeDashboardStats(): Promise<DashboardStats> {
  const events = await readDb().then((d) => d.events)
  const now = Date.now()
  const dayAgo = now - 24 * 60 * 60 * 1000
  const ids = new Set<string>()
  let pptParseCount = 0
  const aiByFeature: Record<string, number> = {}
  let errorCount = 0
  let feedbackCount = 0
  let last24hEvents = 0

  for (const e of events) {
    if (e.anonymous_id) ids.add(e.anonymous_id)
    const t = new Date(e.ts).getTime()
    if (t >= dayAgo) last24hEvents++

    switch (e.kind) {
      case 'ppt.parse':
        pptParseCount++
        break
      case 'ai.call': {
        const f = String(e.data.feature || 'unknown')
        aiByFeature[f] = (aiByFeature[f] || 0) + 1
        break
      }
      case 'api.error':
        errorCount++
        break
      case 'feedback.submit':
        feedbackCount++
        break
      default:
        break
    }
  }

  return {
    totalEvents: events.length,
    uniqueDevices: ids.size,
    pptParseCount,
    aiByFeature,
    errorCount,
    feedbackCount,
    last24hEvents,
  }
}
