/**
 * 免费翻译（无需 API Key）。
 * 请求由访客自己的浏览器发给 Google，网站没有共用翻译配额。
 * 优先用 translate-pa 批量接口（Google 网页翻译组件同源网关），失败再回退旧的 gtx。
 */

import { t } from './i18n.js'

const LANG_MAP = {
  '中文': 'zh-CN',
  '英文': 'en',
  '日本語': 'ja',
  '한국어': 'ko',
  'Español': 'es',
  'Français': 'fr',
}

const PA_ENDPOINT = 'https://translate-pa.googleapis.com/v1/translateHtml'
/** Google 网页翻译组件公开 key，与旧 client=gtx 一样不是用户密钥 */
const PA_KEY = 'AIzaSyATBXajvzQLTDHEQbcpq0Ihe0vWDHmO520'
const GTX_ENDPOINT = 'https://translate.googleapis.com/translate_a/single'

const BATCH_MAX_ITEMS = 16
const BATCH_MAX_CHARS = 3500

let translateQueue = Promise.resolve()

function getTargetLangCode() {
  const saved = localStorage.getItem('target_lang') || '中文'
  return LANG_MAP[saved] || 'zh-CN'
}

function shouldSkipTranslation(text) {
  const txt = text.trim()
  if (txt.length <= 1) return true
  if (/^[\d.\/:,;\s\-]+$/.test(txt)) return true
  const letters = txt.replace(/[\d.\/:,;\s\-]/g, '')
  if (letters.length <= 2) return true
  return false
}

function enqueue(fn) {
  const run = translateQueue.then(fn, fn)
  translateQueue = run.then(() => {}, () => {})
  return run
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function escapeHtml(s) {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}

function decodeEntities(s) {
  return String(s)
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&amp;/g, '&')
}

function chunkJobs(jobs) {
  const chunks = []
  let current = []
  let chars = 0
  for (const job of jobs) {
    const len = job.text.length
    if (current.length && (current.length >= BATCH_MAX_ITEMS || chars + len > BATCH_MAX_CHARS)) {
      chunks.push(current)
      current = []
      chars = 0
    }
    current.push(job)
    chars += len
  }
  if (current.length) chunks.push(current)
  return chunks
}

async function fetchOk(url, options, attempt = 0) {
  const response = await fetch(url, options)
  if (response.status === 429 && attempt < 2) {
    await sleep(800 * (attempt + 1))
    return fetchOk(url, options, attempt + 1)
  }
  if (!response.ok) throw new Error(t('error.freeTranslateFail', { status: response.status }))
  return response
}

async function translateBatchPa(texts, targetLang) {
  const response = await fetchOk(PA_ENDPOINT, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json+protobuf',
      'X-Goog-API-Key': PA_KEY,
    },
    body: JSON.stringify([[texts.map(escapeHtml), 'auto', targetLang], 'te_lib']),
  })
  const data = await response.json()
  const translated = data?.[0]
  if (!Array.isArray(translated) || translated.length !== texts.length) {
    throw new Error(t('error.freeTranslateFail', { status: 'bad-response' }))
  }
  return translated.map((item) => (typeof item === 'string' ? decodeEntities(item).trim() : ''))
}

async function translateOneGtx(text, targetLang) {
  const url = `${GTX_ENDPOINT}?client=gtx&sl=auto&tl=${encodeURIComponent(targetLang)}&dt=t`
  const response = await fetchOk(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: `q=${encodeURIComponent(text)}`,
  })
  const data = await response.json()
  if (!Array.isArray(data?.[0])) {
    throw new Error(t('error.freeTranslateFail', { status: 'bad-response' }))
  }
  return data[0].map((seg) => (Array.isArray(seg) ? seg[0] : '')).join('').trim()
}

async function translateChunk(texts, targetLang) {
  try {
    return await translateBatchPa(texts, targetLang)
  } catch (err) {
    console.warn('translate-pa failed, falling back to gtx', err)
  }

  const out = []
  for (const text of texts) {
    out.push(await translateOneGtx(text, targetLang))
  }
  return out
}

async function translateNeeded(jobs, targetLang) {
  const results = new Array(jobs.length)
  const chunks = chunkJobs(jobs.map((job, i) => ({ ...job, i })))

  for (const chunk of chunks) {
    const texts = chunk.map((job) => job.text)
    const translated = await translateChunk(texts, targetLang)
    chunk.forEach((job, i) => {
      results[job.i] = translated[i] || ''
    })
  }
  return results
}

export async function freeTranslateSlide(texts) {
  if (texts.length === 0) return []

  return enqueue(async () => {
    const targetLang = getTargetLangCode()
    const output = new Array(texts.length).fill('')
    const jobs = []

    texts.forEach((text, i) => {
      if (!text.trim() || shouldSkipTranslation(text)) return
      jobs.push({ i, text })
    })

    if (jobs.length === 0) return output

    try {
      const translated = await translateNeeded(jobs, targetLang)
      let ok = 0
      jobs.forEach((job, k) => {
        const value = (translated[k] || '').trim()
        output[job.i] = value
        if (value) ok += 1
      })
      if (ok === 0) throw new Error(t('error.freeTranslateFail', { status: 'empty' }))
      return output
    } catch (err) {
      console.error('Free translate failed:', err)
      throw err instanceof Error ? err : new Error(t('error.freeTranslateFail', { status: 'network' }))
    }
  })
}
