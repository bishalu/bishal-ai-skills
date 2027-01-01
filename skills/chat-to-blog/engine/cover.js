/* With ?cover=NAME the preview gives one finished figure back as a drawing that needs no stylesheet. Its colors stay names, so it follows light and dark wherever it is shown. publish.py reads it. */
const COLORS = ['--paper', '--paper-soft', '--void', '--ink-2', '--hairline-on-ink', '--content-identity', '--fig-watch', '--fig-edge', '--fig-box', '--fig-off', '--fig-stain',
  '--fig-panel-ground', '--fig-panel-ink', '--fig-panel-soft', '--fig-panel-light', '--fig-panel-watch', '--fig-panel-edge', '--fig-panel-box', '--fig-panel-off']
const PLAIN = { opacity: '1', 'stroke-width': '1px', 'stroke-linecap': 'butt', 'stroke-linejoin': 'miter', 'stroke-dasharray': 'none' }
function cover(name) {
  const svg = $(`figure[data-name="${name}"] svg`), parts = [svg, ...$$('*', svg)], probe = document.body.appendChild(document.createElement('i')), before = root.dataset.theme
  const both = read => ['light', 'dark'].map(m => { if (m === 'light') root.dataset.theme = m; else delete root.dataset.theme; return read() })
  const names = both(() => COLORS.map(c => { probe.style.color = `var(${c})`; return getComputedStyle(probe).color }))
  const looks = both(() => parts.map(p => { const c = getComputedStyle(p); return { fill: c.fill, stroke: c.stroke } }))
  if (before) root.dataset.theme = before
  const color = (i, k) => {
    const [light, dark] = looks.map(l => l[i][k])
    const { width, height } = parts[i].getBBox()
    if (light === 'none' || (k === 'fill' && !(width * height))) return 'none'     // a straight line has nothing to fill
    const at = COLORS.findIndex((_, n) => names[0][n] === light && names[1][n] === dark)
    if (at < 0) throw new Error(`${name} has a ${k} that is none of the site's colors: ${light}, ${dark}`)
    return `var(${COLORS[at]})`
  }
  const out = svg.cloneNode(true)
  ;[out, ...$$('*', out)].forEach((copy, i) => {
    const c = getComputedStyle(parts[i]), style = {}
    for (const k of ['class', 'style']) copy.removeAttribute(k)
    if (copy.matches('path,rect,circle,line,text')) Object.assign(style, { fill: color(i, 'fill'), stroke: color(i, 'stroke') })
    for (const k in PLAIN) { const v = c.getPropertyValue(k); if (v !== PLAIN[k] && (k === 'opacity' || (style.stroke && style.stroke !== 'none'))) style[k] = v }
    if (copy.matches('text')) Object.assign(style, { 'font-family': `var(--font-${c.fontFamily.split(',')[0]})`, 'font-size': c.fontSize, 'font-weight': c.fontWeight, 'text-anchor': c.textAnchor })
    const words = Object.entries(style).map(([k, v]) => `${k}:${v}`).join(';')
    if (words) copy.setAttribute('style', words)
  })
  if (!out.hasAttribute('viewBox')) out.setAttribute('viewBox', `0 0 ${svg.clientWidth} ${svg.clientHeight}`)
  out.setAttribute('aria-hidden', 'true')
  return new XMLSerializer().serializeToString(out).replace(/\s*\n\s*/g, '')
}
