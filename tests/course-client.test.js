import assert from 'node:assert/strict'
import test from 'node:test'
import { requestCourseQuestion, renderCourseResult } from '../src/course-client.js'

test('question request uses only local API and question, without provider credentials/history', async () => {
  let request
  const expected = { result: { status: 'answered' } }
  const result = await requestCourseQuestion('What is ReLU?', { fetchImpl: async (url, options) => {
    request = { url, options }
    return { ok: true, json: async () => expected }
  } })
  assert.deepEqual(result, expected)
  assert.equal(request.url, '/api/course/question')
  assert.deepEqual(JSON.parse(request.options.body), { question: 'What is ReLU?' })
  assert.equal(request.options.headers.Authorization, undefined)
})

test('proxy/backend HTTP errors become actionable messages rather than raw HTML', async () => {
  await assert.rejects(requestCourseQuestion('Q', { fetchImpl: async () => ({ ok: false }) }), /backend/i)
})

test('empty question never starts a request', async () => {
  await assert.rejects(requestCourseQuestion(' ', { fetchImpl: () => assert.fail() }), /question/i)
})

const source = { passage_id: 'b5:p104', source_filename: 'RNN.pdf', page_number: 104,
  url: '/api/course/sources/b5#page=104' }

test('answered result renders cited PDF page, model mode and run identity', () => {
  const html = renderCourseResult({ result: { status: 'answered', answer_text: 'Scale large gradients [b5:p104].', run_id: 'run-1' },
    sources: [source], retrieved_sources: [source], execution: { model_mode: 'live-gemini' } })
  assert.match(html, /Answered/)
  assert.match(html, /Cited sources/)
  assert.match(html, /href="\/api\/course\/sources\/b5#page=104"/)
  assert.match(html, /run-1/)
})

test('abstention keeps supplied sources and explains the evidence gap', () => {
  const html = renderCourseResult({ result: { status: 'abstained', answer_text: 'Insufficient evidence.', run_id: 'run-2' },
    sources: [], retrieved_sources: [source], assessment: { explanation: 'Related background only.', missing_information: ['Assignment rubric.'] },
    execution: { model_mode: 'live-gemini' } })
  assert.match(html, /Abstained/)
  assert.match(html, /Assignment rubric/)
  assert.match(html, /Supplied evidence/)
  assert.match(html, /page 104/)
})

test('error result stays an error and fake mode is visibly identified', () => {
  const html = renderCourseResult({ result: { status: 'error', answer_text: 'Service unavailable.', error_category: 'model_error', run_id: 'run-3' },
    execution: { model_mode: 'fake' } })
  assert.match(html, /Error/)
  assert.match(html, /model_error/)
  assert.match(html, /OFFLINE/)
})

test('model output and source labels are escaped; arbitrary source URLs are never linked', () => {
  const html = renderCourseResult({ result: { status: 'answered', answer_text: '<img src=x onerror=alert(1)>', run_id: 'run-4' },
    sources: [{ ...source, source_filename: '<script>bad</script>', url: 'javascript:alert(1)' }] })
  assert.ok(!html.includes('<img'))
  assert.ok(!html.includes('<script>'))
  assert.ok(!html.includes('href="javascript:'))
  assert.match(html, /&lt;img/)
})
