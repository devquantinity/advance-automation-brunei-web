"""Build the Advance Automation pages into the project folder.

    python3 _build/build.py            every page
    python3 _build/build.py home about only the named groups
                                       (details news home about products categories clients newslist contact notfound)

Sections come from _template/, text and pictures from source-site/; nothing else is written into the pages.
The pages are formatted with Prettier exactly like webformatter.com/html does (see format.mjs).
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import *
import richtext as RT
import perf, pictures, seo

JS_MAIN = 'js/site.schunk.ef3d838b12b5ed87.js'
JS_NOTE = ('/* AAB: (1) the home-two hero lives on the home page, so its 10 scroll-into-view triggers were re-pointed to the home page id (...ad67). '
           '(2) Element interactions are no longer tied to the template page they were designed on (the page-id check in the interaction engine\'s element lookup is switched off), '
           'so a template section keeps its animations on whichever page uses it. Page-level events are unchanged. '
           '(3) The logo strip on the home page carries 11 client logos instead of 5 sample logos; it scrolls one group width per loop, so its trigger (e-1582) '
           'uses a copy of the "Marquee v2" action list (a-203-aab) whose loop time is longer in the same proportion - the strip moves at the template\'s pace. '
           '(4) The "Our services" cards on the home page have no hover interaction any more (its four triggers e-1124/1126/1128/1130 are removed): '
           'js/aab.js opens them one by one as the page scrolls.  On desktop the cards slide in together (e-1672/1674/1676/1678 start after 100 ms '
           'instead of 100-1400 ms), so all pictures are there before the first card opens. */')
SERVICE_CARD_HOVER = ['e-1124', 'e-1126', 'e-1128', 'e-1130']      # "Solution v4" hover triggers of the four card ids
SERVICE_CARD_SLIDE_IN = ['e-1672', 'e-1674', 'e-1676', 'e-1678']   # their desktop slide-in triggers
MARQUEE_TEMPLATE_GROUP = 5 * (140 + 160)          # five 140px logos with 5rem side paddings, moved in 30 s


def patch_js(marquee_width):
    """The four changes to the template's interaction script described in JS_NOTE.  Safe to run again."""
    p = f'{OUT}/{JS_MAIN}'
    s = open(p, encoding='utf-8').read()
    before = s
    # (2) element lookups are not page-scoped
    orig, new = 'if(a=t[1],d!==document.documentElement.getAttribute(r))return null', 'if(a=t[1],!1)return null'
    if orig in s:
        assert s.count(orig) == 1
        s = s.replace(orig, new)
    assert s.count(new) == 1
    # (3) home logo strip: the template's pace with more logos
    ms = round(30 * marquee_width / MARQUEE_TEMPLATE_GROUP) * 1000
    if '"a-203-aab":{' not in s:
        i = s.index('"a-203":{'); j = s.index('},"a-', i) + 1
        al = s[i:j]
        assert al.count('duration:3e4') == 1
        s = s[:j] + ',' + al.replace('a-203', 'a-203-aab').replace('duration:3e4', f'duration:{ms}') + s[j:]
    else:
        i = s.index('"a-203-aab":{'); j = s.index('},"a-', i) + 1
        al, n = re.subn(r'(id:"a-203-aab-n-2",.*?duration:)\d+', lambda m: m.group(1) + str(ms), s[i:j], count=1)
        assert n == 1
        s = s[:i] + al + s[j:]
    k = s.index('"e-1582":{'); seg = s[k:k + 400]
    if 'actionListId:"a-203-aab"' not in seg:
        assert seg.count('actionListId:"a-203"') == 1
        s = s[:k] + seg.replace('actionListId:"a-203"', 'actionListId:"a-203-aab"') + s[k + 400:]
    # (4) home "Our services" cards: no hover interaction (js/aab.js opens them while scrolling), all slide in together
    for key in SERVICE_CARD_HOVER + [e + '-aab' for e in SERVICE_CARD_HOVER] + re.findall(r'"(a-144-aab-\d+)":\{', s):
        s = _drop(s, key)                     # (the -aab keys are left over from an earlier version of this change)
    for e in SERVICE_CARD_SLIDE_IN:
        k = s.index(f'"{e}":{{') + len(f'"{e}":')
        ev = _literal(s, k)
        new_ev, n = re.subn(r'delay:[\de.]+,direction:"LEFT"', 'delay:100,direction:"LEFT"', ev, count=1)   # minified: 1e3
        assert n == 1
        s = s[:k] + new_ev + s[k + len(ev):]
    s, n = re.subn(r'^/\* AAB:.*?\*/', lambda m: JS_NOTE, s, count=1, flags=re.S)
    assert n == 1 and s.startswith(JS_NOTE)
    if s != before:
        open(p, 'w', encoding='utf-8').write(s)
    return s != before


def _literal(s, i):
    """The balanced {...} literal that starts at s[i]."""
    depth, j, quote = 0, i, None
    while True:
        c = s[j]
        if quote:
            if c == '\\':
                j += 1
            elif c == quote:
                quote = None
        elif c in '"\'':
            quote = c
        elif c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return s[i:j + 1]
        j += 1


def _drop(s, key):
    """Remove the entry "key":{...} (and one neighbouring comma) from the interaction data, if it is there."""
    k = s.find(f'"{key}":{{')
    if k < 0:
        return s
    end = k + len(f'"{key}":') + len(_literal(s, k + len(f'"{key}":')))
    if s[end] == ',':
        return s[:k] + s[end + 1:]
    assert s[k - 1] == ','
    return s[:k - 1] + s[end:]


def main():
    import pages
    RT.COPIED.clear(); PAGES.clear()
    todo = sys.argv[1:] or ['all']
    patched = patch_js(pages.marquee_group_width(pages.A.clients()['logos']))
    def want(k): return 'all' in todo or k in todo
    if want('details'): pages.build_details()
    if want('news'): pages.build_news_items()
    for name in ('home', 'about', 'products', 'categories', 'clients', 'newslist', 'contact', 'notfound'):
        if want(name): getattr(pages, 'build_' + name)()
    pages.share_image()
    perf.background_assets()
    n = RT.copy_images()
    prettier([f'{OUT}/{p["file"]}' for p in PAGES])
    if 'all' in todo:
        json.dump(PAGES, open(f'{HERE}/pages.json', 'w'), indent=1)
    # the template's script without the animation data no page of this site uses (all pages count, also those not rebuilt now)
    every = sorted({p['file'] for p in PAGES} | {p['file'] for p in json.load(open(f'{HERE}/pages.json'))})
    js, kept, total, kept_lists, lists, before, after = perf.trim_animation_data(every)
    print(f'{len(PAGES)} pages written, {n} pictures copied to images/aab/' + (', interaction script patched' if patched else ''))
    print(f'{js}: {kept} of {total} animation triggers and {kept_lists} of {lists} animations kept, {before // 1024} KB -> {after // 1024} KB')
    sheets, css_before, css_min, css_max = perf.styles(every)
    print(f'{sheets} style sheets css/site.<hash>.css, one for each kind of page: {css_before // 1024} KB -> {css_min // 1024} to {css_max // 1024} KB')
    gone = pictures.tidy(every) if 'all' in todo else 0
    if 'all' in todo:
        print(f'sitemap.xml: {seo.sitemap(json.load(open(f"{HERE}/pages.json")))} pages')
    print(pictures.report() + (f', {gone} no longer used removed' if gone else ''))
    if pictures.UNMEASURED:
        print(f'{len(pictures.UNMEASURED)} pictures are not in pictures.json (converted, not resized - run "node _build/measure.cjs" and build again):')
        for key in sorted(pictures.UNMEASURED): print('   ' + key.split('|')[0])
    missing = sorted(set(pages.A.MISSING_IMAGES))
    if missing:
        print(f'{len(missing)} pictures referenced by the live pages do not exist on the live site (left out):')
        for page, src in missing: print(f'   {page}: {src}')


if __name__ == '__main__':
    main()
