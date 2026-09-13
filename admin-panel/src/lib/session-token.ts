/**
 * Edge-safe session token（与登录 API 使用同一算法）
 */
export async function computeAdminSessionToken(password: string, secret: string): Promise<string> {
  const data = new TextEncoder().encode(`${secret}:${password}`)
  const hash = await crypto.subtle.digest('SHA-256', data)
  return Array.from(new Uint8Array(hash))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('')
}

/**
 * 允许的登录密码列表。
 * - 若设置 `ADMIN_PASSWORDS`：按逗号或换行分隔，每人可不同密码，便于只改一行即收回某人权限。
 * - 否则回退到单个 `ADMIN_PASSWORD`（未设置则为开发默认，生产务必改掉）。
 */
export function parseAdminPasswords(): string[] {
  const raw = process.env.ADMIN_PASSWORDS?.trim()
  if (raw) {
    const parts = raw
      .split(/[\n,]+/)
      .map((s) => s.trim())
      .filter(Boolean)
    return [...new Set(parts)]
  }
  const one = process.env.ADMIN_PASSWORD?.trim()
  return one ? [one] : ['admin']
}

/** 与任一合法密码对应的 Cookie 值（middleware 校验用） */
export async function getValidSessionTokens(): Promise<string[]> {
  const secret = process.env.ADMIN_SECRET || 'dev-secret-change-in-production'
  const passwords = parseAdminPasswords()
  return Promise.all(passwords.map((p) => computeAdminSessionToken(p, secret)))
}
