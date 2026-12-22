import { useEffect, useRef } from 'react'

// Scroll story: each work stays pinned while you scroll past it and grows as you go,
// then fades so the next one can take over. Progress (0..1) is written to a CSS variable,
// so scrolling never re-renders React.
export const WORKS = [
  { id: 'fallen-angel', src: '/art/fallen-angel.webp', title: 'The Fallen Angel', detail: 'Alexandre Cabanel, 1847, Musée Fabre, Montpellier', grow: 1.9, origin: '34% 22%', tall: 300, hero: true },
  { id: 'rebel-angels', src: '/art/rebel-angels.webp', title: 'The Fall of the Rebel Angels', detail: 'Luca Giordano, about 1666, Kunsthistorisches Museum, Vienna', grow: 1.6, origin: '50% 20%', tall: 260, portrait: true },
  { id: 'athena', src: '/art/coin-athena.webp', title: 'Athena', detail: 'Silver tetradrachm, Athens, 454–404 BC', grow: 1.7, origin: '50% 50%', tall: 200, coin: true },
  { id: 'arethusa', src: '/art/coin-arethusa.webp', title: 'Arethusa', detail: 'Silver decadrachm, Syracuse, 405–400 BC', grow: 1.7, origin: '50% 50%', tall: 200, coin: true },
  { id: 'zeus', src: '/art/coin-zeus.webp', title: 'Zeus', detail: 'Silver stater, Olympia, 421–365 BC', grow: 1.7, origin: '50% 50%', tall: 200, coin: true },
]

export default function Gallery({ onStart }) {
  const refs = useRef([])

  useEffect(() => {
    let raf
    const update = () => {
      const vh = window.innerHeight
      for (const el of refs.current) {
        if (!el) continue
        const r = el.getBoundingClientRect()
        const p = Math.min(1, Math.max(0, -r.top / Math.max(1, r.height - vh)))
        el.style.setProperty('--p', p.toFixed(4))
      }
      raf = 0
    }
    const onScroll = () => { if (!raf) raf = requestAnimationFrame(update) }
    update()
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)
    return () => {
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
      cancelAnimationFrame(raf)
    }
  }, [])

  return (
    <div className="gallery">
      {WORKS.map((w, i) => (
        <section key={w.id} ref={(el) => (refs.current[i] = el)}
          className={`stage ${w.coin ? 'is-coin' : ''} ${w.portrait ? 'is-portrait' : ''} ${w.hero ? 'is-hero' : ''}`}
          style={{ height: `${w.tall}vh`, '--grow': w.grow - 1, '--origin': w.origin }}
          aria-label={w.title}>
          <div className="stage-pin">
            <img className="work" src={w.src} alt={`${w.title}, drawn in points of light`} loading={i < 2 ? 'eager' : 'lazy'} />
            {w.hero ? (
              <div className="hero">
                <h1>Which artifact is this?</h1>
                <p className="lede">
                  Three detectors trained for this capstone, YOLO26s, RetinaNet and SSD300, look at museum photos and
                  name the artifacts they recognise. Scroll on, or go straight to testing.
                </p>
                <button type="button" className="primary" onClick={onStart}>Start testing</button>
              </div>
            ) : (
              <div className="caption">
                <h2>{w.title}</h2>
                <p>{w.detail}</p>
              </div>
            )}
          </div>
        </section>
      ))}
    </div>
  )
}
