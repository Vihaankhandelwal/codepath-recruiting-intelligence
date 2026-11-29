// In-browser AI for "Ask the project". Nothing is sent to a server.
//  1. Search by meaning: all-MiniLM-L6-v2 (int8, 23 MB, served from this site) embeds the question and every written
//     answer the assistant has, so paraphrases ("are they a scam?") find the right answer ("Is CodePath legit?").
//  2. Optional AI answers: a small instruction-tuned model (Qwen2.5 0.5B, about 500 MB, downloaded once from Hugging
//     Face when the visitor turns it on) rewrites the answer in plain prose using ONLY the retrieved project data,
//     and says so when the data doesn't cover the question.
//  Both models live in the browser's "transformers-cache" storage; removeModels() deletes them.

const EMBED_ID = 'all-MiniLM-L6-v2'
export const LLM_ID = 'onnx-community/Qwen2.5-0.5B-Instruct'
export const LLM_SIZE = 'about 500 MB'
let lib, extractor, kbVecs, kbItems, generator

export const aiAvailable = () => typeof window !== 'undefined' && window.location.protocol !== 'file:'

async function load() {
  if (!lib) {
    lib = await import('@huggingface/transformers')
    const base = new URL('.', document.baseURI).href
    lib.env.localModelPath = new URL('models/', base).pathname // must be a path, not a full URL, for local file checks
    lib.env.allowLocalModels = true
    lib.env.backends.onnx.wasm.wasmPaths = `${base}ort/`
  }
  return lib
}

// Every answer is about CodePath, so the name itself carries no signal and would dominate short texts: drop it.
const clean = (t) => String(t).replace(/\bcode\s?path(?:'s|\.org)?\b/gi, ' ').replace(/\s+/g, ' ').trim()
const cos = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += a[i] * b[i]; return s }

// items: [{ key, text, reply }] built by the assistant from its knowledge base
export async function initSearch(items, onStatus = () => {}) {
  if (kbVecs) return true
  onStatus('loading')
  const { pipeline } = await load()
  lib.env.allowRemoteModels = false // the embedding model is served from this site
  extractor = extractor || await pipeline('feature-extraction', EMBED_ID, { dtype: 'q8', device: 'wasm' })
  const out = []
  for (let i = 0; i < items.length; i += 16) {
    const t = await extractor(items.slice(i, i + 16).map((x) => clean(x.text)), { pooling: 'mean', normalize: true })
    out.push(...t.tolist())
  }
  kbVecs = out; kbItems = items
  if (typeof window !== 'undefined') window.__sem = searchByMeaning
  onStatus('ready')
  return true
}

export async function searchByMeaning(q, k = 3) {
  if (typeof window !== 'undefined') window.__sem = searchByMeaning
  if (!kbVecs) return []
  const v = (await extractor([clean(q) || q], { pooling: 'mean', normalize: true })).tolist()[0]
  return kbVecs.map((e, i) => ({ score: cos(v, e), item: kbItems[i] })).sort((a, b) => b.score - a.score).slice(0, k)
}

export async function initLLM(onProgress = () => {}) {
  if (generator) return generator
  const { pipeline } = await load()
  lib.env.allowRemoteModels = true
  const webgpu = typeof navigator !== 'undefined' && 'gpu' in navigator && !!(await navigator.gpu?.requestAdapter?.())
  const files = {}
  generator = await pipeline('text-generation', LLM_ID, {
    dtype: webgpu ? 'q4f16' : 'q4', device: webgpu ? 'webgpu' : 'wasm',
    progress_callback: (p) => {
      if (p.status === 'progress' && p.total) { files[p.file] = [p.loaded, p.total] }
      const [l, t] = Object.values(files).reduce((a, [x, y]) => [a[0] + x, a[1] + y], [0, 0])
      if (t) onProgress(Math.min(1, l / t))
    },
  })
  return generator
}

const SYSTEM = 'You answer questions about a student consulting project for CodePath, a nonprofit. Use ONLY the facts in the CONTEXT. ' +
  'Do not add facts, numbers, names or advice that are not in the CONTEXT. If the CONTEXT does not answer the question, reply exactly: ' +
  '"The project data doesn\'t cover that." Keep the answer under 120 words, in plain sentences.'

export async function generateAnswer(question, contextBlocks, onToken = () => {}) {
  const gen = await initLLM()
  const context = contextBlocks.map((b, i) => `[${i + 1}] ${b}`).join('\n\n').slice(0, 6000)
  const messages = [{ role: 'system', content: SYSTEM }, { role: 'user', content: `CONTEXT:\n${context}\n\nQUESTION: ${question}` }]
  let text = ''
  const streamer = new lib.TextStreamer(gen.tokenizer, { skip_prompt: true, skip_special_tokens: true, callback_function: (t) => { text += t; onToken(text) } })
  const out = await gen(messages, { max_new_tokens: 220, do_sample: false, streamer })
  const final = out?.[0]?.generated_text
  return (Array.isArray(final) ? final[final.length - 1]?.content : text) || text
}

export async function removeModels() {
  extractor = undefined; kbVecs = undefined; generator = undefined
  let removed = false
  if (typeof caches !== 'undefined') {
    for (const k of await caches.keys()) {
      if (/transformers|onnx|hf|huggingface/i.test(k)) { await caches.delete(k); removed = true }
    }
  }
  try { localStorage.removeItem('cp-ai-answers') } catch { /* storage can be unavailable */ }
  return removed
}
