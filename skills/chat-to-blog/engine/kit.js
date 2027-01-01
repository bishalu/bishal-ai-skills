/* What every figure is drawn and moved with. The reasons are in look.md.

   One file for each figure, images/NAME.js:

     figure('NAME', { plays, size, panel, height, choices, starts, html }, f => { draw the parts; return async (t, choice) => { what happens } })

   plays    'still' the finished picture, which is where every figure starts. 'once' a short move when it is first seen. 'loop' a process, one in an article.
            'choice' the reader decides, with choices: [[value, words], ...]. With starts: value it plays that one when seen, and without it waits for a click
   size     'small' in the text, without a caption. 'margin' beside the text. 'column' as wide as the text. 'wide' a little wider
   panel    true puts it on the green panel, for the one or two that matter most. The others are drawn straight on the page
   height   of the drawing, 200 at most, or W => height. html is markup in place of it, or above it
   f        W the width, narrow on a phone, wide the usual width of a pill, el(selector) inside the figure
            pill(x, y, name, { key }) a box centered on x, y, 40 high, which grows to fit its name. key marks the one the figure is about
            file(x, y, w, name) from its top left corner, 40 high, with done(). gate(x, y, name) centered, with its name 32 above
            wire(path, { off }), where off is a dotted path that nothing travels. title(x, y, words), label(x, y, words, { anchor }). Neither ever changes
            tally(total, [[color, high, words], ...]) gives draw([count, ...]), one mark for each thing that was counted, 76 high at most, and a key under them. Height 92
            For a dot graph, copy tests/golden/images/calls.js
   t        say(words) the one line that changes. It waits until it has been read, and only then goes on. send(wire, { watch }) in the watch color
            send(wire, { at: gate, stops }) stops there: 'caught' lights the gate, 'refused' turns it to the watch color
            wait(ms), tween(ms, k => {}). For a crowd, give each its own wire: Promise.all(wires.map(w => t.send(w)))

   Draw a wire from edge to edge: the box at each end is found, and the light leaves it and enters it by itself.
   Colors are names, --fig-light and so on in a stylesheet: light what the figure is about, watch what to look out for, edge the rest, ink and soft for words. */
const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)]
let still = false     // the finished pictures and nothing else, for a reader who asked for less motion
const make = (parent, tag, attrs = {}, words) => {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag)
  for (const k in attrs) el.setAttribute(k, attrs[k])
  if (words != null) el.textContent = words
  return parent.appendChild(el)
}
const fault = words => reportError(new Error(words))     // the page goes on, and whoever listens for errors hears of it
const TINT = { light: 'var(--fig-light)', watch: 'var(--fig-watch)', edge: 'var(--fig-edge)', off: 'var(--fig-off)' }     // whole names, so that the site can check that each is declared
const quiet = e => { if (e) throw e }, STOPPED = 0     // a run that a newer one replaced ends without a word

/* A light on a wire. It leaves fast, stretches with its speed, eases in, and the wire stays lit behind it. */
const TAIL = 16, glide = k => { k **= .8; return k < .5 ? 4 * k ** 3 : 1 - (2 - 2 * k) ** 3 / 2 }
class Wire {
  constructor(f, d, off) {
    this.base = make(f.layer.wires, 'path', { d, class: 'wire' + (off ? ' off' : '') }); this.len = this.base.getTotalLength()
    this.lit = make(f.layer.wires, 'g', { class: 'light' }); this.top = make(f.layer.lights, 'g', { class: 'light' })
    this.trail = make(this.lit, 'path', { d, class: 'trail' })
    this.tail = Array.from({ length: TAIL }, (_, i) => make(this.lit, 'path', { d, class: 'tail', 'stroke-opacity': (((i + 1) / TAIL) ** 1.8).toFixed(3) }))
    this.head = make(this.top, 'circle', { class: 'head' }); this.clear()
  }
  dash(path, from, to) { path.setAttribute('stroke-dasharray', to > from ? `0 ${from} ${to - from} ${this.len + 9}` : `0 ${this.len + 9}`) }
  draw(at, { speed = 0, watch = this.watch, size = 1 } = {}) {
    this.watch = watch; this.at = at
    for (const g of [this.lit, this.top]) { g.style.transition = 'none'; g.style.opacity = 1; g.classList.toggle('w', !!watch) }
    const long = speed * Math.min(170, this.len * .6), step = long / TAIL, p = this.base.getPointAtLength(at)
    this.dash(this.trail, 0, at); this.tail.forEach((s, i) => this.dash(s, Math.max(0, at - long + i * step), Math.max(0, at - long + (i + 1) * step + .4)))
    this.head.setAttribute('cx', p.x); this.head.setAttribute('cy', p.y); this.head.setAttribute('r', (3.2 * size).toFixed(2))
  }
  clear() { for (const g of [this.lit, this.top]) { g.style.transition = ''; g.style.opacity = 0 } }
}

/* The edge of a box, or a gate. A light that arrives runs around it both ways from where it came in, and glows inside. One that leaves gathers at the way out. */
class Edge {
  constructor(f, d, rest, open = false) {
    Object.assign(this, { rest, open }); this.line = make(f.layer.glow, 'path', { d, class: 'run' + (open ? ' gate' : '') }); this.len = this.line.getTotalLength()
    if (!open) {
      const id = `wash${f.edges.length}-${f.name}`; this.wash = make(f.layer.glow, 'radialGradient', { id, gradientUnits: 'userSpaceOnUse', r: 1 })
      make(this.wash, 'stop', { offset: 0, class: 'in' }); make(this.wash, 'stop', { offset: 1, class: 'out' })
      this.fill = make(f.layer.glow, 'path', { d, class: 'wash', fill: `url(#${id})` })
    }
    this.reset()
  }
  /* A point for every 2 along the edge. The browser is slow to give them, so it is asked for one in four, and only once a light comes by. */
  get points() {
    if (this.known) return this.known
    const step = this.len / Math.ceil(this.len / 8), far = Array.from({ length: Math.round(this.len / step) + 1 }, (_, i) => this.line.getPointAtLength(i * step))
    return this.known = Array.from({ length: Math.ceil(this.len / 2) }, (_, i) => { const at = i * 2 / step, p = far[Math.floor(at)], q = far[Math.floor(at) + 1] ?? p, k = at % 1; return { x: p.x + (q.x - p.x) * k, y: p.y + (q.y - p.y) * k } })
  }
  near(p) { let best = 0, gap = Infinity; this.points.forEach((q, i) => { const far = Math.hypot(q.x - p.x, q.y - p.y); if (far < gap) { gap = far; best = i * 2 } }); return { at: best, gap } }
  light(share, at, alpha, watch) {
    const half = share * this.len / (this.open ? 1 : 2), from = this.open ? Math.max(0, at - half) : at - half, long = Math.min(this.len, this.open ? Math.min(this.len, at + half) - from : 2 * half)
    this.line.classList.toggle('w', !!watch); this.line.style.opacity = share ? alpha : 0
    this.line.setAttribute('stroke-dasharray', `${long} ${this.open ? this.len + 9 : Math.max(0, this.len - long)}`); this.line.setAttribute('stroke-dashoffset', -from)
  }
  receive(t, p, watch) {
    const turn = this.turn = {}, { at } = this.near(p); let held = false
    if (this.wash) { this.wash.setAttribute('cx', p.x); this.wash.setAttribute('cy', p.y); this.fill.classList.toggle('w', !!watch) }
    return t.tween(1150, k => {
      if (this.turn !== turn) return
      const run = Math.min(1, k / .55), out = Math.max(0, (k - .55) / .45); this.light(1 - (1 - run) ** 2.6, at, 1 - out, watch)
      if (this.wash) { this.wash.setAttribute('r', 8 + 120 * (1 - (1 - k) ** 2)); this.fill.style.opacity = k === 1 ? 0 : .42 * Math.min(1, k * 7) * (1 - k) }
      if (run === 1 && !held) { held = true; this.rest.style.stroke = TINT[watch ? 'watch' : 'light'] }
    })
  }
  give(t, p, watch) {
    const turn = this.turn = {}, { at } = this.near(p); this.rest.style.stroke = ''; if (this.fill) this.fill.style.opacity = 0
    return t.tween(340, k => { if (this.turn === turn) this.light(k === 1 ? 0 : 1 - k ** 2.2, at, Math.min(1, .3 + k * 4), watch) })
  }
  reset() { this.turn = {}; this.rest.style.stroke = ''; this.rest.classList.remove('done'); this.line.style.opacity = 0; if (this.fill) this.fill.style.opacity = 0 }
}

/* What a figure may do. Time stands still while it is off the screen or the reader has paused it. */
function clock(f) {
  const run = f.run = {}, stands = still || f.options.plays === 'still', t = {
    tween: (ms, move) => new Promise((ok, no) => {
      if (stands) { move(1); ok(); return }
      let gone = 0, last
      const step = now => { if (f.run !== run) { no(STOPPED); return } if (f.seen && !f.paused) gone += Math.min(50, now - (last ?? now)); last = now; const k = Math.min(1, gone / ms); move(k); k < 1 ? requestAnimationFrame(step) : ok() }
      requestAnimationFrame(step)
    }),
    wait: ms => t.tween(ms, () => {}),
    say: words => { f.say(words); return t.wait(600 + 240 * words.split(' ').length) },
    async send(wire, { watch = false, stops, at } = {}) {
      const near = p => f.edges.map(edge => ({ edge, ...edge.near(p) })).filter(e => e.gap < 9).sort((a, b) => a.gap - b.gap)[0]?.edge, point = s => wire.base.getPointAtLength(s)
      let end = wire.len
      if (at) { let gap = Infinity; for (let s = 0; s < wire.len; s += 2) { const far = at.near(point(s)).gap; if (far < gap) { gap = far; end = s - 8 } } }
      const from = near(point(0)), to = at ?? near(point(end)); let landed
      if (from && !from.open) { from.give(t, point(0), watch).catch(quiet); await t.wait(230) }
      await t.tween(Math.min(1500, Math.max(800, wire.len * 2.1)), k => {
        wire.draw(glide(k) * end, { speed: Math.min(1, (glide(Math.min(1, k + .01)) - glide(Math.max(0, k - .01))) / .05), watch, size: Math.min(1, k * 6) })
        if (k > .8 && !landed) landed = to?.receive(t, point(end), stops ? stops === 'refused' : watch).catch(quiet) ?? true
      })
      if (stops) await t.tween(420, k => wire.draw(end - 13 * (1 - (1 - k) ** 3)))     // knocked back
      await landed; await t.wait(200)     // the glow is over before anything else happens
    },
  }
  return t
}

export const figure = (name, options, build) => ({ name, options, build })
const PAUSE = '<svg viewBox="0 0 16 16" aria-hidden="true"><path class="on" d="M5 3v10M11 3v10"/><path class="off" d="M5 3l8 5l-8 5z"/></svg>'
function setUp(f) {
  const { plays, size = 'column', panel, html = '', choices = [] } = f.options, stage = f.stage = $('.stage', f.box); f.el = s => $(s, stage); f.run = {}
  f.box.className = panel ? `${size} panel` : size
  stage.innerHTML = (choices.length ? `<div class="pickone">${choices.map(([v, words]) => `<button value="${v}">${words}</button>`).join('')}</div>` : '') + html + (f.options.height ? '<svg class="draw" aria-hidden="true"></svg>' : '')
    + (plays === 'loop' ? `<div class="bar"><p class="says"></p><button class="pause" aria-label="Pause">${PAUSE}</button></div>` : plays === 'choice' ? '<p class="says" aria-live="polite"></p>' : '')
  const svg = f.svg = $('svg.draw', stage); f.W = svg ? svg.clientWidth : stage.clientWidth; f.narrow = f.W < 520; f.wide = f.narrow ? 62 : 74; f.edges = []; f.wires = []
  f.say = words => { const says = f.el('.says') ?? Object.assign(stage.appendChild(document.createElement('p')), { className: 'says' }); says.textContent = words }
  if (svg) {
    svg.setAttribute('height', typeof f.options.height === 'function' ? f.options.height(f.W) : f.options.height); f.layer = Object.fromEntries(['wires', 'boxes', 'glow', 'words', 'lights'].map(k => [k, make(svg, 'g')]))
    const words = (x, y, text, cls, anchor = 'middle') => make(f.layer.words, 'text', { x, y, 'text-anchor': anchor, class: cls }, text)
    const box = (x, y, w, h, r, cls) => { const d = `M${x + r},${y}h${w - 2 * r}q${r},0 ${r},${r}v${h - 2 * r}q0,${r} ${-r},${r}h${2 * r - w}q${-r},0 ${-r},${-r}v${2 * r - h}q0,${-r} ${r},${-r}z`, e = new Edge(f, d, make(f.layer.boxes, 'path', { d, class: cls })); f.edges.push(e); return e }
    f.pill = (x, y, name, { key } = {}) => { const w = Math.max(f.wide, words(x, y + 6, name, 'n').getComputedTextLength() + 14); return box(x - w / 2, y - 20, w, 40, 11, 'pill' + (key ? ' key' : '')) }
    f.file = (x, y, w, name) => { words(x + 13, y + 25, name, 'f', 'start'); const e = box(x, y, w, 40, 9, 'file'); if (w > 140) make(f.layer.boxes, 'path', { class: 'tick', d: `M${x + w - 27},${y + 21}l5,5l9,-11` }); e.done = () => e.rest.classList.add('done'); return e }
    f.gate = (x, y, name) => { words(x, y - 32, name, 'n'); const d = `M${x},${y - 20}V${y + 20}`, e = new Edge(f, d, make(f.layer.boxes, 'path', { d, class: 'gate' }), true); f.edges.push(e); return e }
    f.wire = (d, { off } = {}) => { const w = new Wire(f, d, off); f.wires.push(w); return w }
    f.title = (x, y, text) => words(x, y, text, 'h', 'start')
    f.label = (x, y, text, { anchor } = {}) => words(x, y, text, '', anchor)
    f.tally = (total, groups) => {
      const base = 84, step = f.W / total, marks = Array.from({ length: total }, (_, i) => { const m = make(f.layer.boxes, 'path', { d: `M${(i + .5) * step},${base}V0`, class: 'mark' }); m.style.strokeWidth = Math.min(5, step * .5); return m })
      const key = stage.appendChild(document.createElement('p')); key.className = 'counts'
      const numbers = groups.map(([color, , text]) => { const item = key.appendChild(document.createElement('span')), number = document.createElement('b'); if (!TINT[color]) fault(`${f.name}: there is no color "${color}"`); item.style.setProperty('--c', TINT[color]); item.append(number, text); return number })
      return counts => {
        let from = 0; const ends = counts.map(n => from += n)
        marks.forEach((m, i) => { const k = ends.findIndex(e => i < Math.floor(e)), [color, high] = groups[k < 0 ? groups.length - 1 : k]; m.style.stroke = TINT[color]; m.style.strokeDasharray = `${high || .01}px 300px` })
        numbers.forEach((number, k) => { number.textContent = Math.round(counts[k]) })
      }
    }
  }
  const script = f.build(f), value = f.options.starts
  f.start = async (choice = value) => {
    f.started = true; f.last = choice; const t = clock(f)
    for (;;) {
      f.edges.forEach(e => e.reset()); f.wires.forEach(w => w.clear()); $$('.pickone button', stage).forEach(b => b.setAttribute('aria-pressed', b.value === choice))
      try { await script(t, choice); if (plays !== 'loop' || still) return; await t.wait(3000); f.edges.forEach(e => e.reset()); f.wires.forEach(w => w.clear()); await t.wait(500) } catch (e) { quiet(e); return }
    }
  }
  $$('.pickone button', stage).forEach(b => { b.onclick = () => f.start(b.value) })
  const pause = f.el('.pause'), show = () => { pause.classList.toggle('paused', !!f.paused); pause.setAttribute('aria-label', f.paused ? 'Play' : 'Pause') }
  if (pause) { show(); pause.onclick = () => { f.paused = !f.paused; show() } }
}

/* The picture beside the opening: one dot for each thing that was counted, which regroup as the reader moves on. images/side.js:
     side({ until: 2, groups: [[count, words], ...], states: { name: { big, words, lit: [group], watch: [group], sorted } }, rows: [words for each group], marks: [[selector or 'text:...', state], ...] })
   until is the heading that the split view ends with. lit is the first group unless you say otherwise, so lit: [] for none. rows, if there is a table, ties each group to its row. */
export const side = config => ({ name: 'side', ...config })
function setSide(page, beside, signal) {
  const box = $('.side', page); if (!beside || !box) return
  const { groups, rows = [], marks } = beside, states = { ...beside.states }, field = $('.field', box), of = groups.flatMap(([n], g) => Array(n).fill(g)), wide = matchMedia('(min-width:64rem)')
  rows.forEach((words, g) => { states[`row${g + 1}`] = { big: groups[g][0], words, sorted: true, only: g } })
  const dots = of.map(() => field.appendChild(document.createElement('i'))), names = groups.map(([n, words]) => { const s = field.appendChild(document.createElement('span')), b = document.createElement('b'); b.textContent = n; s.append(b, words); return s })
  const first = marks[0][1], most = Math.max(...groups.map(g => g[0])); let state = first, reached = first
  const table = rows.length ? $$('tbody tr', page) : []
  const draw = to => {
    state = to; const { big, words, sorted, lit = [0], watch = [], only = -1 } = states[to], W = field.clientWidth, cols = sorted ? most : 12, cell = Math.min(34, W / cols) , size = cell * (sorted ? .78 : .7), row = Math.max(cell, 14) + 44, at = groups.map(() => 0)
    $('.big', box).textContent = big; $('.what', box).textContent = words
    dots.forEach((d, i) => { const g = of[i], k = at[g]++, [x, y] = sorted ? [k * cell, g * row + 34] : [i % cols * cell, Math.floor(i / cols) * cell]; Object.assign(d.style, { transform: `translate(${x}px,${y}px) scale(${size / 24})`, transitionDelay: still ? '0s' : `${i * 6}ms` }); d.className = only >= 0 ? (g === only ? 'w' : 'dim') : watch.includes(g) ? 'w' : lit.includes(g) ? 'm' : '' })
    names.forEach((s, g) => { s.style.transform = `translateY(${g * row}px)`; s.style.opacity = sorted ? 1 : 0; s.classList.toggle('on', g === only) }); field.style.height = `${sorted ? groups.length * row : Math.ceil(of.length / cols) * cell}px`; table.forEach((r, g) => r.classList.toggle('on', g === only))
  }
  const spots = marks.map(([where, to]) => [where.startsWith('text:') ? $$('.split p', page).find(p => p.textContent.includes(where.slice(5))) : $(where, page), to]); spots.forEach(([el], i) => { if (!el) fault(`side.js: nothing on the page matches "${marks[i][0]}"`) })
  const follow = () => { if (!wide.matches) return; let to = first; for (const [el, s] of spots) if (el && el.getBoundingClientRect().top < innerHeight * .5) to = s; if (to !== reached) { reached = to; draw(to) } }
  addEventListener('scroll', follow, { passive: true, signal })
  table.forEach((r, g) => { r.tabIndex = 0; const on = () => draw(`row${g + 1}`); r.onclick = r.onfocus = on; r.onmouseenter = () => { if (wide.matches) on() }; r.onmouseleave = () => { if (wide.matches) draw(reached) } })
  draw(first); follow()
  const f = { box, seen: true, start: async () => { f.started = true; if (wide.matches) return; const t = clock(f); try { for (const [, s] of marks.slice(0, 3)) { draw(s); await t.wait(1700) } } catch (e) { quiet(e) } }, again: () => draw(state) }
  return f
}

/* Draws the figures in one article and plays each when it is first seen. drawn is what the figure files gave: { NAME: figure(...), side: side(...) }.
   It returns what to call when the reader leaves, because a site can change pages without loading a new one. ready gets the figures once they are drawn. */
export function start(page, drawn, { finished = false, ready = () => {} } = {}) {
  const gone = new AbortController(), { signal } = gone; let moving = [], watch
  still = finished || matchMedia('(prefers-reduced-motion: reduce)').matches; page.classList.toggle('still', still)
  document.fonts.ready.then(async () => {
    if (signal.aborted) return
    const all = $$('figure[data-name]', page).map(box => { const f = { ...drawn[box.dataset.name], box }; if (!f.build) fault(`nothing draws "${box.dataset.name}"`); return f }).filter(f => f.build)
    all.forEach(setUp); const panel = setSide(page, drawn.side, signal); moving = panel ? [...all, panel] : all
    if (still) await Promise.all(moving.map(f => f.start()))
    else { watch = new IntersectionObserver(list => list.forEach(e => { const f = moving.find(m => m.box === e.target); f.seen = e.isIntersecting; if (f.seen && !f.started) f.start() }), { threshold: .45 }); moving.forEach(f => watch.observe(f.box)) }
    let width = innerWidth
    addEventListener('resize', () => { if (innerWidth === width) return; width = innerWidth; panel?.again(); all.forEach(f => { const { started, last } = f; setUp(f); if (started) f.start(last) }) }, { signal })
    ready(all)
  })
  return () => { gone.abort(); watch?.disconnect(); moving.forEach(f => { f.run = {} }) }
}
