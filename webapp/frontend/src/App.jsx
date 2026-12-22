import { useEffect, useRef, useState } from 'react'
import Starfield from './Starfield.jsx'
import Gallery from './Gallery.jsx'
import TestView from './TestView.jsx'
import { DATASET_LABEL, getJSON, prettyClass } from './api.js'

export default function App() {
  const [status, setStatus] = useState(null)
  const [error, setError] = useState('')
  const toolRef = useRef(null)

  useEffect(() => {
    getJSON('/api/status').then(setStatus).catch(() =>
      setError('The detection engine is not running. Start the app with start.bat in the webapp folder.'))
  }, [])

  const collections = status?.collections || []
  const goToTest = () => toolRef.current?.scrollIntoView({
    behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
  })

  return (
    <>
      <Starfield />

      <nav className="top" aria-label="Main">
        <a className="mark" href="#top" onClick={(e) => { e.preventDefault(); window.scrollTo({ top: 0, behavior: 'smooth' }) }}>
          Artifact detection
        </a>
        <button type="button" onClick={goToTest}>Test a photo</button>
      </nav>

      <Gallery onStart={goToTest} />

      <div className="page" id="tool" ref={toolRef}>
        <header className="tool-head">
          <h2>Test a photo</h2>
          <p>Drop a photo or a video and see which artifact is in it</p>
        </header>

        {error && <p className="notice is-error">{error}</p>}

        {collections.length > 0 && (
          <section className="collections" aria-label="Artifacts it recognises">
            {collections.map((d) => (
              <div key={d.name}>
                <h3 className="collection-name">{DATASET_LABEL[d.name]}</h3>
                <p>{d.classes.map(prettyClass).join(', ')}</p>
              </div>
            ))}
          </section>
        )}

        <main>
          <TestView ready={!!status?.ready} />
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
