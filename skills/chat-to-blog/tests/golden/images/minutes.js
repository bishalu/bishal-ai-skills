figure('minutes', { plays: 'choice', size: 'column', panel: true, height: 92, choices: [['before', 'Before'], ['after', 'After']], starts: 'after' }, ({ tally }) => {
  const draw = tally(84, [['light', 76, 'real work'], ['watch', 18, 'waste'], ['edge', 0, 'gone']]); let now = 70
  const show = n => { now = n; draw([14, n, 70 - n]) }
  show(70)
  return async (t, choice) => { const from = now, to = choice === 'after' ? 4 : 70; await t.wait(500); await t.tween(1500, k => show(Math.round(from + (to - from) * (1 - (1 - k) ** 3)))) }
})
