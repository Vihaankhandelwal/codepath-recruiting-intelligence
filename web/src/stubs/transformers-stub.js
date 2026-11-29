// Used only by the single-file build: the in-browser AI needs the hosted site (it loads its model files over HTTP).
export const env = { backends: { onnx: { wasm: {} } } }
export const pipeline = () => Promise.reject(new Error('AI features need the hosted site'))
export class TextStreamer {}
