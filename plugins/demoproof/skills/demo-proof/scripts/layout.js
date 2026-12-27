(() => {
  const problems = [];
  const width = document.documentElement.clientWidth;
  const flag = (kind, element) => {
    if (problems.length < 50) problems.push({kind, element});
  };
  if (document.documentElement.scrollWidth > width + 1) flag('horizontal-scroll','document');
  const controls = document.querySelectorAll('a[href],button,input:not([type=hidden]),textarea,select,[role=button]');
  let shown = 0;
  for (const [index, el] of controls.entries()) {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height || getComputedStyle(el).visibility !== 'visible') continue;
    shown++;
    const ref = el.tagName.toLowerCase() + ' [control ' + (index+1) + ']';
    if (r.left < -1 || r.right > width + 1) flag('outside-viewport',ref);
    const label = el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.title ||
      el.innerText?.trim() || el.labels?.length || el.querySelector('img[alt]') ||
      (el.matches('input[type=button],input[type=submit]') && el.value);
    if (!label) flag('check-accessible-name',ref);
    const x=r.left+r.width/2, y=r.top+r.height/2;
    if (x>0 && y>0 && x<width && y<innerHeight && !el.disabled) {
      const top = document.elementFromPoint(x,y);
      if (top && !el.contains(top) && !top.contains(el)) flag('covered-centre',ref);
    }
    if (el.getAttribute('href') === '#') flag('placeholder-link',ref);
  }
  return {width, visibleControls:shown, review:problems};
})()
