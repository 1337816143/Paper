"""Check the current doctoral guide without changing the teaching corpus."""
import hashlib
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'dist/site'
ROUTE = '#/phd-design'


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def ready(page):
    page.locator('.pd-module #s4').wait_for(state='attached')
    page.evaluate('''() => new Promise(done =>
        requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(() => done(true)))))''')


def layout(page):
    assert page.evaluate('''() => document.documentElement.scrollWidth <= innerWidth+1''')
    module = json.loads((OUT/'release.json').read_text())['researchModules']['phdDesign']
    assert page.locator('.pd-module .pd-revision').count() == module['records']
    assert page.locator('.pd-module .pd-level-4').count() == module['outline']['sections']
    assert page.locator('.pd-module .pd-level-5:not(.pd-auxiliary)').count() == module['outline']['subsections']
    auxiliary = page.locator('.pd-module .pd-auxiliary')
    assert auxiliary.count() == module['outline']['auxiliary'] == 1
    assert auxiliary.get_attribute('id') == 'pd-section-p1-review'
    assert auxiliary.locator('.pd-position,h4,h5').count() == 0
    assert auxiliary.locator('[data-block]').evaluate_all(
        'rows => rows.map(p=>[p.id,p.dataset.block])') == [
            ['pd-point-p1-review-b1','pd-point-p1-review-b1'],
            ['pd-point-p1-review-b2','pd-point-p1-review-b2']]
    assert page.locator('.pd-outline a[href$="pd-section-p1-review"],'
                        '.pd-content-group a[href$="pd-section-p1-review"]').count() == 0
    assert page.locator('#pd-section-p1-agrisilvicultural h5 .pd-position').text_content() == '1.3.2'
    assert page.locator('.pd-module [data-block^=pd-point-]').count() == module['outline']['paragraphs']
    required = set('p1-scale p1-method p1-scope p1-division p1-purpose p2-data p2-references p2-tool p2-choice p2-interface p2-inputs p3-normal p3-timing p3-preseason p3-scenarios'.split())
    ids = page.locator('.pd-module .pd-revision').evaluate_all("els => els.map(el=>el.id)")
    assert {'rev-'+key for key in required} <= set(ids)
    assert not page.locator('.pd-revision .pd-unit,.pd-revision .pd-detail').count()
    assert page.locator('.pd-module .pd-field').count() == 18
    assert module['outline']['numberedSections'] + module['outline']['leads'] == module['outline']['sections']
    assert page.locator('.pd-outline a').count() == module['outline']['sections'] + module['outline']['subsections']
    assert page.locator('.pd-outline a').evaluate_all(
        'links => links.every(link => !!document.getElementById(link.hash.split("/").pop().replace(/^#/,"")))')
    assert page.locator('.pd-module .pd-framework').count() == 1
    assert page.locator('.pd-framework .pd-links').count() == 3
    assert page.locator('.pd-module .pd-outline>ol>.pd-lead').count() == module['outline']['leads']
    for lang, suffix in [('zh','.json'),('en','.en.json')]:
        expected = json.loads((ROOT/'resources'/('phd-design'+suffix)).read_text())['bridge']
        assert page.locator('#pd-framework-purpose-1 .pd-'+lang).text_content() == expected
    assert page.locator('.pd-detail').count() == 3
    assert page.locator('.pd-detail [data-block^=pd-point-]').evaluate_all(
        'rows => rows.every(row => !row.closest("details") && row.getBoundingClientRect().height > 5)')
    assert page.locator('.pd-module .pd-steps a').count() == 3
    outlines = page.locator('.pd-outline a').evaluate_all(
        'els => els.map(a=>a.getAttribute("href"))')
    containers = ['.pd-static-contents'] if page.locator('[data-pd-static]').count() else ['.toc','.mobiletoc']
    if '.mobiletoc' in containers:
        assert page.locator('.mobiletoc + .pd-intro').count() == 1
    for locator in containers:
        groups = page.locator(locator+' .pd-content-group')
        assert groups.count() == 3
        assert groups.locator('a').evaluate_all(
            'els => els.map(a=>a.getAttribute("href"))') == outlines
        if locator != '.pd-static-contents':
            assert page.locator(locator).locator('a[href^="#/phd-design/s"]').count() == 5
    assert page.locator('.pd-module .pd-aims dd').count() == 3
    assert page.locator('.pd-module [id]').evaluate_all(
        'els => new Set(els.map(el => el.id)).size === els.length')


def check_language(page, static=False):
    switch = page.locator('.pd-language')
    article = page.locator('.pd-module')
    note = page.locator('#note')
    for mode in ['zh','en','both','zh']:
        switch.locator('[data-mode="'+mode+'"]').press('Enter')
        assert article.get_attribute('data-pd-mode') == mode
        assert switch.locator('[aria-pressed=true]').count() == 1
        assert page.locator('.pd-revision[open]').count() == 1
        for part in ['h1', '#p1-question p', '#p2-how p', '#p3-validation p',
                     '#s4 p', '.pd-aims dd', '#rev-p1-scope-text',
                     '#pd-framework-1', '.pd-links dd', '.pd-unit h5', '.pd-unit p']:
            for lang in ['zh','en']:
                element = article.locator(part+' .pd-'+lang).first
                assert element.is_visible() == (mode in [lang,'both']), (part,lang,mode)
        if not static:
            assert note.input_value() == 'Synthetic design note'
        layout(page)


def preserved_review_target(page, target='pd-section-p1-review'):
    # Existing shared and annotation links must continue to land on old IDs.
    match = page.locator('#'+target)
    match.wait_for(state='visible')
    page.wait_for_function("""id => {
        const y = document.getElementById(id)?.getBoundingClientRect().top;
        return y >= 0 && y <= Math.min(245, innerHeight-1);
    }""",arg=target)
    assert page.evaluate('location.hash').endswith(target)
    assert page.locator('#pd-section-p1-review').locator('#pd-point-p1-review-b1').is_visible()
    assert page.locator('#pd-section-p1-review').locator('#pd-point-p1-review-b2').is_visible()


def run(browser, url):
    source = (ROOT / 'resources/phd-design.json').read_bytes()
    release = json.loads((OUT / 'release.json').read_text())['researchModules']['phdDesign']
    assert release['contentSHA256'] == hashlib.sha256(source).hexdigest()
    assert release['version'] == json.loads(source)['version']
    assert release['languages'] == ['zh','en','both']
    assert release['englishSHA256'] == hashlib.sha256((ROOT / 'resources/phd-design.en.json').read_bytes()).hexdigest()
    errors = []
    page = browser.new_page(viewport={'width': 1300, 'height': 900})
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_default_timeout(8000)
    page.goto(url + '#/home')
    page.locator('.pd-entry').click()
    ready(page)
    layout(page)
    assert page.locator('.pd-revision[open]').count() == 0
    page.locator('.pd-tools button').first.click()
    assert page.locator('.pd-revision[open]').count() == release['records']
    page.locator('.pd-tools button').last.click()
    assert page.locator('.pd-revision[open]').count() == 0
    page.locator('.pd-steps a').first.click()
    ready(page)
    assert page.locator('#s0').bounding_box()['y'] < 220
    page.locator('#rev-p1-scope summary').press('Enter')
    page.locator('#rev-p1-scope-text').wait_for()
    page.locator('#rev-p1-scope a').click()
    ready(page)
    assert page.locator('#rev-p1-scope[open]').count() == 1
    page.locator('#note').fill('Synthetic design note')
    page.reload()
    ready(page)
    assert page.locator('#note').input_value() == 'Synthetic design note'
    # A saved annotation points at the text block, not its details ancestor.
    page.goto(url + ROUTE + '/rev-p1-scope-text')
    ready(page)
    assert page.locator('#rev-p1-scope[open]').count() == 1
    assert 0 <= page.locator('#rev-p1-scope').bounding_box()['y'] <= 240
    assert page.evaluate("document.activeElement.tagName") == 'SUMMARY'
    page.evaluate('window.scrollBy(0,145)')
    page.wait_for_timeout(350)
    y = page.evaluate('scrollY')
    page.evaluate("""document.querySelector('a[href="#/home"]').click()""")
    page.wait_for_selector('.pd-entry')
    page.go_back()
    ready(page)
    assert page.locator('#rev-p1-scope[open]').count() == 1
    assert abs(page.evaluate('scrollY') - y) < 10
    for width in [320, 360, 390, 768, 1280]:
        page.set_viewport_size({'width': width, 'height': 850})
        page.evaluate("""document.body.classList.toggle('dark');
            document.documentElement.style.setProperty('--body-size','21px')""")
        layout(page)
    for width, control in [(1300,'.toc'),(390,'.mobiletoc')]:
        page.set_viewport_size({'width':width,'height':870})
        page.goto(url+ROUTE)
        ready(page)
        if control=='.mobiletoc':
            page.locator('.mobiletoc > summary').click()
        group=page.locator(control+' [data-paper="s1"]')
        group.locator('summary').press('Enter')
        target=group.locator(':scope > ol > li > ol > li > a').first
        url_hash=target.get_attribute('href')
        target.click()
        ready(page)
        assert page.evaluate('location.hash') == url_hash
        assert 0 <= page.locator('#'+url_hash.split('/')[-1]).bounding_box()['y'] <= 245
        assert group.get_attribute('open') is not None
    for width, target in [(1300,'pd-section-p1-review'),(390,'pd-point-p1-review-b1')]:
        page.set_viewport_size({'width':width,'height':870})
        page.goto(url+ROUTE+'/'+target)
        ready(page)
        preserved_review_target(page,target)
    page.goto(url + '#/liang-2022')
    page.locator('#note').fill('Synthetic legacy note')
    page.goto(url + ROUTE)
    ready(page)
    assert page.locator('#note').input_value() == 'Synthetic design note'
    page.goto(url + '#/liang-2022')
    assert page.locator('#note').input_value() == 'Synthetic legacy note'
    page.goto(url + ROUTE + '/rev-p1-scope')
    ready(page)
    check_language(page)
    page.locator('.pd-language [data-mode="both"]').click()
    page.reload()
    ready(page)
    assert page.locator('.pd-module').get_attribute('data-pd-mode') == 'both'
    assert page.locator('#rev-p1-scope[open]').count() == 1
    assert page.locator('#note').input_value() == 'Synthetic design note'
    page.goto(url + 'read/phd-design.html#rev-p1-scope')
    assert page.locator('.pd-module').get_attribute('data-pd-mode') == 'both'
    check_language(page,static=True)
    page.close()
    static = browser.new_page(java_script_enabled=False, viewport={'width': 390, 'height': 844})
    static.goto(url + 'read/phd-design.html')
    layout(static)
    static.locator('#rev-p1-scope summary').click()
    assert static.locator('#rev-p1-scope-text').is_visible()
    static.locator('.pd-static-contents .pd-content-group summary').first.press('Enter')
    target = static.locator('.pd-static-contents .pd-content-group a[href^="#pd-section-"]').nth(1)
    deep_link = target.get_attribute('href')
    target.click()
    assert static.evaluate('location.hash') == deep_link
    assert 0 <= static.locator(deep_link).bounding_box()['y'] <= 245
    static.goto(url+'read/phd-design.html#pd-section-p1-review')
    preserved_review_target(static)
    static.close()
    portable = browser.new_page(viewport={'width': 390, 'height': 844})
    portable.on('pageerror', lambda error: errors.append(str(error)))
    portable.context.set_offline(True)
    portable.goto((OUT / 'downloads/Paper-Lab-offline.html').as_uri() + ROUTE + '/rev-p1-scope')
    ready(portable)
    layout(portable)
    assert portable.locator('#rev-p1-scope[open]').count() == 1
    portable.locator('#note').fill('Synthetic design note')
    check_language(portable)
    portable.locator('.mobiletoc > summary').click()
    group=portable.locator('.mobiletoc [data-paper="s2"]')
    group.locator('summary').click()
    link=group.locator(':scope > ol > li > ol > li > a').first
    url_hash=link.get_attribute('href')
    link.click()
    ready(portable)
    assert portable.evaluate('location.hash') == url_hash
    assert portable.locator('#'+url_hash.split('/')[-1]).count() == 1
    portable.goto((OUT / 'downloads/Paper-Lab-offline.html').as_uri() + ROUTE + '/pd-section-p1-review')
    ready(portable)
    preserved_review_target(portable)
    portable.close()
    assert not errors, errors


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=str(OUT))) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                run(browser, f'http://127.0.0.1:{server.server_port}/')
                browser.close()
        finally:
            server.shutdown()
    print('PASS doctoral guide: links, disclosures, keyboard, history, notes, responsive, static and offline')
