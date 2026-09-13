import { NextRequest, NextResponse } from 'next/server'
import { getCorsHeaders } from '@/lib/cors'
import { appendEvent, type EventKind } from '@/lib/store'

const ALLOWED_KINDS: EventKind[] = [
  'session.start',
  'ppt.parse',
  'ppt.view',
  'ai.call',
  'api.error',
  'feedback.submit',
]

type TrackBody = {
  kind?: string
  anonymous_id?: string
  data?: Record<string, unknown>
}

export async function OPTIONS(request: NextRequest) {
  return new NextResponse(null, { status: 204, headers: getCorsHeaders(request) })
}

export async function POST(request: NextRequest) {
  const cors = getCorsHeaders(request)
  let body: TrackBody
  try {
    body = (await request.json()) as TrackBody
  } catch {
    return NextResponse.json({ ok: false, error: 'invalid_json' }, { status: 400, headers: cors })
  }

  const kind = body.kind as EventKind
  if (!kind || !ALLOWED_KINDS.includes(kind)) {
    return NextResponse.json({ ok: false, error: 'invalid_kind' }, { status: 400, headers: cors })
  }

  const data =
    body.data && typeof body.data === 'object' && !Array.isArray(body.data) ? body.data : {}
  const anonymous_id =
    typeof body.anonymous_id === 'string' && body.anonymous_id.length <= 128
      ? body.anonymous_id
      : undefined

  try {
    await appendEvent(kind, data, anonymous_id)
  } catch (e) {
    console.error(e)
    return NextResponse.json({ ok: false, error: 'store_failed' }, { status: 500, headers: cors })
  }

  return NextResponse.json({ ok: true }, { headers: cors })
}
