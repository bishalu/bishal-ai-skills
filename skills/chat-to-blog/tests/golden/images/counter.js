const cup = x => `<g transform="translate(${x} 128)"><path d="M0 0h34v26a9 9 0 0 1-9 9H9a9 9 0 0 1-9-9zM34 7h6a7 7 0 0 1 0 15h-6" class="drawn"/><path d="M4 9q6 5 12 0t14 1" class="stain"/></g>`
figure('counter', { plays: 'once', size: 'small', html: `<svg viewBox="50 0 460 176" aria-hidden="true"><path d="M50 164h460" class="shelf"/>${[96, 176, 256, 336, 416].map(cup).join('')}
  <rect x="60" y="30" width="160" height="60" rx="4" class="drawn"/><text x="140" y="66" class="first">one a minute</text>
  <g class="second"><rect x="270" y="8" width="230" height="86" rx="4"/><text x="385" y="46">FASTER MACHINE</text><text x="385" y="74">TWO A MINUTE</text></g></svg>` }, ({ el }) => {
  const second = el('.second'), at = k => { const e = 1 + 2.4 * (k - 1) ** 3 + 1.4 * (k - 1) ** 2; second.setAttribute('transform', `translate(0 ${-70 * (1 - e)}) rotate(${-7 * (1 - e)} 385 50)`); second.style.opacity = Math.min(1, k * 2.5) }
  at(0)
  return async t => { await t.wait(900); await t.tween(700, at) }
})
