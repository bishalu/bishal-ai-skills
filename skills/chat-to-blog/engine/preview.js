/* Only for the preview: the button for light and dark, and with ?still what the page itself finds wrong. render.py puts it after kit.js and before the figures. */
const root = document.documentElement, want = new URLSearchParams(location.search), shown = {}
const faults = [], found = words => { faults.push(words); root.dataset.faults = faults.join(' | ') }
addEventListener('error', e => found(e.message)); addEventListener('unhandledrejection', e => found(String(e.reason?.message ?? e.reason)))

const mode = $('.mode'), setMode = m => { if (m === 'light') root.dataset.theme = m; else delete root.dataset.theme; mode.textContent = m === 'dark' ? 'Light' : 'Dark' }
mode.onclick = () => setMode(root.dataset.theme ? 'dark' : 'light'); setMode(want.get('mode') ?? 'light')

if (want.has('width')) document.body.style.width = `${want.get('width')}px`     // Chrome draws no window narrower than 500, and phones are

/* With ?still, look for what a reader would call broken: labels on top of each other, on a box or outside their figure, and a page that scrolls sideways. */
function audit(all) {
  if (root.scrollWidth > innerWidth || document.body.scrollWidth > document.body.clientWidth) found('the page scrolls sideways')
  for (const f of all) if (f.svg) {
    const edge = f.stage.getBoundingClientRect(), words = $$('text', f.svg).filter(x => x.textContent && getComputedStyle(x).opacity > .1).map(x => [x.textContent, x.getBoundingClientRect()])
    const across = (r, q) => Math.min(r.right, q.right) - Math.max(r.left, q.left), down = (r, q) => Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top)
    const boxes = $$('.pill, .file', f.svg).map(x => x.getBoundingClientRect())
    words.forEach(([a, r], i) => {
      if (r.left < edge.left - 2 || r.right > edge.right + 2 || r.top < edge.top - 2 || r.bottom > edge.bottom + 2) found(`${f.name}: "${a}" runs out of the figure`)
      for (const [b, q] of words.slice(i + 1)) if (across(r, q) > 1 && down(r, q) > 5) found(`${f.name}: "${a}" and "${b}" overlap`)
      if (boxes.some(q => across(r, q) > 1 && down(r, q) > 5 && (r.left < q.left || r.right > q.right))) found(`${f.name}: "${a}" runs into a box`)
    })
  }
  root.dataset.checked = innerWidth
}
const checked = all => { audit(all); if (want.has('cover')) root.dataset.cover = cover(want.get('cover')) }
