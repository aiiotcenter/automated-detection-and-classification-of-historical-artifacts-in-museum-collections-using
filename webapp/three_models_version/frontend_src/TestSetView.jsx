import { useState } from 'react'
import Boxes from './Boxes.jsx'
import { DATASET_LABEL, MODEL_LABEL, MODEL_ORDER, prettyClass, streamLines } from './api.js'

// History: every collection's test photos through that collection's models, with the notebook's rule:
// correct = every true box found with the right name and overlap (IoU) of at least 0.5.
const CONF = 0.25 // same minimum confidence as the Colab notebook

export default function TestSetView({ collections, models }) {
  const [rows, setRows] = useState([]) // each row has .dataset
  const [progress, setProgress] = useState('')
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')
  const [show, setShow] = useState('missed')

  const readyFor = (d) => MODEL_ORDER.filter((m) => models.includes(m) && d.models[m])
  const runnable = collections.filter((d) => d.test_photos > 0 && readyFor(d).length)

  async function start() {
    setRows([]); setError(''); setRunning(true)
    const got = []
    try {
      for (const d of runnable) {
        let total = 0, done = 0
        await streamLines(`/api/testset/${d.name}?models=${readyFor(d).join(',')}&conf=${CONF}`, {}, (row) => {
          if (row.total !== undefined) { total = row.total; return }
          got.push({ ...row, dataset: d.name })
          done += 1
          setProgress(`${DATASET_LABEL[d.name]}: ${done} of ${total}`)
          setRows([...got])
        })
      }
    } catch (e) {
      setError(e.message)
    } finally {
      setRunning(false); setProgress('')
    }
  }

  const ran = runnable.filter((d) => rows.some((r) => r.dataset === d.name))
  const missed = (r) => Object.values(r.results).some((x) => x.verdict !== 'correct')
  const shown = show === 'missed' ? rows.filter(missed) : rows

  return (
    <section className="testset">
      <header className="section-head">
        <button type="button" className="primary" disabled={running || !runnable.length} onClick={start}>
          {running ? `Checking ${progress}` : rows.length ? 'Check again' : 'Check the test photos'}
        </button>
      </header>

      {error && <p className="notice is-error">{error}</p>}

      {rows.length > 0 && (
        <>
          <table className="scores">
            <thead>
              <tr>
                <th scope="col">Collection</th>
                {MODEL_ORDER.filter((m) => models.includes(m)).map((m) => <th scope="col" key={m}>{MODEL_LABEL[m]}</th>)}
              </tr>
            </thead>
            <tbody>
              {ran.map((d) => {
                const mine = rows.filter((r) => r.dataset === d.name)
                return (
                  <tr key={d.name}>
                    <th scope="row" className="collection-cell">{DATASET_LABEL[d.name]}</th>
                    {MODEL_ORDER.filter((m) => models.includes(m)).map((m) => {
                      const ok = mine.filter((r) => r.results[m]?.verdict === 'correct').length
                      return (
                        <td key={m} className={`num model-${m}`}>
                          {d.models[m] ? `${ok} of ${mine.length}` : 'no weights'}
                        </td>
                      )
                    })}
                  </tr>
                )
              })}
            </tbody>
          </table>

          <div className="toggle" role="radiogroup" aria-label="Which photos to show">
            <button type="button" role="radio" aria-checked={show === 'missed'} onClick={() => setShow('missed')}>Missed by any model</button>
            <button type="button" role="radio" aria-checked={show === 'all'} onClick={() => setShow('all')}>All photos</button>
          </div>
          {shown.length === 0 && !running && <p className="notice">Every test photo was found correctly by every chosen model</p>}

          <ul className="sheet">
            {shown.map((r) => (
              <li key={r.dataset + r.photo}>
                <p className="photo-name">
                  {prettyClass(r.truth[0]?.cls || '')}
                  <span>{DATASET_LABEL[r.dataset]}, {r.photo}</span>
                </p>
                <div className="sheet-row">
                  {Object.keys(r.results).map((m) => (
                    <figure key={m} className={`model-${m}`}>
                      <Boxes src={`/api/testset/${r.dataset}/image/${encodeURIComponent(r.photo)}`} width={r.width}
                        height={r.height} truth={r.truth} detections={r.results[m].detections.slice(0, 3)}
                        color={`var(--${m})`} alt={`${MODEL_LABEL[m]} on ${r.photo}`} />
                      <figcaption>
                        <span className="model-name">{MODEL_LABEL[m]}</span>
                        <span className={`verdict ${r.results[m].verdict === 'correct' ? 'is-ok' : 'is-miss'}`}>
                          {r.results[m].verdict === 'correct' ? 'Correct' : verdictText(r.results[m])}
                        </span>
                      </figcaption>
                    </figure>
                  ))}
                </div>
              </li>
            ))}
          </ul>
          <p className="legend"><span className="truth-key" /> Dashed box: the true position from the labels</p>
        </>
      )}
    </section>
  )
}

function verdictText(r) {
  const top = r.detections[0]
  if (r.verdict === 'nothing detected') return 'Nothing detected'
  if (r.verdict === 'wrong class') return `Wrong name: ${prettyClass(top.cls)} ${Math.round(top.score * 100)}%`
  return `Right name, box off target (${Math.round(top.score * 100)}%)`
}
