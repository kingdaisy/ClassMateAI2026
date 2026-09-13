/**
 * 录音 + 浏览器本地 Whisper 分段转写。
 * 识别语言由 getRecognitionLang 提供（默认 en-US）。
 */

import { t } from './i18n.js'
import { isCjkRecognitionLang, preloadWhisper, transcribePcm, whisperLoadError } from './whisper-stt.js'

const TARGET_RATE = 16000
const FIRST_CHUNK_SEC = 5
const NEXT_CHUNK_SEC = 8
const MAX_CHUNK_SEC = 20
const MIN_FLUSH_SEC = 0.5
const SILENCE_RMS = 0.008

export class Recorder {
  constructor({ onTranscript, onStatusChange, onTimeUpdate, getRecognitionLang } = {}) {
    this.mediaRecorder = null
    this.audioChunks = []
    this.isRecording = false
    this.startTime = null
    this.timerInterval = null
    this.fullTranscript = ''

    this.onTranscript = onTranscript || (() => {})
    this.onStatusChange = onStatusChange || (() => {})
    this.onTimeUpdate = onTimeUpdate || (() => {})
    this.getRecognitionLang =
      typeof getRecognitionLang === 'function' ? getRecognitionLang : () => 'en-US'

    this._pcmParts = []
    this._pendingSamples = 0
    this._hasFlushed = false
    this._transcribeChain = Promise.resolve()
    this._inFlight = 0
    this._audioContext = null
    this._processor = null
    this._sourceNode = null
    this._muteGain = null
    this._acceptPcm = false
    this._statusText = ''
    this._stopping = false
    this._stopPromise = null
  }

  async start() {
    let stream
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
        },
      })
    } catch (err) {
      console.error('Failed to start recording:', err)
      throw new Error(t('error.micPermission'))
    }

    this.audioChunks = []
    this.fullTranscript = ''
    this._pcmParts = []
    this._pendingSamples = 0
    this._hasFlushed = false
    this._inFlight = 0
    this._statusText = t('recorder.loadingModel')
    this.isRecording = true
    this.startTime = Date.now()

    this.mediaRecorder = new MediaRecorder(stream)
    this.mediaRecorder.ondataavailable = (e) => {
      if (e.data.size > 0) this.audioChunks.push(e.data)
    }
    this.mediaRecorder.start(1000)

    this._startPcmCapture(stream)
    this._startTimer()
    this.onStatusChange('recording')
    this._emitTranscript()

    preloadWhisper((info) => {
      if (!this.isRecording) return
      if (info?.status === 'progress' && info.progress != null) {
        this._statusText = t('recorder.modelProgress', { pct: info.progress })
      } else if (!this.fullTranscript) {
        this._statusText = t('recorder.loadingModel')
      }
      this._emitTranscript()
    }).then(() => {
      if (!this.isRecording) return
      this._statusText = ''
      this._emitTranscript()
      this._flushReadyChunks()
    }).catch(async (err) => {
      console.error('Whisper load failed:', err)
      if (this.isRecording || this.mediaRecorder) {
        await this.stop().catch(() => {})
      }
      this.onStatusChange('error', whisperLoadError())
    })

    return true
  }

  async stop() {
    if (this._stopPromise) return this._stopPromise
    if (!this.isRecording) return
    this._stopping = true
    this._stopPromise = this._finishStop().finally(() => {
      this._stopping = false
      this._stopPromise = null
    })
    return this._stopPromise
  }

  async _finishStop() {
    this.isRecording = false
    this._acceptPcm = false
    this._stopTimer()
    this._statusText = t('recorder.finalizing')
    this._emitTranscript()

    this._disconnectPcm()
    const rest = this._drainPcm()
    if (rest.length >= TARGET_RATE * MIN_FLUSH_SEC) {
      this._enqueueTranscribe(rest)
    }

    await this._stopMediaRecorder()
    try {
      await this._transcribeChain
    } catch (err) {
      console.error('Whisper finalize failed:', err)
    }

    this._statusText = ''
    this._emitTranscript()
    this.onStatusChange('stopped')
  }

  getAudioBlob() {
    if (this.audioChunks.length === 0) return null
    const type = this.mediaRecorder?.mimeType || 'audio/webm'
    return new Blob(this.audioChunks, { type })
  }

  getTranscript() {
    return this.fullTranscript.trim()
  }

  _startPcmCapture(stream) {
    const audioContext = new AudioContext()
    this._audioContext = audioContext
    const source = audioContext.createMediaStreamSource(stream)
    const processor = audioContext.createScriptProcessor(4096, 1, 1)
    const mute = audioContext.createGain()
    mute.gain.value = 0

    this._sourceNode = source
    this._processor = processor
    this._muteGain = mute
    this._acceptPcm = true

    const inputRate = audioContext.sampleRate || TARGET_RATE
    processor.onaudioprocess = (event) => {
      if (!this._acceptPcm) return
      const input = event.inputBuffer.getChannelData(0)
      const samples = resampleTo16k(input, inputRate)
      if (!samples.length) return
      this._pcmParts.push(samples)
      this._pendingSamples += samples.length
      this._flushReadyChunks()
    }

    source.connect(processor)
    processor.connect(mute)
    mute.connect(audioContext.destination)
    audioContext.resume().catch(() => {})
  }

  _disconnectPcm() {
    try { this._processor?.disconnect() } catch {}
    try { this._sourceNode?.disconnect() } catch {}
    try { this._muteGain?.disconnect() } catch {}
    this._processor = null
    this._sourceNode = null
    this._muteGain = null
    const ctx = this._audioContext
    this._audioContext = null
    if (ctx && ctx.state !== 'closed') {
      ctx.close().catch(() => {})
    }
  }

  _stopMediaRecorder() {
    const rec = this.mediaRecorder
    if (!rec || rec.state === 'inactive') return Promise.resolve()
    return new Promise((resolve) => {
      rec.addEventListener('stop', () => {
        rec.stream?.getTracks().forEach((track) => track.stop())
        resolve()
      }, { once: true })
      try {
        rec.stop()
      } catch {
        rec.stream?.getTracks().forEach((track) => track.stop())
        resolve()
      }
    })
  }

  _flushReadyChunks() {
    if (this._inFlight > 1) return
    const minSamples = (this._hasFlushed ? NEXT_CHUNK_SEC : FIRST_CHUNK_SEC) * TARGET_RATE
    while (this._pendingSamples >= minSamples) {
      const take = Math.min(this._pendingSamples, MAX_CHUNK_SEC * TARGET_RATE)
      const chunk = this._takeSamples(take)
      this._hasFlushed = true
      this._enqueueTranscribe(chunk)
      if (this._inFlight > 1) break
    }
  }

  _enqueueTranscribe(samples) {
    this._inFlight += 1
    this._statusText = this.fullTranscript ? t('recorder.transcribing') : t('recorder.listening')
    this._emitTranscript()

    this._transcribeChain = this._transcribeChain
      .then(() => this._transcribeChunk(samples))
      .catch((err) => {
        console.error('Whisper transcription failed:', err)
      })
      .finally(() => {
        this._inFlight = Math.max(0, this._inFlight - 1)
        if (this.isRecording) this._flushReadyChunks()
        if (this._inFlight === 0) {
          this._statusText = this.isRecording ? '' : ''
          this._emitTranscript()
        }
      })
  }

  async _transcribeChunk(samples) {
    const energy = rms(samples)
    if (energy < SILENCE_RMS) return

    const lang = this.getRecognitionLang()
    const raw = await transcribePcm(samples, lang)
    const text = cleanTranscript(raw, energy)
    if (!text) return

    this.fullTranscript = joinTranscript(this.fullTranscript, text, lang)
    this._statusText = this.isRecording && this._inFlight > 1 ? t('recorder.transcribing') : ''
    this._emitTranscript()
  }

  _emitTranscript() {
    this.onTranscript({
      final: this.fullTranscript,
      interim: '',
      fullText: this.fullTranscript,
      statusText: this._statusText,
    })
  }

  _drainPcm() {
    return this._takeSamples(this._pendingSamples)
  }

  _takeSamples(count) {
    if (count <= 0 || this._pendingSamples <= 0) return new Float32Array(0)
    const take = Math.min(count, this._pendingSamples)
    const out = new Float32Array(take)
    let filled = 0
    while (filled < take && this._pcmParts.length) {
      const part = this._pcmParts[0]
      const need = take - filled
      if (part.length <= need) {
        out.set(part, filled)
        filled += part.length
        this._pcmParts.shift()
      } else {
        out.set(part.subarray(0, need), filled)
        this._pcmParts[0] = part.subarray(need)
        filled += need
      }
    }
    this._pendingSamples -= filled
    return out
  }

  _startTimer() {
    this.timerInterval = setInterval(() => {
      const elapsed = Date.now() - this.startTime
      const h = Math.floor(elapsed / 3600000)
      const m = Math.floor((elapsed % 3600000) / 60000)
      const s = Math.floor((elapsed % 60000) / 1000)
      this.onTimeUpdate(
        `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
      )
    }, 1000)
  }

  _stopTimer() {
    if (this.timerInterval) {
      clearInterval(this.timerInterval)
      this.timerInterval = null
    }
  }
}

function resampleTo16k(input, fromRate) {
  if (!input?.length) return new Float32Array(0)
  if (fromRate === TARGET_RATE) return new Float32Array(input)
  const ratio = fromRate / TARGET_RATE
  const outLen = Math.max(1, Math.floor(input.length / ratio))
  const out = new Float32Array(outLen)
  for (let i = 0; i < outLen; i++) {
    const pos = i * ratio
    const i0 = Math.floor(pos)
    const i1 = Math.min(i0 + 1, input.length - 1)
    const frac = pos - i0
    out[i] = input[i0] * (1 - frac) + input[i1] * frac
  }
  return out
}

function rms(samples) {
  if (!samples.length) return 0
  let sum = 0
  for (let i = 0; i < samples.length; i++) sum += samples[i] * samples[i]
  return Math.sqrt(sum / samples.length)
}

function cleanTranscript(text, energy) {
  let s = String(text || '').replace(/[♪♫]/g, '').replace(/\s+/g, ' ').trim()
  if (!s) return ''
  const compact = s.toLowerCase().replace(/[\s.。!！?？,，、~～…\-—()[\]【】"'“”]/g, '')
  if (
    compact.includes('请不吝点赞') ||
    compact.includes('明镜与点点') ||
    compact.includes('thanksforwatching') ||
    compact.includes('thankyouforwatching') ||
    compact.includes('subtitlesby')
  ) {
    return ''
  }
  const lowEnergyJunk = new Set([
    'thankyou',
    'thanks',
    'you',
    'yeah',
    'okay',
    'ok',
    'um',
    'uh',
    '字幕',
    '谢谢观看',
    '感谢观看',
  ])
  if (energy < 0.02 && (lowEnergyJunk.has(compact) || compact.length <= 1)) return ''
  return s
}

function joinTranscript(prev, next, recognitionLang) {
  const piece = next.trim()
  if (!piece) return prev
  if (!prev) return piece
  if (isCjkRecognitionLang(recognitionLang)) return prev + piece
  return `${prev} ${piece}`
}
