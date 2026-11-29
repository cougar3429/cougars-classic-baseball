"""Screen-size check (version 1.93): on phone-shaped, high-density screens the field canvas must be drawn at the size it is shown.
In 1.92 a saved-volume variable named 'cv' replaced the canvas, so the field was drawn about twice too big and cut off (the batter was out of sight).
Usage: python3 screens.py"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
PAGE = (Path(__file__).parent.parent / 'index.html').resolve().as_uri()
SIZES = [(915, 412, 3.5), (844, 390, 2), (1040, 421, 1), (740, 360, 3), (1366, 1024, 2)]
fails = 0
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h, d in SIZES:
        ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=d, has_touch=True)
        pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        pg.goto(PAGE); pg.wait_for_timeout(600)
        r = pg.evaluate("""() => { const c = document.getElementById('cv'), st = document.getElementById('stage').getBoundingClientRect(), dpr = Math.min(devicePixelRatio || 1, 2);
          return { cw: c.width, ch: c.height, want: [Math.round(st.width * dpr), Math.round(st.height * dpr)], fits: st.left >= -1 && st.top >= -1 && st.right <= innerWidth + 1 && st.bottom <= innerHeight + 1 }; }""")
        ok = abs(r['cw'] - r['want'][0]) <= 2 and abs(r['ch'] - r['want'][1]) <= 2 and r['fits'] and not errs
        fails += not ok
        print(('PASS' if ok else 'FAIL'), f'{w}x{h} @{d}x', r, errs)
        ctx.close()
    b.close()
print(f'{len(SIZES) - fails}/{len(SIZES)} passed')
sys.exit(1 if fails else 0)
