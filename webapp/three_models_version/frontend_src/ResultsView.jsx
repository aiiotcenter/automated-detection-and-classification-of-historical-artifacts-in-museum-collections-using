import { useEffect, useState } from 'react'
import { DATASET_LABEL, getJSON, prettyClass } from './api.js'

const KEY = { YOLO26s: 'yolo', RetinaNet: 'retinanet', SSD300: 'ssd' }
const pct = (v) => (v === '' || v === undefined || isNaN(+v) ? null : +v)

// The scores Colab saved in runs/summary.csv, shown as a table and as bars per artifact.
export default function ResultsView({ dataset }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [split, setSplit] = useState('test')

  useEffect(() => {
    setData(null); setError('')
    getJSON(`/api/results/${dataset}`).then(setData).catch((e) => setError(e.message))
  }, [dataset])

  if (error) return <p className="notice is-error">{error}</p>
  if (!data) return null
  if (!data.summary) {
    return (
      <p className="notice">
        No scores for {DATASET_LABEL[dataset]} yet. After training on Colab, download the <code>runs</code> folder into
        <code> C:\senior project\{dataset}\runs</code>. The table is read from <code>runs\summary.csv</code>.
      </p>
    )
  }
  const rows = data.summary.filter((r) => r.split === split)
  const best = Math.max(...rows.map((r) => +r['mAP50-95']))

  return (
    <section className="results">
      <header className="section-head">
        <h2>{DATASET_LABEL[dataset]}: scores from training</h2>
        <p className="intro">
          mAP50-95 rewards tight boxes and is the main score; mAP50 only asks for a box that overlaps by half.
          Each model was scored with the weights from its best validation epoch.
        </p>
        <div className="toggle" role="radiogroup" aria-label="Which photos the scores come from">
          <button type="button" role="radio" aria-checked={split === 'test'} onClick={() => setSplit('test')}>Test photos</button>
          <button type="button" role="radio" aria-checked={split === 'val'} onClick={() => setSplit('val')}>Validation photos</button>
        </div>
      </header>

      <table className="scores">
        <thead>
          <tr><th scope="col">Model</th><th scope="col">mAP50-95</th><th scope="col">mAP50</th><th scope="col">Precision</th><th scope="col">Recall</th><th scope="col">Best epoch</th></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.model} className={`model-${KEY[r.model]} ${+r['mAP50-95'] === best ? 'is-best' : ''}`}>
              <th scope="row">{r.model}</th>
              <td className="num">{(+r['mAP50-95']).toFixed(3)}</td>
              <td className="num">{(+r.mAP50).toFixed(3)}</td>
              <td className="num">{pct(r.precision) === null ? 'not measured' : (+r.precision).toFixed(3)}</td>
              <td className="num">{(+r.recall).toFixed(3)}</td>
              <td className="num">{r.best_epoch} of {r.epochs_run}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="footnote">Recall is not directly comparable: YOLO measures it at its confidence threshold, RetinaNet and SSD over their top 100 boxes.</p>

      <h3>mAP50-95 per artifact</h3>
      <div className="bars">
        {data.classes.map((c) => (
          <div className="bar-group" key={c}>
            <p className="artifact">{prettyClass(c)}</p>
            {rows.map((r) => {
              const v = pct(r[c])
              return (
                <div className={`bar model-${KEY[r.model]}`} key={r.model}>
                  <span className="bar-label">{r.model}</span>
                  <span className="bar-track"><span className="bar-fill" style={{ width: `${(v ?? 0) * 100}%` }} /></span>
                  <span className="num">{v === null ? 'n/a' : v.toFixed(2)}</span>
                </div>
              )
            })}
          </div>
        ))}
      </div>
    </section>
  )
}
