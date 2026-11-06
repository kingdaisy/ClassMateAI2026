// Course Q&A talks only to the local Python service. Provider keys stay on that service.
export const htmlEscape = (value) => String(value ?? '').replace(/[&<>"']/g,
  character => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[character])

export async function requestCourseQuestion(question, { fetchImpl = fetch } = {}) {
  const text = question.trim()
  if (!text) throw new Error('Enter a question first.')
  let response
  try {
    response = await fetchImpl('/api/course/question', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: text }),
    })
  } catch {
    throw new Error('The local backend is unavailable. Start ./start-local.sh, then try again.')
  }
  if (!response.ok) throw new Error('The local backend could not accept this question. Check that it is running and try again.')
  return response.json()
}

function sourceList(sources) {
  return sources.map(source => {
    const label = `${source.source_filename} · ${source.page_number ? `page ${source.page_number}` : source.source_locator || 'source'}`
    const safeUrl = /^\/api\/course\/sources\/[a-z0-9_-]+(?:#page=\d+)?$/i.test(source.url || '')
    return `<li>${safeUrl ? `<a href="${htmlEscape(source.url)}" target="_blank" rel="noopener">${htmlEscape(label)} ↗</a>` : htmlEscape(label)}
      <small>${htmlEscape(source.passage_id)}</small></li>`
  }).join('')
}

export function renderCourseResult(payload) {
  const result = payload.result
  const status = ['answered', 'abstained', 'error'].includes(result.status) ? result.status : 'error'
  const label = { answered: 'Answered', abstained: 'Abstained', error: 'Error' }[status]
  const assessment = payload.assessment
  const missing = assessment?.missing_information || []
  const sources = payload.sources || []
  const supplied = payload.retrieved_sources || []
  return `<div class="course-result">
    <div class="course-result-top"><span class="course-status course-status-${status}">${label}</span>
      <span class="course-model-mode">${payload.execution?.model_mode === 'fake' ? 'OFFLINE DEMO' : 'Course workflow'}</span></div>
    <div class="course-answer">${htmlEscape(result.answer_text)}</div>
    ${result.error_category ? `<p class="course-error-category">${htmlEscape(result.error_category)}</p>` : ''}
    ${sources.length ? `<section class="course-citations"><h4>Cited sources</h4><ul>${sourceList(sources)}</ul></section>` : ''}
    ${assessment ? `<details class="course-decision"><summary>Evidence decision</summary><p>${htmlEscape(assessment.explanation)}</p>
      ${missing.length ? `<h4>What is missing</h4><ul>${missing.map(gap => `<li>${htmlEscape(gap)}</li>`).join('')}</ul>` : ''}</details>` : ''}
    ${supplied.length ? `<details class="course-supplied"><summary>Supplied evidence (${supplied.length} pages)</summary>
      <p>These pages were supplied to the workflow. Inclusion alone does not establish support for an answer.</p>
      <ul>${sourceList(supplied)}</ul></details>` : ''}
    <p class="course-run-id">Run ID: ${htmlEscape(result.run_id)}${payload.execution?.record_saved === false ? ' · Trace could not be saved' : ''}</p>
  </div>`
}
