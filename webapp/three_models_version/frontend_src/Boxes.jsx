import { prettyClass } from './api.js'

// A photo with boxes drawn on top. The SVG uses the photo's own pixel size as its coordinate system,
// so boxes from the engine (in pixels) line up at any display size.
export default function Boxes({ src, width, height, detections = [], truth = [], color, alt, children }) {
  const stroke = Math.max(2, Math.round(Math.max(width, height) / 320))
  const font = Math.max(12, Math.round(Math.max(width, height) / 42))
  return (
    <div className="plate">
      {children}
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={alt}>
        <image href={src} width={width} height={height} />
        {truth.map((g, i) => (
          <rect key={`t${i}`} className="truth" x={g.box[0]} y={g.box[1]} width={g.box[2] - g.box[0]}
            height={g.box[3] - g.box[1]} strokeWidth={stroke} />
        ))}
        {detections.map((d, i) => {
          const [x1, y1, x2, y2] = d.box
          const label = `${prettyClass(d.cls)} ${Math.round(d.score * 100)}%`
          const ty = y1 > font * 1.6 ? y1 - font * 0.45 : y1 + font * 1.15
          return (
            <g key={i}>
              <rect x={x1} y={y1} width={x2 - x1} height={y2 - y1} fill="none" stroke={color} strokeWidth={stroke} />
              <text x={x1 + stroke} y={ty} fontSize={font} fill={color} className="box-label"
                paintOrder="stroke" stroke="#000" strokeWidth={font * 0.22}>{label}</text>
            </g>
          )
        })}
      </svg>
    </div>
  )
}
