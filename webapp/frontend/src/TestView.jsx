import { useEffect, useRef, useState } from 'react'
import Boxes from './Boxes.jsx'
import { DATASET_LABEL, prettyClass, postForm, streamLines } from './api.js'

const VIDEO = /\.(mp4|mov|avi|mkv|webm)$/i

export default function TestView({ ready }) {
  const [file, setFile] = useState(null)
  const [url, setUrl] = useState(null)
  const [result, setResult] = useState(null) // photo: {width,height,collection,detections}; video: {width,height,frames:[...]}
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [dragging, setDragging] = useState(false)
  const inputRef = useRef(null)
  const isVideo = file && (file.type.startsWith('video') || VIDEO.test(file.name))

  useEffect(() => () => url && URL.revokeObjectURL(url), [url])

  function choose(f) {
    if (!f || busy) return
    setFile(f); setResult(null); setError('')
    setUrl(URL.createObjectURL(f))
  }

  async function detect() {
    if (!file || !ready) return
    setError(''); setResult(null)
    const form = new FormData()
    form.append('file', file)
    try {
      if (!isVideo) {
        setBusy('Detecting')
        setResult(await postForm('/api/detect', form))
      } else {
        const frames = []
        let head = null
        setBusy('Reading the video')
        await streamLines('/api/detect-video', { method: 'POST', body: form }, (row) => {
          if (row.error) throw new Error(row.error)
          if (row.width) { head = row; return }
          if (row.done) return
          frames.push(row)
          if (head?.frames) setBusy(`Detecting frame ${row.frame} of ${head.frames}`)
          if (frames.length % 10 === 1) setResult({ ...head, frames: [...frames] })
        })
        setResult({ ...head, frames })
      }
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy('')
    }
  }

  return (
    <section className="test">
      <div
        className={`drop ${dragging ? 'is-over' : ''} ${file ? 'has-file' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); choose(e.dataTransfer.files[0]) }}
      >
        <input ref={inputRef} type="file" accept="image/*,video/*" hidden onChange={(e) => choose(e.target.files[0])} />
        <button type="button" className="ghost" onClick={() => inputRef.current.click()}>
          {file ? 'Choose another file' : 'Choose a photo or video'}
        </button>
        <span className="hint">{file ? file.name : 'or drop it anywhere on this panel'}</span>
        <button type="button" className="primary" disabled={!file || !ready || !!busy} onClick={detect}>
          {busy || 'Detect artifacts'}
        </button>
      </div>

      {error && <p className="notice is-error">{error}</p>}

      {file && !isVideo && (
        <figure className="photo">
          {result ? (
            <Boxes src={url} width={result.width} height={result.height} detections={result.detections}
              color="var(--box)" alt="The photo with the artifact marked" />
          ) : (
            <div className="plate"><img src={url} alt="" /></div>
          )}
          {result && <figcaption><Findings r={result} /></figcaption>}
        </figure>
      )}

      {file && isVideo && <VideoResult url={url} result={result} />}
    </section>
  )
}

function Findings({ r }) {
  if (!r.detections.length) return <span className="finding none">No known artifact found</span>
  const top = r.detections[0]
  return (
    <span className="finding">
      {r.collection && <span className="collection">{DATASET_LABEL[r.collection]}</span>}
      <span className="artifact">{prettyClass(top.cls)}</span>
      <span className="num">{Math.round(top.score * 100)}%</span>
      {r.detections.length > 1 && <span className="more">+{r.detections.length - 1} more</span>}
     
    </span>
  )
}

// Plays the video and draws the boxes from the nearest analysed frame on top of it.
function VideoResult({ url, result }) {
  const videoRef = useRef(null)
  const [t, setT] = useState(0)
  useEffect(() => {
    const v = videoRef.current
    if (!v) return
    let raf
    const tick = () => { setT(v.currentTime); raf = requestAnimationFrame(tick) }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [url])

  const frames = result?.frames || []
  let near = null
  for (const f of frames) { if (f.t <= t + 0.1) near = f; else break }
  const W = result?.width || 16, H = result?.height || 9

  return (
    <figure className="video">
      <div className="plate" style={{ aspectRatio: `${W} / ${H}` }}>
        <video ref={videoRef} src={url} controls muted playsInline />
        {near && (
          <svg viewBox={`0 0 ${W} ${H}`} className="overlay" aria-hidden="true">
            {near.detections.map((d, i) => (
              <g key={i}>
                <rect x={d.box[0]} y={d.box[1]} width={d.box[2] - d.box[0]} height={d.box[3] - d.box[1]}
                  fill="none" stroke="var(--box)" strokeWidth={Math.max(2, W / 320)} />
                <text x={d.box[0] + 4} y={Math.max(d.box[1] - 6, 18)} fontSize={Math.max(14, W / 45)}
                  fill="var(--box)" paintOrder="stroke" stroke="#000" strokeWidth={3} className="box-label">
                  {prettyClass(d.cls)} {Math.round(d.score * 100)}%
                </text>
              </g>
            ))}
          </svg>
        )}
      </div>
      <figcaption>
        {!result && 'Press Detect artifacts to analyse the video. Boxes appear on the video as frames are processed.'}
        {result && `${frames.length} frames analysed (5 per second). Play the video to see the boxes.`}
      </figcaption>
    </figure>
  )
}
