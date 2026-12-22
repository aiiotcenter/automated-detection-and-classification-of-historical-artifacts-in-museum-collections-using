// Small helpers for talking to the Python engine.
export const DATASET_LABEL = { Tdata: 'Turkish artifacts', Pdata: 'Paintings', Edata: 'Egyptian artifacts' }
export const MODEL_ORDER = ['yolo', 'retinanet', 'ssd']
export const MODEL_LABEL = { yolo: 'YOLO26s', retinanet: 'RetinaNet', ssd: 'SSD300' }

// "NightWatch" -> "Night Watch", "ObeliskOfTheodosius" -> "Obelisk of Theodosius"
export function prettyClass(name) {
  const s = name
    .replace(/([a-z])([A-Z])/g, '$1 $2')
    .replace(/\b(Of|The|And)\b/g, (w) => w.toLowerCase())
    .replace(/_/g, ' ')
  return s[0].toUpperCase() + s.slice(1)
}

async function errorText(res) {
  try {
    const j = await res.json()
    return j.detail || res.statusText
  } catch {
    return res.statusText
  }
}

export async function getJSON(url) {
  const res = await fetch(url)
  if (!res.ok) throw new Error(await errorText(res))
  return res.json()
}

export async function postForm(url, form) {
  const res = await fetch(url, { method: 'POST', body: form })
  if (!res.ok) throw new Error(await errorText(res))
  return res.json()
}

// Reads a streamed answer (one JSON object per line) and calls onRow for each line as it arrives.
export async function streamLines(url, options, onRow) {
  const res = await fetch(url, options)
  if (!res.ok) throw new Error(await errorText(res))
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    let i
    while ((i = buf.indexOf('\n')) >= 0) {
      const line = buf.slice(0, i).trim()
      buf = buf.slice(i + 1)
      if (line) onRow(JSON.parse(line))
    }
  }
}
