import type { NextRequest } from 'next/server'

export function getCorsHeaders(request: NextRequest): Record<string, string> {
  const allowed = process.env.ALLOW_ORIGIN
  let origin = '*'
  if (allowed && allowed.trim()) {
    const reqOrigin = request.headers.get('origin') || ''
    const list = allowed.split(',').map((s) => s.trim())
    if (list.includes(reqOrigin)) origin = reqOrigin
    else if (list.length === 1) origin = list[0]
  }
  return {
    'Access-Control-Allow-Origin': origin,
    'Access-Control-Allow-Methods': 'POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Access-Control-Max-Age': '86400',
  }
}
