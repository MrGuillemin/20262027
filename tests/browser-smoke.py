"""Real Chromium checks on the same static files GitHub Pages will serve.

Files are served from the checkout over local HTTP, without external dependencies.
The HTML, deferred scripts, CSS, origin and localStorage are exercised normally.
"""
import json
import http.server
import mimetypes
import os
import re
import shutil
import threading
from pathlib import Path
from urllib.parse import urlsplit, unquote
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
manifest=json.loads((ROOT/'assets/lessons.json').read_text())
screenshots=Path(os.environ.get('SITE_SCREENSHOTS','/tmp/english-practice-review'))
screenshots.mkdir(parents=True,exist_ok=True)

def config(entry):
    source=(ROOT/entry['path']/entry['script']).read_text()
    return json.loads(source.split('window.'+entry.get('engine','EnglishPractice')+'.mount(',1)[1].rsplit(');',1)[0])

class SiteHandler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self,path):
        relative=unquote(urlsplit(path).path).removeprefix('/20262027/').lstrip('/')
        target=(ROOT/relative).resolve()
        return str(target if target.is_relative_to(ROOT) else ROOT/'not-found')
    def do_GET(self):
        url=urlsplit(self.path)
        # An unversioned request gets the former cached engine, reproducing the regression.
        if url.path=='/20262027/assets/js/app.js' and not url.query:
            data=b'window.EnglishPractice={};'
            self.send_response(200);self.send_header('Content-Type','application/javascript')
            self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        else:super().do_GET()
    def log_message(self,*args):pass

server=http.server.ThreadingHTTPServer(('127.0.0.1',0),SiteHandler)
threading.Thread(target=server.serve_forever,daemon=True).start()
ORIGIN='http://127.0.0.1:'+str(server.server_port)+'/20262027/'

with sync_playwright() as p:
    executable=os.environ.get('PLAYWRIGHT_CHROMIUM_EXECUTABLE') or (None if os.environ.get('CI') else shutil.which('chromium'))
    options={'headless':True,'args':['--no-sandbox','--disable-crashpad-for-testing']}
    if executable:options['executable_path']=executable
    browser=p.chromium.launch(**options)
    context=browser.new_context(viewport={'width':1440,'height':1000})
    page=context.new_page()
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    if os.environ.get('SITE_RENDER_ONLY')=='1':
        # Restricted hosts may allow Chromium rendering but block all navigations.
        # This mode checks the real DOM and layout; CI uses full navigation below.
        css=(ROOT/'assets/css/style.css').read_text()
        app=(ROOT/'assets/js/app.js').read_text()
        def display(relative,entry=None):
            html=(ROOT/relative).read_text()
            html=re.sub(r'<script\b[^>]*>[\s\S]*?</script>','',html)
            html=re.sub(r'<link\b[^>]*>','',html)
            page.set_content(html,wait_until='domcontentloaded')
            page.add_style_tag(content=css)
            if entry:
                page.evaluate(app)
                if entry.get('engineRuntime'):page.evaluate((ROOT/entry['path']/entry['engineRuntime']).read_text())
                if entry.get('engineScript'):page.evaluate((ROOT/entry['path']/entry['engineScript']).read_text())
                page.evaluate((ROOT/entry['path']/entry['script']).read_text())
        for width in [1440,390]:
            page.set_viewport_size({'width':width,'height':1000 if width==1440 else 844})
            total=0
            for entry in manifest:
                display(entry['path']+'/index.html',entry)
                count=page.locator('.exercise').count()
                assert count==len(config(entry)['exercises']),(entry['path'],count,errors)
                assert page.locator('.exercise-error').count()==0
                assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+1'),entry['path']+' overflows'
                total+=count
            assert total==74
            display('index.html')
            assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+1')
            suffix='desktop' if width==1440 else 'mobile'
            page.screenshot(path=str(screenshots/('home-'+suffix+'.png')),full_page=True)
            entry=next(entry for entry in manifest if entry['path']=='4E2/unit1/lesson-a')
            display(entry['path']+'/index.html',entry)
            page.screenshot(path=str(screenshots/('lesson-'+suffix+'.png')),full_page=True)
        for entry in manifest:
            display(entry['path']+'/index.html')
            assert page.locator('.fallback-exercise').count()==len(config(entry)['exercises'])
        assert not errors,errors
        browser.close()
        print('PASS render-only: 74 exercises at desktop and mobile widths; 23 readable fallbacks. Navigation not tested in this mode.')
        raise SystemExit(0)
    total=0
    for entry in manifest:
        lesson=config(entry)
        page.goto(ORIGIN+entry['path']+'/',wait_until='networkidle')
        expected=len(lesson['exercises'])
        assert page.locator('.exercise').count()==expected,(entry['path'],errors)
        assert page.locator('.fallback-exercise').count()==0,entry['path']+' did not initialize'
        assert page.locator('.exercise-error').count()==0,entry['path']+' failed to render'
        assert not errors,(entry['path'],errors)
        assert page.locator('.question input, .question select, .question textarea').count()>0
        total+=expected
        print(entry['path']+': '+str(expected)+' exercises visible',flush=True)
    assert total==74,total

    # Go through each class and unit instead of only opening deep links.
    for code in ['5E4','4E2','4E3','3E2','3E4']:
        page.goto(ORIGIN,wait_until='networkidle')
        page.locator('.class-card[href="'+code+'/"]').click()
        page.locator('.unit-card').first.click()
        page.locator('.lesson-card').first.click()
        page.wait_for_selector('.exercise:not(.fallback-exercise)')
        assert page.locator('.exercise-error').count()==0,code

    # Save, revisit and restart one exercise in each class.
    for code in ['5E4','4E2','4E3','3E2','3E4']:
        entry=next(entry for entry in manifest if entry['className']==code)
        url=ORIGIN+entry['path']+'/'
        page.goto(url,wait_until='networkidle')
        field=page.locator('#ex1 .question input, #ex1 .question select').first
        field_id=field.get_attribute('id')
        if field.evaluate('(node)=>node.tagName')=='SELECT':
            value=field.locator('option').nth(1).get_attribute('value');field.select_option(value)
        else:value='My saved answer';field.fill(value)
        page.goto(ORIGIN,wait_until='networkidle');page.goto(url,wait_until='networkidle')
        assert page.locator('#'+field_id).input_value()==value,code+' lost a saved answer'
        other=page.locator('#ex2 .question input, #ex2 .question select').first
        if other.evaluate('(node)=>node.tagName')=='SELECT':
            other_value=other.locator('option').nth(1).get_attribute('value');other.select_option(other_value)
        else:other_value='Keep this answer';other.fill(other_value)
        other_id=other.get_attribute('id')
        page.locator('#ex1 > .actions').get_by_role('button',name='Try again',exact=True).click()
        assert page.locator('#'+other_id).input_value()==other_value,code+' reset another exercise'

    # Navigate to both new Unit 2 lessons, then check wrong and correct choices.
    for entry in [entry for entry in manifest if entry.get('engine')=='AussieRules']:
        page.goto(ORIGIN,wait_until='networkidle')
        page.locator('.class-card[href="'+entry['className']+'/"]').click()
        page.locator('.unit-card[href="'+entry['unit']+'/"]').click()
        page.locator('.lesson-card[href="'+entry['path'].split('/')[-1]+'/"]').click()
        page.wait_for_selector('#ex1 select')
        bank={q['id']:q for q in config(entry)['exercises'][0]['items']}
        orders=set();seen=set();choice_orders=set()
        for attempt in range(10):
            section=page.locator('#ex1');fields=section.locator('select')
            ids=fields.evaluate_all('(nodes)=>nodes.map(n=>n.id)')
            assert len(ids)==10 and len(set(ids))==10
            orders.add(tuple(ids))
            assert all(v=='' for v in fields.evaluate_all('(nodes)=>nodes.map(n=>n.value)'))
            assert all(t=='' for t in section.locator('.feedback').all_text_contents())
            for field_id in ids:
                qid=field_id.split('-')[1];seen.add(qid);item=bank[qid]
                field=page.locator('#'+field_id)
                options=field.locator('option').evaluate_all('(nodes)=>nodes.map(n=>n.value).filter(Boolean)')
                assert sorted(options)==sorted(item['choices'])
                choice_orders.add(tuple(options))
                field.select_option(next(c for c in options if c!=item['answers'][0]))
            section.get_by_role('button',name='Check answers',exact=True).click()
            assert section.locator('.score').inner_text().startswith('0 / 10')
            for field_id in ids:
                item=bank[field_id.split('-')[1]]
                feedback=page.locator('#'+field_id+'-feedback').inner_text()
                assert 'Réponse attendue : '+item['answers'][0] in feedback
                assert item['explanation'] in feedback
                page.locator('#'+field_id).select_option(item['answers'][0])
            section.get_by_role('button',name='Check answers',exact=True).click()
            assert section.locator('.score').inner_text().startswith('10 / 10')
            assert all(t.startswith('✓ Correct !') for t in section.locator('.feedback').all_text_contents())
            section.get_by_role('button',name='Try again',exact=True).click()
            assert page.locator('#ex1-score').inner_text().startswith('0 / 10')
        assert len(orders)==10 and len(choice_orders)>10
        assert any(int(qid[1:])>10 for qid in seen)
        page.screenshot(path=str(screenshots/(entry['className']+'-aussie-rules.png')),full_page=True)
        print(entry['path']+': PASS 10 retries; choice shuffle, check, correction and reset',flush=True)

    # Telling the time: real navigation, variants, corrections and scoped retries.
    time_entry=next(entry for entry in manifest if entry.get('engine')=='TimePractice')
    page.goto(ORIGIN,wait_until='networkidle')
    page.locator('.class-card[href="5E4/"]').click()
    page.locator('.unit-card[href="unit2/"]').click()
    page.locator('.lesson-card[href="'+time_entry['path'].split('/')[-1]+'/"]').click()
    page.wait_for_selector('#ex1 input')
    for width in [1440,390]:
        page.set_viewport_size({'width':width,'height':1000 if width==1440 else 844})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        for exercise in config(time_entry)['exercises']:
            bank={q['id']:q for q in exercise['items']}
            orders=set();seen=set()
            for attempt in range(10 if width==1440 else 1):
                section=page.locator('#'+exercise['id']);fields=section.locator('input')
                ids=fields.evaluate_all('(nodes)=>nodes.map(n=>n.id)')
                assert len(ids)==10 and len(set(ids))==10
                orders.add(tuple(ids));seen.update(field_id.split('-')[1] for field_id in ids)
                assert all(v=='' for v in fields.evaluate_all('(nodes)=>nodes.map(n=>n.value)'))
                assert all(t=='' for t in section.locator('.feedback').all_text_contents())
                for field_id in ids:page.locator('#'+field_id).fill('25:99')
                section.get_by_role('button',name='Check answers',exact=True).click()
                assert section.locator('.score').inner_text().startswith('0 / 10')
                for field_id in ids:
                    q=bank[field_id.split('-')[1]]
                    feedback=page.locator('#'+field_id+'-feedback').inner_text()
                    assert q['answers'][0] in feedback and q['explanation'] in feedback
                    answer=q['answers'][0]
                    if exercise['mode']=='timeWords':answer=answer.replace("It's ",'').replace('quarter','a quarter').upper().replace('-',' ')
                    else:answer=answer.zfill(5) if attempt%2 else answer.replace(':','h')
                    page.locator('#'+field_id).fill(answer)
                section.get_by_role('button',name='Check answers',exact=True).click()
                assert section.locator('.score').inner_text().startswith('10 / 10')
                if width==1440 and attempt==0:
                    page.reload(wait_until='networkidle')
                    assert page.locator('#'+exercise['id']+'-score').inner_text().startswith('10 / 10')
                section.get_by_role('button',name='Try again',exact=True).click()
                assert page.locator('#'+exercise['id']+'-score').inner_text().startswith('0 / 10')
            if width==1440:
                assert len(orders)==10
                assert any(int(qid[1:])>10 for qid in seen)
        page.screenshot(path=str(screenshots/('telling-time-'+str(width)+'.png')),full_page=True)
    page.set_viewport_size({'width':1440,'height':1000})
    print('5E4 Telling the time: PASS navigation, 10 retries per exercise, variants, corrections, scores, reload, desktop and mobile.',flush=True)

    # 5E4 Lesson B: sibling navigation, immediate feedback and touch-friendly word ordering.
    page.locator('.lesson-nav').get_by_role('link', name='Lesson B').click()
    routines=next(entry for entry in manifest if entry.get('engine')=='RoutinesPractice')
    for width in [1440,768,390,320]:
        page.set_viewport_size({'width':width,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    for exercise in config(routines)['exercises']:
        section=page.locator('#'+exercise['id'])
        rows=section.locator('.question')
        assert rows.count()==10
        bank={q['id']:q for q in exercise['items']}
        sampled=set()
        for row in rows.all():
            if exercise['type']=='ordering':
                prompt=row.locator('legend').inner_text()
                item=next(q for q in bank.values() if q['prompt']==prompt)
                groups=item['groups']
                correct=[item[key] for key in ['subject','adverb','verb','time']]
                available=row.locator('fieldset > .actions').first
                assert sorted(available.get_by_role('button').all_text_contents())==sorted(groups)
                available.get_by_role('button',name=correct[0],exact=True).click()
                row.get_by_role('button',name='Retirer « '+correct[0]+' »',exact=True).click()
                for part in [correct[0],correct[2],correct[1],correct[3]]:
                    available.get_by_role('button',name=part,exact=True).click()
                assert 'adverbe' in row.locator('.feedback').inner_text()
                row.get_by_role('button',name='Déplacer « '+correct[1]+' » vers le début',exact=True).click()
            else:
                field=row.locator('select, input')
                item=bank[field.get_attribute('id').split('-')[1]]
                if exercise['type']=='choice':
                    field.select_option(next(choice for choice in item['choices'] if choice!=item['answers'][0]))
                    assert item['explanation'] in row.locator('.feedback').inner_text()
                    field.select_option(item['answers'][0])
                else:
                    field.fill('unrecognized phrase')
                    row.get_by_role('button',name='Check answer').click()
                    assert 'Formulation non reconnue' in row.locator('.feedback').inner_text()
                    field.fill(item['answers'][-1].upper().rstrip('.'))
                    field.press('Enter')
            sampled.add(item['id'])
            assert row.locator('.feedback').inner_text().startswith('✓ Correct !')
        assert len(sampled)==10
        assert section.locator('.score').inner_text().startswith('10 / 10')
    section=page.locator('#ex1')
    section.get_by_role('button',name='Try again').click()
    assert section.locator('.score').inner_text().startswith('0 / 10')
    assert page.locator('#ex4-score').inner_text().startswith('10 / 10')
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    page.locator('.lesson-nav').get_by_role('link', name='Lesson A').click()
    assert page.locator('#ex1 input').count()==10
    page.set_viewport_size({'width':1440,'height':1000})
    print('5E4 Lesson B: PASS word controls, choice and text feedback, scores, scoped reset and mobile layout.',flush=True)

    # 3E2-specific banks and correction, independent of 3E4.
    money_entry=next(entry for entry in manifest if entry.get('engine')=='PocketMoney3E2')
    page.goto(ORIGIN,wait_until='networkidle')
    page.locator('.class-card[href="3E2/"]').click()
    page.locator('.unit-card[href="unit2/"]').click()
    page.locator('.lesson-card[href="'+money_entry['path'].split('/')[-1]+'/"]').click()
    page.wait_for_selector('#ex1 input')
    for width in [1440,768,390]:
        page.set_viewport_size({'width':width,'height':1000 if width==1440 else 844})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        assert 'undefined' not in page.locator('body').inner_text()
        for index,exercise in enumerate(config(money_entry)['exercises']):
            bank={q['id']:q for q in exercise['items']}
            orders=set();seen=set()
            for attempt in range(10 if width==1440 else 1):
                section=page.locator('#'+exercise['id']);fields=section.locator('input')
                ids=fields.evaluate_all('(nodes)=>nodes.map(n=>n.id)')
                assert len(ids)==10 and len(set(ids))==10
                orders.add(tuple(ids));seen.update(field_id.split('-')[1] for field_id in ids)
                assert all(v=='' for v in fields.evaluate_all('(nodes)=>nodes.map(n=>n.value)'))
                assert all(t=='' for t in section.locator('.feedback').all_text_contents())
                if index==1:assert section.get_by_role('button',name='Show a possible answer').first.is_disabled()
                for field_id in ids:page.locator('#'+field_id).fill('by sell' if index==0 else 'She want to work')
                if index==1:assert section.get_by_role('button',name='Show a possible answer').first.is_disabled()
                section.get_by_role('button',name='Check answers',exact=True).click()
                assert section.locator('.score').inner_text().startswith('0 / 10 validées · 10 erreur')
                if index==1:
                    section.get_by_role('button',name='Show a possible answer').first.click()
                    assert bank[ids[0].split('-')[1]]['answers'][0] in section.locator('.model').first.inner_text()
                for field_id in ids:
                    answer=bank[field_id.split('-')[1]]['answers'][0]
                    if index==0:answer=answer.upper().replace(' ','   ')
                    else:answer=answer.replace('Teenagers','Young people').replace('earn money','make money').replace('USA','United States').replace('by babysitting','by looking after children')
                    page.locator('#'+field_id).fill(answer)
                section.get_by_role('button',name='Check answers',exact=True).click()
                assert section.locator('.score').inner_text().startswith('10 / 10 validées')
                if index==1:
                    first=page.locator('#'+ids[0]);first.fill('An alternative formulation to compare')
                    section.get_by_role('button',name='Check answers',exact=True).click()
                    assert '1 à comparer' in section.locator('.score').inner_text()
                    assert 'Réponse à comparer avec la proposition.' in page.locator('#'+ids[0]+'-feedback').inner_text()
                section.get_by_role('button',name='Try again',exact=True).click()
                assert page.locator('#'+exercise['id']+'-score').inner_text().startswith('0 / 10 validées · 0 erreur')
                assert all(t=='' for t in page.locator('#'+exercise['id']+' .model').all_text_contents())
            if width==1440:
                assert len(orders)==10 and any(int(qid[1:])>=21 for qid in seen)
        page.screenshot(path=str(screenshots/('3e2-pocket-money-'+str(width)+'.png')),full_page=True)
    page.set_viewport_size({'width':1440,'height':1000})
    print('3E2 Making Pocket Money: PASS navigation, 10 retries per exercise, late questions, variants, errors, compare score, model gating, desktop/tablet/mobile.',flush=True)

    # Small viewports: no horizontal page overflow, and controls stay available.
    page.set_viewport_size({'width':390,'height':844})
    for entry in manifest:
        page.goto(ORIGIN+entry['path']+'/',wait_until='networkidle')
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth+1'),entry['path']+' overflows on mobile'
        assert page.locator('.exercise').count()==len(config(entry)['exercises'])
    page.goto(ORIGIN,wait_until='networkidle')
    page.screenshot(path=str(screenshots/'home-mobile.png'),full_page=True)
    page.goto(ORIGIN+'4E2/unit1/lesson-a/',wait_until='networkidle')
    page.screenshot(path=str(screenshots/'lesson-mobile.png'),full_page=True)
    page.set_viewport_size({'width':1440,'height':1000})
    page.goto(ORIGIN,wait_until='networkidle')
    page.screenshot(path=str(screenshots/'home-desktop.png'),full_page=True)
    page.goto(ORIGIN+'4E2/unit1/lesson-a/',wait_until='networkidle')
    page.screenshot(path=str(screenshots/'lesson-desktop.png'),full_page=True)

    # With scripts disabled the fifty exercise sections and prompts remain readable.
    reading=browser.new_context(java_script_enabled=False)
    reader=reading.new_page()
    for entry in manifest:
        reader.goto(ORIGIN+entry['path']+'/',wait_until='networkidle')
        assert reader.locator('.fallback-exercise').count()==len(config(entry)['exercises'])
        assert reader.locator('.reading-questions li').count()>0
    assert not errors,errors
    browser.close()
server.shutdown()
print('PASS: 23 lessons, 74 exercises, five navigation journeys, saved responses, scoped retries, mobile and script-free reading.',flush=True)
