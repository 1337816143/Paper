#!/usr/bin/env python3
"""Build a fully local static learning site. No network dependencies."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import argparse,hashlib,html,json,re,shutil,struct,subprocess,zipfile,zlib
from phd_design import compile_module, static_design, add_assets
from research_leads import load_research_leads,static_lead_html
from method_transfer import load_method_transfers,static_transfer_html,static_source_notice
ROOT=Path(__file__).resolve().parents[1]

def png_icon(size):
    rows=[]
    for y in range(size):
        row=bytearray([0])
        for x in range(size):
            stem=size*.28<x<size*.4 and size*.23<y<size*.78
            top=size*.35<x<size*.69 and (size*.23<y<size*.33 or size*.46<y<size*.56)
            side=size*.59<x<size*.69 and size*.3<y<size*.49
            row.extend((245,249,241,255) if stem or top or side else (23,92,80,255))
        rows.append(bytes(row))
    def chunk(t,b):return struct.pack('!I',len(b))+t+b+struct.pack('!I',zlib.crc32(t+b)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',size,size,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(rows),9))+chunk(b'IEND',b'')

def source_date(commit):
    try:
        date=subprocess.check_output(['git','show','-s','--format=%cI',commit],cwd=ROOT,stderr=subprocess.DEVNULL,text=True).strip()
        return datetime.fromisoformat(date).astimezone(timezone(timedelta(hours=8))).date().isoformat()
    except (ValueError,OSError,subprocess.CalledProcessError):return datetime.now(timezone(timedelta(hours=8))).date().isoformat()

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='dist/site');p.add_argument('--source-commit',default='local');p.add_argument('--date');a=p.parse_args()
    date=a.date or source_date(a.source_commit);out=Path(a.out).resolve()
    if out==ROOT or out in ROOT.parents or (ROOT in out.parents and out.name in {'src','content','examples','scripts'}):raise ValueError('Unsafe output directory')
    if out.exists():shutil.rmtree(out)
    for d in ('read','downloads','examples'):(out/d).mkdir(parents=True,exist_ok=True)
    documents=[]
    for name in ('papers','dong-2026','methods','navigation','session-log','reading-proof-workflow','xu-thesis-chapter4','research-planning-v53','sampling-v53','indicator-audit-v53','method-ledgers-v54','paper-ledgers-v54','dong-2026-ledger','research-library-v55','thesis-evidence-v552','exemplar-transfer-v553','explanation-roadmap-v553','liang-2023-context-v554','interactive-research-v554','rda-walkthrough-v555','q-walkthrough-v556','wholefarm-balance-v557'):
        file=ROOT/'content'/f'{name}.json'
        if file.exists():documents+=json.loads(file.read_text(encoding='utf-8'))
    # Published reading corpus and research modules have independent releases.
    # Keep original documents and their annotation order intact.
    module_logs=[d for d in documents if d.get('module')]
    documents=[d for d in documents if not d.get('module')]
    phd,modules,design=compile_module(ROOT,module_logs)
    corpus=documents+modules
    byid={d['id']:d for d in corpus}
    if len(byid)!=len(corpus):raise ValueError('Duplicate content ID')
    d=byid['liang-2022'];d['sections'][2][3]='§2.5.1–2.5.2；§3.1–3.2';d['sections'][3][3]='§2.5.2，公式9–12；零范围处理为实现补充'
    aliases={'home','library','methods','notes','offline','search','lab','discover','my-library','workbook','glossary','coverage','my-work'}|set(byid)
    for d in corpus:
        if not re.fullmatch('[a-z0-9-]+',d['id']) or not d.get('sections'):raise ValueError('Invalid document')
        if d.get('sourceId') and (d['sourceId'] not in byid or byid[d['sourceId']]['type'] not in ('paper','thesis')):raise ValueError('Invalid canonical paper source')
        refs=re.findall(r'\[\[([a-z0-9-]+)\|',json.dumps(d,ensure_ascii=False))+(d.get('related') or [])+(d.get('sources') or [])
        if set(refs)-aliases:raise ValueError('Broken links: '+str(set(refs)-aliases))
    research_leads=load_research_leads(ROOT,byid)
    method_transfers=load_method_transfers(ROOT,byid)
    extended_transfers=load_method_transfers(ROOT,byid,'method-transfer-expanded.json')
    if set(extended_transfers)&set(method_transfers):raise ValueError('Expanded transfers cannot overwrite existing methods')
    method_transfers.update(extended_transfers)
    ditzler_transfers=load_method_transfers(ROOT,byid,'method-transfer-ditzler.json')
    if set(ditzler_transfers)&set(method_transfers):raise ValueError('Ditzler transfer cannot overwrite existing methods')
    method_transfers.update(ditzler_transfers)
    files={f.name:f.read_bytes().decode('utf-8') for f in sorted((ROOT/'examples').iterdir()) if f.is_file() and f.suffix in {'.py','.R','.csv','.md','.json'}}
    for name,text in files.items():(out/'examples'/name).write_bytes(text.encode('utf-8'))
    inputs=sorted([*(ROOT/'content').glob('*.json'),*(ROOT/'src').glob('*'),*(ROOT/'examples').glob('*'),Path(__file__)])
    inputs.extend([ROOT/'scripts/research_leads.py',ROOT/'scripts/phd_design.py',ROOT/'resources/phd-design.json',ROOT/'resources/phd-design.en.json'])
    inputs += [ROOT/'scripts/method_transfer.py',ROOT/'resources/method-transfer.json',ROOT/'resources/method-transfer-expanded.json',ROOT/'resources/method-transfer-ditzler.json']
    inputs += sorted((ROOT/'resources/research-leads').rglob('*')) if (ROOT/'resources/research-leads').exists() else []
    digest=hashlib.sha256(b''.join(f.read_bytes() for f in inputs if f.is_file())).hexdigest()[:12]
    data={'version':digest,'sourceCommit':a.source_commit,'updated':date,'documents':documents,'files':files}
    data.update(researchModules=modules,phdDesign=design)
    if research_leads:data['researchLeads']=research_leads
    if method_transfers:data['methodTransfers']=method_transfers
    datajs='window.PAPER_DATA='+json.dumps(data,ensure_ascii=False).replace('<','\\u003c')+';\n'
    for name in ('index.html','style.css','app.js'):shutil.copyfile(ROOT/'src'/name,out/name)
    add_assets(ROOT,out)
    css=(out/'style.css').read_text(encoding='utf-8')+'\n@media(max-width:800px){.reader .prose{font-size:var(--body-size)!important}}\n'
    (out/'style.css').write_text(css,encoding='utf-8');(out/'data.js').write_text(datajs,encoding='utf-8')
    (out/'icon.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 192 192"><rect width="192" height="192" rx="36" fill="#175c50"/><path d="M55 145V46H115V99H66M66 58H104V87H66" fill="none" stroke="#f5f9f1" stroke-width="13"/></svg>')
    for n in (192,512):(out/f'icon-{n}.png').write_bytes(png_icon(n))
    manifest={'name':'Paper Lab · 农业系统论文带读','short_name':'Paper Lab','id':'./','start_url':'./#/home','scope':'./','display':'standalone','background_color':'#f4f5f0','theme_color':'#175c50','lang':'zh-CN','icons':[{'src':f'icon-{n}.png','sizes':f'{n}x{n}','type':'image/png','purpose':'any maskable'} for n in (192,512)]}
    (out/'manifest.webmanifest').write_text(json.dumps(manifest,ensure_ascii=False),encoding='utf-8');(out/'.nojekyll').touch()
    presentation=json.loads((ROOT/'resources/research-presentation.json').read_text())
    def explain(s):
        for a,b in sorted(presentation.items(),key=lambda item:-len(item[0])):s=str(s).replace(a,b)
        return s
    def rich(s):
        text=html.escape(explain(str(s)));text=re.sub(r'\[\[([a-z0-9-]+)\|([^\]]+)\]\]',lambda m:f'<a href="../index.html#/{m[1]}">{m[2]}</a>',text)
        return '<p>'+text.replace('\n\n','</p><p>').replace('\n','<br>')+'</p>'
    def shell(title,body):return '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+html.escape(title)+' · Paper Lab</title><link rel="stylesheet" href="../style.css"></head><body><main style="max-width:850px;margin:auto;padding:28px"><p><a href="../index.html">Paper Lab</a> / <a href="index.html">静态目录</a></p>'+body+'</main></body></html>'
    index=[]
    for d in corpus:
        title=html.escape(d['title']);body='<header class="articlehead"><span class="eyebrow">'+html.escape(d.get('stage',''))+'</span><h1>'+title+'</h1><p>'+html.escape(d.get('en',''))+'</p><p>'+html.escape(d.get('citation',''))+'</p>'+rich(d.get('summary',''))+'</header>'
        if d.get('evidence'):body+='<div class="notice">核读范围：'+html.escape(d['evidence'])+'</div>'
        if d.get('url'):body+='<p><a target="_blank" rel="noopener noreferrer" href="'+html.escape(d['url'],quote=True)+'">原始文献来源 ↗</a></p>'
        body+='<p><a href="../index.html#/'+d['id']+'">交互阅读、保存位置与笔记 →</a></p>'
        if d['id'] in {'q-method','cheng-2025','ledger-cheng-2025'}:body+='<p class="notice q-coverage-update">更新说明（5.5.6）：本页原有小示例的排序、相关演示继续保留。2026-10-05已核对官方补充材料pp.3–5与TableS3：类别缩放已确认，旧“未取得／反推候选”的来源状态由新增校正节取代；作者原始数据与确切软件设置仍未补齐。合成例的输入与数值保持不变。<a href="../index.html#/cheng-2025-q-walkthrough/q-walkthrough">进入新增带读 →</a></p>'
        if d['id'] in {'farmdesign-2012','qu-2025','whole-farm','nutrients','ledger-farmdesign-2012','ledger-qu-2025','farmdesign-2012-balance-walkthrough','qu-2025-chain-walkthrough'}:body+='<p class="notice annual-balance-link">新增5.5.7带读：主文与参数附录、同一合成农场的年度饲料/N账和可运行代码。<a href="../index.html#/farmdesign-2012-balance-walkthrough/annual-balance">进入交互与完整推导 →</a></p>'
        def q_source_correction(i):
            if d['id']!='cheng-2025-q-walkthrough' or i not in (16,19):return ''
            return '<p class="notice q-si-legacy-update" data-no-terms>历史来源状态：本节保留旧文字以保护已有笔记。2026-10-05已取得官方SI，类别缩放公式已确认；下文“未取得／反推候选／细式未补齐”不再表示当前状态。<a href="#s20">查看原文证据校正</a> · <a href="#s22">查看类别完整代入</a></p>'
        def dong_source_correction(i):
            if (d['id']=='dong-2026' and i==4) or (d['id']=='dong-2026-ledger' and i==3):
                return '<p class="notice dong-source-update">历史输入口径校正：下文旧段落把268 Gg与四个阈值并列，不能据此把268逐项相除。当前应当用人为输入268配262；作物总输入314分别配218、187、174。旧段落仅保留来源纠正历史与笔记，不再表示当前口径。<a href="../index.html#/dong-si-boundary-walkthrough/s1">查看原表配对和完整复算</a></p>'
            if not ((d['id']=='dong-2026' and i in (5,6,8)) or (d['id']=='dong-2026-ledger' and i in (3,5)) or (d['id']=='explanation-roadmap' and i==25)):return ''
            return '<p class="notice dong-source-update">历史来源状态：官方SI现已取得；下文旧“补充缺失”等字样仅保留当时记录，不再表示当前状态。原始数据、完整NUFER与P拟合仍缺。<a href="../index.html#/dong-si-boundary-walkthrough">新带读与完整推导</a></p>'
        body+=static_lead_html(research_leads.get(d['id'],{}),d['id'])
        body+=static_transfer_html(method_transfers.get(d['id'],{}),d['id'])
        if d['id'] in method_transfers:body+=static_source_notice(ROOT,d['id'])
        for i,s in enumerate(d['sections']):body+=f'<section class="reader" id="s{i}"><span class="kind">{html.escape(explain(s[1]))}</span><h2>{i+1}. {html.escape(explain(s[0]))}</h2>{q_source_correction(i)}{dong_source_correction(i)}<div class="prose">{rich(s[2])}</div>'+('<p class="source-note">'+html.escape(s[3])+'</p>' if len(s)>3 else '')+'</section>'
        if d.get('quiz'):body+='<section id="self-test"><h2>关键问题与解说</h2><p>直接查看解释；本页没有答题或评分。</p>'
        for q,ans in d.get('quiz',[]):body+='<details open><summary>'+html.escape(q)+'</summary>'+rich(ans)+'</details>'
        if d.get('quiz'):body+='</section>'
        if d.get('sources'):body+='<h2>来源与应用</h2>'+''.join('<p><a href="'+i+'.html">'+html.escape(byid[i]['title'])+'</a></p>' for i in d['sources'])
        if d['id']==design['id']:
            body=static_design(d,phd,design)
        page=shell(d['title'],body)
        if d['id']==design['id']:page=page.replace('</head>','<link rel="stylesheet" href="../phd-design.css"><script defer src="../phd-design.js"></script></head>')
        (out/'read'/f'{d["id"]}.html').write_text(page,encoding='utf-8');index.append(f'<p><a href="{d["id"]}.html">{title}</a></p>')
    (out/'read/index.html').write_text(shell('静态目录','<h1>论文与方法全文目录</h1>'+''.join(index)),encoding='utf-8')
    app=(out/'app.js').read_text(encoding='utf-8');base=(out/'index.html').read_text(encoding='utf-8')
    single=base.replace('<link rel="stylesheet" href="style.css">','<style>'+css+'body.single a[href^="read/"],body.single a[download]{display:none}</style>')
    single=re.sub(r'<link rel="(?:icon|manifest)"[^>]+>','',single).replace('<body>','<body class="single">')
    single=single.replace('<script src="data.js"></script>','<script>'+datajs+'</script>').replace('<script src="app.js"></script>','<script>'+app.replace('</script','<\\/script')+'</script>')
    # The standalone file is nested under downloads when served; never emit
    # broken sibling links, including literal templates inspected by link QA.
    single=single.replace('href="downloads/','href="./').replace('href="read/index.html"','href="../read/index.html"')
    single=single.replace('<link rel="stylesheet" href="phd-design.css">','<style>'+(out/'phd-design.css').read_text(encoding='utf-8')+'</style>')
    single=single.replace('<script src="phd-design.js"></script>','<script>'+(out/'phd-design.js').read_text(encoding='utf-8').replace('</script','<\\/script')+'</script>')
    single=single.replace('href="read/phd-design.html"','href="../read/phd-design.html"')
    (out/'downloads/Paper-Lab-offline.html').write_text(single,encoding='utf-8')
    (out/'data.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    release={'version':digest,'sourceCommit':a.source_commit,'updated':date,'documents':len(documents),'paperEntries':sum(d['type'] in ('paper','thesis') for d in documents),'methodEntries':sum(d['type']=='method' for d in documents),'externalPDFsCached':False}
    release['researchModules']={'guides':len(modules),'phdDesign':{k:design[k] for k in ('id','version','updated','records','contentSHA256','englishSHA256','languages','outline')}}
    (out/'release.json').write_text(json.dumps(release,ensure_ascii=False,indent=2),encoding='utf-8')
    asset_paths=sorted('./'+str(f.relative_to(out)).replace('\\','/') for f in out.rglob('*') if f.is_file() and f.name not in {'.nojekyll','data.json'})
    (out/'sw.js').write_text("""'use strict';
const VERSION=__VERSION__, ASSETS=__ASSETS__;
const PREFIX='paper-lab:'+new URL(self.registration.scope).pathname+':', CACHE=PREFIX+VERSION;
const URLS=ASSETS.map(p=>new URL(p,self.registration.scope).href);
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(URLS.map(u=>new Request(u,{cache:'reload'}))))));
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const k of await caches.keys())if(k.startsWith(PREFIX)&&k!==CACHE)await caches.delete(k);await self.clients.claim();})()));
self.addEventListener('message',e=>{if(e.data?.type==='SKIP_WAITING')self.skipWaiting();if(e.data?.type==='STATUS')e.waitUntil((async()=>{const c=await caches.open(CACHE);let n=0;for(const u of URLS)if(await c.match(u))n++;e.ports[0]?.postMessage({complete:n===URLS.length,count:n,expected:URLS.length,version:VERSION});})());});
self.addEventListener('fetch',e=>{const u=new URL(e.request.url),scope=new URL(self.registration.scope);if(e.request.method!=='GET'||u.origin!==scope.origin||!u.pathname.startsWith(scope.pathname))return;e.respondWith((async()=>{const c=await caches.open(CACHE);const normalized=u.pathname===scope.pathname?new URL('index.html',scope).href:e.request;const hit=await c.match(normalized);if(hit)return hit;try{return await fetch(e.request);}catch{return new Response('该资源未在离线包中。请返回已缓存的论文正文。',{status:503,headers:{'Content-Type':'text/plain;charset=utf-8'}});}})());});
""".replace('__VERSION__',json.dumps(digest)).replace('__ASSETS__',json.dumps(asset_paths)),encoding='utf-8')
    with zipfile.ZipFile(out/'downloads/Paper-Lab-offline.zip','w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in sorted(out.rglob('*')):
            if f.is_file() and f.suffix!='.zip':
                info=zipfile.ZipInfo(str(f.relative_to(out)).replace('\\','/'),date_time=(2026,9,28,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,f.read_bytes())
    print(json.dumps(release,ensure_ascii=False));print('Built',out)
if __name__=='__main__':main()
