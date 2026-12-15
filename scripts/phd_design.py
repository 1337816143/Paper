"""Research-design module. Compile one reviewed source for all three readers."""
import hashlib
import html
import json
import re
from datetime import date

ID = 'phd-design'
E = html.escape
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


def overview(source, english, static):
    def anchor(key):
        return ('#' if static else '#/'+ID+'/')+key
    links = ''.join(
        f'<a href="{anchor("s"+str(i))}"><span>0{i+1}</span><b>{pair(p["short"],q["short"])}</b>'
        f'<small>{pair(p["step"],q["step"])}</small></a>'
        for i,(p,q) in enumerate(zip(source['papers'],english['papers'],strict=True)))
    goals = ''.join(f'<div><dt>O{i+1}</dt><dd>{pair(zh,en,block=True)}</dd></div>'
                    for i,(zh,en) in enumerate(zip(source['objectives'],english['objectives'],strict=True)))
    return (f'<nav class="pd-steps" aria-label="三篇论文 / Three studies">{links}</nav>'
            f'<div class="pd-aims"><h2>{pair("课题目标","Project objectives")}</h2>'
            f'<dl>{goals}</dl><p>{pair(source["bridge"],english["bridge"],block=True)}</p></div>')


def revision(item, english, static):
    key = 'rev-'+item['id']
    href = ('#' if static else '#/'+ID+'/')+key
    title = pair(item['topic'],english['topic'])
    text = pair(item['text'],english['text'],block=True)
    return (f'<details class="pd-revision" id="{key}"><summary data-no-terms>'
            f'<b class="pd-record-label">{pair("修订记录","Revision")}</b> '
            f'{title} <small>{E(item["date"])}</small></summary>'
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
    if not changes or any(row['module'] != ID for row in changes):
        raise ValueError('Missing or invalid design log')
    sections = []
    for i,paper in enumerate(source['papers']):
        prose = [text for field,_ in FIELDS for text in paper[field]]
        prose += [f'{r["date"]} {r["topic"]}：{r["text"]}' for r in paper['history']]
        sections.append([paper['title'],'论文'+'一二三'[i],'\n\n'.join(prose)])
    for extra in source['extra']:
        sections.append([extra['title'],'研究设计','\n\n'.join(extra['paragraphs'])])
    count = sum(len(paper['history']) for paper in source['papers'])
    citation = f'工作题 · 设计版 v{source["version"]} · {source["updated"]} · 依据课题提案、研究设计讨论和阶段汇报整理'
    guide = dict(id=ID, title=source['title'],type='guide',stage='博士论文设计',summary=source['summary'],
                 sections=sections,citation=citation,minutes=13,related=source['related']+[changes[-1]['id']],
                 tags=['研究设计','农林复合','F-AMS','适应性管理'],quiz=[],objectives=source['objectives'])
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
                  records=count,overview=overview(source,english,False), labels=labels,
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
            f'{overview(source,english,True)}{blocks}<div class="source-links">{links}</div></article>')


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
