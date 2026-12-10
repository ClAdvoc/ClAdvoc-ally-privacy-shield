"""Optional local Chromium smoke test. Requires preinstalled Playwright and Chromium.
No external AI service is contacted. Browser context denies non-loopback requests.
Run from repository root: python -m tests.browser_smoke (see README).
"""
import os, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from shield.store import Store

ROOT=Path(__file__).resolve().parents[1]
FIXTURE=(ROOT/'fixtures'/'synthetic_claim.txt').read_text().strip()

def main():
    with tempfile.TemporaryDirectory() as tmp:
        store=Store(Path(tmp)/'vault'); store.initialize(); _,token=store.add_user()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
        base=f'http://127.0.0.1:{port}'
        proc=subprocess.Popen([sys.executable,'-m','shield','--data-dir',str(store.root),'serve','--port',str(port)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for i in range(100):
                try:
                    with urllib.request.urlopen(base,timeout=1) as r: assert r.status==200
                    break
                except OSError: time.sleep(.1)
            else: raise RuntimeError('Local service did not start')
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'),headless=True,args=['--disable-background-networking']+(['--no-sandbox'] if os.name=='posix' and os.geteuid()==0 else []))
                context=browser.new_context(viewport={'width':1440,'height':1000},service_workers='block')
                external=[]; errors=[]
                def guard(route):
                    if route.request.url.startswith(base+'/'): route.continue_()
                    else: external.append(route.request.url); route.abort()
                context.route('**/*',guard)
                page=context.new_page(); page.on('pageerror',lambda e: errors.append(str(e)))
                page.goto(base); page.locator('#access').fill(token); page.locator('#signin').click(); expect(page.locator('#workspace')).to_be_visible()
                page.locator('#synthetic').check(); page.locator('#create').click(); expect(page.locator('#cases')).not_to_have_value(''); page.locator('#example').click(); page.locator('#prepare').click(); expect(page.locator('#reviewpanel')).to_be_visible()
                candidate=page.locator('#candidate').input_value(); assert 'Jordan Example' not in candidate and 'claimant@example.invalid' not in candidate and '$250,000' in candidate
                expect(page.locator('#simulate')).to_be_disabled(); page.locator('#reviewed').check(); page.locator('#simulate').click(); expect(page.locator('#released')).to_be_visible(); assert page.locator('#outbound').input_value()==candidate
                page.locator('#toresponse').click(); page.locator('#restore').click(); expect(page.locator('#restorestatus')).to_contain_text('Restored locally'); assert page.locator('#restored').input_value().strip()==FIXTURE
                # Optional screenshot of the synthetic-only UI, no token or genuine information.
                if os.getenv('SHIELD_SCREENSHOT'): page.screenshot(path=os.environ['SHIELD_SCREENSHOT'],full_page=True)
                page.locator('#source').fill('SSN: 000-00-0000'); page.locator('#prepare').click(); expect(page.locator('#preparestatus')).to_contain_text('SSN'); expect(page.locator('#reviewpanel')).to_be_hidden()
                page.locator('#source').fill(''); page.locator('#import').set_input_files({'name':'sample.pdf','mimeType':'application/pdf','buffer':b'%PDF-1.4'}); expect(page.locator('#preparestatus')).to_contain_text('Only small .txt'); assert not page.locator('#source').input_value()
                page.locator('#signout').click(); expect(page.locator('#login')).to_be_visible(); assert not page.locator('#source').input_value() and not page.locator('#restored').input_value()
                assert not errors,errors; assert not external,external
                browser.close()
            print('PASS: live loopback HTTP + Chromium UI, 7 replacements, exact candidate simulation, restoration, blocking, unsupported import, logout, no page-level external requests or JS errors.')
        finally:
            proc.terminate(); proc.wait(timeout=10)

if __name__=='__main__':main()
