/**
 * PPTX file parser - extracts slides text content using JSZip + XML parsing.
 * PPTX is essentially a ZIP file containing XML files.
 */

const JSZIP_CDN = 'https://cdn.jsdelivr.net/npm/jszip@3.10.1/dist/jszip.min.js'

let JSZip = null

async function loadJSZip() {
  if (JSZip) return JSZip
  if (window.JSZip) {
    JSZip = window.JSZip
    return JSZip
  }
  return new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = JSZIP_CDN
    script.crossOrigin = 'anonymous'
    script.onload = () => {
      JSZip = window.JSZip
      resolve(JSZip)
    }
    script.onerror = () => reject(new Error('Failed to load JSZip'))
    document.head.appendChild(script)
  })
}

function extractTextFromXml(xmlString) {
  const parser = new DOMParser()
  const doc = parser.parseFromString(xmlString, 'application/xml')

  const textElements = doc.getElementsByTagName('a:t')
  const paragraphs = doc.getElementsByTagName('a:p')

  const result = []
  for (const p of paragraphs) {
    const texts = p.getElementsByTagName('a:t')
    const line = Array.from(texts).map(t => t.textContent).join('')
    if (line.trim()) {
      result.push(line.trim())
    }
  }
  return result
}

function extractNotesFromXml(xmlString) {
  const parser = new DOMParser()
  const doc = parser.parseFromString(xmlString, 'application/xml')
  const textElements = doc.getElementsByTagName('a:t')
  const notes = Array.from(textElements).map(t => t.textContent).join(' ').trim()
  return notes
}

export async function parsePPTX(file) {
  const zip = await loadJSZip()
  const arrayBuffer = await file.arrayBuffer()
  const pptx = await zip.loadAsync(arrayBuffer)

  const slideFiles = Object.keys(pptx.files)
    .filter(name => /^ppt\/slides\/slide\d+\.xml$/.test(name))
    .sort((a, b) => {
      const numA = parseInt(a.match(/slide(\d+)/)[1])
      const numB = parseInt(b.match(/slide(\d+)/)[1])
      return numA - numB
    })

  const slides = []

  for (const slideFile of slideFiles) {
    const xmlContent = await pptx.files[slideFile].async('text')
    const texts = extractTextFromXml(xmlContent)

    const slideNum = slideFile.match(/slide(\d+)/)[1]
    const notesFile = `ppt/notesSlides/notesSlide${slideNum}.xml`
    let notes = ''
    if (pptx.files[notesFile]) {
      const notesXml = await pptx.files[notesFile].async('text')
      notes = extractNotesFromXml(notesXml)
    }

    slides.push({
      number: parseInt(slideNum),
      texts,
      notes,
      title: texts[0] || `Slide ${slideNum}`,
      body: texts.slice(1)
    })
  }

  return slides
}
