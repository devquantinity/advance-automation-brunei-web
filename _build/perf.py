"""Speed work, applied to every page as it is written (core.write_page) and to the template's scripts (build.py).

Nothing here changes what a page says or how it is laid out.  The one visible difference: on screens narrower than
768px the home page shows the still picture of its hero film instead of the film (the film is 1.8 MB).

    fonts       Source Sans 3 is served from fonts/ (one variable file, preloaded) instead of through Google's font
                loader, which was a script the page had to wait for before it could show anything.
    main picture  the picture that fills the top of a page (the film's still on the home page, the banner elsewhere)
                is fetched first: a preload for the still, fetchpriority="high" for the banner.
    scripts     the template's scripts are fetched and run once the main picture is on screen, so they no longer
                stand between the visitor and the first view.  (Animated parts start from the same hidden state as
                before and appear when the scripts run, as before.)
    animation data  the template's script carries the animation data of every demo page (1,149 triggers, 1.2 MB).
                js/site.aab.<hash>.js is a copy with only the triggers whose elements exist on this site's pages.
    styles      a page loads one style sheet, css/site.<hash>.css: the template's sheet and css/aab.css without the
                rules its kind of page cannot use, minified (styles.mjs).  The two source files are not changed.
    pictures    see pictures.py.
"""
import hashlib, json, os, re, subprocess, tempfile
from core import ASSET, OUT, ROOT, HERE

FONT = 'fonts/source-sans-3-latin.woff2'
HERO_FILM = 'videos/aab-hero.mp4'
HERO_STILL = 'images/aab/hero-poster.webp'             # 1280 x 720, the first frame of the film
HERO_STILL_PHONE = 'images/aab/hero-poster-phone.webp' # 720 x 720: its middle, which is all a phone screen shows of it
PHONE, WIDER = '(max-width: 767px)', '(min-width: 768px)'

JS_TEMPLATE = 'js/site.schunk.ef3d838b12b5ed87.js'     # the template's script with all of its animation data
JS_PLACEHOLDER = 'js/site.aab.__HASH__.js'             # stands in the pages until the trimmed copy has its name
JS_FIRST = ['js/jquery-3.5.1.min.dc5e7f18c8.js', 'js/site.schunk.36b8fb49256177c8.js', JS_PLACEHOLDER]


# ------------------------------------------------------------------ <head>
def head_links(doc):
    """Preloads for the font and - on the home page - for the still of the hero film (a CSS background, which a
    browser otherwise only finds once the style sheets are in)."""
    out = [f'<link rel="preload" href="{ASSET}{FONT}" as="font" type="font/woff2" crossorigin="anonymous" />']
    if 'aab-hero-film' in doc:
        out.append(f'<link rel="preload" href="{ASSET}{HERO_STILL_PHONE}" as="image" type="image/webp" media="{PHONE}" fetchpriority="high" data-aab-first="" />')
        out.append(f'<link rel="preload" href="{ASSET}{HERO_STILL}" as="image" type="image/webp" media="{WIDER}" fetchpriority="high" data-aab-first="" />')
    return '\n'.join(out)


def first_picture(doc):
    """The banner picture of an inner page is what fills the first screen: fetch it before anything else."""
    def mark(m):
        tag = m.group(0)
        if 'fetchpriority' in tag:
            return tag
        return tag[:4] + ' data-aab-first="" fetchpriority="high"' + tag[4:]
    return re.sub(r'<img\b[^>]*\bclass="[^"]*\bfda-banner-image-animation\b[^"]*"[^>]*>', mark, doc, count=1)


# ------------------------------------------------------------------ the hero film of the home page
FILM_SOURCE = 'videos/69b2a15200bc2cb1d23eaf5e_13976706_1920_1080_30fps-1_mp4.mp4'                    # the template's file: 1280 x 720, 30 s, 8 MB
STILL_SOURCE = 'images/6989d5dd88740358beb2339d_13976706_1920_1080_30fps-1_poster.0000000.jpg'      # its first frame, 1280 x 720


def hero_assets():
    """The lighter film and its two stills.  Each is made once and then kept (delete a file to have it made again);
    the film needs ffmpeg."""
    import subprocess
    from PIL import Image
    film = f'{OUT}/{HERO_FILM}'
    if not os.path.isfile(film):
        # the film runs behind a 50% black layer and the text of the hero: at this quality the difference to the
        # template's file cannot be seen there, at under a quarter of its size
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f'{ROOT}/{FILM_SOURCE}', '-an', '-c:v', 'libx264', '-preset', 'veryslow', '-crf', '37',
                            '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-movflags', '+faststart', film], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError('ffmpeg could not make ' + HERO_FILM + ':\n' + r.stderr[-2000:])
    wide, phone = f'{OUT}/{HERO_STILL}', f'{OUT}/{HERO_STILL_PHONE}'
    if not (os.path.isfile(wide) and os.path.isfile(phone)):
        with Image.open(f'{ROOT}/{STILL_SOURCE}') as im:
            im = im.convert('RGB')
            os.makedirs(os.path.dirname(wide), exist_ok=True)
            im.save(wide, 'WEBP', quality=68, method=6)
            x = (im.width - im.height) // 2
            im.crop((x, 0, x + im.height, im.height)).save(phone, 'WEBP', quality=62, method=6)


def hero_film(hero):
    """The hero of the home page: the <video> starts without its file.  css/aab.css gives it the still as background
    (the small one on phones), js/aab.js sets the film once the page has loaded, on screens from 768px up."""
    wrap = hero.select_one('.w-background-video')
    video = wrap.select_one('video')
    for s in video.find_all('source'):
        s.decompose()
    for k in ('style', 'autoplay'):
        if video.has_attr(k): del video[k]
    video['class'] = ['aab-hero-film']
    video['preload'] = 'none'
    video['data-aab-src'] = ASSET + HERO_FILM
    wrap['data-poster-url'] = ASSET + HERO_STILL
    wrap['data-video-urls'] = ASSET + HERO_FILM
    for img in wrap.select('noscript img'):
        img['src'] = ASSET + HERO_STILL
    hero_assets()


# ------------------------------------------------------------------ background pictures (set in css/aab.css)
BAND_SOURCE = 'images/69b2a15200bc2cb1d23eb0d0_Project-about-two-bg-2.webp'     # the template's file: 3840 x 1828, 392 KB
BAND = [('images/aab/expertise-bg-phone.webp', 0.9, 1100),      # (file, width / height kept from the left edge, height in px)
        ('images/aab/expertise-bg.webp', 1.35, 1200),
        ('images/aab/expertise-bg-wide.webp', None, 1219)]
PILL = 'images/aab/services4-pill.webp'                          # the small picture in the heading of the hero card
PILL_WIDTH = 171                                                 # it is shown 57px wide: three times that for sharp screens


def background_assets():
    """Lighter files for the two pictures that are CSS backgrounds.  Made once and then kept.
    The dark band of the About page ("We are the leader ...") has the template's sea picture behind it, set to cover
    the band from its top left corner.  Below 1440px the band is narrower than the picture's shape, so only the left
    part of the picture is ever seen: the band is at most 0.86 times as wide as high up to 767px and at most 1.29
    times from 768 to 1439px.  css/aab.css gives the first range the left 0.9 : 1 of the picture, the second the
    left 1.35 : 1 and wider screens all of it.  What is seen stays the same; if the band's content changes its
    height, check those two numbers again."""
    from PIL import Image
    if not all(os.path.isfile(f'{OUT}/{f}') for f, _, _ in BAND):
        with Image.open(f'{ROOT}/{BAND_SOURCE}') as im:
            im = im.convert('RGB')
            for f, shape, height in BAND:
                part = im if shape is None else im.crop((0, 0, min(im.width, round(im.height * shape)), im.height))
                part = part.resize((round(part.width * height / part.height), height), Image.LANCZOS, reducing_gap=3.0)
                part.save(f'{OUT}/{f}', 'WEBP', quality=58, method=6)
    with Image.open(f'{OUT}/{PILL}') as im:
        small = im.copy() if im.width > PILL_WIDTH else None
    if small is not None:
        small = small.resize((PILL_WIDTH, round(small.height * PILL_WIDTH / small.width)), Image.LANCZOS)
        small.save(f'{OUT}/{PILL}', 'WEBP', quality=82, alpha_quality=100, method=6)


# ------------------------------------------------------------------ scripts
# The scripts are fetched and run only after the main picture has been shown: until then the connection belongs to
# what the visitor is waiting to see, and a browser that is busy running scripts cannot paint.  (Fetching them from
# the start at low priority was tried: the first view then came about half a second later on a slow phone
# connection, because everything in flight shares the line.)
# Usually the page has finished loading by then (the pictures further down are fetched as they come into view and do
# not count).  The template's animations start what belongs to "the page has loaded" when the document tells them
# so - which it has already done.  So they are told again once the scripts are ready (jQuery runs what is handed to
# it in the order it came, so "tell" runs after the template's own start-up), and the template's own "look at the
# page again" is sent twice a little later, in case the first telling came at a bad moment.  Each animation starts
# once, however often it is told.  Without this the parts that animate in when a page opens would stay hidden until
# the visitor scrolls.
LOADER = '''<script type="text/javascript">
(function (d, w) {
var list = [%(list)s], begun = false;
function again() { d.dispatchEvent(new Event("IX2_PAGE_UPDATE")); }
function run() {
if (begun) return;
begun = true;
var late = d.readyState === "complete", left = list.length;
function done() {
if (--left) return;
var tell = function () {
w.setTimeout(function () {
if (d.readyState !== "complete") return;
d.dispatchEvent(new Event("readystatechange"));
if (late) w.dispatchEvent(new Event("load"));
}, 0);
w.setTimeout(again, 700);
w.setTimeout(again, 2500);
};
if (w.jQuery) w.jQuery(tell); else tell();
}
for (var i = 0; i < list.length; i++) {
var s = d.createElement("script");
s.src = list[i]; s.async = false; s.onload = s.onerror = done;
d.body.appendChild(s);
}
}
function shown() {
if (d.hidden || !w.requestAnimationFrame) return run();
w.requestAnimationFrame(function () { w.requestAnimationFrame(function () { w.setTimeout(run, 30); }); });
}
var all = d.querySelectorAll("[data-aab-first]"), el = null;
for (var i = 0; i < all.length; i++) if (!all[i].media || w.matchMedia(all[i].media).matches) { el = all[i]; break; }
if (!el) shown();
else if (el.tagName === "IMG") { if (el.complete) shown(); else { el.addEventListener("load", shown); el.addEventListener("error", shown); } }
else { var im = new Image(); im.onload = im.onerror = shown; im.src = el.href; }
w.setTimeout(run, 2500);
})(document, window);
</script>'''


def scripts(chunk, own):
    """What stands at the end of <body> in place of the template's <script src> list."""
    files = JS_FIRST + [f'js/{chunk}'] + [f'js/{n}' for n in own]
    return LOADER % {'list': ', '.join(f'"{ASSET}{f}"' for f in files)}


# ------------------------------------------------------------------ the template's animation data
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


_KEY = re.compile(r'(?:"([^"]+)"|([A-Za-z_$][\w$]*)):')
_TARGET = re.compile(r'id:"(?:[0-9a-f]{24}\|)?([0-9a-f]{8}-[0-9a-f-]{27}|[0-9a-f]{24})",appliesTo:"(\w+)"')


def _entries(lit):
    """[(key, 'key:{...}')] of an object literal whose values are object literals."""
    out, k = [], 1
    while k < len(lit) - 1:
        m = _KEY.match(lit, k)
        assert m, lit[k:k + 60]
        v = _literal(lit, m.end())
        out.append((m.group(1) or m.group(2), lit[k:m.end()] + v))
        k = m.end() + len(v)
        if lit[k] == ',':
            k += 1
    return out


def trim_animation_data(page_files):
    """Write js/site.aab.<hash>.js: the template's script (as patched by build.patch_js) without the triggers that have
    no element on any of this site's pages, and without the animations only those triggers start.
    A trigger is kept when the element it is attached to (data-w-id) is on one of the pages, or when it is a page
    trigger of a template page id one of the pages carries.  Returns (site path, kept, total)."""
    s = open(f'{OUT}/{JS_TEMPLATE}', encoding='utf-8').read()
    ids, wf_pages = set(), set()
    for f in page_files:
        h = open(f'{OUT}/{f}', encoding='utf-8').read()
        ids.update(re.findall(r'data-w-id="([^"]+)"', h))
        wf_pages.update(re.findall(r'data-wf-page="([^"]+)"', h))
    i = s.index('events:{"e-') + len('events:'); ev = _literal(s, i)
    j = s.index('actionLists:{', i + len(ev)) + len('actionLists:'); al = _literal(s, j)
    events, lists = _entries(ev), _entries(al)
    kept = []
    for key, text in events:
        t = _TARGET.findall(text)
        assert t, text[:200]
        if any((kind == 'ELEMENT' and el in ids) or (kind == 'PAGE' and el in wf_pages) for el, kind in t):
            kept.append((key, text))
    used = set()
    for key, text in kept:
        used.update(re.findall(r'actionListId:"([\w-]+)"', text))
    kept_lists = [(k, t) for k, t in lists if k in used]
    assert used <= {k for k, t in lists}, sorted(used - {k for k, t in lists})
    out = s[:i] + '{' + ','.join(t for k, t in kept) + '}' + s[i + len(ev):j] + '{' + ','.join(t for k, t in kept_lists) + '}' + s[j + len(al):]
    name = f'js/site.aab.{hashlib.sha256(out.encode("utf-8")).hexdigest()[:16]}.js'
    for old in os.listdir(f'{OUT}/js'):
        if re.fullmatch(r'site\.aab\.[0-9a-f]{16}\.js', old) and f'js/{old}' != name:
            os.remove(f'{OUT}/js/{old}')
    open(f'{OUT}/{name}', 'w', encoding='utf-8').write(out)
    for f in page_files:
        p = f'{OUT}/{f}'
        h = open(p, encoding='utf-8').read()
        h2 = re.sub(r'js/site\.aab\.(?:__HASH__|[0-9a-f]{16})\.js', name, h)
        if h2 != h:
            open(p, 'w', encoding='utf-8').write(h2)
    return name, len(kept), len(events), len(kept_lists), len(lists), len(s), len(out)


# ------------------------------------------------------------------ the style sheet
CSS_SOURCES = ['css/veltom.shared.7640c260e.css', 'css/aab.css']      # in this order: aab.css adds to the template's sheet


def styles(page_files):
    """Write the style sheets css/site.<hash>.css from CSS_SOURCES - one for each kind of page, with only the rules
    that kind can use, minified (styles.mjs) - and put their names into the pages.  Pages of one kind are those built
    on the same template page (data-wf-page).  Returns (number of sheets, bytes of the sources, smallest, largest)."""
    groups = {}
    for f in page_files:
        kind = re.search(r'data-wf-page="([^"]+)"', open(f'{OUT}/{f}', encoding='utf-8').read()).group(1)
        groups.setdefault(kind, []).append(f)
    scripts = sorted(f'js/{f}' for f in os.listdir(f'{OUT}/js') if f.endswith('.js') and f'js/{f}' != JS_TEMPLATE)
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as t:
        json.dump({'groups': groups, 'scripts': scripts, 'sheets': CSS_SOURCES}, t)
    try:
        r = subprocess.run(['node', f'{HERE}/styles.mjs', OUT, t.name], capture_output=True, text=True, cwd=HERE)
    finally:
        os.unlink(t.name)
    if r.returncode != 0:
        raise RuntimeError('The style sheets could not be made (run "npm install" in _build/).\n' + r.stdout[-1000:] + r.stderr[-3000:])
    made = json.loads(r.stdout.strip().splitlines()[-1])
    for kind, files in groups.items():
        for f in files:
            p = f'{OUT}/{f}'
            h = open(p, encoding='utf-8').read()
            h2 = re.sub(r'css/site\.(?:__HASH__|[0-9a-f]{16})\.css', made['files'][kind], h)
            if h2 != h:
                open(p, 'w', encoding='utf-8').write(h2)
    return len(made['sizes']), made['before'], min(made['sizes'].values()), max(made['sizes'].values())
