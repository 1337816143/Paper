/* Paper research modules use the same search, notes and route conventions as
   the reading corpus. Its original array and annotation identities stay intact. */
(() => {
  'use strict';
  const catalog = window.PAPER_DATA;
  const design = catalog?.phdDesign;
  const view = document.getElementById('view');
  if (!design || !view) return;
  window.PAPER_DATA = {...catalog, documents: catalog.documents.concat(catalog.researchModules)};
  const entry = '#/' + design.id;
  const records = '.pd-revision';
  const forRoute = () => location.hash.split('/')[1] || 'home';
  function makeLink(label, href, name) {
    const a = document.createElement('a');
    a.className = name; a.href = href; a.textContent = label;
    return a;
  }
  function mount() {
    const id = forRoute();
    const hero = view.querySelector('.research-hero');
    if (id === 'home' && hero && !hero.querySelector('.pd-entry')) {
      const a = makeLink('博士论文设计', entry, 'pd-entry');
      const direction = document.createElement('span');
      direction.textContent = design.short.join(' → ');
      a.append(direction);
      const actions = hero.querySelector('.actions');
      if (actions) actions.after(a);
      return;
    }
    const root = view.querySelector('article.reader');
    if (!root || root.classList.contains('pd-module')) return;
    if (['research-studio', 'research-synthesis', 'research-directions', 'topic6-requirements'].includes(id)) {
      const links = root.querySelector('.source-links');
      if (links && !links.querySelector('.pd-link'))
        links.append(makeLink('当前三篇论文设计与修订记录', entry, 'pd-link'));
      return;
    }
    if (id !== design.id) return;
    root.classList.add('pd-module');
    const head = root.querySelector('.articlehead');
    const intro = document.createElement('div');
    intro.className = 'pd-intro';
    // The build emits escaped, link-validated markup from the reviewed catalog.
    intro.innerHTML = design.overview;
    head.after(intro);
    for (const [i, content] of design.parts.entries()) {
      const section = root.querySelector('#s' + i);
      if (!section) continue;
      const title = section.querySelector('h2');
      title.textContent = title.textContent.replace(/^\d+\.\s*/, '');
      const prose = section.querySelector('.prose');
      prose.innerHTML = content;
      window.PaperStudy?.terms?.(prose);
    }
    const all = Array.from(root.querySelectorAll(records));
    const tools = document.createElement('div');
    tools.className = 'pd-tools';
    const expand = document.createElement('button');
    expand.type = 'button';
    const collapse = document.createElement('button');
    collapse.type = 'button';
    expand.textContent = '展开全部修订（' + all.length + '）';
    collapse.textContent = '收起全部修订';
    const recordIds = all.map(item => item.id).join(' ');
    for (const b of [expand, collapse]) {
      b.setAttribute('aria-controls', recordIds);
      b.addEventListener('click', () => {for (const row of all) row.open = b === expand;});
    }
    tools.append(expand, collapse);
    intro.append(tools);
    // Back/forward navigation restores only this entry's disclosures. The
    // browser history object contains IDs, never text, notes or identity data.
    const key = location.hash.split('/')[2] || '';
    const saved = history.state?.phdOpen;
    const anchor = key && document.getElementById(key);
    const section = anchor && root.contains(anchor) ? anchor : null;
    const target = section?.closest('details.pd-revision');
    const fresh = !Array.isArray(saved) && !history.state?.y;
    if (Array.isArray(saved)) {
      for (const item of all) item.open = saved.includes(item.id);
    }
    if (target && !Array.isArray(saved)) target.open = true;
    const remember = () => {
      if (!root.isConnected || forRoute() !== design.id) return;
      const open = all.filter(item => item.open).map(item => item.id);
      history.replaceState({...history.state, phdOpen:open}, '', location.href);
    };
    for (const item of all) item.addEventListener('toggle',remember);
    if (section && fresh) {
      // On a cold link the reader restores y=0; first open the containing
      // disclosure, then focus it after the reader's own focus pass.
      requestAnimationFrame(() => requestAnimationFrame(() => {
        if (!section.isConnected || forRoute() !== design.id) return;
        const point = target || section;
        point.scrollIntoView({block:'start', behavior:'instant'});
        const focus = target?.querySelector('summary') || section.querySelector('h2') || section;
        if (document.activeElement === document.body || document.activeElement === head.querySelector('h1')) {
          if (focus.tagName !== 'SUMMARY') focus.setAttribute('tabindex','-1');
          focus.focus({preventScroll:true});
        }
      }));
    }
  }
  // The shell replaces the direct children of #view once per navigation.
  new MutationObserver(mount).observe(view, {childList:true});
  mount();
})();
