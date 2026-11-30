import { useMemo, useState } from 'react'
import { geoAlbersUsa } from 'd3-geo'

export const C = { ink: '#17243A', green: '#1E7B5C', greenSoft: '#9FCDB8', gold: '#D99A1E', slate: '#66748A', rule: '#DCE0DA', faint: '#B9C1CC', blue: '#3A6EA5' }

/* A stage of the recruiting loop. The stage name says where it sits; the headline is the question it answers. */
export function Stage({ id, stage, question, sim, lede, children }) {
  return (
    <section id={id} className={`stage ${sim ? 'is-sim' : ''}`}>
      <div className="stage-head">
        <p className="stage-name">{stage}{sim && <span className="sim-note">Simulated data · {sim}</span>}</p>
        <h2>{question}</h2>
        {lede && <p className="lede">{lede}</p>}
      </div>
      <div className="stage-body">{children}</div>
    </section>
  )
}

export const Panel = ({ title, note, children, className = '' }) => (
  <div className={`panel ${className}`}>
    {title && <h3>{title}</h3>}
    {note && <p className="note">{note}</p>}
    {children}
  </div>
)

export const Figure = ({ value, label }) => (
  <div className="figure"><span className="figure-v">{value}</span><span className="figure-l">{label}</span></div>
)

export function Bars({ rows, label, value, text, max, color = C.green, note }) {
  const m = max ?? Math.max(...rows.map((r) => +value(r)), 1e-9)
  return (
    <div className="bars" role="list">
      {rows.map((r, i) => {
        const v = Math.max(0, +value(r))
        const c = typeof color === 'function' ? color(r, i) : color
        return (
          <div className="bar" role="listitem" key={i}>
            <div className="bar-l" title={label(r)}>{label(r)}</div>
            <div className="bar-t"><div className="bar-f" style={{ width: `${Math.max(0.8, (100 * v) / m)}%`, background: c }} /></div>
            <div className="bar-v">{text(r)}</div>
            {note && <div className="bar-n">{note(r)}</div>}
          </div>
        )
      })}
    </div>
  )
}

export function Table({ cols, rows, rowClass, dense }) {
  return (
    <div className="tscroll">
      <table className={dense ? 'dense' : ''}>
        <thead><tr>{cols.map((c) => <th key={c.h} className={c.num ? 'num' : ''}>{c.h}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className={rowClass ? rowClass(r) : ''} title={r.__title}>
              {cols.map((c) => <td key={c.h} className={c.num ? 'num' : ''}>{c.f ? c.f(r, i) : r[c.k]}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export const Tag = ({ tone = 'ok', children, title }) => <span className={`tag ${tone}`} title={title}>{children}</span>

export function Tabs({ options, value, onChange, label }) {
  return (
    <div className="tabs" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.v} className="tab" aria-pressed={value === o.v} onClick={() => onChange(o.v)}>{o.label}</button>
      ))}
    </div>
  )
}

/* Every scored college on one map: grey = scored, green = top-100 target, gold = known CodePath partner. */
export function CollegeMap({ points }) {
  const [hover, setHover] = useState(null)
  const proj = useMemo(() => geoAlbersUsa().scale(1280).translate([480, 300]), [])
  const dots = useMemo(() => {
    const maxO = Math.max(...points.map((p) => +p.o), 1)
    return points.map((p) => {
      const xy = proj([+p.lo, +p.la])
      return xy && { ...p, x: xy[0], y: xy[1], r: 0.9 + 6.5 * Math.sqrt(+p.o / maxO) }
    }).filter(Boolean)
      .sort((a, b) => b.r - a.r)
  }, [points, proj])
  const base = dots.filter((d) => !d.t && !d.p), tops = dots.filter((d) => d.t && !d.p), parts = dots.filter((d) => d.p)
  return (
    <figure className="map">
      <svg viewBox="0 0 960 600" role="img" aria-label="Map of 2,085 U.S. colleges with CS programs, top 100 targets and known CodePath partners">
        <g className="m-base">{base.map((d, i) => <circle key={i} cx={d.x} cy={d.y} r={Math.max(1.1, d.r * 0.75)} onMouseEnter={() => setHover(d)} onMouseLeave={() => setHover(null)} />)}</g>
        <g className="m-top">{tops.map((d, i) => <circle key={i} cx={d.x} cy={d.y} r={Math.max(3.2, d.r)} style={{ animationDelay: `${300 + i * 12}ms` }} onMouseEnter={() => setHover(d)} onMouseLeave={() => setHover(null)} />)}</g>
        <g className="m-partner">{parts.map((d, i) => <g key={i} onMouseEnter={() => setHover(d)} onMouseLeave={() => setHover(null)}><circle cx={d.x} cy={d.y} r={7} /><circle cx={d.x} cy={d.y} r={2.6} className="core" /></g>)}</g>
        {hover && <circle cx={hover.x} cy={hover.y} r={Math.max(6, hover.r + 3)} className="m-ring" />}
      </svg>
      <div className="map-tip" aria-live="polite">
        {hover
          ? <><b>{hover.n}</b>, {hover.s} — {hover.p ? 'CodePath partner' : `fit ${hover.f} of 100, opportunity ${Math.round(hover.o).toLocaleString()}${hover.t ? ' · top-100 target' : ''}`}</>
          : <span className="muted">Point at a dot to see the college.</span>}
      </div>
      <figcaption className="legend">
        <span><i className="k k-base" />2,085 colleges scored</span>
        <span><i className="k k-top" />Top 100 targets</span>
        <span><i className="k k-partner" />Known CodePath partners</span>
        <span className="muted">Dot size = estimated opportunity</span>
      </figcaption>
    </figure>
  )
}
