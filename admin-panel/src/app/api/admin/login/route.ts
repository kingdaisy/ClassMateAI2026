import { NextRequest, NextResponse } from 'next/server'
import { computeAdminSessionToken, parseAdminPasswords } from '@/lib/session-token'

export async function POST(request: NextRequest) {
  let password = ''
  try {
    const j = (await request.json()) as { password?: string }
    password = typeof j.password === 'string' ? j.password : ''
  } catch {
    return NextResponse.json({ ok: false }, { status: 400 })
  }

  const allowed = parseAdminPasswords()
  const secret = process.env.ADMIN_SECRET || 'dev-secret-change-in-production'

  if (!allowed.includes(password)) {
    return NextResponse.json({ ok: false, error: 'bad_password' }, { status: 401 })
  }

  const token = await computeAdminSessionToken(password, secret)
  const res = NextResponse.json({ ok: true })
  res.cookies.set('admin_session', token, {
    httpOnly: true,
    sameSite: 'lax',
    path: '/',
    maxAge: 60 * 60 * 24 * 7,
    secure: process.env.NODE_ENV === 'production',
  })
  return res
}
