import { useEffect, useRef, useState } from 'react'
import Starfield from './Starfield.jsx'
import Gallery from './Gallery.jsx'
import TestView from './TestView.jsx'
import TestSetView from './TestSetView.jsx'
import ResultsView from './ResultsView.jsx'
import { DATASET_LABEL, MODEL_LABEL, MODEL_ORDER, getJSON, prettyClass } from './api.js'

const VIEWS = [
  { id: 'test', label: 'Test a photo' },
  { id: 'testset', label: 'History' },
  { id: 'results', label: 'Scores' },
]

const VIEW_TITLE = { test: 'Test the detectors', testset: 'History', results: 'Scores' }
const VIEW_INTRO = {
  test: 'Drop a photo or a video. Each detector checks it against every collection and names the artifact it recognises',
  testset: 'Every collection\'s test photos, checked by the detectors trained on it',
  results: 'The scores each detector reached on Colab, per collection',
}

export default function App() {
  const [status, setStatus] = useState(null)
  const [error, setError] = useState('')
  const [view, setView] = useState('test')
  const [models, setModels] = useState(MODEL_ORDER)
  const toolRef = useRef(null)

  useEffect(() => {
    getJSON('/api/status').then(setStatus).catch(() =>
      setError('The detection engine is not running. Start the app with start.bat in the webapp folder.'))
  }, [])

  const collections = status?.datasets || []
  // a detector can be used once at least one collection has its weights
  const hasWeights = (m) => collections.some((d) => d.models[m])
  const toggleModel = (m) => setModels((cur) => (cur.includes(m) ? cur.filter((x) => x !== m) : MODEL_ORDER.filter((x) => cur.includes(x) || x === m)))
  const goTo = (id) => {
    setView(id)
    toolRef.current?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  }

  return (
    <>
      <Starfield />

      <nav className="top" aria-label="Main">
        <a className="mark" href="#top" onClick={(e) => { e.preventDefault(); window.scrollTo({ top: 0, behavior: 'smooth' }) }}>
          Artifact detection
        </a>
        <ul>
          {VIEWS.map((v) => (
            <li key={v.id}>
              <button type="button" aria-current={view === v.id ? 'page' : undefined} onClick={() => goTo(v.id)}>
                {v.label}
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <Gallery onStart={() => goTo('test')} />

      <div className="page" id="tool" ref={toolRef}>
        <header className="tool-head">
          <h2>{VIEW_TITLE[view]}</h2>
          <p>{VIEW_INTRO[view]}</p>
        </header>

        {error && <p className="notice is-error">{error}</p>}

        <div className="controls">
          {view !== 'results' && (
            <>
              <fieldset>
                <legend>Detectors</legend>
                <div className="choice">
                  {MODEL_ORDER.map((m) => {
                    const has = status ? hasWeights(m) : true
                    return (
                      <label key={m} className={`model-${m} ${models.includes(m) ? 'is-on' : ''} ${has ? '' : 'is-missing'}`}
                        title={has ? undefined : `No weights for ${MODEL_LABEL[m]} yet`}>
                        <input type="checkbox" checked={models.includes(m)} onChange={() => toggleModel(m)} />
                        <span className="star" aria-hidden="true" />
                        {MODEL_LABEL[m]}
                      </label>
                    )
                  })}
                </div>
              </fieldset>
            </>
          )}
        </div>

        {collections.length > 0 && (
          <section className="collections" aria-label="What the detectors know">
            {collections.map((d) => (
              <div key={d.name}>
                <h3 className="collection-name">{DATASET_LABEL[d.name]}</h3>
                <p>{d.classes.map(prettyClass).join(', ')}</p>
              </div>
            ))}
          </section>
        )}

        <main>
          {view === 'test' && <TestView collections={collections} models={models} />}
          {view === 'testset' && <TestSetView collections={collections} models={models} />}
          {view === 'results' && (
            collections.some((d) => d.has_summary)
              ? collections.filter((d) => d.has_summary).map((d) => <ResultsView key={d.name} dataset={d.name} />)
              : <p className="notice">No scores yet. After training on Colab, download each collection's <code>runs</code> folder into <code>C:\senior project\&lt;collection&gt;\runs</code></p>
          )}
        </main>

        <footer>
          <p>Images, redrawn in points of light</p>
          <ul>
            <li>Alexandre Cabanel, <cite>The Fallen Angel</cite>, 1847, public domain</li>
            <li>Luca Giordano, <cite>The Fall of the Rebel Angels</cite>, about 1666, public domain</li>
            <li>Athena tetradrachm and Zeus stater, photos by ArchaiOptix, CC BY-SA 4.0, via Wikimedia Commons</li>
            <li>Arethusa decadrachm, American Numismatic Society, CC0, via Wikimedia Commons</li>
          </ul>
        </footer>
      </div>
    </>
  )
}
