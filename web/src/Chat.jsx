import { useEffect, useRef, useState } from 'react'
import { answer, START } from './assistant'

// Renders the assistant's light markdown: **bold**, "- " bullets and "1. " numbered lines.
function Rich({ text }) {
  const parts = String(text).split(/(\*\*[^*]+\*\*)/g)
  return parts.map((p, i) => (p.startsWith('**') ? <b key={i}>{p.slice(2, -2)}</b> : <span key={i}>{p}</span>))
}
function Reply({ r }) {
  const blocks = []
  let list = null
  for (const line of r.text) {
    const m = line.match(/^(- |\d+\. )(.*)$/)
    if (m) {
      const ordered = /\d/.test(m[1][0])
      if (!list || list.ordered !== ordered) { list = { ordered, items: [] }; blocks.push(list) }
      list.items.push(m[2])
    } else { list = null; blocks.push(line) }
  }
  return (
    <div className="msg-body">
      {blocks.map((b, i) => (typeof b === 'string'
        ? <p key={i}><Rich text={b} /></p>
        : b.ordered ? <ol key={i}>{b.items.map((t, j) => <li key={j}><Rich text={t} /></li>)}</ol>
          : <ul key={i}>{b.items.map((t, j) => <li key={j}><Rich text={t} /></li>)}</ul>))}
      {r.tag && <p className="msg-src">From the team's research: {r.tag}</p>}
      {r.pre && <pre className="msg-pre">{r.pre}</pre>}
      {r.links?.length > 0 && (
        <p className="msg-src">Source: {r.links.map((l, i) => <span key={l.href}>{i ? ' · ' : ''}<a href={l.href} target="_blank" rel="noreferrer">{l.label}</a></span>)}</p>
      )}
      {!r.links?.length && r.sources?.length > 0 && <p className="msg-src">Source: {r.sources.join('; ')}</p>}
    </div>
  )
}

export default function Chat() {
  const [log, setLog] = useState([{ who: 'bot', r: { text: ['Ask me about any of the 2,085 colleges, a state, the team\'s research from all 11 weeks (survey, SWOT, SEO and AI visibility, website, content, creators), the skills employers want, or CodePath itself. I can also draft an outreach email to any college. Every answer comes from the project\'s data or CodePath\'s public record, with its source.'], followups: START } }])
  const [q, setQ] = useState('')
  const box = useRef(null)
  useEffect(() => { const el = box.current; if (el && log.length > 1) el.scrollTop = el.scrollHeight }, [log])
  const ask = (text) => {
    const t = String(text).trim()
    if (!t) return
    setLog((l) => [...l, { who: 'you', text: t }, { who: 'bot', r: answer(t) }])
    setQ('')
  }
  const last = log[log.length - 1]
  return (
    <div className="chat">
      <div className="chat-log" role="log" aria-live="polite" ref={box}>
        {log.map((m, i) => (m.who === 'you'
          ? <div key={i} className="msg you"><p>{m.text}</p></div>
          : <div key={i} className="msg bot"><Reply r={m.r} /></div>))}
      </div>
      {last.r?.followups?.length > 0 && (
        <div className="chips" aria-label="Suggested questions">
          {last.r.followups.map((f) => <button key={f} className="chip" onClick={() => ask(f)}>{f}</button>)}
        </div>
      )}
      <form className="ask" onSubmit={(e) => { e.preventDefault(); ask(q) }}>
        <label htmlFor="ask-input" className="visually-hidden">Your question</label>
        <input id="ask-input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about a college, a state, skills, or CodePath…" autoComplete="off" />
        <button type="submit" disabled={!q.trim()}>Ask</button>
      </form>
    </div>
  )
}
