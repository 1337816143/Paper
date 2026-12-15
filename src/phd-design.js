/* Paper research modules use the same search, notes and route conventions as
   the reading corpus. Its original array and annotation identities stay intact. */
(() => {
  'use strict';
  const modeKey = 'paper-lab:phd-design-language';
  const modes = [['zh','中文','zh-CN'], ['en','English','en'], ['both','中英对照 / Bilingual','']];
  let mode = 'zh';
  try {
    const stored = localStorage.getItem(modeKey);
    if (modes.some(([key]) => key === stored)) mode = stored;
  } catch {}
  function label(zh, en) {
    const pieces = document.createDocumentFragment();
    for (const [text, lang, name] of [[zh,'zh-CN','pd-zh'],[en,'en','pd-en']]) {
      const span = document.createElement('span');
      span.className = name; span.lang = lang; span.textContent = text;
      pieces.append(span);
    }
    return pieces;
  }
  function languageControl(root, head, isStatic = false) {
    const chooser = document.createElement('div');
    chooser.className = 'pd-language';
    chooser.setAttribute('role','group');
    chooser.setAttribute('aria-label','阅读语言 / Reading language');
    const buttons = modes.map(([key, name, lang]) => {
      const b = document.createElement('button');
      b.type = 'button'; b.dataset.mode = key; b.textContent = name;
      if (lang) b.lang = lang;
      b.addEventListener('click', () => {
        mode = key;
        try { localStorage.setItem(modeKey,key); } catch {}
        applyMode();
      });
      chooser.append(b);
      return b;
    });
    function applyMode() {
      root.dataset.pdMode = mode;
      const toc = root.parentElement.querySelector(':scope > .toc');
      if (toc) toc.dataset.pdMode = mode;
      for (const b of buttons) b.setAttribute('aria-pressed',String(b.dataset.mode === mode));
      if (isStatic) document.documentElement.lang = mode === 'en' ? 'en' : 'zh-CN';
    }
    head.prepend(chooser);
    applyMode();
  }
  function openCurrentPaper(tocs, target) {
    const paper = target?.closest('section[id]')?.id;
    if (!paper) return;
    for (const toc of tocs) {
      for (const group of toc?.querySelectorAll('.pd-content-group') || []) {
        if (group.dataset.paper === paper) group.open = true;
      }
    }
  }
  const staticReader = document.querySelector('[data-pd-static]');
  if (staticReader) {
    languageControl(staticReader,staticReader.querySelector('.articlehead'),true);
    const openHash = () => {
      const key = location.hash.slice(1);
      const target = key ? document.getElementById(key) : null;
      const record = target?.closest('details.pd-revision');
      if (record) record.open = true;
      openCurrentPaper([staticReader],target);
    };
    openHash();
    window.addEventListener('hashchange',openHash);
  }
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
    for (const [selector, content] of [
      ['h1', design.labels.title], ['.eyebrow', design.labels.eyebrow],
      ['.summary', design.labels.summary], ['.citation', design.labels.citation],
    ]) {
      const el = head.querySelector(selector);
      if (el) el.innerHTML = content;
    }
    head.querySelector('.source-links a[href^="read/"]')?.replaceChildren(label('静态正文版','Static reader'));
    head.querySelector('#print')?.replaceChildren(label('打印 / 存为 PDF','Print / save PDF'));
    const main = design.outline?.numberedSections;
    const sub = design.outline?.subsections;
    if (main) head.querySelector('.articletools > span')?.replaceChildren(
      label(main+' 节 · '+sub+' 小节',main+' sections · '+sub+' subsections'));
    const mobileToc = root.querySelector('.mobiletoc');
    if (mobileToc) intro.before(mobileToc);
    mobileToc?.querySelector('summary')?.replaceChildren(label('本篇目录','Contents'));
    const sidebar = root.parentElement.querySelector(':scope > .toc');
    sidebar?.querySelector('strong')?.replaceChildren(label('本篇目录','Contents'));
    languageControl(root, head);
    for (const [i, content] of design.parts.entries()) {
      const section = root.querySelector('#s' + i);
      if (!section) continue;
      const title = section.querySelector('h2');
      title.innerHTML = design.labels.titles[i];
      section.querySelector('.kind').innerHTML = design.labels.kinds[i];
      for (const toc of [mobileToc,sidebar]) {
        const a = toc?.querySelector('a[href="' + entry + '/s' + i + '"]');
        if (!a) continue;
        a.innerHTML = (i+1) + '. ' + design.labels.titles[i];
        // The build emits this tree from the same reviewed body anchors.
        if (design.navigation?.[i]) a.insertAdjacentHTML('afterend',design.navigation[i]);
      }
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
    expand.append(label('展开全部修订（' + all.length + '）','Expand all revisions (' + all.length + ')'));
    collapse.append(label('收起全部修订','Collapse all revisions'));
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
    openCurrentPaper([mobileToc,sidebar],section);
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
