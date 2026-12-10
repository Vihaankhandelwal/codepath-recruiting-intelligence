import { useEffect, useRef, useState } from 'react'
import { answer, START, knowledgeItems } from './assistant'
import { aiAvailable, initSearch, searchByMeaning, initLLM, generateAnswer, removeModels, LLM_SIZE } from './ai'

// Renders the assistant's light markdown: **bold**, "- " bullets and "1. " numbered lines.
function Rich({ text }) {
  const parts = String(text).split(/(\*\*[^*]+\*\*)/g)
  return parts.map((p, i) => (p.startsWith('**') ? <b key={i}>{p.slice(2, -2)}</b> : <span key={i}>{p}</span>))
}
function Reply({ r }) {
  if (r.ai !== undefined) {
    return (
      <div className="msg-body">
        <p className="msg-ai-tag">AI answer, written only from the project data below</p>
        <p className={r.aiDone ? '' : 'typing'}>{r.ai || 'Thinking…'}</p>
        <details className="msg-data"><summary>Show the exact project data</summary><Reply r={{ ...r, ai: undefined }} /></details>
      </div>
    )
  }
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
      {r.semantic && <p className="msg-src">Matched by meaning ({Math.round(r.semantic * 100)}% similar)</p>}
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
  const [search, setSearch] = useState('off')   // off | loading | ready | error
  const [aiOn, setAiOn] = useState(() => { try { return localStorage.getItem('cp-ai-answers') === '1' } catch { return false } })
  const [llm, setLlm] = useState('off')          // off | loading | ready | error
  const [pct, setPct] = useState(0)
  const [note, setNote] = useState('')
  const can = aiAvailable()
  useEffect(() => { const el = box.current; if (el && log.length > 1) el.scrollTop = el.scrollHeight }, [log])
  const startSearch = () => {
    if (!can || search !== 'off') return
    initSearch(knowledgeItems(), setSearch).catch((e) => { console.warn('search by meaning:', e); setSearch('error') })
  }
  const startLLM = () => {
    setLlm('loading'); setPct(0)
    initLLM(setPct).then(() => setLlm('ready')).catch(() => { setLlm('error'); setAiOn(false) })
  }
  useEffect(() => { if (aiOn && can) { startSearch(); startLLM() } }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const turnOnAI = () => {
    setAiOn(true); try { localStorage.setItem('cp-ai-answers', '1') } catch { /* private mode */ }
    startSearch(); startLLM()
  }
  const remove = async () => {
    await removeModels()
    setAiOn(false); setLlm('off'); setSearch('off')
    setNote('Removed. The AI models were deleted from this browser and will only download again if you turn AI answers back on.')
  }
  const patch = (id, f) => setLog((l) => l.map((m) => (m.id === id ? { ...m, r: f(m.r) } : m)))
  const ask = async (text) => {
    const t = String(text).trim()
    if (!t) return
    setQ(''); setNote('')
    let r = answer(t)
    const id = Date.now() + Math.random()
    if ((r.fallback || r.weak) && search === 'ready') {
      // keep the keyword answer when meaning search agrees with it (it is in the top 3); otherwise take a clear meaning match
      const top = await searchByMeaning(t, 3)
      const agrees = r.key && top.some((h) => h.item.key === r.key)
      const best = top[0]
      if (best && !agrees && best.score >= (r.fallback ? 0.4 : 0.48)) r = { ...best.item.reply, semantic: best.score, followups: r.followups }
    }
    setLog((l) => [...l, { who: 'you', text: t }, { who: 'bot', id, r }])
    if (aiOn && llm === 'ready' && !r.pre) {
      const hits = search === 'ready' ? await searchByMeaning(t, 2) : []
      const ctx = [r.text.join('\n'), ...hits.filter((h) => h.score > 0.3).map((h) => h.item.text)]
      patch(id, (x) => ({ ...x, ai: '' }))
      generateAnswer(t, ctx, (txt) => patch(id, (x) => ({ ...x, ai: txt })))
        .then((final) => patch(id, (x) => ({ ...x, ai: final, aiDone: true })))
        .catch(() => patch(id, (x) => ({ ...x, ai: undefined })))
    }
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
        <input id="ask-input" value={q} onFocus={startSearch} onChange={(e) => setQ(e.target.value)} placeholder="Ask about a college, a state, skills, or CodePath…" autoComplete="off" />
        <button type="submit" disabled={!q.trim()}>Ask</button>
      </form>
      {can && (
        <div className="ai-bar">
          <span className={`ai-dot ${search}`} />
          <span>{{ off: 'Search by meaning starts when you click the box', loading: 'Loading search by meaning (23 MB, from this site)…', ready: 'Search by meaning is on', error: "Search by meaning couldn't load; keyword answers still work" }[search]}</span>
          {!aiOn && llm !== 'loading' && <button className="link-btn" onClick={turnOnAI}>Turn on AI answers ({LLM_SIZE}, downloads once)</button>}
          {llm === 'loading' && <span className="ai-load">Downloading the AI model… {Math.round(pct * 100)}%</span>}
          {llm === 'ready' && <span>AI answers on</span>}
          {llm === 'error' && <span>The AI model couldn't load in this browser.</span>}
          {(aiOn || llm !== 'off' || search === 'ready') && <button className="link-btn" onClick={remove}>Remove AI models from this browser</button>}
          {note && <span className="ai-note">{note}</span>}
        </div>
      )}
    </div>
  )
}
