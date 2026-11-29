import { useState } from 'react'
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid, ReferenceArea, Legend,
} from 'recharts'

export const C = { ink: '#0c2a4a', mint: '#3fa878', mintSoft: '#a9d7ba', blue: '#2f6fb0', muted: '#9aa8b8', warn: '#c7831a', bad: '#c0473f' }

export function Section({ id, eyebrow, title, demo, children, lede }) {
  return (
    <section id={id} className="section">
      <div className="eyebrow">{eyebrow}</div>
      <h2>{title}{demo && <span className="demo" title="Simulated data with a known answer, not CodePath data">{demo}</span>}</h2>
      {lede && <p className="lede">{lede}</p>}
      {children}
    </section>
  )
}

export const Card = ({ title, sub, children, className = '' }) => (
  <div className={`card ${className}`}>
    {title && <h3>{title}</h3>}
    {sub && <p className="sub">{sub}</p>}
    {children}
  </div>
)

export const Kpi = ({ value, label, tone }) => (
  <div className={`kpi ${tone || ''}`}>
    <div className="kpi-v">{value}</div>
    <div className="kpi-l">{label}</div>
  </div>
)

export function Bars({ rows, label, value, text, max, color = C.mint, note, highlight }) {
  const m = max ?? Math.max(...rows.map((r) => +value(r)), 1e-9)
  return (
    <div className="bars" role="list">
      {rows.map((r, i) => {
        const v = Math.max(0, +value(r))
        const c = typeof color === 'function' ? color(r, i) : color
        return (
          <div className="bar" role="listitem" key={i} title={note ? note(r) : undefined}>
            <div className="bar-l">{label(r)}</div>
            <div className="bar-t"><div className="bar-f" style={{ width: `${Math.max(1, (100 * v) / m)}%`, background: c, opacity: highlight && !highlight(r) ? 0.55 : 1 }} /></div>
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
              {cols.map((c) => <td key={c.h} className={c.num ? 'num' : ''}>{c.f ? c.f(r) : r[c.k]}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export const Tag = ({ tone = 'ok', children, title }) => <span className={`tag ${tone}`} title={title}>{children}</span>

export function Lines({ data, x, series, yFmt = (v) => v, xLabel, shade, height = 260 }) {
  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 8, right: 16, bottom: 18, left: 4 }}>
          <CartesianGrid stroke="#e6ebf1" vertical={false} />
          {shade && <ReferenceArea x1={shade[0]} x2={shade[1]} fill="#eaf5ee" fillOpacity={1} />}
          <XAxis dataKey={x} tick={{ fontSize: 12, fill: '#5b6b7d' }} label={xLabel ? { value: xLabel, position: 'insideBottom', offset: -10, fontSize: 12, fill: '#5b6b7d' } : undefined} />
          <YAxis tickFormatter={yFmt} tick={{ fontSize: 12, fill: '#5b6b7d' }} width={56} />
          <Tooltip formatter={(v, n) => [yFmt(v), n]} labelFormatter={(l) => `${xLabel || x} ${l}`} contentStyle={{ borderRadius: 8, fontSize: 13 }} />
          <Legend verticalAlign="top" height={28} iconType="plainline" wrapperStyle={{ fontSize: 13 }} />
          {series.map((s) => <Line key={s.k} type="monotone" dataKey={s.k} name={s.name} stroke={s.color} strokeWidth={s.width || 2.25} dot={false} />)}
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

export function Tabs({ options, value, onChange }) {
  return (
    <div className="tabs" role="group">
      {options.map((o) => (
        <button key={o.v} className="tab" aria-pressed={value === o.v} onClick={() => onChange(o.v)}>{o.label}</button>
      ))}
    </div>
  )
}

export function useToggle(init) { return useState(init) }
