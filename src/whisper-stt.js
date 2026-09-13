/**
 * 浏览器本地 Whisper 转写（@huggingface/transformers）。
 * 模型首次从 Hugging Face 下载并缓存在本机，音频不会上传。
 */

import { t } from './i18n.js'

const MODEL_ID = 'Xenova/whisper-base'

const WHISPER_LANGUAGE = {
  'en-US': 'english',
  'zh-CN': 'chinese',
  'ja-JP': 'japanese',
  'ko-KR': 'korean',
  'es-ES': 'spanish',
  'fr-FR': 'french',
}

let loadPromise = null

function whisperLanguage(recognitionLang) {
  return WHISPER_LANGUAGE[recognitionLang] || 'english'
}

export function isCjkRecognitionLang(recognitionLang) {
  return recognitionLang === 'zh-CN' || recognitionLang === 'ja-JP' || recognitionLang === 'ko-KR'
}

async function createPipeline(onProgress) {
  const { pipeline, env } = await import('@huggingface/transformers')
  env.allowLocalModels = false
  env.useBrowserCache = true
  if (env.backends?.onnx?.wasm) {
    const isolated = typeof crossOriginIsolated === 'boolean' && crossOriginIsolated
    env.backends.onnx.wasm.numThreads = isolated
      ? Math.min(4, navigator.hardwareConcurrency || 2)
      : 1
    env.backends.onnx.wasm.proxy = true
  }

  const options = {
    dtype: 'q8',
    device: 'wasm',
    progress_callback: (data) => {
      if (!onProgress) return
      const pct = typeof data?.progress === 'number' ? Math.round(data.progress) : null
      onProgress({ status: data?.status || '', progress: pct })
    },
  }

  try {
    return await pipeline('automatic-speech-recognition', MODEL_ID, options)
  } catch (err) {
    console.warn('Quantized Whisper load failed, retrying default dtype', err)
    return pipeline('automatic-speech-recognition', MODEL_ID, {
      device: 'wasm',
      progress_callback: options.progress_callback,
    })
  }
}

export function preloadWhisper(onProgress) {
  if (!loadPromise) {
    loadPromise = createPipeline(onProgress).catch((err) => {
      loadPromise = null
      throw err
    })
  }
  return loadPromise
}

export async function transcribePcm(samples, recognitionLang) {
  const transcriber = await preloadWhisper()
  const result = await transcriber(samples, {
    language: whisperLanguage(recognitionLang),
    task: 'transcribe',
    return_timestamps: false,
  })
  const text = Array.isArray(result) ? result.map((r) => r?.text || '').join(' ') : result?.text
  return typeof text === 'string' ? text : ''
}

export function whisperLoadError() {
  return new Error(t('error.whisperLoad'))
}
