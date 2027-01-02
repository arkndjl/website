// The build gate's undefined-name check for the Node scripts, the Worker and the browser scripts (the CFB ranking stood still for
// ten days in December because three constants it read had been removed and the error was caught and only printed).
//   npx --yes eslint@9.39.5 -c scripts/names_lint.config.mjs --no-inline-config 'scripts/*.mjs' 'worker/*.js' 'assets/js/*.js'
// Python has the same check: ruff check --select F821,F823 scripts --exclude scripts/research
const names = (s) => Object.fromEntries(s.split(' ').map((k) => [k, 'readonly']));
const both = 'console URL URLSearchParams fetch setTimeout clearTimeout setInterval clearInterval structuredClone performance TextDecoder TextEncoder AbortController AbortSignal Blob Headers Request Response FormData crypto atob btoa globalThis queueMicrotask';
const page = 'window document location navigator history localStorage sessionStorage getComputedStyle matchMedia requestAnimationFrame cancelAnimationFrame requestIdleCallback Image Node Element Event CustomEvent KeyboardEvent MouseEvent DOMParser MutationObserver IntersectionObserver ResizeObserver HTMLElement CSS FontFace ClipboardItem File FileReader OffscreenCanvas Path2D DOMMatrix NodeFilter XMLSerializer createImageBitmap addEventListener removeEventListener innerWidth innerHeight scrollTo scrollY devicePixelRatio open alert AudioContext caches screen Audio YT';
// Hugo fills {{ ... }} in some of the browser scripts at build time; a zero of the same length stands in for it here
const hugo = { preprocess: (t) => [t.replace(/\{\{.*\{\{-? *end *-?\}\}(?:\{\{.*?\}\})*|\{\{.*?\}\}/g, (m) => '0' + m.slice(1).replace(/[^\n]/g, ' '))], postprocess: (m) => m.flat(), supportsAutofix: false };
const rules = { 'no-undef': 'error' };
export default [
  { files: ['scripts/**/*.mjs'], languageOptions: { globals: names(`${both} process Buffer setImmediate document`), ecmaVersion: 'latest', sourceType: 'module' }, rules },
  { files: ['scripts/cbb_dpm.mjs'], languageOptions: { globals: names(page) } },        // parts of these run in a page (document everywhere)
  { files: ['assets/js/*.js'], processor: hugo, languageOptions: { globals: names(`${both} ${page}`), ecmaVersion: 'latest', sourceType: 'script' }, rules },
  { files: ['worker/*.js'], languageOptions: { globals: names(`${both} caches WebSocketPair HTMLRewriter`), ecmaVersion: 'latest', sourceType: 'module' }, rules },
];
