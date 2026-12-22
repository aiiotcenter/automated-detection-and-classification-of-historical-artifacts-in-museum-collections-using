import { useEffect, useRef } from 'react'

// Stars only, no galaxies: single points drifting slowly toward the viewer.
// Scrolling the page speeds them up for a moment, so the stars move with you.
const COUNT = 900
const TINT = [[233, 236, 242], [233, 236, 242], [233, 236, 242], [243, 214, 170], [186, 204, 255]]

export default function Starfield() {
  const ref = useRef(null)

  useEffect(() => {
    const canvas = ref.current
    const ctx = canvas.getContext('2d')
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)')
    let w, h, stars, raf, last = performance.now(), lastY = window.scrollY, boost = 0

    const spawn = (s, far) => {
      s.x = (Math.random() - 0.5) * 2
      s.y = (Math.random() - 0.5) * 2
      s.z = far ? 1 : 0.05 + Math.random() * 0.95
      s.tint = TINT[(Math.random() * TINT.length) | 0]
      s.base = 0.35 + Math.random() * 0.65
      return s
    }

    function resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      w = canvas.clientWidth; h = canvas.clientHeight
      canvas.width = w * dpr; canvas.height = h * dpr
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      stars = Array.from({ length: COUNT }, () => spawn({}, false))
    }

    function frame(now) {
      const dt = Math.min(0.05, (now - last) / 1000); last = now
      const dy = Math.abs(window.scrollY - lastY); lastY = window.scrollY
      boost = Math.min(3, boost * 0.92 + dy * 0.004)
      const speed = reduce.matches ? 0 : 0.018 + boost * 0.06
      ctx.fillStyle = '#000'
      ctx.fillRect(0, 0, w, h)
      const f = Math.max(w, h) * 0.5
      for (const s of stars) {
        s.z -= speed * dt
        if (s.z <= 0.02) spawn(s, true)
        const x = w / 2 + (s.x / s.z) * f * 0.5
        const y = h / 2 + (s.y / s.z) * f * 0.5
        if (x < 0 || x > w || y < 0 || y > h) { if (!reduce.matches) spawn(s, true); continue }
        const near = 1 - s.z
        const size = 0.5 + near * near * 1.8
        const [r, g, b] = s.tint
        ctx.fillStyle = `rgba(${r},${g},${b},${Math.min(1, s.base * (0.25 + near))})`
        ctx.fillRect(x, y, size, size)
      }
      if (!reduce.matches) raf = requestAnimationFrame(frame)
    }

    const start = () => { cancelAnimationFrame(raf); last = performance.now(); raf = requestAnimationFrame(frame) }
    resize(); start()
    const onResize = () => { resize(); start() }
    const onVis = () => (document.hidden ? cancelAnimationFrame(raf) : start())
    window.addEventListener('resize', onResize)
    reduce.addEventListener('change', start)
    document.addEventListener('visibilitychange', onVis)
    return () => {
      cancelAnimationFrame(raf)
      window.removeEventListener('resize', onResize)
      reduce.removeEventListener('change', start)
      document.removeEventListener('visibilitychange', onVis)
    }
  }, [])

  return <canvas ref={ref} className="void" aria-hidden="true" />
}
