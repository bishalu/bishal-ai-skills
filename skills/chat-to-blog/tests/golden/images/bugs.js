const BUGS = { minus: 'Caught: the total of a refund should be -12.50', date: 'Caught: an order placed at midnight shows tomorrow', cent: 'Missed: nothing failed, and every total is a cent too low.' }
figure('bugs', { plays: 'choice', size: 'column', height: 78, choices: [['minus', 'Drop a minus sign'], ['date', 'Move a date by a day'], ['cent', 'Round down a cent']] }, ({ W, gate, wire, label }) => {
  const bug = wire(`M0,56H${W}`), suite = gate(W * .66, 56, 'the tests')
  label(0, 42, 'a planted bug', { anchor: 'start' })
  return async (t, choice) => {
    if (!choice) { await t.say('Pick a bug to plant.'); return }
    await t.send(bug, choice === 'cent' ? { watch: true } : { at: suite, stops: 'caught' }); await t.say(BUGS[choice])
  }
})
