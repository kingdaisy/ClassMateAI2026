import { NextResponse, type NextRequest } from 'next/server'
import { getValidSessionTokens } from '@/lib/session-token'

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl
  if (!pathname.startsWith('/admin')) {
    return NextResponse.next()
  }
  if (pathname === '/admin/login') {
    return NextResponse.next()
  }

  const cookie = request.cookies.get('admin_session')?.value
  const valid = await getValidSessionTokens()
  if (!cookie || !valid.includes(cookie)) {
    const url = request.nextUrl.clone()
    url.pathname = '/admin/login'
    url.searchParams.set('from', pathname)
    return NextResponse.redirect(url)
  }

  return NextResponse.next()
}

export const config = {
  matcher: ['/admin', '/admin/:path*'],
}
