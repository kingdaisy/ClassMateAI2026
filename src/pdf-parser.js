/**
 * PDF parser - extracts page text with positions and renders page images using pdf.js.
 * Groups text into semantic paragraph blocks (not individual lines) for overlay rendering.
 */

const PDFJS_CDN = 'https://cdn.jsdelivr.net/npm/pdfjs-dist@4.9.155/build/pdf.min.mjs'
const PDFJS_WORKER_CDN = 'https://cdn.jsdelivr.net/npm/pdfjs-dist@4.9.155/build/pdf.worker.min.mjs'

let pdfjsLib = null

async function loadPdfJs() {
  if (pdfjsLib) return pdfjsLib
  pdfjsLib = await import(/* @vite-ignore */ PDFJS_CDN)
  pdfjsLib.GlobalWorkerOptions.workerSrc = PDFJS_WORKER_CDN
  return pdfjsLib
}

export async function parsePDF(file) {
  const lib = await loadPdfJs()
  const arrayBuffer = await file.arrayBuffer()
  const pdf = await lib.getDocument({ data: arrayBuffer }).promise

  const slides = []

  for (let i = 1; i <= pdf.numPages; i++) {
    const page = await pdf.getPage(i)

    const baseViewport = page.getViewport({ scale: 1 })
    const pageW = baseViewport.width
    const pageH = baseViewport.height

    const textContent = await page.getTextContent()
    const lines = extractLines(textContent.items, pageW, pageH)
    const textBlocks = mergeLinesToBlocks(lines, pageW)

    const texts = textBlocks.map(b => b.text)

    const RENDER_SCALE = 3
    const renderViewport = page.getViewport({ scale: RENDER_SCALE })
    const canvas = document.createElement('canvas')
    canvas.width = renderViewport.width
    canvas.height = renderViewport.height
    const ctx = canvas.getContext('2d')
    await page.render({ canvasContext: ctx, viewport: renderViewport }).promise
    const imageDataUrl = canvas.toDataURL('image/png')

    slides.push({
      number: i,
      texts,
      notes: '',
      title: texts[0] || `Page ${i}`,
      body: texts.slice(1),
      imageDataUrl,
      isPDF: true,
      textBlocks,
      pageW,
      pageH,
    })
  }

  return slides
}

// Step 1: Group raw text items into individual lines
function extractLines(items, pageWidth, pageHeight) {
  const valid = items.filter(item => item.str.trim())
  if (valid.length === 0) return []

  const processed = valid.map(item => {
    const fontSize = item.height || Math.abs(item.transform[3]) || 12
    return {
      str: item.str,
      x: item.transform[4],
      baseline: item.transform[5],
      width: item.width || 0,
      fontSize,
      fontName: item.fontName || '',
    }
  })

  processed.sort((a, b) => {
    const threshold = Math.max(a.fontSize, b.fontSize) * 0.4
    const dy = b.baseline - a.baseline
    if (Math.abs(dy) > Math.max(threshold, 3)) return dy
    return a.x - b.x
  })

  const rawLines = []
  let curLine = null

  for (const item of processed) {
    if (!curLine) {
      curLine = { items: [item], baseline: item.baseline, fontSize: item.fontSize }
    } else {
      const threshold = Math.max(curLine.fontSize, item.fontSize) * 0.4
      if (Math.abs(item.baseline - curLine.baseline) <= Math.max(threshold, 3)) {
        curLine.items.push(item)
        curLine.fontSize = Math.max(curLine.fontSize, item.fontSize)
      } else {
        rawLines.push(curLine)
        curLine = { items: [item], baseline: item.baseline, fontSize: item.fontSize }
      }
    }
  }
  if (curLine) rawLines.push(curLine)

  const splitLines = []
  for (const line of rawLines) {
    if (line.items.length <= 1) {
      splitLines.push(line)
      continue
    }

    line.items.sort((a, b) => a.x - b.x)
    let group = [line.items[0]]

    for (let k = 1; k < line.items.length; k++) {
      const prev = line.items[k - 1]
      const cur = line.items[k]
      const prevEnd = prev.x + (prev.width || prev.fontSize * prev.str.length * 0.6)
      const hGap = cur.x - prevEnd
      const gapThreshold = Math.max(prev.fontSize, cur.fontSize) * 1.5

      const fontChanged = cur.fontName !== prev.fontName && cur.fontName && prev.fontName

      if (hGap > gapThreshold || fontChanged) {
        splitLines.push({
          items: group,
          baseline: line.baseline,
          fontSize: Math.max(...group.map(i => i.fontSize)),
        })
        group = [cur]
      } else {
        group.push(cur)
      }
    }
    splitLines.push({
      items: group,
      baseline: line.baseline,
      fontSize: Math.max(...group.map(i => i.fontSize)),
    })
  }

  return splitLines.map(line => {
    let text = line.items.map(i => i.str).join(' ').replace(/\s+/g, ' ').trim()
    if (!text) return null
    if (/^[^\p{L}\p{N}\s()\[\]{}"'`]\s/u.test(text)) {
      text = '•' + text.slice(1)
    }

    const fs = line.fontSize
    const minX = Math.min(...line.items.map(i => i.x))
    const maxX = Math.max(...line.items.map(i => i.x + i.width))
    const screenTop = pageHeight - line.baseline - fs * 0.85

    const xPct = (minX / pageWidth) * 100
    const yPct = (screenTop / pageHeight) * 100
    const wPct = ((maxX - minX) / pageWidth) * 100
    const hPct = (fs * 1.4 / pageHeight) * 100
    const fontSizeCqi = (fs / pageWidth) * 100

    const fontCounts = {}
    for (const item of line.items) {
      const fn = item.fontName || ''
      fontCounts[fn] = (fontCounts[fn] || 0) + item.str.length
    }
    const fontName = Object.entries(fontCounts).sort((a, b) => b[1] - a[1])[0]?.[0] || ''

    return { text, x: xPct, y: yPct, w: wPct, h: hPct, fontSize: fs, fontSizeCqi, fontName }
  }).filter(Boolean)
}

// Step 2: Merge consecutive lines into semantic paragraph blocks
function mergeLinesToBlocks(lines, pageWidth) {
  if (lines.length === 0) return []

  const blocks = []
  let curBlock = [lines[0]]

  for (let i = 1; i < lines.length; i++) {
    const prev = curBlock[curBlock.length - 1]
    const cur = lines[i]

    const hasBullet = /^[^\p{L}\p{N}\s()\[\]{}"'`]\s/u.test(cur.text) || /^\d+[.)]\s/.test(cur.text) || /^[a-zA-Z][.)]\s/.test(cur.text)

    if (hasBullet) {
      blocks.push(curBlock)
      curBlock = [cur]
      continue
    }

    const gap = cur.y - (prev.y + prev.h)
    const lineH = Math.max(prev.h, cur.h)
    const xDiff = Math.abs(cur.x - curBlock[0].x)
    const sizeDiff = Math.abs(cur.fontSize - curBlock[0].fontSize)
    const isSameSize = sizeDiff < curBlock[0].fontSize * 0.2
    const isSameFont = !cur.fontName || !curBlock[0].fontName || cur.fontName === curBlock[0].fontName

    const blockMinX = Math.min(...curBlock.map(l => l.x))
    const blockMaxX = Math.max(...curBlock.map(l => l.x + l.w))
    const hasXOverlap = cur.x < blockMaxX + 2 && (cur.x + cur.w) > blockMinX - 2

    // Tier 1: bounding boxes overlap vertically AND horizontally
    const isLineWrap = gap < 0 && hasXOverlap

    // Tier 2: small positive gap + exact same indent
    const isNearby = gap < lineH * 0.3
    const isSameIndent = xDiff < 1.5

    if (isSameSize && isSameFont && (isLineWrap || (isNearby && isSameIndent))) {
      curBlock.push(cur)
    } else {
      blocks.push(curBlock)
      curBlock = [cur]
    }
  }
  blocks.push(curBlock)

  return blocks.map(blockLines => {
    const text = blockLines.map(l => l.text).join(' ')
    const x = Math.min(...blockLines.map(l => l.x))
    const y = blockLines[0].y
    const maxRight = Math.max(...blockLines.map(l => l.x + l.w))
    const w = maxRight - x
    const lastLine = blockLines[blockLines.length - 1]
    const h = (lastLine.y + lastLine.h) - y
    const fontSize = Math.max(...blockLines.map(l => l.fontSize))
    const fontSizeCqi = Math.max(...blockLines.map(l => l.fontSizeCqi))

    return { text, x, y, w, h, fontSize, fontSizeCqi }
  })
}
