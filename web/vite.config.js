import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { viteSingleFile } from 'vite-plugin-singlefile'

// `npm run build`         -> dist/ (normal static site, e.g. GitHub Pages), including the in-browser AI model files
// `npm run build:single`  -> dist-single/index.html (one file, opens anywhere, no server). It leaves out the AI model
//                            and runtime (they need the hosted site), so the assistant uses keyword answers there.
export default defineConfig(({ mode }) => ({
  base: './',
  plugins: mode === 'single' ? [react(), viteSingleFile()] : [react()],
  publicDir: mode === 'single' ? false : 'public',
  resolve: mode === 'single'
    ? { alias: { '@huggingface/transformers': fileURLToPath(new URL('./src/stubs/transformers-stub.js', import.meta.url)) } }
    : {},
  build: { outDir: mode === 'single' ? 'dist-single' : 'dist', chunkSizeWarningLimit: 2000 },
}))
