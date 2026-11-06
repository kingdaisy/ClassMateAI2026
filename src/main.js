import { parsePPTX } from './pptx-parser.js'
import { parsePDF } from './pdf-parser.js'
import { freeTranslateSlide } from './free-translate.js'
import {
  translateSlide,
  chatWithAI,
  correctTranscript,
  isConfigured,
  DEFAULT_MODELS,
  DEFAULT_PROVIDER,
  readStoredApiKeyForProvider,
  persistApiKeyForProvider,
} from './ai-service.js'
import { Recorder } from './recorder.js'
import { showToast, downloadFile, downloadText, escapeHtml, formatTimestamp } from './utils.js'
import {
  t,
  applyStaticI18n,
  getTypingIndicatorHtml,
  getProviderGuideHtml,
  getModelHintText,
  setUiLocale,
  registerRecorderStateGetter,
  refreshRecorderButtonLabels,
} from './i18n.js'
import { track } from './analytics.js'
import { initCourseChat } from './course-chat.js'

function aiRefineBtnHtml() {
  return `\u2728 <span class="header-text-long btn-translate-text">${t('btn.aiTranslate')}</span>`
}

function aiRefineLoadingBtnHtml() {
  return `<span class="loading-spinner"></span><span class="header-text-long btn-translate-text">${t('aiRefine.btnLoading')}</span>`
}

// ===== State =====
const state = {
  slides: [],
  currentSlide: 0,
  translatedSlides: {},
  translatingSlide: -1,
  chatHistory: [],
  recorder: null,
  pdfFile: null,
  /** 译文大纲专用：每页标题的中文（首次展开大纲时批量生成） */
  outlineTitlesZh: null,
  outlineTitlesFetched: false,
  outlineTitlesLoading: false,
}

function reportPptView(reason) {
  if (!state.slides?.length) return
  track('ppt.view', {
    reason,
    slide_index: state.currentSlide,
    total_slides: state.slides.length,
  })
}

// ===== DOM References =====
const $ = (sel) => document.querySelector(sel)
const $$ = (sel) => document.querySelectorAll(sel)

/** Whisper 识别语言：独立存储，默认 en-US（课堂英文） */
const ALLOWED_SPEECH_RECOGNITION_LANGS = new Set([
  'en-US',
  'zh-CN',
  'ja-JP',
  'ko-KR',
  'es-ES',
  'fr-FR',
])

function getSpeechRecognitionLang() {
  const v = (localStorage.getItem('speech_recognition_lang') || 'en-US').trim()
  return ALLOWED_SPEECH_RECOGNITION_LANGS.has(v) ? v : 'en-US'
}

/** AI 精翻（API 术语增强翻译）：当前效果待优化，暂不对用户展示；改回 true 即可恢复按钮 */
const ENABLE_AI_REFINE_TRANSLATE = false

/** 与设置、free-translate、AI 翻译目标一致 */
const TARGET_LANG_VALUES = ['中文', '英文', '日本語', '한국어', 'Español', 'Français']
const TARGET_LANG_SET = new Set(TARGET_LANG_VALUES)

function normalizeTargetLang(v) {
  return TARGET_LANG_SET.has(v) ? v : '中文'
}

function setTargetLang(value) {
  const next = normalizeTargetLang(value)
  const prev = localStorage.getItem('target_lang') || '中文'
  localStorage.setItem('target_lang', next)
  const panelSel = $('#panel-target-lang')
  const settingsSel = $('#target-lang')
  if (panelSel) panelSel.value = next
  if (settingsSel) settingsSel.value = next

  if (prev === next || !state.slides?.length) return

  state.translatedSlides = {}
  state.outlineTitlesZh = null
  state.outlineTitlesFetched = false
  state.outlineTitlesLoading = false
  state.translatingSlide = -1
  renderSlideOutline()
  renderCurrentSlide()
  showToast(t('toast.targetLangChanged'), 'info')
}

function initPanelTargetLang() {
  const sel = $('#panel-target-lang')
  if (!sel) return
  sel.value = normalizeTargetLang(localStorage.getItem('target_lang') || '中文')
  sel.addEventListener('change', () => setTargetLang(sel.value))
}

// ===== Settings =====
function initSettings() {
  const btnSettings = $('#btn-settings')
  const modal = $('#settings-modal')
  const btnClose = $('#btn-close-settings')
  const btnSave = $('#btn-save-settings')
  const providerSelect = $('#api-provider')
  const customUrlGroup = $('#custom-url-group')

  /** 仅更新说明文案与自定义 URL 显隐，不改动模型输入框（避免保存时误覆盖） */
  function refreshProviderChrome(provider) {
    customUrlGroup.style.display = provider === 'custom' ? 'block' : 'none'
    $('#provider-guide-text').innerHTML = getProviderGuideHtml(provider)
    $('#model-hint').textContent = getModelHintText(provider)
  }

  /** 切换服务商时：填入该服务商默认模型 */
  function applyDefaultModelForProvider(provider) {
    $('#api-model').value = DEFAULT_MODELS[provider] || DEFAULT_MODELS[DEFAULT_PROVIDER] || ''
  }

  /**
   * 将当前表单写入 localStorage。refreshI18n：是否刷新界面文案（API Key 逐字输入时不刷新，避免卡顿）。
   */
  function writeAllFromForm({ refreshI18n = true } = {}) {
    const p = providerSelect.value
    setUiLocale($('#ui-locale').value === 'en' ? 'en' : 'zh')
    localStorage.setItem('ai_provider', p)
    persistApiKeyForProvider(p, $('#api-key').value)
    localStorage.setItem('ai_api_url', $('#api-url').value.trim())
    localStorage.setItem('ai_model', $('#api-model').value.trim())
    setTargetLang($('#target-lang').value)
    localStorage.setItem('speech_recognition_lang', $('#speech-recognition-lang').value)
    const recorderLang = $('#recorder-speech-lang')
    if (recorderLang) recorderLang.value = getSpeechRecognitionLang()
    refreshProviderChrome(p)
    if (refreshI18n) applyStaticI18n()
  }

  function persistSettingsFromForm({ closeModal = false, notify = false } = {}) {
    writeAllFromForm({ refreshI18n: true })
    if (closeModal) modal.classList.add('hidden')
    if (notify) showToast(t('toast.settingsSaved'), 'success')
  }

  btnSettings.addEventListener('click', () => modal.classList.remove('hidden'))
  btnClose.addEventListener('click', () => modal.classList.add('hidden'))
  modal.querySelector('.modal-overlay').addEventListener('click', () => {
    persistSettingsFromForm({ closeModal: true, notify: true })
  })

  modal.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter') return
    if (e.target.tagName === 'TEXTAREA') return
    if (modal.classList.contains('hidden')) return
    e.preventDefault()
    persistSettingsFromForm({ closeModal: true, notify: true })
  })

  let previousProvider = localStorage.getItem('ai_provider') || DEFAULT_PROVIDER

  providerSelect.addEventListener('change', () => {
    const newP = providerSelect.value
    persistApiKeyForProvider(previousProvider, $('#api-key').value)
    previousProvider = newP
    refreshProviderChrome(newP)
    applyDefaultModelForProvider(newP)
    $('#api-key').value = readStoredApiKeyForProvider(newP)
    writeAllFromForm({ refreshI18n: true })
  })

  const savedProvider = localStorage.getItem('ai_provider') || DEFAULT_PROVIDER
  previousProvider = savedProvider
  const saved = {
    provider: savedProvider,
    apiKey: readStoredApiKeyForProvider(savedProvider),
    apiUrl: localStorage.getItem('ai_api_url') || '',
    model:
      localStorage.getItem('ai_model') ||
      DEFAULT_MODELS[savedProvider] ||
      DEFAULT_MODELS[DEFAULT_PROVIDER],
    targetLang: normalizeTargetLang(localStorage.getItem('target_lang') || '中文'),
    speechRecognitionLang: localStorage.getItem('speech_recognition_lang') || 'en-US',
  }
  providerSelect.value = saved.provider
  $('#api-key').value = saved.apiKey
  $('#api-url').value = saved.apiUrl
  $('#api-model').value = saved.model
  $('#target-lang').value = saved.targetLang
  const panelTl = $('#panel-target-lang')
  if (panelTl) panelTl.value = saved.targetLang
  $('#speech-recognition-lang').value = ALLOWED_SPEECH_RECOGNITION_LANGS.has(
    saved.speechRecognitionLang
  )
    ? saved.speechRecognitionLang
    : 'en-US'
  refreshProviderChrome(saved.provider)

  $('#ui-locale').addEventListener('change', () => writeAllFromForm({ refreshI18n: true }))
  $('#api-url').addEventListener('input', () => writeAllFromForm({ refreshI18n: false }))
  $('#api-url').addEventListener('change', () => writeAllFromForm({ refreshI18n: false }))
  $('#api-key').addEventListener('input', () => writeAllFromForm({ refreshI18n: false }))
  $('#api-model').addEventListener('input', () => writeAllFromForm({ refreshI18n: false }))
  $('#api-model').addEventListener('change', () => writeAllFromForm({ refreshI18n: false }))
  $('#target-lang').addEventListener('change', () => writeAllFromForm({ refreshI18n: true }))
  $('#speech-recognition-lang').addEventListener('change', () =>
    writeAllFromForm({ refreshI18n: true })
  )

  btnSave.addEventListener('click', () => persistSettingsFromForm({ closeModal: true, notify: true }))
}

// ===== PPT Upload & Display =====
function initPPTUpload() {
  const uploadZone = $('#upload-zone')
  const fileInput = $('#file-input')
  const btnUpload = $('#btn-upload')

  btnUpload.addEventListener('click', (e) => {
    e.stopPropagation()
    fileInput.click()
  })
  uploadZone.addEventListener('click', () => fileInput.click())

  uploadZone.addEventListener('dragover', (e) => {
    e.preventDefault()
    uploadZone.classList.add('drag-over')
  })
  uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('drag-over'))
  uploadZone.addEventListener('drop', (e) => {
    e.preventDefault()
    uploadZone.classList.remove('drag-over')
    const file = e.dataTransfer.files[0]
    if (file && (file.name.endsWith('.pptx') || file.name.endsWith('.pdf'))) handleFile(file)
    else showToast(t('toast.badFileType'), 'error')
  })

  fileInput.addEventListener('change', (e) => {
    const file = e.target.files[0]
    if (file) handleFile(file)
  })
}

async function handleFile(file) {
  const isPDF = file.name.toLowerCase().endsWith('.pdf')
  showToast(t('toast.parsing', { type: isPDF ? 'PDF' : 'PPT' }), 'info')
  try {
    state.pdfFile = isPDF ? file : null
    state.slides = isPDF ? await parsePDF(file) : await parsePPTX(file)
    state.currentSlide = 0
    state.translatedSlides = {}
    state.outlineTitlesZh = null
    state.outlineTitlesFetched = false
    state.outlineTitlesLoading = false

    if (state.slides.length === 0) {
      track('api.error', { feature: 'ppt.parse', message: 'empty_slides' })
      showToast(t('toast.emptyFile'), 'error')
      renderSlideOutline()
      return
    }

    track('ppt.parse', {
      file_type: isPDF ? 'pdf' : 'pptx',
      page_count: state.slides.length,
    })
    showToast(t('toast.parsed', { n: state.slides.length }), 'success')
    $('#upload-zone').classList.add('hidden')
    $('#original-slide-content').classList.remove('hidden')
    $('#slide-nav-original').style.display = 'flex'
    if (ENABLE_AI_REFINE_TRANSLATE) {
      $('#btn-translate-slide').style.display = 'inline-flex'
      $('#btn-translate-slide').innerHTML = aiRefineBtnHtml()
    } else {
      $('#btn-translate-slide').style.display = 'none'
    }
    if (state.slides[0]?.isPDF) {
      $('#download-dropdown').style.display = ''
    }
    document.querySelectorAll('.ppt-split-stack').forEach((s) => {
      s.style.removeProperty('--ppt-outline-height')
    })
    renderCurrentSlide()
    kickoffOutlineTitlesIfTranslatedPanelOpen()
    reportPptView('file_open')
  } catch (err) {
    console.error(err)
    track('api.error', { feature: 'ppt.parse', message: String(err?.message || err) })
    showToast(t('toast.parseFail', { msg: err.message }), 'error')
  }
}

function getFullDocumentContext() {
  if (!state.slides || state.slides.length === 0) return ''
  let allText = []
  state.slides.forEach(slide => {
    const textContext = slide.texts.join('\n').trim()
    if (textContext) {
      allText.push(`${t('context.pageLine', { n: slide.number })}\n${textContext}`)
    }
  })
  return allText.length > 0 ? `${t('context.fullDoc')}\n${allText.join('\n\n')}` : ''
}

function renderCurrentSlide() {
  const slide = state.slides[state.currentSlide]
  if (!slide) return

  $('#slide-indicator').textContent = `${state.currentSlide + 1} / ${state.slides.length}`

  const originalEl = $('#original-slide-content')
  const translatedEl = $('#translated-slide-content')
  const translated = state.translatedSlides[state.currentSlide]

  if (slide.isPDF) {
    originalEl.innerHTML = renderPdfPage(slide)
    if (translated) {
      showTranslatedPanel()
      translatedEl.innerHTML = renderPdfPageWithOverlay(slide, translated)
      schedulePdfOverlayFit(translatedEl)
    } else {
      autoTranslateCurrentSlide()
    }
  } else {
    originalEl.innerHTML = renderSlideCard(slide.title, slide.body, slide.notes)
    if (translated) {
      showTranslatedPanel()
      translatedEl.innerHTML = renderSlideCard(translated[0] || '', translated.slice(1), null, true)
    } else {
      autoTranslateCurrentSlide()
    }
  }

  renderSlideOutline()
}


function showTranslatedPanel() {
  const translatedEl = $('#translated-slide-content')
  translatedEl.classList.remove('hidden')
  const placeholder = $('#ppt-translated-body .placeholder-text')
  if (placeholder) placeholder.style.display = 'none'
}

async function autoTranslateCurrentSlide() {
  const slideIdx = state.currentSlide
  const slide = state.slides[slideIdx]
  if (!slide || state.translatedSlides[slideIdx] || state.translatingSlide === slideIdx) return

  state.translatingSlide = slideIdx

  const translatedEl = $('#translated-slide-content')
  showTranslatedPanel()

  if (slide.isPDF) {
    translatedEl.innerHTML = renderPdfPage(slide, true)
  } else {
    translatedEl.innerHTML = `<div class="slide-card"><p><span class="loading-spinner"></span>${escapeHtml(t('translate.loading'))}</p></div>`
  }

  const t0 = Date.now()
  try {
    const translated = await freeTranslateSlide(slide.texts)
    state.translatedSlides[slideIdx] = translated

    if (state.currentSlide === slideIdx) {
      if (slide.isPDF) {
        translatedEl.innerHTML = renderPdfPageWithOverlay(slide, translated)
        schedulePdfOverlayFit(translatedEl)
      } else {
        translatedEl.innerHTML = renderSlideCard(translated[0] || '', translated.slice(1), null, true)
      }
    }
    renderSlideOutline()
    track('ai.call', {
      feature: 'translate',
      mode: 'auto_free',
      duration_ms: Date.now() - t0,
      slide_index: slideIdx,
    })
  } catch (err) {
    console.error('Auto translate failed:', err)
    track('api.error', {
      feature: 'translate',
      message: String(err?.message || err),
      mode: 'auto_free',
      slide_index: slideIdx,
    })
    if (state.currentSlide === slideIdx) {
      translatedEl.innerHTML = `<div class="slide-card"><p style="color:var(--danger)">${escapeHtml(t('translate.fail', { msg: err.message }))}</p></div>`
    }
  } finally {
    if (state.translatingSlide === slideIdx) state.translatingSlide = -1
  }
}

// ===== PDF Rendering =====
function renderPdfPage(slide, showLoading = false) {
  const loadingHtml = showLoading
    ? `<div class="pdf-loading-overlay"><span class="loading-spinner"></span>${escapeHtml(t('translate.loading'))}</div>`
    : ''
  return `
    <div class="pdf-page-container">
      <img src="${slide.imageDataUrl}" alt="${escapeHtml(t('slide.pageAlt', { n: slide.number }))}" onload="this.parentElement.style.aspectRatio = this.naturalWidth + '/' + this.naturalHeight" />
      ${loadingHtml}
    </div>
  `
}

function isNumericBlock(text) {
  const t = text.trim()
  if (t.length <= 1) return true
  const letters = t.replace(/[\d.\/:,;\s\-]/g, '')
  return letters.length <= 2
}

function renderPdfPageWithOverlay(slide, translatedTexts) {
  const blocks = slide.textBlocks || []
  let overlaysHtml = ''

  for (let i = 0; i < blocks.length; i++) {
    const block = blocks[i]
    const text = translatedTexts[i]
    if (!text || isNumericBlock(block.text)) continue

    overlaysHtml += `<div class="pdf-text-overlay" style="left:${block.x.toFixed(2)}%;top:${block.y.toFixed(2)}%;width:${block.w.toFixed(2)}%;height:${block.h.toFixed(2)}%;font-size:${block.fontSizeCqi.toFixed(3)}cqi" data-initial-cqi="${block.fontSizeCqi.toFixed(5)}">${escapeHtml(text)}</div>`
  }

  return `
    <div class="pdf-page-container pdf-page-overlay">
      <img src="${slide.imageDataUrl}" alt="${escapeHtml(t('slide.pageAltTrans', { n: slide.number }))}" onload="this.parentElement.style.aspectRatio = this.naturalWidth + '/' + this.naturalHeight" />
      ${overlaysHtml}
    </div>
  `
}

// ===== PPTX Rendering =====
function renderSlideCard(title, bodyLines, notes, isTranslated = false) {
  const bodyHtml = bodyLines.map(line => `<p>${escapeHtml(line)}</p>`).join('')
  const notesHtml = notes
    ? `<div class="slide-note"><strong>${escapeHtml(t('slide.notes'))}</strong>${escapeHtml(notes)}</div>`
    : ''
  const badge = isTranslated
    ? ` <span style="font-size:0.75rem;opacity:0.6">${escapeHtml(t('slide.translatedBadge'))}</span>`
    : ''

  return `
    <div class="slide-card">
      <h2>${escapeHtml(title)}${badge}</h2>
      <div class="slide-text-block">${bodyHtml}</div>
      ${notesHtml}
    </div>
  `
}

function outlineItemHtml(s, i, useTranslated) {
  let label = ''
  let pending = false
  if (useTranslated) {
    const tr = state.translatedSlides[i]
    const line0 = tr && tr[0] != null ? String(tr[0]).trim() : ''
    if (line0) {
      label = line0
    } else {
      const bulk = state.outlineTitlesZh?.[i]
      if (bulk != null && String(bulk).trim()) {
        label = String(bulk).trim()
      } else {
        pending = true
        label = (s.title || s.texts?.[0] || '').trim()
        if (!label) label = t('slide.pageAlt', { n: s.number })
      }
    }
  } else {
    label = (s.title || s.texts?.[0] || '').trim()
    if (!label) label = t('slide.pageAlt', { n: s.number })
  }
  const short = label.length > 52 ? `${label.slice(0, 49)}…` : label
  const active = i === state.currentSlide
  const pendClass = pending ? ' slide-outline-item-pending' : ''
  const activeClass = active ? ' active' : ''
  return `<li><button type="button" class="slide-outline-item${activeClass}${pendClass}" data-idx="${i}" title="${escapeHtml(label)}"><span class="slide-outline-label">${escapeHtml(short)}</span><span class="slide-outline-page">${s.number}</span></button></li>`
}

/** 译文侧「文档大纲」已展开时批量翻译各页标题（上传后默认展开不会触发 toggle，需主动调用） */
function kickoffOutlineTitlesIfTranslatedPanelOpen() {
  const wrap = $('#slide-outline-wrap-translated')
  if (!wrap?.open || !state.slides?.length) return
  void ensureOutlineTitlesTranslated()
}

async function ensureOutlineTitlesTranslated() {
  if (!state.slides?.length) return
  if (state.outlineTitlesFetched) return
  if (state.outlineTitlesLoading) return

  const n = state.slides.length
  const zhTitles = []
  const needIdx = []
  const needRaw = []

  for (let i = 0; i < n; i++) {
    const line0 = state.translatedSlides[i]?.[0]
    if (line0 != null && String(line0).trim()) {
      zhTitles[i] = String(line0).trim()
      continue
    }
    const s = state.slides[i]
    const raw = (s.title || s.texts?.[0] || '').trim() || t('slide.pageAlt', { n: s.number })
    needIdx.push(i)
    needRaw.push(raw)
    zhTitles[i] = null
  }

  if (needIdx.length === 0) {
    state.outlineTitlesZh = zhTitles
    state.outlineTitlesFetched = true
    renderSlideOutline()
    return
  }

  state.outlineTitlesLoading = true
  renderSlideOutline()

  const t0 = Date.now()
  try {
    const translated = await freeTranslateSlide(needRaw)
    needIdx.forEach((slideIdx, k) => {
      const out = translated[k] != null ? String(translated[k]).trim() : ''
      zhTitles[slideIdx] = out || needRaw[k]
    })
    state.outlineTitlesZh = zhTitles
    state.outlineTitlesFetched = true
    track('ai.call', {
      feature: 'translate',
      mode: 'outline_titles',
      duration_ms: Date.now() - t0,
      lines: needIdx.length,
    })
  } catch (err) {
    console.error('Outline titles translate failed:', err)
    track('api.error', {
      feature: 'translate',
      message: String(err?.message || err),
      mode: 'outline_titles',
    })
    needIdx.forEach((slideIdx, k) => {
      zhTitles[slideIdx] = needRaw[k]
    })
    state.outlineTitlesZh = zhTitles
    state.outlineTitlesFetched = true
  } finally {
    state.outlineTitlesLoading = false
    renderSlideOutline()
  }
}

function updatePptSplitStackState() {
  const active = !!(state.slides?.length)
  document.querySelectorAll('.ppt-split-stack').forEach((el) => {
    el.classList.toggle('ppt-split-active', active)
  })
  const pc = $('.ppt-container')
  if (pc) pc.classList.toggle('ppt-has-slides', active)
}

function syncPptOutlineCollapseClass() {
  const vert = !!$('.ppt-container')?.classList.contains('layout-vertical')
  document.querySelectorAll('.ppt-split-stack').forEach((stack) => {
    if (vert) {
      stack.classList.remove('ppt-split-collapsed')
      return
    }
    const wrap = stack.querySelector('.slide-outline-wrap')
    if (!wrap || wrap.classList.contains('hidden')) {
      stack.classList.remove('ppt-split-collapsed')
      return
    }
    stack.classList.toggle('ppt-split-collapsed', !wrap.open)
  })
}

/** 原版 / 译文 / 左侧独立栏 的大纲列表：把当前页条目滚到可视区中部，两侧位置对齐 */
function scrollOutlineListsToActiveItem() {
  if (!state.slides?.length) return
  const idx = state.currentSlide
  requestAnimationFrame(() => {
    document.querySelectorAll('.slide-outline-scroll, .ppt-stack-rail-scroll').forEach((scrollEl) => {
      const btn = scrollEl.querySelector(`.slide-outline-item[data-idx="${idx}"]`)
      if (btn) {
        btn.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'auto' })
      }
    })
  })
}

function renderSlideOutline() {
  const pairs = [
    { wrap: $('#slide-outline-wrap'), list: $('#slide-outline-list'), useTranslated: false },
    { wrap: $('#slide-outline-wrap-translated'), list: $('#slide-outline-list-translated'), useTranslated: true },
    { wrap: $('#slide-outline-wrap-stack'), list: $('#slide-outline-list-stack'), useTranslated: false },
  ]
  for (const { wrap, list, useTranslated } of pairs) {
    if (!wrap || !list) continue
    if (!state.slides?.length) {
      wrap.classList.add('hidden')
      list.innerHTML = ''
      continue
    }
    wrap.classList.remove('hidden')
    list.innerHTML = state.slides.map((s, i) => outlineItemHtml(s, i, useTranslated)).join('')
  }
  updatePptSplitStackState()
  syncPptOutlineCollapseClass()
  scrollOutlineListsToActiveItem()
}

function initPptOutlineResizer() {
  const minOutline = 72
  const minBody = 100

  document.querySelectorAll('.ppt-split-resizer-h').forEach((resizer) => {
    resizer.addEventListener('mousedown', (e) => {
      e.preventDefault()
      const stack = resizer.closest('.ppt-split-stack')
      const host = stack?.querySelector('.ppt-split-outline-host')
      if (!stack || !host || !stack.classList.contains('ppt-split-active')) return

      const startY = e.clientY
      const startH = host.getBoundingClientRect().height
      const resizerH = resizer.offsetHeight || 1
      resizer.classList.add('dragging')

      function applyHeight(px) {
        const sRect = stack.getBoundingClientRect()
        const maxH = Math.max(minOutline, sRect.height - minBody - resizerH)
        const h = Math.min(maxH, Math.max(minOutline, Math.round(px)))
        document.querySelectorAll('.ppt-split-stack.ppt-split-active').forEach((s) => {
          s.style.setProperty('--ppt-outline-height', `${h}px`)
        })
      }

      function onMove(ev) {
        applyHeight(startH + (ev.clientY - startY))
      }

      function onUp() {
        resizer.classList.remove('dragging')
        document.removeEventListener('mousemove', onMove)
        document.removeEventListener('mouseup', onUp)
        window.dispatchEvent(new Event('resize'))
      }

      document.addEventListener('mousemove', onMove)
      document.addEventListener('mouseup', onUp)
    })
  })
}

function initSlideOutline() {
  /* 委托到 main：独立左侧栏的大纲列表在 details 外（.ppt-stack-rail-scroll），点条目不会冒泡到 .slide-outline-wrap */
  const mainLayout = document.querySelector('.main-layout')
  if (mainLayout) {
    mainLayout.addEventListener('click', (e) => {
      const btn = e.target.closest('.slide-outline-item')
      if (!btn) return
      const idx = parseInt(btn.dataset.idx, 10)
      if (Number.isNaN(idx) || idx < 0 || idx >= state.slides.length) return
      if (idx === state.currentSlide) return
      state.currentSlide = idx
      renderCurrentSlide()
      reportPptView('outline')
    })
  }

  const syncWraps = document.querySelectorAll('.slide-outline-wrap[data-outline-sync]')
  if (syncWraps.length < 2) return
  let syncing = false
  syncWraps.forEach((el) => {
    el.addEventListener('toggle', () => {
      if (syncing) return
      syncing = true
      syncWraps.forEach((other) => {
        if (other !== el) other.open = el.open
      })
      syncing = false
      syncPptOutlineCollapseClass()
      if (el.open) {
        kickoffOutlineTitlesIfTranslatedPanelOpen()
      }
      window.dispatchEvent(new Event('resize'))
    })
  })
}

function initSlideNav() {
  $('#btn-prev-slide').addEventListener('click', () => {
    if (state.currentSlide > 0) {
      state.currentSlide--
      renderCurrentSlide()
      reportPptView('nav_prev')
    }
  })
  $('#btn-next-slide').addEventListener('click', () => {
    if (state.currentSlide < state.slides.length - 1) {
      state.currentSlide++
      renderCurrentSlide()
      reportPptView('nav_next')
    }
  })

  document.addEventListener('keydown', (e) => {
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.isContentEditable) return
    if (e.key === 'ArrowLeft' && state.slides.length) {
      const prev = state.currentSlide
      state.currentSlide = Math.max(0, state.currentSlide - 1)
      renderCurrentSlide()
      if (prev !== state.currentSlide) reportPptView('keyboard')
    }
    if (e.key === 'ArrowRight' && state.slides.length) {
      const prev = state.currentSlide
      state.currentSlide = Math.min(state.slides.length - 1, state.currentSlide + 1)
      renderCurrentSlide()
      if (prev !== state.currentSlide) reportPptView('keyboard')
    }
  })
}

// ===== Translation =====
function initTranslation() {
  $('#btn-translate-slide').addEventListener('click', async () => {
    if (!isConfigured()) {
      showToast(t('toast.needKeyForTranslate'), 'info')
      return
    }

    const slide = state.slides[state.currentSlide]
    if (!slide) return

    const btn = $('#btn-translate-slide')
    btn.disabled = true
    btn.innerHTML = aiRefineLoadingBtnHtml()

    const translatedEl = $('#translated-slide-content')
    translatedEl.classList.remove('hidden')
    const transPlaceholder = $('#ppt-translated-body .placeholder-text')
    if (transPlaceholder) transPlaceholder.style.display = 'none'
    translatedEl.innerHTML = `<div class="slide-card"><p><span class="loading-spinner"></span>${escapeHtml(t('aiRefine.loading'))}</p></div>`

    const t0 = Date.now()
    try {
      const translated = await translateSlide(slide.texts)
      state.translatedSlides[state.currentSlide] = translated
      renderCurrentSlide()
      showToast(t('toast.translateDone'), 'success')
      track('ai.call', {
        feature: 'translate',
        mode: 'refine_api',
        duration_ms: Date.now() - t0,
        slide_index: state.currentSlide,
      })
    } catch (err) {
      track('api.error', {
        feature: 'translate',
        message: String(err?.message || err),
        mode: 'refine_api',
      })
      showToast(t('toast.translateFail', { msg: err.message }), 'error')
      translatedEl.innerHTML = `<div class="slide-card"><p style="color:var(--danger)">${escapeHtml(t('aiRefine.fail', { msg: err.message }))}</p></div>`
    } finally {
      btn.disabled = false
      btn.innerHTML = aiRefineBtnHtml()
    }
  })

  initDownloadDropdown()
}

// ===== PDF Download =====
function initDownloadDropdown() {
  const dropdown = $('#download-dropdown')
  const toggleBtn = $('#btn-download-toggle')

  toggleBtn.addEventListener('click', () => dropdown.classList.toggle('open'))

  document.addEventListener('click', (e) => {
    if (!dropdown.contains(e.target)) dropdown.classList.remove('open')
  })

  $$('.download-option').forEach(btn => {
    btn.addEventListener('click', () => {
      dropdown.classList.remove('open')
      downloadTranslatedPDF(btn.dataset.mode)
    })
  })
}

function wrapText(ctx, text, maxWidth) {
  const lines = []
  let line = ''
  for (const char of text) {
    const test = line + char
    if (ctx.measureText(test).width > maxWidth && line) {
      lines.push(line)
      line = char
    } else {
      line = test
    }
  }
  if (line) lines.push(line)
  return lines
}

const FONT_FAMILY = '"PingFang SC","Microsoft YaHei","Noto Sans SC",sans-serif'
const BLOCK_RENDER_SCALE = 5
const LINE_HEIGHT_FACTOR = 1.3
const TEXT_BOTTOM_PAD_FACTOR = 0.3

let measureCanvas = null
function getMeasureCtx() {
  if (!measureCanvas) {
    measureCanvas = document.createElement('canvas')
    measureCanvas.width = 8
    measureCanvas.height = 8
  }
  return measureCanvas.getContext('2d')
}

function textBlockHeightPx(ctx, text, fontSizePx, maxWidthPx) {
  if (!text) return 0
  ctx.font = `600 ${fontSizePx}px ${FONT_FAMILY}`
  const lines = wrapText(ctx, text, maxWidthPx)
  const lh = fontSizePx * LINE_HEIGHT_FACTOR
  return lines.length * lh + fontSizePx * TEXT_BOTTOM_PAD_FACTOR
}

function fitFontSizeToRect(ctx, text, maxWidthPx, maxHeightPx, initialFontPx, minFontPx = 4) {
  if (!text || maxWidthPx <= 0 || maxHeightPx <= 0) return Math.max(minFontPx, initialFontPx)
  if (textBlockHeightPx(ctx, text, initialFontPx, maxWidthPx) <= maxHeightPx) return initialFontPx
  let lo = minFontPx
  let hi = initialFontPx
  for (let i = 0; i < 28 && hi - lo > 0.15; i++) {
    const mid = (lo + hi) / 2
    if (textBlockHeightPx(ctx, text, mid, maxWidthPx) <= maxHeightPx) lo = mid
    else hi = mid
  }
  return lo
}

function fitPdfOverlayFontSizes(containerEl) {
  const img = containerEl.querySelector('img')
  if (!img || !img.offsetWidth) return
  if (!img.complete) {
    img.addEventListener('load', () => fitPdfOverlayFontSizes(containerEl), { once: true })
    return
  }
  const ctx = getMeasureCtx()
  const cqiBase = containerEl.clientWidth
  const overlays = containerEl.querySelectorAll('.pdf-text-overlay')
  for (const el of overlays) {
    const wPct = parseFloat(el.style.width) || 0
    const hPct = parseFloat(el.style.height) || parseFloat(el.style.minHeight) || 0
    const cqi = parseFloat(el.dataset.initialCqi)
    if (!Number.isFinite(cqi) || !wPct || !hPct) continue
    const text = el.innerText || ''
    const maxW = img.clientWidth * (wPct / 100)
    const maxH = img.clientHeight * (hPct / 100)
    const initialPx = (cqi / 100) * cqiBase
    const minPx = Math.max(3, initialPx * 0.28)
    const fitPx = fitFontSizeToRect(ctx, text, maxW, maxH, initialPx, minPx)
    el.style.fontSize = `${fitPx}px`
  }
}

function schedulePdfOverlayFit(rootEl) {
  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      const c = rootEl.querySelector('.pdf-page-overlay')
      if (c) fitPdfOverlayFontSizes(c)
    })
  })
}

function renderBlockCanvas(text, blockW, blockH, fontSize) {
  const canvasW = Math.ceil(blockW * BLOCK_RENDER_SCALE)
  const canvasH = Math.ceil(blockH * BLOCK_RENDER_SCALE)
  const ctx = getMeasureCtx()
  const initialFs = fontSize * BLOCK_RENDER_SCALE
  const minFs = Math.max(2, initialFs * 0.28)
  const scaledFs = fitFontSizeToRect(ctx, text, canvasW, canvasH, initialFs, minFs)

  const tmpCanvas = document.createElement('canvas')
  tmpCanvas.width = canvasW
  tmpCanvas.height = 10
  const tmpCtx = tmpCanvas.getContext('2d')
  tmpCtx.font = `600 ${scaledFs}px ${FONT_FAMILY}`
  const wrappedLines = wrapText(tmpCtx, text, canvasW)
  const lineHeight = scaledFs * LINE_HEIGHT_FACTOR

  const canvas = document.createElement('canvas')
  canvas.width = canvasW
  canvas.height = canvasH
  const drawCtx = canvas.getContext('2d')

  drawCtx.fillStyle = '#ffffff'
  drawCtx.fillRect(0, 0, canvasW, canvasH)
  drawCtx.fillStyle = '#1a1a2e'
  drawCtx.font = `600 ${scaledFs}px ${FONT_FAMILY}`
  let textY = scaledFs
  for (const line of wrappedLines) {
    if (textY - lineHeight * 0.25 > canvasH) break
    drawCtx.fillText(line, 0, textY)
    textY += lineHeight
  }

  return canvas
}

async function downloadTranslatedPDF(mode) {
  const toggleBtn = $('#btn-download-toggle')
  toggleBtn.disabled = true
  const originalText = toggleBtn.innerHTML

  try {
    const untranslated = []
    for (let i = 0; i < state.slides.length; i++) {
      if (!state.translatedSlides[i]) untranslated.push(i)
    }

    if (untranslated.length > 0) {
      toggleBtn.innerHTML = `<span class="loading-spinner"></span>${escapeHtml(t('pdf.remaining', { n: untranslated.length }))}`
      await Promise.all(untranslated.map(async (idx) => {
        state.translatedSlides[idx] = await freeTranslateSlide(state.slides[idx].texts)
      }))
      renderCurrentSlide()
    }

    toggleBtn.innerHTML = `<span class="loading-spinner"></span>${escapeHtml(t('pdf.generating'))}`

    if (!state.pdfFile) { showToast(t('toast.pdfNoFile'), 'error'); return }

    const pdfLib = await import(/* @vite-ignore */ 'https://cdn.jsdelivr.net/npm/pdf-lib@1.17.1/+esm')
    const { PDFDocument } = pdfLib

    const originalBytes = await state.pdfFile.arrayBuffer()
    const srcDoc = await PDFDocument.load(originalBytes)
    const outDoc = await PDFDocument.create()

    for (let i = 0; i < state.slides.length; i++) {
      const slide = state.slides[i]
      if (!slide.isPDF) continue

      const pageIdx = slide.number - 1
      const translated = state.translatedSlides[i]
      const srcPage = srcDoc.getPage(pageIdx)
      const { width: pageW, height: pageH } = srcPage.getSize()

      if (mode === 'bilingual') {
        const [origPage] = await outDoc.copyPages(srcDoc, [pageIdx])
        outDoc.addPage(origPage)
      }

      const [transPage] = await outDoc.copyPages(srcDoc, [pageIdx])
      outDoc.addPage(transPage)

      if (translated && slide.textBlocks) {
        for (let j = 0; j < slide.textBlocks.length; j++) {
          const block = slide.textBlocks[j]
          const text = translated[j]
          if (!text || isNumericBlock(block.text)) continue

          const bx = (block.x / 100) * pageW
          const byTop = (block.y / 100) * pageH
          const bw = (block.w / 100) * pageW
          const bh = (block.h / 100) * pageH
          const fontSize = (block.fontSizeCqi / 100) * pageW

          const blockCanvas = renderBlockCanvas(text, bw, bh, fontSize)

          const pngDataUrl = blockCanvas.toDataURL('image/png')
          const base64 = pngDataUrl.split(',')[1]
          const pngBytes = Uint8Array.from(atob(base64), c => c.charCodeAt(0))
          const embeddedImg = await outDoc.embedPng(pngBytes)

          transPage.drawImage(embeddedImg, {
            x: bx,
            y: pageH - byTop - bh,
            width: bw,
            height: bh,
          })
        }
      }
    }

    const pdfBytes = await outDoc.save()
    const blob = new Blob([pdfBytes], { type: 'application/pdf' })
    const suffix = mode === 'bilingual' ? t('pdf.suffixBilingual') : t('pdf.suffixTranslated')
    downloadFile(blob, `ClassMateAI-${suffix}-${formatTimestamp()}.pdf`)
    showToast(t('toast.pdfDownloaded', { suffix }), 'success')
  } catch (err) {
    console.error('PDF download failed:', err)
    track('api.error', { feature: 'pdf_export', message: String(err?.message || err) })
    showToast(t('toast.pdfFail', { msg: err.message }), 'error')
  } finally {
    toggleBtn.disabled = false
    toggleBtn.innerHTML = originalText
  }
}

// ===== AI Chat =====
function initChat() {
  const chatInput = $('#chat-input')
  const btnSend = $('#btn-send-chat')
  const messagesEl = $('#chat-messages')
  const btnSuggestExplain = $('#btn-suggest-explain')
  const btnSuggestSummarize = $('#btn-suggest-summarize')
  const cbNewbieMode = $('#cb-newbie-mode')

  if (btnSuggestExplain) {
    btnSuggestExplain.addEventListener('click', () => {
      sendMessage(t('chat.msg.explainSlide'), { entry: 'suggest_explain' })
    })
  }

  if (btnSuggestSummarize) {
    btnSuggestSummarize.addEventListener('click', () => {
      sendMessage(t('chat.msg.summarize'), { entry: 'suggest_summarize' })
    })
  }

  async function sendMessage(overrideText, opts = {}) {
    const text = typeof overrideText === 'string' ? overrideText : chatInput.value.trim()
    if (!text) return

    if (!isConfigured()) {
      showToast(t('toast.configureKey'), 'error')
      return
    }

    const entry = opts.entry ?? 'manual'
    const isNewbie = cbNewbieMode && cbNewbieMode.checked

    const payloadText = isNewbie ? `${text}${t('chat.newbie.suffix')}` : text
    const displayText = isNewbie ? `${t('chat.newbie.prefix')}${text}` : text

    chatInput.value = ''
    chatInput.style.height = 'auto' // shrink back when cleared
    chatInput.style.overflowY = 'hidden'
    appendMessage('user', displayText)
    state.chatHistory.push({ role: 'user', content: payloadText })

    const isFullDocQuery =
      /整份文档|全文|全部|总结/.test(payloadText) ||
      /\b(full document|entire document|all pages|summarize|summary)\b/i.test(payloadText)
    const contextToSend = isFullDocQuery ? getFullDocumentContext() : getCurrentSlideContext()
    const feature =
      entry === 'suggest_summarize' || (entry === 'manual' && isFullDocQuery) ? 'summary' : 'chat'

    const botMsgEl = appendMessage('bot', getTypingIndicatorHtml())
    const bodyEl = botMsgEl.querySelector('.msg-body')

    btnSend.disabled = true
    chatInput.disabled = true

    const t0 = Date.now()
    try {
      let accumulated = ''
      let streamRaf = null
      await chatWithAI(state.chatHistory, contextToSend, {
        onChunk: (_chunk, fullText) => {
          accumulated = fullText
          if (streamRaf != null) return
          streamRaf = requestAnimationFrame(() => {
            streamRaf = null
            const trimmed = accumulated.trim()
            bodyEl.innerHTML = trimmed
              ? formatChatMessage(accumulated)
              : getTypingIndicatorHtml()
            messagesEl.scrollTop = messagesEl.scrollHeight
          })
        }
      })

      if (streamRaf != null) {
        cancelAnimationFrame(streamRaf)
        streamRaf = null
      }
      bodyEl.innerHTML = formatChatMessage(accumulated)
      messagesEl.scrollTop = messagesEl.scrollHeight

      state.chatHistory.push({ role: 'assistant', content: accumulated })
      track('ai.call', {
        feature,
        entry,
        duration_ms: Date.now() - t0,
        newbie_mode: !!isNewbie,
        has_slides: state.slides.length > 0,
      })
    } catch (err) {
      bodyEl.innerHTML = `<p style="color:var(--danger)">${escapeHtml(t('toast.chatError', { msg: err.message }))}</p>`
      track('api.error', {
        feature,
        entry,
        message: String(err?.message || err),
      })
    } finally {
      btnSend.disabled = false
      chatInput.disabled = false
      chatInput.focus()
      messagesEl.scrollTop = messagesEl.scrollHeight
    }
  }

  btnSend.addEventListener('click', sendMessage)

  chatInput.addEventListener('input', () => {
    chatInput.style.height = 'auto'
    chatInput.style.height = chatInput.scrollHeight + 'px'
    
    const maxHeight = parseFloat(getComputedStyle(chatInput).maxHeight)
    if (chatInput.scrollHeight >= maxHeight) {
      chatInput.style.overflowY = 'auto'
    } else {
      chatInput.style.overflowY = 'hidden'
    }
  })

  chatInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  })
}

function appendMessage(role, content) {
  const messagesEl = $('#chat-messages')

  const msgEl = document.createElement('div')
  msgEl.className = `chat-msg ${role}`
  msgEl.innerHTML = `
    <div class="msg-body">${role === 'user' ? `<p>${escapeHtml(content)}</p>` : content}</div>
  `
  messagesEl.appendChild(msgEl)
  messagesEl.scrollTop = messagesEl.scrollHeight
  return msgEl
}

function applyInlineMarkdownChunk(text) {
  let content = text
  let parts = content.split('**')
  content = parts[0]
  let bold = false
  for (let i = 1; i < parts.length; i++) {
    bold = !bold
    content += (bold ? '<strong>' : '</strong>') + parts[i]
  }
  content = content.replace(/(^|\s)\*([^\s*][^\n*]*?)\*/g, '$1<em>$2</em>')
  content = content.replace(/`([^`]+)(?:`|$)/g, '<code style="background:rgba(0,0,0,0.06);padding:2px 6px;border-radius:6px;font-size:0.85em;">$1</code>')
  return content
}

function isPipeDelimitedTableRow(s) {
  const t = s.trim()
  return t.startsWith('|') && t.endsWith('|')
}

function isMarkdownTableSeparatorLine(s) {
  const t = s.trim()
  if (!t.includes('|') || !/-/.test(t)) return false
  return /^[\s|\-:]+$/.test(t)
}

function isTableSeparatorRow(row) {
  const r = row.trim()
  if (isMarkdownTableSeparatorLine(r)) return true
  return /^\|[\s\-:|]+\|$/.test(r)
}

function formatChatMessage(text) {
  let safeText = escapeHtml(text)

  // 1. Isolate code blocks
  const codeBlocks = []
  safeText = safeText.replace(/```[^\n]*(?:\n|)([\s\S]*?)(?:```|$)/g, (match, code) => {
    codeBlocks.push(code)
    return `\n___CODE_BLOCK_${codeBlocks.length - 1}___\n`
  })

  const lines = safeText.split('\n')
  const result = []
  
  let boldOpen = false

  for (let i = 0; i < lines.length; i++) {
    let line = lines[i]
    const trimmed = line.trim()

    if (trimmed.startsWith('___CODE_BLOCK_')) {
      const match = trimmed.match(/^___CODE_BLOCK_(\d+)___$/)
      if (match) {
        const code = codeBlocks[parseInt(match[1])]
        result.push(`<pre style="background:var(--bg-secondary);padding:12px;border-radius:12px;overflow-x:auto;margin:8px 0;font-family:monospace;font-size:0.9em;box-shadow:inset 0 1px 4px rgba(0,0,0,0.05);"><code>${code.trim()}</code></pre>`)
      }
      continue
    }

    if (!trimmed) {
      result.push('<div style="height:4px"></div>')
      continue
    }

    // Table: pipe rows + markdown separator lines (|----| or streaming-incomplete |----)
    if (isPipeDelimitedTableRow(trimmed) || (isMarkdownTableSeparatorLine(trimmed) && result.length > 0)) {
      if (!isPipeDelimitedTableRow(trimmed)) {
        // orphan separator line without a preceding pipe row in this pass — show nothing, skip dash wall
        continue
      }
      const tableRows = []
      while (i < lines.length) {
        const t = lines[i].trim()
        if (!t) break
        if (isPipeDelimitedTableRow(t) || isMarkdownTableSeparatorLine(t)) {
          tableRows.push(t)
          i++
        } else break
      }
      i--

      const dataRows = tableRows.filter(r => !isTableSeparatorRow(r))

      if (dataRows.length > 0) {
        let tableHtml = '<table style="border-collapse:collapse;width:100%;margin:10px 0;font-size:1em;">'
        dataRows.forEach((row, idx) => {
          const rawCells = row.split('|').filter((c, ci, arr) => ci > 0 && ci < arr.length - 1).map(c => c.trim())
          const tag = idx === 0 ? 'th' : 'td'
          const bgStyle = idx === 0
            ? 'background:var(--bg-secondary);font-weight:600;'
            : (idx % 2 === 0 ? 'background:rgba(0,0,0,0.02);' : '')
          tableHtml += '<tr>'
          rawCells.forEach(cell => {
            const inner = applyInlineMarkdownChunk(cell)
            tableHtml += `<${tag} style="border:1px solid var(--border);padding:8px 12px;text-align:left;${bgStyle}">${inner}</${tag}>`
          })
          tableHtml += '</tr>'
        })
        tableHtml += '</table>'
        result.push(tableHtml)
      }
      continue
    }

    let content = line
    let wrapperStart = ''
    let wrapperEnd = ''

    // Headers
    const hMatch = trimmed.match(/^(#{1,6})\s+(.*)$/)
    if (hMatch) {
      const level = hMatch[1].length
      content = hMatch[2]
      // 用 em 相对 .msg-body，避免 rem 跟根元素走、正文跟 --chat-msg-font-size 走时上下块字号脱节
      const size = level === 1 ? 1.28 : level === 2 ? 1.14 : level === 3 ? 1.08 : 1.02
      wrapperStart = `<h${level} style="margin: 14px 0 8px; font-weight: 600; font-size: ${size}em;">`
      wrapperEnd = `</h${level}>`
    }
    // Horizontal Rule (avoid mistaking |---| table junk for HR; no pipe chars)
    else if (!trimmed.includes('|') && trimmed.match(/^[-*_]{3,}$/)) {
      result.push('<hr style="border: 0; border-top: 1px solid var(--border); margin: 16px 0;">')
      continue
    }
    // Unordered Lists
    else if (trimmed.match(/^[-*]\s+/)) {
      content = trimmed.replace(/^[-*]\s+/, '')
      wrapperStart = `<li style="margin-bottom: 6px; line-height: 1.6;">`
      wrapperEnd = `</li>`
    }
    // Ordered Lists
    else if (trimmed.match(/^\d+\.\s+/)) {
      content = trimmed
      wrapperStart = `<div style="margin-left: 8px; margin-bottom: 6px; line-height: 1.6;">`
      wrapperEnd = `</div>`
    }
    // Normal Paragraph
    else {
      content = trimmed
      wrapperStart = `<div style="margin-bottom: 6px; line-height: 1.6;">`
      wrapperEnd = `</div>`
    }

    // Inline **bold** (track boldOpen across lines for unclosed **)
    let parts = content.split('**')
    content = parts[0]
    for (let j = 1; j < parts.length; j++) {
      boldOpen = !boldOpen
      content += (boldOpen ? '<strong>' : '</strong>') + parts[j]
    }

    content = content.replace(/(^|\s)\*([^\s*][^\n*]*?)\*/g, '$1<em>$2</em>')
    content = content.replace(/`([^`]+)(?:`|$)/g, '<code style="background:rgba(0,0,0,0.06);padding:2px 6px;border-radius:6px;font-size:0.85em;">$1</code>')

    result.push(wrapperStart + content + wrapperEnd)
  }

  let finalHtml = result.join('')
  
  if (boldOpen) {
    finalHtml += '</strong>'
  }

  // Group adjacent list items
  finalHtml = finalHtml.replace(/(<li style.*?<\/li>)+/g, '<ul style="padding-left:22px; margin-bottom:12px; list-style-type:disc;">$&</ul>')
  
  return finalHtml
}

function getCurrentSlideContext() {
  if (state.slides.length === 0) return ''
  const slide = state.slides[state.currentSlide]
  return `${t('context.slideCtx', { n: state.currentSlide + 1 })} ${slide.texts.join('\n')}`
}

// ===== Tabs =====
function initTabs() {
  const tabBtns = $$('.tab-btn')
  tabBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      tabBtns.forEach(b => b.classList.remove('active'))
      btn.classList.add('active')
      $$('.tab-content').forEach((tabEl) => tabEl.classList.remove('active'))
      $(`#tab-${btn.dataset.tab}`).classList.add('active')
    })
  })
}

function renderLiveTranscript(el, fullText, statusText) {
  const text = (fullText || '').trim()
  const status = (statusText || '').trim()
  if (!text && !status) {
    el.innerHTML = `<p class="placeholder-text">${escapeHtml(t('recorder.placeholder'))}</p>`
    return
  }
  const parts = []
  if (text) parts.push(`<p>${escapeHtml(text)}</p>`)
  if (status) parts.push(`<p class="transcript-status">${escapeHtml(status)}</p>`)
  el.innerHTML = parts.join('')
}

// ===== Recorder =====
function initRecorder() {
  const btnRecord = $('#btn-record')
  const recordTime = $('#record-time')
  const recorderSpeechLang = $('#recorder-speech-lang')
  const transcriptText = $('#transcript-text')
  const btnCorrect = $('#btn-correct')
  const btnSaveTxt = $('#btn-save-txt')
  const btnSaveAudio = $('#btn-save-audio')

  function syncRecorderSpeechLangFromStorage() {
    if (!recorderSpeechLang) return
    recorderSpeechLang.value = getSpeechRecognitionLang()
  }

  syncRecorderSpeechLangFromStorage()

  recorderSpeechLang?.addEventListener('change', () => {
    let v = (recorderSpeechLang.value || 'en-US').trim()
    if (!ALLOWED_SPEECH_RECOGNITION_LANGS.has(v)) v = 'en-US'
    localStorage.setItem('speech_recognition_lang', v)
    recorderSpeechLang.value = v
    const settingsSel = $('#speech-recognition-lang')
    if (settingsSel) settingsSel.value = v
  })

  state.recorder = new Recorder({
    getRecognitionLang: getSpeechRecognitionLang,
    onTranscript: ({ fullText, statusText }) => {
      renderLiveTranscript(transcriptText, fullText, statusText)
    },
    onStatusChange: (status, err) => {
      if (status === 'error') {
        showToast(err?.message || t('error.whisperLoad'), 'error')
      }
      if (status === 'recording') {
        btnRecord.classList.add('recording')
        btnRecord.innerHTML = `<span class="record-dot"></span>${t('recorder.stop')}`
      } else if (status === 'stopped' || status === 'error') {
        btnRecord.classList.remove('recording')
        btnRecord.innerHTML = `<span class="record-dot"></span>${t('recorder.start')}`
        btnCorrect.disabled = !state.recorder.getTranscript()
        btnSaveTxt.disabled = !state.recorder.getTranscript()
        btnSaveAudio.disabled = !state.recorder.getAudioBlob()
      }
    },
    onTimeUpdate: (time) => {
      recordTime.textContent = time
    }
  })

  registerRecorderStateGetter(() => !!state.recorder?.isRecording)
  refreshRecorderButtonLabels()

  btnRecord.addEventListener('click', async () => {
    if (state.recorder.isRecording) {
      btnRecord.disabled = true
      try {
        await state.recorder.stop()
        showToast(t('toast.recordStopped'), 'info')
      } catch (err) {
        showToast(err.message || t('error.whisperLoad'), 'error')
      } finally {
        btnRecord.disabled = false
      }
    } else {
      try {
        await state.recorder.start()
        showToast(t('toast.recordStart'), 'success')
      } catch (err) {
        showToast(err.message, 'error')
      }
    }
  })

  // AI Correction
  btnCorrect.addEventListener('click', async () => {
    if (!isConfigured()) {
      showToast(t('toast.configureKey'), 'error')
      return
    }

    const transcript = transcriptText.innerText.trim()
    if (!transcript) return

    btnCorrect.disabled = true
    btnCorrect.innerHTML = `<span class="loading-spinner"></span>${escapeHtml(t('correct.loading'))}`

    const t0 = Date.now()
    try {
      const slideContext = state.slides.length > 0
        ? state.slides.map((s, i) => `[P${i+1}] ${s.texts.join(' ')}`).join('\n')
        : ''

      const corrected = await correctTranscript(transcript, slideContext)
      transcriptText.innerHTML = corrected
        .split('\n')
        .map(line => `<p>${escapeHtml(line)}</p>`)
        .join('')

      showToast(t('toast.correctDone'), 'success')
      track('ai.call', {
        feature: 'correct',
        duration_ms: Date.now() - t0,
        transcript_chars: transcript.length,
      })
    } catch (err) {
      track('api.error', {
        feature: 'correct',
        message: String(err?.message || err),
      })
      showToast(t('toast.correctFail', { msg: err.message }), 'error')
    } finally {
      btnCorrect.disabled = false
      btnCorrect.innerHTML = t('recorder.correct')
    }
  })

  // Save Text
  btnSaveTxt.addEventListener('click', () => {
    const text = transcriptText.innerText.trim()
    if (!text) return
    downloadText(text, `ClassMateAI-transcript-${formatTimestamp()}.txt`)
    showToast(t('toast.txtSaved'), 'success')
  })

  // Save Audio
  btnSaveAudio.addEventListener('click', () => {
    const blob = state.recorder.getAudioBlob()
    if (!blob) return
    downloadFile(blob, `ClassMateAI-recording-${formatTimestamp()}.webm`)
    showToast(t('toast.audioSaved'), 'success')
  })
}

// ===== Panel Resizer =====
function initPanelResizer() {
  const layout = document.querySelector('.main-layout')
  const resizers = layout.querySelectorAll('.panel-resizer')

  resizers.forEach(resizer => {
    let startX, startY, prevPanel, nextPanel, prevWidth, nextWidth, prevHeight, nextHeight, isVertical

    function onMouseDown(e) {
      e.preventDefault()
      const pptRoot = resizer.closest('.ppt-container')
      if (resizer.dataset.resizer === 'outline-rail' && !pptRoot?.classList.contains('layout-vertical')) return

      startX = e.clientX
      startY = e.clientY
      prevPanel = resizer.previousElementSibling
      nextPanel = resizer.nextElementSibling

      isVertical = !!pptRoot?.classList.contains('layout-vertical')

      // 大纲竖条：DOM 顺序为 [aside 大纲] [展开按钮] [本 resizer] …，不能用 previousElementSibling（会是按钮）
      if (resizer.dataset.resizer === 'outline-rail' && pptRoot) {
        const rail = pptRoot.querySelector('.ppt-stack-outline-rail')
        prevWidth = rail ? rail.getBoundingClientRect().width : 256
      } else {
        prevWidth = prevPanel.getBoundingClientRect().width
      }
      nextWidth = nextPanel.getBoundingClientRect().width
      prevHeight = prevPanel.getBoundingClientRect().height
      nextHeight = nextPanel.getBoundingClientRect().height

      resizer.classList.add('active')
      const rowSplitOriginalTranslated = isVertical && resizer.dataset.resizer === '0'
      document.body.style.cursor = rowSplitOriginalTranslated ? 'row-resize' : 'col-resize'
      document.body.style.userSelect = 'none'

      document.addEventListener('mousemove', onMouseMove)
      document.addEventListener('mouseup', onMouseUp)
    }

    function onMouseMove(e) {
      const minW = 180
      const minH = 100

      if (resizer.dataset.resizer === 'outline-rail') {
        const ppt = resizer.closest('.ppt-container')
        if (!ppt?.classList.contains('layout-vertical')) return
        const dx = e.clientX - startX
        const containerW = ppt.getBoundingClientRect().width
        const minR = 160
        const maxR = Math.max(minR + 40, Math.min(520, containerW * 0.55))
        let w = Math.round(prevWidth + dx)
        w = Math.min(maxR, Math.max(minR, w))
        ppt.style.setProperty('--ppt-outline-rail-width', `${w}px`)
        window.dispatchEvent(new Event('resize'))
        return
      }

      if (isVertical && resizer.dataset.resizer === "0") {
        const dy = e.clientY - startY
        const newPrev = prevHeight + dy
        const newNext = nextHeight - dy
        if (newPrev < minH || newNext < minH) return
        const total = prevHeight + nextHeight
        prevPanel.style.flex = `1 1 ${(newPrev / total) * 100}%`
        nextPanel.style.flex = `1 1 ${(newNext / total) * 100}%`
      } else {
        const dx = e.clientX - startX
        const newPrev = prevWidth + dx
        const newNext = nextWidth - dx
        if (newPrev < minW || newNext < minW) return
        
        if (resizer.dataset.resizer === "0") {
          const stack = resizer.parentElement
          if (stack?.classList.contains('ppt-stack-panels')) {
            stack.style.gridTemplateColumns = `${Math.round(newPrev)}px 1px ${Math.round(newNext)}px`
          } else {
            const total = prevWidth + nextWidth
            prevPanel.style.flex = `1 1 ${(newPrev / total) * 100}%`
            nextPanel.style.flex = `1 1 ${(newNext / total) * 100}%`
          }
        } else {
          // Keep ppt-container fluid, only adjust the assistant panel width
          nextPanel.style.flex = `0 0 ${newNext}px`
        }
      }
      
      // trigger resize for PDF overlays if needed
      window.dispatchEvent(new Event('resize'))
    }

    function onMouseUp() {
      resizer.classList.remove('active')
      document.body.style.cursor = ''
      document.body.style.userSelect = ''
      document.removeEventListener('mousemove', onMouseMove)
      document.removeEventListener('mouseup', onMouseUp)
    }

    resizer.addEventListener('mousedown', onMouseDown)
  })
}

// ===== Init =====
function initPdfOverlayResizeObserver() {
  const el = $('#translated-slide-content')
  if (!el || typeof ResizeObserver === 'undefined') return
  let t = 0
  const ro = new ResizeObserver(() => {
    window.clearTimeout(t)
    t = window.setTimeout(() => {
      const c = el.querySelector('.pdf-page-overlay')
      if (c) fitPdfOverlayFontSizes(c)
    }, 100)
  })
  ro.observe(el)
}

function initSidebarToggle() {
  const btnToggle = $('#btn-toggle-assistant')
  const assistantPanel = $('.panel-assistant')
  const resizer = document.querySelector('.panel-resizer[data-resizer="1"]')
  
  if (!btnToggle || !assistantPanel) return

  btnToggle.addEventListener('click', () => {
    assistantPanel.classList.toggle('collapsed')
    const isCollapsed = assistantPanel.classList.contains('collapsed')
    
    if (isCollapsed) {
      const w = assistantPanel.getBoundingClientRect().width
      assistantPanel.style.marginRight = `-${w}px`
      if (resizer) {
        resizer.classList.add('collapsed')
        resizer.style.marginRight = '-5px'
      }
      btnToggle.innerHTML = '◀️'
    } else {
      assistantPanel.style.marginRight = '0px'
      if (resizer) {
        resizer.classList.remove('collapsed')
        resizer.style.marginRight = '0px'
      }
      btnToggle.innerHTML = '▶️'
    }
    // trigger resize logic for pdf overlay
    window.dispatchEvent(new Event('resize'))
  })
}

function initOutlineRailCollapse() {
  const ppt = $('.ppt-container')
  const stackDetails = $('#slide-outline-wrap-stack')
  const expandBtn = $('#btn-ppt-rail-expand')
  if (!ppt || !stackDetails || !expandBtn) return

  stackDetails.addEventListener(
    'click',
    (e) => {
      if (!ppt.classList.contains('layout-vertical') || !ppt.classList.contains('ppt-has-slides')) return
      if (ppt.classList.contains('ppt-outline-rail-collapsed')) return
      const sum = e.target.closest('.slide-outline-summary')
      if (!sum || !stackDetails.contains(sum)) return
      e.preventDefault()
      ppt.classList.add('ppt-outline-rail-collapsed')
      window.dispatchEvent(new Event('resize'))
    },
    true
  )

  expandBtn.addEventListener('click', () => {
    ppt.classList.remove('ppt-outline-rail-collapsed')
    window.dispatchEvent(new Event('resize'))
  })
}

function initLayoutToggle() {
  const btnToggleLayout = $('#btn-toggle-layout')
  const pptContainer = $('.ppt-container')
  if (!btnToggleLayout || !pptContainer) return
  
  btnToggleLayout.addEventListener('click', () => {
    const isVertical = pptContainer.classList.toggle('layout-vertical')
    const mainLayout = document.querySelector('.main-layout')
    if (mainLayout) mainLayout.classList.toggle('stacked-ppt-layout', isVertical)

    if (!isVertical) {
      pptContainer.style.removeProperty('--ppt-outline-rail-width')
      pptContainer.classList.remove('ppt-outline-rail-collapsed')
    }

    $('.panel-ppt-original').style.flex = ''
    $('.panel-ppt-translated').style.flex = ''

    const assistantPanel = $('.panel-assistant')
    if (assistantPanel) assistantPanel.style.flex = ''

    const pptContainerEl = $('.ppt-container')
    if (pptContainerEl) pptContainerEl.style.flex = ''

    const stackPanels = $('.ppt-stack-panels')
    if (stackPanels) {
      stackPanels.style.flex = ''
      stackPanels.style.gridTemplateColumns = ''
    }

    syncPptOutlineCollapseClass()
    window.dispatchEvent(new Event('resize'))
  })
}

function init() {
  if (!localStorage.getItem('ui_locale')) localStorage.setItem('ui_locale', 'en')
  applyStaticI18n()
  initSettings()
  initPanelTargetLang()
  initSidebarToggle()
  initLayoutToggle()
  initOutlineRailCollapse()
  initPPTUpload()
  initSlideNav()
  initSlideOutline()
  initPptOutlineResizer()
  initTranslation()
  initCourseChat()
  initTabs()
  initRecorder()
  initPanelResizer()
  initPdfOverlayResizeObserver()

  track('session.start', {
    configured: isConfigured(),
    ai_provider: (localStorage.getItem('ai_provider') || '').slice(0, 32),
  })
}

document.addEventListener('DOMContentLoaded', init)
