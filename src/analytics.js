/**
 * 上报至 admin-panel（Next）的 /api/track。未配置 VITE_ADMIN_ORIGIN 时静默跳过。
 * 不发送任何 API Key、课件正文或聊天原文。
 */

const ANON_KEY = 'cm_anon_id'

function getBaseUrl() {
  try {
    const v = import.meta.env?.VITE_ADMIN_ORIGIN
    return typeof v === 'string' && v.trim() ? v.trim().replace(/\/$/, '') : ''
  } catch {
    return ''
  }
}

export function getAnonymousId() {
  try {
    let id = localStorage.getItem(ANON_KEY)
    if (!id) {
      id = crypto.randomUUID()
      localStorage.setItem(ANON_KEY, id)
    }
    return id
  } catch {
    return 'unknown'
  }
}

/**
 * @param {'session.start'|'ppt.parse'|'ppt.view'|'ai.call'|'api.error'|'feedback.submit'} kind
 * @param {Record<string, unknown>} [data]
 */
export function track(kind, data = {}) {
  const base = getBaseUrl()
  if (!base) return

  const anonymous_id = getAnonymousId()
  const body = JSON.stringify({ kind, anonymous_id, data })

  try {
    if (navigator.sendBeacon) {
      const ok = navigator.sendBeacon(
        `${base}/api/track`,
        new Blob([body], { type: 'application/json' })
      )
      if (ok) return
    }
  } catch {
    /* fall through */
  }

  fetch(`${base}/api/track`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body,
    keepalive: true,
    credentials: 'omit',
    mode: 'cors',
  }).catch(() => {})
}
