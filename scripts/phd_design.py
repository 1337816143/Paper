"""Research-design module. Compile one reviewed source for all three readers."""
import hashlib
import html
import json
import re
from datetime import date

ID = 'phd-design'
E = html.escape
# Keep the literature-review material out of numbered contents while retaining
# existing deep links and annotation targets.
UNNUMBERED_DETAIL = frozenset({'p1-review'})
FIELDS = (
    ('question', '科学问题'), ('what', '做什么'), ('how', '怎么做'),
    ('validation', '数据与验证'), ('confirmed', '已确认'), ('pending', '待定'),
)
EN_FIELDS = {
    'question': 'Research question', 'what': 'Research scope', 'how': 'Methods',
    'validation': 'Data and validation', 'confirmed': 'Agreed', 'pending': 'Open decisions',
}
# Only textual labels and DOI links from editorial material, never arbitrary HTML.
REF = re.compile(r'\[([^\[\]\n]{1,128})\]\((https://doi\.org/10\.\d{4,9}/[-._a-zA-Z0-9;/()]+)\)')


def inline(text):
    def field(match):
        title, link = match.groups()
        return f'<a href="{E(link)}" target="_blank" rel="noopener noreferrer">{E(title)}<span aria-hidden="true"> ↗</span></a>'
    return ''.join(E(text[a:b]) if k is None else field(k)
                   for a, b, k in fragments(text))


def fragments(text):
    end = 0
    for ref in REF.finditer(text):
        yield end, ref.start(), None
        yield ref.start(), ref.end(), ref
        end = ref.end()
    yield end, len(text), None


def validate(source):
    if source['schema'] != 'paper.phd-design.v1' or source['id'] != ID:
        raise ValueError('Unknown doctoral design schema')
    date.fromisoformat(source['updated'])
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', source['version']):
        raise ValueError('Expected an independent module version')
    if len(source['papers']) != 3 or len(source['objectives']) != 3:
        raise ValueError('Expected three studies and three project objectives')
    ids = set()
    for paper in source['papers']:
        for name, _ in FIELDS:
            if not isinstance(paper[name], list) or not paper[name] or not all(
                    isinstance(p, str) and p.strip() for p in paper[name]):
                raise ValueError('Missing design content: '+name)
        if not paper['history']:
            raise ValueError('Missing revision history')
        for rev in paper['history']:
            key = rev['id']
            if key in ids or not re.fullmatch(r'p[123]-[a-z0-9-]+', key):
                raise ValueError('Invalid or duplicate revision: '+key)
            ids.add(key)
            if rev['field'] not in dict(FIELDS) or any(not rev[k].strip() for k in ('topic','date','text')):
                raise ValueError('Missing revision field: '+key)
    clean = REF.sub('', json.dumps(source, ensure_ascii=False))
    if re.search(r'https?://|\.pptx\b|\.docx\b|file://|/private/|@[a-z0-9-]+\.', clean, re.I):
        raise ValueError('Only reviewed public design text and DOI citations may be added.')


def pair(zh, en, *, formatter=E, block=False):
    style = ' pd-stack' if block else ''
    return (f'<span class="pd-zh{style}" lang="zh-CN">{formatter(zh)}</span>'
            f'<span class="pd-en{style}" lang="en">{formatter(en)}</span>')


def validate_translation(source, english):
    def check(zh, en):
        if not isinstance(en, str) or not en.strip():
            raise ValueError('Missing English design text')
        if [r[1] for r in REF.findall(zh)] != [r[1] for r in REF.findall(en)]:
            raise ValueError('Different reference targets')
    def checks(z, e):
        for zh, en in zip(z, e, strict=True):
            check(zh, en)
    for name in ('title','summary','bridge'):
        check(source[name],english[name])
    checks(source['objectives'],english['objectives'])
    for zp, ep in zip(source['papers'],english['papers'],strict=True):
        for name in ('title','short','step'):
            check(zp[name],ep[name])
        for name, _ in FIELDS:
            checks(zp[name],ep[name])
        for z, e in zip(zp['history'],ep['history'],strict=True):
            if z['id'] != e['id']:
                raise ValueError('Revision translation attached to wrong ID')
            for name in ('topic','text'):
                check(z[name],e[name])
    for z, e in zip(source['extra'],english['extra'],strict=True):
        check(z['title'],e['title'])
        checks(z['paragraphs'],e['paragraphs'])
    clean = REF.sub('', json.dumps(english, ensure_ascii=False))
    if re.search(r'https?://|\.pptx\b|\.docx\b|file://|/private/|@[a-z0-9-]+\.', clean, re.I):
        raise ValueError('Only reviewed public design text and DOI citations may be added.')



# Main text, open decisions and revisions are independent. IDs in the content
# (not positions in an array or translated labels) are permanent note targets.
DETAIL_STATUS = {
    'agreed': ('已确认', 'Agreed'),
    'proposed': ('讨论方案', 'Proposed approach'),
    'open': ('待定', 'Open decision'),
    'evidence': ('证据与检验', 'Evidence and checks'),
}


def detail_nodes(chapter):
    for node in chapter.get('sections', []):
        yield node
        yield from node.get('subsections', [])


def detail_text(chapter):
    if not chapter:
        return []
    lines = [chapter['title'], chapter['intro']]
    for node in detail_nodes(chapter):
        lines.append(node['title'])
        lines.extend(p['text'] for p in node['body'])
        lines.extend(r['topic'] + ': ' + r['text'] for r in node.get('history', []))
    return lines


def validate_details(source, english):
    seen = {'rev-'+r['id'] for p in source['papers'] for r in p['history']}
    def ensure(ok, description):
        if not ok:
            raise ValueError('Invalid chapter detail: ' + description)
    def keys(item, required, optional=()):
        ensure(isinstance(item, dict) and set(required) <= item.keys()
               and item.keys() <= set(required).union(optional), 'unexpected keys')
    def same_text(z, e, label):
        for t in (z, e):
            ensure(isinstance(t, str) and t.strip(), label)
            ensure(not re.search(r'(?:[a-z]+://|[A-Z]:[\\/]|(?:^|\s)www\.|[\w.-]+@[\w.-]+|(?:^|\s)(?:/workspace/|/home/)|Sentinel_[a-f0-9]+|(?:^|\s)@[\w.-]+|github_pat_|gh[pousr]_|sk-[a-z0-9]{12,}|<[^>]*>)',
                                 REF.sub('', t), re.I), 'non-editorial content')
        ensure([r[1] for r in REF.findall(z)] == [r[1] for r in REF.findall(e)], 'unaligned DOI')
    def ids(z, e, prefix, namespace):
        key = z['id']
        ensure(isinstance(key,str) and key == e['id'] and namespace+key not in seen
               and re.fullmatch(prefix+r'[a-z0-9]+(?:-[a-z0-9]+)*', key)
               and not key.endswith('-text'), 'unstable, duplicate, or unaligned ID')
        seen.add(namespace+key)
    def array(z, e, minimum=0):
        ensure(isinstance(z, list) and isinstance(e, list) and len(z) == len(e)
               and len(z) >= minimum, 'unpaired lists')
        return zip(z, e, strict=True)
    def node(z, e, prefix, nested=False):
        for item in (z, e):
            keys(item, ('id','title','body'), ('history','status') if nested
                 else ('history','status','subsections','role'))
        ensure(z.get('role')==e.get('role') and z.get('role') in (None,'lead'), 'section role')
        if z.get('role')=='lead':
            ensure(not z.get('subsections'),'lead cannot renumber its own subsections')
        ids(z,e,prefix,'pd-section-')
        same_text(z['title'],e['title'],'section title')
        ensure(z.get('status') == e.get('status')
               and ('status' not in z or z['status'] in DETAIL_STATUS), 'status')
        for p, q in array(z['body'],e['body'],0 if z.get('subsections') else 1):
            keys(p, ('id','text'))
            keys(q, ('id','text'))
            ids(p,q,z['id']+'-','pd-point-')
            same_text(p['text'],q['text'],'paragraph')
        for r, t in array(z.get('history',[]),e.get('history',[])):
            keys(r, ('id','topic','text'), ('date',))
            keys(t, ('id','topic','text'))
            ids(r,t,z['id']+'-','rev-')
            if 'date' in r:
                ensure(isinstance(r['date'], str) and re.fullmatch(r'[0-9. /–—-]{4,28}',r['date']), 'date')
            same_text(r['topic'],t['topic'],'change topic')
            same_text(r['text'],t['text'],'change text')
        for a, b in array(z.get('subsections',[]),e.get('subsections',[])):
            node(a,b,prefix,True)
    for i,(z,e) in enumerate(zip(source['papers'],english['papers'],strict=True),1):
        if 'detail' not in z and 'detail' not in e:
            continue
        for paper in (z,e):
            keys(paper.get('detail'),('title','intro','sections'))
        a,b = z['detail'],e['detail']
        for label in ('title','intro'):
            same_text(a[label],b[label],label)
        for n,m in array(a['sections'],b['sections'],1):
            ensure(n.get('role')!='lead' or n is a['sections'][0], 'lead must come first')
            node(n,m,f'p{i}-')


def detail_index(zh,en,paper_number):
    number = 0
    for n,m in zip(zh['sections'],en['sections'],strict=True):
        if n.get('role') == 'lead':
            yield 'Q',n,m
        else:
            number += 1
            yield f'{paper_number}.{number}',n,m


def detail_links(zh, en, paper_number, static):
    def href(key):
        return ('#' if static else '#/'+ID+'/')+key
    def toc(n, m, position):
        children = ''.join(toc(k,l,position+'.'+str(j)) for j,(k,l) in
                           enumerate(zip(n.get('subsections',[]),m.get('subsections',[]),strict=True),1)
                           if k['id'] not in UNNUMBERED_DETAIL)
        sub = '<ol>'+children+'</ol>' if children else ''
        lead = ' class="pd-lead"' if n.get('role')=='lead' else ''
        return (f'<li{lead}><a href="{href("pd-section-"+n["id"])}">'
                f'<span class="pd-position">{position}</span>'
                f'<span>{pair(n["title"],m["title"],block=True)}</span></a>{sub}</li>')
    return ''.join(toc(n,m,pos) for pos,n,m in detail_index(zh,en,paper_number))


def detail_navigation(source, english, static=False):
    """The sidebar, mobile contents and static reader reuse body anchors."""
    groups = []
    for i,(paper,translated) in enumerate(zip(source['papers'],english['papers'],strict=True)):
        zh, en = paper.get('detail'), translated.get('detail')
        if not zh:
            groups.append('')
            continue
        main = sum(n.get('role')!='lead' for n in zh['sections'])
        subs = sum(k['id'] not in UNNUMBERED_DETAIL
                   for n in zh['sections'] for k in n.get('subsections',[]))
        z = f'{main} 节、{subs} 小节'
        e = f'{main} sections, {subs} subsections'
        if static:
            z = paper['short']+'：'+z
            e = translated['short']+': '+e
        groups.append(f'<details class="pd-content-group" data-paper="s{i}"><summary>{pair(z,e,block=True)}</summary>'
                      f'<ol>{detail_links(zh,en,i+1,static)}</ol></details>')
    return groups


def static_contents(source, english):
    content = ''.join(detail_navigation(source,english,True))
    return (f'<nav class="pd-static-contents" aria-label="分节目录 / Detailed contents">'
            f'<h2>{pair("分节目录","Detailed contents")}</h2>{content}</nav>') if content else ''


def detail_html(zh, en, paper_number, static):
    if not zh:
        return ''
    def href(key):
        return ('#' if static else '#/'+ID+'/')+key
    index_id = f'pd-index-p{paper_number}'
    def entry(n, m, position, level=4):
        sid = 'pd-section-'+n['id']
        title = pair(n['title'],m['title'],block=True)
        state = ''
        if n.get('status'):
            state = (f'<span class="pd-status pd-status-{n["status"]}">'
                     f'{pair(*DETAIL_STATUS[n["status"]])}</span>')
        blocks = []
        for p,q in zip(n['body'],m['body'],strict=True):
            bid = 'pd-point-'+p['id']
            blocks.append(f'<p id="{bid}" data-block="{bid}">'
                          f'{pair(p["text"],q["text"],formatter=styled_text,block=True)}</p>')
        rows = ''.join(revision(z,e,static) for z,e in
                       zip(n.get('history',[]),m.get('history',[]),strict=True))
        children = ''.join(entry(k,l,position+'.'+str(j),level+1) for j,(k,l) in
                           enumerate(zip(n.get('subsections',[]),m.get('subsections',[]),strict=True),1))
        if n['id'] in UNNUMBERED_DETAIL:
            return (f'<aside class="pd-unit pd-level-{level} pd-auxiliary" id="{sid}">'
                    f'<p data-no-terms><strong><a href="{href(sid)}">{title}</a></strong></p>'
                    +''.join(blocks)+rows+children+'</aside>')
        back = (f'<a class="pd-back" href="{href(index_id)}">'
                f'{pair("返回本篇目录","Back to study outline")}</a>') if level==4 else ''
        return (f'<div class="pd-unit pd-level-{level}" id="{sid}">'
                f'<h{level} data-no-terms><a href="{href(sid)}"><span class="pd-position">{position}</span>'
                f'<span>{title}</span></a>{state}</h{level}>'
                +''.join(blocks)+rows+children+back+'</div>')
    sequence = list(detail_index(zh,en,paper_number))
    index = detail_links(zh,en,paper_number,static)
    entries = ''.join(entry(n,m,pos) for pos,n,m in sequence)
    bid = 'pd-intro-p'+str(paper_number)
    return (f'<div class="pd-detail" id="{index_id}"><h3 data-no-terms>'
            f'{pair(zh["title"],en["title"],block=True)}</h3>'
            f'<p id="{bid}" data-block="{bid}">{pair(zh["intro"],en["intro"],formatter=inline,block=True)}</p>'
            f'<nav class="pd-outline" data-no-terms aria-label="分节目录 / Study outline"><ol>{index}</ol></nav>'
            f'{entries}</div>')


def validate_framework(source, english):
    """The optional general outline consists of parallel, public text only."""
    if 'framework' not in source and 'framework' not in english:
        return
    fields = {'titles','scope','targets','definition','revision','labels',
              'connections','bridge','criteria','history'}
    zh,en = source.get('framework'),english.get('framework')
    for block in (zh,en):
        if not isinstance(block,dict) or set(block) != fields:
            raise ValueError('Invalid overview fields')
        for key,n in (('titles',5),('targets',3),('labels',3),('connections',3)):
            if not isinstance(block[key],list) or len(block[key]) != n:
                raise ValueError('Missing framework dimension '+key)
        for key in ('scope','criteria','history','bridge'):
            if not isinstance(block[key],list) or not block[key]:
                raise ValueError('Empty framework part '+key)
        for row in block['connections']:
            if not isinstance(row,list) or len(row)!=3:
                raise ValueError('Missing framework comparison')
    def aligned(a,b):
        if isinstance(a,list):
            if not isinstance(b,list):
                raise ValueError('Missing overview translation')
            for x,y in zip(a,b,strict=True):
                aligned(x,y)
        else:
            for value in (a,b):
                if not isinstance(value,str) or not value.strip() or re.search(
                        r'://|/workspace/|[A-Za-z]:[\\/]|Sentinel_|<[^>]*>|(?:^|\s)www\.|\S+@\S+\.\S+|github_pat_|gh[pousr]_|sk-[a-z0-9]{12,}',
                        REF.sub('',value),re.I):
                    raise ValueError('Invalid overview content')
            if [r[1] for r in REF.findall(a)] != [r[1] for r in REF.findall(b)]:
                raise ValueError('Different overview DOI')
    for field in fields:
        aligned(zh[field],en[field])
    if en['targets'] != english['objectives']:
        raise ValueError('The project objectives differ from the agreed English text')


def framework_html(z,e,static,bridge):
    def fields(key):
        return enumerate(zip(z[key],e[key],strict=True),1)
    def heading(i):
        return f'<h2 id="pd-framework-{i+1}" data-no-terms>'+pair(z['titles'][i],e['titles'][i],block=True)+'</h2>'
    def lines(key):
        return ''.join(paragraph(x,y,'framework-'+key,j-1) for j,(x,y) in fields(key))
    def aim(i,a,b):
        return f'<div><dt>O{i}</dt><dd>'+pair(a,b,block=True)+'</dd></div>'
    out=['<div class="pd-framework">',heading(0),lines('scope'),'<div class="pd-aims">',heading(1),
         '<dl>',''.join(aim(i,a,b) for i,(a,b) in fields('targets')),'</dl>',
         paragraph(z['definition'],e['definition'],'framework-definition',0),
         paragraph(*bridge,'framework-purpose',0),'</div>']
    out.append(revision(dict(id='general-objectives',topic='三项目标的版本',text=z['revision']),
                        dict(topic='Version of the three objectives',text=e['revision']),static))
    out.append(heading(2))
    for number,(zp,ep) in fields('connections'):
        dest = ('#' if static else '#/'+ID+'/')+'s'+str(number-1)
        name = pair('第'+'一二三'[number-1]+'篇','Paper '+str(number))
        out.append(f'<div class="pd-links"><h3><a href="{dest}">{name} ↘</a></h3><dl>')
        for j,(a,b) in fields('labels'):
            bid=f'pd-connection-{number}-{j}'
            out.append(f'<div><dt>{pair(a,b,block=True)}</dt><dd id="{bid}" data-block="{bid}">'
                       +pair(zp[j-1],ep[j-1],formatter=inline,block=True)+'</dd></div>')
        out.append('</dl></div>')
    out.extend([lines('bridge'),heading(3),'<ol>'])
    out += ['<li>'+paragraph(a,b,'criteria',i-1)+'</li>' for i,(a,b) in fields('criteria')]
    out.extend(['</ol>',heading(4),lines('history'),'</div>'])
    return ''.join(out)


def overview(source, english, static):
    def anchor(key):
        return ('#' if static else '#/'+ID+'/')+key
    links = ''.join(
        f'<a href="{anchor("s"+str(i))}"><span>0{i+1}</span><b>{pair(p["short"],q["short"])}</b>'
        f'<small>{pair(p["step"],q["step"])}</small></a>'
        for i,(p,q) in enumerate(zip(source['papers'],english['papers'],strict=True)))
    if 'framework' in source:
        return (f'<nav class="pd-steps" aria-label="三篇论文 / Three studies">{links}</nav>'
                + framework_html(source['framework'],english['framework'],static,
                                 (source['bridge'], english['bridge'])))
    goals = ''.join(f'<div><dt>O{i+1}</dt><dd>{pair(zh,en,block=True)}</dd></div>'
                    for i,(zh,en) in enumerate(zip(source['objectives'],english['objectives'],strict=True)))
    return (f'<nav class="pd-steps" aria-label="三篇论文 / Three studies">{links}</nav>'
            f'<div class="pd-aims"><h2>{pair("课题目标","Project objectives")}</h2>'
            f'<dl>{goals}</dl><p>{pair(source["bridge"],english["bridge"],block=True)}</p></div>')


def revision(item, english, static):
    key = 'rev-'+item['id']
    href = ('#' if static else '#/'+ID+'/')+key
    title = pair(item['topic'],english['topic'])
    text = pair(item['text'],english['text'],formatter=inline,block=True)
    when = f' <small>{E(item["date"])}</small>' if item.get('date') else ''
    return (f'<details class="pd-revision" id="{key}"><summary data-no-terms>'
            f'<b class="pd-record-label">{pair("修订记录","Revision")}</b> '
            f'{title}{when}</summary>'
            f'<div><p id="{key}-text" data-block="{key}-text">{text}</p>'
            f'<a href="{href}">{pair("本条链接","Link to this revision")}</a></div></details>')


def styled_text(text):
    for marker in ('：', ': '):
        if marker in text:
            label, rest = text.split(marker,1)
            if len(label) < (25 if marker == '：' else 30) and '。' not in label and '.' not in label:
                return '<strong>'+E(label+marker)+'</strong>'+inline(rest)
            break
    return inline(text)


def paragraph(text, english, key, index):
    anchor = 'pd-'+key+'-'+str(index+1)
    return f'<p id="{anchor}" data-block="{anchor}">{pair(text,english,formatter=styled_text,block=True)}</p>'


def article(source, english, static=False):
    parts = []
    for i,(paper,translated) in enumerate(zip(source['papers'],english['papers'],strict=True)):
        content = []
        for field,label in FIELDS:
            key = f'p{i+1}-{field}'
            block = ''.join(paragraph(zh,en,key,n)
                            for n,(zh,en) in enumerate(zip(paper[field],translated[field],strict=True)))
            records = ''.join(revision(row,en,static) for row,en in zip(paper['history'],translated['history'],strict=True)
                              if row['field'] == field)
            content.append(f'<div class="pd-field pd-{field}" id="{key}"><h3 data-no-terms>{pair(label,EN_FIELDS[field])}</h3>{block}{records}</div>')
        if 'detail' in paper:
            key = ('#' if static else '#/'+ID+'/') + f'pd-index-p{i+1}'
            count = sum(n.get('role')!='lead' for n in paper['detail']['sections'])
            content.insert(0,f'<a class="pd-jump" href="{key}">'
                           + pair(f'分节正文（{count} 节）',f'Full study outline ({count} sections)') + ' ↓</a>')
            content.append(detail_html(paper['detail'],translated['detail'],i+1,static))
        parts.append(''.join(content))
    for i,(extra,translation) in enumerate(zip(source['extra'],english['extra'],strict=True)):
        parts.append(''.join(paragraph(zh,en,'extra-'+str(i),n)
                             for n,(zh,en) in enumerate(zip(extra['paragraphs'],translation['paragraphs'],strict=True))))
    return parts


def compile_module(root, changes):
    raw = (root/'resources/phd-design.json').read_bytes()
    translation = (root/'resources/phd-design.en.json').read_bytes()
    source = json.loads(raw.decode('utf-8'))
    english = json.loads(translation.decode('utf-8'))
    digest = hashlib.sha256(raw).hexdigest()
    validate(source)
    validate_translation(source,english)
    validate_details(source, english)
    validate_framework(source, english)
    if not changes or any(row['module'] != ID for row in changes):
        raise ValueError('Missing or invalid design log')
    sections = []
    for i,paper in enumerate(source['papers']):
        prose = [text for field,_ in FIELDS for text in paper[field]]
        prose += [f'{r["date"]} {r["topic"]}：{r["text"]}' for r in paper['history']]
        prose += detail_text(paper.get('detail'))
        sections.append([paper['title'],'论文'+'一二三'[i],'\n\n'.join(prose)])
    for extra in source['extra']:
        sections.append([extra['title'],'研究设计','\n\n'.join(extra['paragraphs'])])
    details = [p['detail'] for p in source['papers'] if 'detail' in p]
    units = [n for d in details for n in detail_nodes(d)]
    count = (sum(len(paper['history']) for paper in source['papers'])
             + sum(len(n.get('history', [])) for n in units))
    if 'framework' in source:
        count += 1
    section_count = sum(len(d['sections']) for d in details)
    leads = sum(n.get('role')=='lead' for n in units)
    auxiliary = sum(n['id'] in UNNUMBERED_DETAIL for n in units)
    outline = dict(sections=section_count, numberedSections=section_count-leads,
                   leads=leads, subsections=len(units)-section_count-auxiliary,
                   auxiliary=auxiliary, paragraphs=sum(len(n['body']) for n in units))
    citation = f'工作题 · 设计版 v{source["version"]} · {source["updated"]} · 依据课题提案、研究设计讨论和阶段汇报整理'
    guide = dict(id=ID, title=source['title'],type='guide',stage='博士论文设计',summary=source['summary'],
                 sections=sections,citation=citation,minutes=13,related=source['related']+[changes[-1]['id']],
                 tags=['研究设计','农林复合','F-AMS','适应性管理'],quiz=[],objectives=source['objectives'])
    if details:
        guide['searchEnglish'] = [line for p in english['papers'] for line in detail_text(p.get('detail'))]
    if 'framework' in source:
        guide['frameworkIndex'] = [source['framework'],english['framework']]
    titles = [p['title'] for p in english['papers']] + [x['title'] for x in english['extra']]
    kinds = ['Study 1','Study 2','Study 3','Research design','Research design']
    english_citation = f'Working titles · Design v{source["version"]} · {source["updated"]} · Project proposal, research design discussions and progress presentation'
    labels = {
        'title': pair(guide['title'],english['title'],block=True),
        'summary': pair(guide['summary'],english['summary'],block=True),
        'eyebrow': pair('博士论文设计','Doctoral research design'),
        'citation': pair(citation,english_citation,block=True),
        'titles': [pair(section[0],en) for section,en in zip(sections,titles,strict=True)],
        'kinds': [pair(section[1],en) for section,en in zip(sections,kinds,strict=True)],
    }
    design = dict(id=ID,version=source['version'],updated=source['updated'],contentSHA256=digest,
                  englishSHA256=hashlib.sha256(translation).hexdigest(),languages=('zh','en','both'),
                  records=count,outline=outline,overview=overview(source,english,False), labels=labels,
                  navigation=detail_navigation(source,english),
                  parts=article(source,english),short=[p['short'] for p in source['papers']])
    return (source,english), [guide,*changes], design


def static_design(guide, sources, design):
    source, english = sources
    labels = design['labels']
    blocks = ''.join(
        f'<section id="s{i}"><span class="kind">{labels["kinds"][i]}</span><h2>{labels["titles"][i]}</h2>'
        f'<div class="prose">{content}</div></section>'
        for i,content in enumerate(article(source,english,True)))
    links = ''.join(f'<a href="{key}.html">{pair(zh,en)}</a>' for key,zh,en in (
        ('topic6-requirements','原课题目标与边界','Original project objectives and scope'),
        ('farmdesign-2012','FarmDESIGN','FarmDESIGN'),('farmsteps-2026','FarmSTEPS','FarmSTEPS'),
        (guide['related'][-1],'更新记录','Release notes')))
    link = pair('交互版与笔记','Interactive reader and notes')
    return ('<article class="reader pd-module" data-pd-static><header class="articlehead">'
            f'<span class="eyebrow">{labels["eyebrow"]}</span><h1>{labels["title"]}</h1>'
            f'<p class="citation">{labels["citation"]}</p><p class="summary">{labels["summary"]}</p>'
            f'<a href="../index.html#/{ID}">{link}</a></header>'
            f'{static_contents(source,english)}{overview(source,english,True)}{blocks}'
            f'<div class="source-links">{links}</div></article>')


def add_assets(root,out):
    for name in ('phd-design.js','phd-design.css'):
        (out/name).write_bytes((root/'src'/name).read_bytes())
    index = (out/'index.html').read_text(encoding='utf-8')
    for marker,addition in (
        ('</head>', '<link rel="stylesheet" href="phd-design.css">'),
        ('<script src="resources.js">','<script src="phd-design.js"></script>'),
        ('<details class="research-nav-tools">','<nav class="pd-nav" aria-label="博士研究"><a href="#/phd-design">博士论文设计</a></nav>'),
        ('</noscript>',' <a href="read/phd-design.html">博士论文设计</a>')):
        if index.count(marker) != 1:
            raise ValueError('Paper module mount point changed: '+marker)
        index = index.replace(marker,addition+marker)
    (out/'index.html').write_text(index,encoding='utf-8')
