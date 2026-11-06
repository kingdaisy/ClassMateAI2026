import { htmlEscape, requestCourseQuestion, renderCourseResult } from './course-client.js'
import './course.css'

const EXAMPLES = [
  ['Gradient clipping', 'What is gradient clipping, and which problem does it address?'],
  ['ReLU', 'What is ReLU according to the neural-network slides?'],
  ['Convolution shapes', 'For a 7×7×3 input, eight 3×3 convolution filters, stride 1, and padding 1, what are the output shape and total parameters including biases?'],
  ['LSTM gates', 'Does an LSTM forget-gate value near one retain or discard old memory? How do the input and output gates differ?'],
]

export function initCourseChat() {
  document.title = 'ClassMateAI · CSCI 566 Course Q&A'
  document.querySelector('.tagline').textContent = 'CSCI 566 · Local course prototype'
  const input = document.querySelector('#chat-input')
  const send = document.querySelector('#btn-send-chat')
  const messages = document.querySelector('#chat-messages')
  const tab = document.querySelector('#tab-chat')
  let busy = false

  document.querySelector('[data-tab="chat"]').textContent = 'Course Q&A'
  input.placeholder = 'Ask about CSCI 566… Enter to send, Shift+Enter for a new line'
  input.setAttribute('aria-label', 'Course question')
  input.maxLength = 20000
  send.textContent = 'Ask'
  send.setAttribute('aria-label', 'Ask course question')
  messages.setAttribute('role', 'log')
  messages.setAttribute('aria-live', 'polite')
  const bar = document.createElement('div')
  bar.className = 'course-connection'
  bar.innerHTML = '<span class="course-connection-dot"></span><span id="course-connection-text">Connecting to local course workflow…</span><button id="course-reconnect" class="course-link-button">Refresh</button>'
  tab.prepend(bar)
  const suggestions = document.querySelector('.chat-suggestions')
  suggestions.classList.add('course-suggestions')
  suggestions.removeAttribute('style')
  suggestions.innerHTML = EXAMPLES.map(([title], index) => `<button class="course-example" data-example="${index}">${title}</button>`).join('')
  messages.innerHTML = `<div class="course-welcome">
    <span class="course-eyebrow">CSCI 566 · GROUNDED COURSE Q&A</span>
    <h2>Ask a question.<br>Follow the evidence.</h2>
    <p>Answers from the prepared lecture passages, with source pages you can open. When the evidence falls short, you’ll see the gap and the supplied sources.</p>
    <div class="course-flow"><span>Course passages</span><b>→</b><span>Evidence gate</span><b>→</b><span>Cited result</span></div>
    <p class="course-context-note">Context is limited to selected development pages. Each question is independent. Uploading a document in the viewer does not add it to this course context.</p>
  </div>`

  function append(role, html) {
    const element = document.createElement('div')
    element.className = `chat-msg ${role}`
    element.innerHTML = `<div class="msg-body">${html}</div>`
    messages.append(element)
    messages.scrollTop = messages.scrollHeight
    return element
  }

  async function submit(text = input.value) {
    const question = text.trim()
    if (busy || !question) return
    busy = true
    send.disabled = true
    input.disabled = true
    suggestions.querySelectorAll('button').forEach(button => { button.disabled = true })
    append('user', `<p>${htmlEscape(question)}</p>`)
    input.value = ''
    input.style.height = 'auto'
    const reply = append('bot', '<div class="course-loading" role="status"><span class="loading-spinner"></span>Running the course workflow…</div>')
    try {
      const payload = await requestCourseQuestion(question)
      reply.querySelector('.msg-body').innerHTML = renderCourseResult(payload)
    } catch (error) {
      reply.querySelector('.msg-body').innerHTML = `<div class="course-status course-status-error">Connection error</div><p>${htmlEscape(error.message)}</p>`
    } finally {
      busy = false
      send.disabled = false
      input.disabled = false
      suggestions.querySelectorAll('button').forEach(button => { button.disabled = false })
      input.focus()
      messages.scrollTop = messages.scrollHeight
    }
  }

  send.addEventListener('click', () => submit())
  input.addEventListener('keydown', event => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault()
      submit()
    }
  })
  input.addEventListener('input', () => {
    input.style.height = 'auto'
    input.style.height = `${Math.min(input.scrollHeight, 160)}px`
  })
  suggestions.addEventListener('click', event => {
    const button = event.target.closest('[data-example]')
    if (button) submit(EXAMPLES[Number(button.dataset.example)][1])
  })

  async function refreshConnection() {
    const label = document.querySelector('#course-connection-text')
    try {
      const [healthResponse, courseResponse] = await Promise.all([fetch('/api/health'), fetch('/api/course')])
      if (!healthResponse.ok || !courseResponse.ok) throw new Error('Backend unavailable')
      const health = await healthResponse.json()
      const course = await courseResponse.json()
      const offline = health.model_mode === 'fake'
      bar.dataset.state = offline ? 'offline' : health.key_configured ? 'connected' : 'setup'
      label.textContent = `${offline ? 'OFFLINE DEMO' : health.key_configured ? 'Local backend connected' : 'Backend connected · Gemini key missing'} · ${health.model_identifier} · ${course.fixture_page_count} fixture page${course.fixture_page_count === 1 ? '' : 's'}`
      const placeholder = document.querySelector('#ppt-translated-body .placeholder-text')
      if (placeholder) {
        placeholder.classList.add('course-library')
        placeholder.innerHTML = `<span class="course-eyebrow">PREPARED COURSE LIBRARY</span><h2>Your sources,<br>one click away.</h2>
          <p>${course.fixture_page_count} selected page${course.fixture_page_count === 1 ? '' : 's'} from ${course.sources.length} decks (${course.total_pdf_pages} total PDF pages). The workflow uses the selected pages only.</p>
          <div class="course-deck-list">${course.sources.map(source => `<a href="${htmlEscape(source.url)}" target="_blank" rel="noopener" class="course-deck"><strong>${htmlEscape(source.filename.replace(/^F26-/, '').replace(/-\d+p\.pdf$/, '').replaceAll('-', ' '))}</strong><span>${source.selected_pages.length} selected / ${source.page_count} pages ↗</span></a>`).join('')}</div>
          ${!offline && !health.key_configured ? '<div class="course-setup"><strong>Enable live answers</strong><p>Set GEMINI_API_KEY in the Python backend’s .env, or launch start-local.sh from the terminal where you exported it. The chat does not use browser API-key settings.</p></div>' : ''}
          ${offline ? '<div class="course-setup"><strong>Offline demonstration</strong><p>This session uses scripted decisions and source excerpts. Restart with ./start-local.sh for live Gemini after configuring your key.</p></div>' : ''}`
      }
    } catch {
      bar.dataset.state = 'error'
      label.textContent = 'Local backend unavailable · start ./start-local.sh, then refresh'
    }
  }
  document.querySelector('#course-reconnect').addEventListener('click', refreshConnection)
  refreshConnection()
}
