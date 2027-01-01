const dots = n => '<i></i>'.repeat(n)
figure('calls', { plays: 'still', size: 'margin', html: `<p class="name">The real sandbox</p><p class="num">1,900<small>ms</small></p><div class="dots w">${dots(190)}</div>
  <p class="name">A recorded reply</p><p class="num">10<small>ms, or one dot</small></p><div class="dots">${dots(1)}</div>` }, () => () => {})
