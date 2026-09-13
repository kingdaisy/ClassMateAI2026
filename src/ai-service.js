/**
 * AI Service - handles communication with LLM APIs (Gemini OpenAI-compat / DeepSeek / OpenAI 等).
 */

import { t } from './i18n.js'

const PROVIDER_URLS = {
  gemini: 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions',
  siliconflow: 'https://api.siliconflow.cn/v1/chat/completions',
  deepseek: 'https://api.deepseek.com/v1/chat/completions',
  openai: 'https://api.openai.com/v1/chat/completions',
}

const DEFAULT_PROVIDER = 'gemini'

const DEFAULT_MODELS = {
  gemini: 'gemini-2.5-flash',
  siliconflow: 'Qwen/Qwen3-8B',
  deepseek: 'deepseek-chat',
  openai: 'gpt-3.5-turbo',
}

/** HTTP 头值须为 ISO-8859-1；混入中文/零宽字符会导致 fetch 抛错；去掉重复的 Bearer 前缀（请求里会再加 Bearer） */
function apiKeyForAuthorizationHeader(raw) {
  let k = (raw || '').trim().replace(/^\uFEFF/, '').replace(/[\u200B-\u200D\uFEFF]/g, '')
  k = k.replace(/^Bearer\s+/i, '').trim()
  if (/[^\x20-\x7E]/.test(k)) {
    throw new Error(t('error.apiKeyIllegal'))
  }
  return k
}

const LEGACY_SINGLE_API_KEY = 'ai_api_key'

export function apiKeyStorageKey(provider) {
  return `ai_api_key__${provider}`
}

/** 读取某服务商已保存的 Key；若从未按服务商保存过则回退到旧版单一 ai_api_key */
export function readStoredApiKeyForProvider(provider) {
  const k = apiKeyStorageKey(provider)
  if (localStorage.getItem(k) !== null) {
    return (localStorage.getItem(k) || '').trim()
  }
  return (localStorage.getItem(LEGACY_SINGLE_API_KEY) || '').trim()
}

export function persistApiKeyForProvider(provider, rawValue) {
  localStorage.setItem(apiKeyStorageKey(provider), (rawValue || '').trim())
}

function getConfig() {
  const provider = localStorage.getItem('ai_provider') || DEFAULT_PROVIDER
  const storedModel = localStorage.getItem('ai_model')
  const modelDefault =
    DEFAULT_MODELS[provider] || DEFAULT_MODELS[DEFAULT_PROVIDER]
  return {
    provider,
    apiKey: readStoredApiKeyForProvider(provider),
    apiUrl: (localStorage.getItem('ai_api_url') || '').trim(),
    model: (storedModel?.trim() || modelDefault).trim(),
    targetLang: localStorage.getItem('target_lang') || '中文',
  }
}

export { DEFAULT_MODELS, DEFAULT_PROVIDER }

function getApiUrl(config) {
  if (config.provider === 'custom' && config.apiUrl) return config.apiUrl
  return PROVIDER_URLS[config.provider] || PROVIDER_URLS[DEFAULT_PROVIDER]
}

export function isConfigured() {
  const config = getConfig()
  return !!config.apiKey
}

function stripThinkingTags(text) {
  if (!text) return ''
  let s = text
  const stripPair = (open, close) => {
    let i = 0
    while ((i = s.indexOf(open, i)) !== -1) {
      const j = s.indexOf(close, i + open.length)
      if (j === -1) break
      s = s.slice(0, i) + s.slice(j + close.length)
    }
  }
  stripPair('\u003cthink\u003e', '\u003c/think\u003e')
  stripPair('\u003credacted_reasoning\u003e', '\u003c/redacted_reasoning\u003e')
  stripPair('\u003credacted_thinking\u003e', '\u003c/redacted_thinking\u003e')
  stripPair('\u003credacted_thinking\u003e', '\u003c/think\u003e')
  return s.trim()
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

/** 可对同一请求安全重试的状态（限流、过载、临时不可用） */
function isTransientApiStatus(status) {
  return status === 408 || status === 429 || status === 500 || status === 502 || status === 503 || status === 504
}

const API_RETRY_MAX = 6
const API_RETRY_BASE_MS = 1400
const GEMINI_FALLBACK_MODEL = 'gemini-2.0-flash'

function formatApiFailureHint(status, body, config) {
  const b = (body || '').toLowerCase()
  const model = (config.model || '').trim()
  const onGemini = config.provider === 'gemini'
  const isFlash20 = model.toLowerCase() === GEMINI_FALLBACK_MODEL.toLowerCase()

  if (status === 401) {
    const p = config.provider
    if (p === 'siliconflow') return t('apiHint.401.siliconflow')
    if (p === 'gemini') return t('apiHint.401.gemini')
    return t('apiHint.401.generic')
  }

  if (status === 429) {
    if (b.includes('limit: 0') || b.includes('resource_exhausted')) {
      return t('apiHint.429.limit0')
    }
    const retryM = body && body.match(/retry\s+in\s+([\d.]+)\s*s/i)
    if (retryM) {
      const sec = Math.ceil(Number.parseFloat(retryM[1]) || 0)
      if (sec > 0 && sec < 120) {
        return t('apiHint.429.retry', { sec })
      }
    }
    return t('apiHint.429.generic')
  }

  if (status === 503 && onGemini) {
    if (isFlash20) return t('apiHint.503.flash20')
    return t('apiHint.503.gemini')
  }

  return ''
}

async function callAI(messages, { stream = false, onChunk } = {}) {
  const config = getConfig()
  if (!config.apiKey) {
    throw new Error(t('error.needApiKey'))
  }

  const apiKey = apiKeyForAuthorizationHeader(config.apiKey)
  const url = getApiUrl(config)

  let lastStatus = 0
  let lastBody = ''

  async function tryModel(modelName) {
    const body = {
      model: modelName,
      messages,
      stream,
      temperature: 0.7,
      max_tokens: 2048,
    }
    for (let attempt = 0; attempt < API_RETRY_MAX; attempt++) {
      if (attempt > 0) {
        const backoff = Math.min(
          16_000,
          API_RETRY_BASE_MS * 2 ** (attempt - 1) + Math.random() * 500
        )
        await sleep(Math.round(backoff))
      }

      const res = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${apiKey}`,
        },
        body: JSON.stringify(body),
      })

      if (res.ok) return res

      lastStatus = res.status
      lastBody = await res.text()
      const canRetry = isTransientApiStatus(lastStatus) && attempt < API_RETRY_MAX - 1
      if (!canRetry) return null
    }
    return null
  }

  let response = await tryModel(config.model)
  const primaryLower = config.model.trim().toLowerCase()
  const alreadyFallback = primaryLower === GEMINI_FALLBACK_MODEL.toLowerCase()
  if (
    !response &&
    config.provider === 'gemini' &&
    isTransientApiStatus(lastStatus) &&
    !alreadyFallback
  ) {
    response = await tryModel(GEMINI_FALLBACK_MODEL)
  }

  if (!response) {
    const busyHint = formatApiFailureHint(lastStatus, lastBody, config)
    throw new Error(
      t('error.apiWrapper', {
        status: lastStatus,
        body: lastBody.slice(0, 900),
        hint: busyHint,
      })
    )
  }

  if (stream && onChunk) {
    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let fullText = ''
    /** SSE 行可能被 TCP 拆包；必须跨 read 缓冲，否则会丢半截 JSON，表现为生成到一半卡住 */
    let sseLineBuffer = ''

    const handleSseDataPayload = (payload) => {
      if (!payload || payload === '[DONE]') return
      let parsed
      try {
        parsed = JSON.parse(payload)
      } catch {
        return
      }
      if (parsed.error) {
        const e = parsed.error
        throw new Error(typeof e === 'string' ? e : (e.message || JSON.stringify(e)))
      }
      const piece = parsed.choices?.[0]?.delta?.content
      if (piece == null || piece === '') return
      fullText += piece
      onChunk(piece, stripThinkingTags(fullText))
    }

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      sseLineBuffer += decoder.decode(value, { stream: true })
      let nl
      while ((nl = sseLineBuffer.indexOf('\n')) >= 0) {
        const rawLine = sseLineBuffer.slice(0, nl)
        sseLineBuffer = sseLineBuffer.slice(nl + 1)
        const line = rawLine.replace(/\r$/, '').trim()
        if (!line || line.startsWith(':')) continue
        const m = line.match(/^data:\s*(.*)$/s)
        if (!m) continue
        handleSseDataPayload(m[1].trim())
      }
    }

    const tail = sseLineBuffer.replace(/\r$/, '').trim()
    if (tail) {
      const m = tail.match(/^data:\s*(.*)$/s)
      if (m) handleSseDataPayload(m[1].trim())
    }

    return stripThinkingTags(fullText)
  }

  const data = await response.json()
  return stripThinkingTags(data.choices?.[0]?.message?.content || '')
}

export async function translateSlide(texts, targetLang) {
  const config = getConfig()
  const lang = targetLang || config.targetLang
  const content = texts.join('\n')

  const messages = [
    {
      role: 'system',
      content: `你是一位专业的学术翻译。请将以下 PPT 各行的原文译为${lang}（原文语种以实际内容为准，可能是英文或其他语言）。要求：
1. 保持原文的层级结构（第一行通常是标题）
2. 专业术语要准确，必要时可在括号内保留另一语种的原文
3. 翻译要通顺自然，符合学术表达
4. 每一行对应翻译，用换行符分隔
5. 只输出翻译结果，不要添加额外说明`
    },
    { role: 'user', content }
  ]

  const result = await callAI(messages)
  return result.split('\n').filter(l => l.trim())
}

export async function chatWithAI(chatHistory, slideContext, { onChunk } = {}) {
  const systemPrompt = `你是 ClassMateAI，一位专业耐心的学习助手，专门帮助国际留学生理解课堂内容。

你的职责：
1. 用通俗易懂的语言解释知识点
2. 对专业术语给出中英文对照解释
3. 举例子帮助理解抽象概念
4. 回答与课程内容相关的问题

${slideContext ? `参考资料：\n${slideContext}\n` : ''}
请用用户的语言回答（如果用户用中文提问就用中文回答）。保持回答简洁但信息丰富。`

  const messages = [
    { role: 'system', content: systemPrompt },
    ...chatHistory.slice(-10),
  ]

  return callAI(messages, { stream: true, onChunk })
}

export async function correctTranscript(transcript, slideContext) {
  const messages = [
    {
      role: 'system',
      content: `你是一位专业的语音转写校对助手。用户提供的是课堂录音的语音转文字结果，可能存在识别错误。

请结合以下 PPT 内容进行勘误校正：
${slideContext || '（无 PPT 内容）'}

要求：
1. 修正明显的语音识别错误（如同音词错误、专业术语拼写等）
2. 结合 PPT 上下文，确保术语使用正确
3. 适当添加标点符号，使文本更易读
4. 保持原意不变，不要添加原文没有的内容
5. 返回修正后的完整文本
6. 在文末用 "---\n勘误说明：" 列出主要修改`
    },
    { role: 'user', content: `请校正以下转写文本：\n\n${transcript}` }
  ]

  return callAI(messages)
}
