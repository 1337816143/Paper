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


def overview(source, static):
    def anchor(key):
        return ('#' if static else '#/'+ID+'/')+key
    links = ''.join(
        f'<a href="{anchor("s"+str(i))}"><span>0{i+1}</span><b>{E(p["short"])}</b>'
        f'<small>{E(p["step"])}</small></a>' for i,p in enumerate(source['papers']))
    goals = ''.join(f'<div><dt>O{i+1}</dt><dd>{E(text)}</dd></div>'
                    for i,text in enumerate(source['objectives']))
    return (f'<nav class="pd-steps" aria-label="三篇论文">{links}</nav>'
            '<div class="pd-aims"><h2>课题目标</h2>'
            f'<dl>{goals}</dl><p>{E(source["bridge"])}</p></div>')


def revision(item, static):
    key = 'rev-'+item['id']
    href = ('#' if static else '#/'+ID+'/')+key
    title = E(item['topic'])
    return (f'<details class="pd-revision" id="{key}"><summary data-no-terms>'
            f'<span>修订记录</span> {title} <small>{E(item["date"])}</small></summary>'
            f'<div><p id="{key}-text" data-block="{key}-text">{E(item["text"])}</p>'
            f'<a href="{href}" aria-label="链接到修订记录：{title}">本条链接</a></div></details>')


def paragraph(text, key, index):
    head = ''
    if '：' in text:
        label, rest = text.split('：',1)
        if len(label) < 25 and '。' not in label:
            head, text = '<strong>'+E(label)+'：</strong>', rest
    anchor = 'pd-'+key+'-'+str(index+1)
    return f'<p id="{anchor}" data-block="{anchor}">{head}{inline(text)}</p>'


def article(source, static=False):
    parts = []
    for i,paper in enumerate(source['papers']):
        content = []
        for field,label in FIELDS:
            key = f'p{i+1}-{field}'
            block = ''.join(paragraph(text,key,n) for n,text in enumerate(paper[field]))
            records = ''.join(revision(row,static) for row in paper['history'] if row['field'] == field)
            content.append(f'<div class="pd-field pd-{field}" id="{key}"><h3 data-no-terms>{label}</h3>{block}{records}</div>')
        parts.append(''.join(content))
    for i,extra in enumerate(source['extra']):
        parts.append(''.join(paragraph(text,'extra-'+str(i),n)
                             for n,text in enumerate(extra['paragraphs'])))
    return parts


def compile_module(root, changes):
    raw = (root/'resources/phd-design.json').read_bytes()
    source = json.loads(raw.decode('utf-8'))
    digest = hashlib.sha256(raw).hexdigest()
    validate(source)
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
    design = dict(id=ID,version=source['version'],updated=source['updated'],contentSHA256=digest,
                  records=count,overview=overview(source,False),
                  parts=article(source),short=[p['short'] for p in source['papers']])
    return source, [guide,*changes], design


def static_design(guide, source):
    blocks = ''.join(
        f'<section id="s{i}"><span class="kind">{E(kind)}</span><h2>{E(title)}</h2>'
        f'<div class="prose">{content}</div></section>'
        for i,((title,kind,_),content) in enumerate(zip(guide['sections'],article(source,True),strict=True)))
    links = ''.join(f'<a href="{key}.html">{E(label)}</a>' for key,label in (
        ('topic6-requirements','原课题目标与边界'),('farmdesign-2012','FarmDESIGN'),('farmsteps-2026','FarmSTEPS'),
        (guide['related'][-1],'更新记录')))
    return ('<article class="reader pd-module"><header class="articlehead"><span class="eyebrow">博士论文设计</span>'
            f'<h1>{E(guide["title"])}</h1><p class="citation">{E(guide["citation"])}</p>'
            f'<p class="summary">{E(guide["summary"])}</p><a href="../index.html#/{ID}">交互版与笔记</a></header>'
            f'{overview(source,True)}{blocks}<div class="source-links">{links}</div></article>')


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
