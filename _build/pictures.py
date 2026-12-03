"""Lighter pictures.  Every <img> of a page gets WebP files made from its picture, as wide as the picture is shown.

    pictures.json   written by measure.cjs: for every picture the box it is shown in at each screen width.
    images/webp/    the files made here: <the source's path below images/>.<width>.<hash>.webp
                    (the hash is of the source file, so a replaced picture gets new files and the old ones can be
                    cached by browsers for good; files no page uses any more are removed by a full build).

What a page gets depends on how its layout treats the picture (the "kind" in pictures.json):

    box, width      the layout sets the width.  The <img> gets a srcset - the widths the measured boxes ask for, for
                    plain and for sharp (2x) screens - and a sizes attribute that says how wide the picture is shown
                    at each screen width, so a browser can pick the smallest file that is sharp enough.
                    (Not sizes="auto": browsers that know it then stop taking the height of a picture from its
                    shape, which changes the layout wherever no height is set.)
    natural         the picture is shown in its own size, so its size must not change: same size, as WebP.
    not measured    like natural (and listed at the end of the build: run measure.cjs).

The source pictures stay where they are and are never changed; the pages simply no longer load them.  Nothing here
changes the layout: a picture only ever gets a file of its own shape.

    python3 _build/pictures.py        makes the files the pages ask for that are missing (after a build they all exist)
"""
import hashlib, json, math, os, re, sys
from html.parser import HTMLParser
from urllib.parse import unquote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import ASSET, OUT, ROOT

FOLDER = 'images/webp'
VERSION = '2'                       # goes into every hash: change it to have all files made again (new quality rules)
MAX_WIDTH = 2560                    # no file is made wider than this
STEP = 1.25                         # a box is served by a file at most this much wider than it asks for
SCAN = 1.5                          # a PNG - a scan, a logo, a drawing - is asked for this much wider than its box (see extra())
COMMON = {1366: (1,), 412: (1.75, 2)}       # screen width: pixels per CSS px - the screens that get a file of exactly their size
                                            # (1.75 is the phone PageSpeed Insights tests with, 2 what most phones have at least)
RANGES = [479, 767, 991, 1279, 1439, 1919]      # upper ends of the template's layout ranges (its CSS breakpoints)
SOURCES = ('jpg', 'jpeg', 'png', 'webp', 'avif')
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}

USED = set()                        # files the pages written in this run refer to
UNMEASURED = set()                  # pictures that are not in pictures.json
_plan = _by_file = None
_size, _hash, _widths = {}, {}, {}


def plan():
    global _plan, _by_file
    if _plan is None:
        p = f'{HERE}/pictures.json'
        _plan = json.load(open(p, encoding='utf-8')) if os.path.isfile(p) else {'widths': [], 'slots': {}}
        _by_file = {}
        for key, slot in _plan['slots'].items():
            _by_file.setdefault(key.split('|')[0], []).append(slot)
    return _plan


def where(file):
    """The file a source picture is read from: the site's file, or - when a picture of the live site has not been
    copied into images/aab/ yet (richtext.copy_images does that at the end of a build) - its file in source-site/."""
    p = f'{ROOT}/{file}'
    if not os.path.isfile(p):
        import richtext
        p = richtext.COPIED.get(file, p)
    return p


# ------------------------------------------------------------------ what a box asks for
def natural(file):
    """(width, height) of a source picture, as a browser shows it."""
    if file not in _size:
        from PIL import Image, ImageOps
        with Image.open(where(file)) as im:
            _size[file] = ImageOps.exif_transpose(im).size
    return _size[file]


def shown(slot, i, shape):
    """How wide (CSS px) the picture has to be for the box it has at screen width number i.  shape = width / height.
    A picture that covers a box of another shape is cut, so it is drawn wider than the box: it gets the width it is
    drawn at, so that it stays sharp - up to twice the width of the box, which is enough for the few pictures that
    are cut more than that (backgrounds behind a dark layer, of which a phone shows a narrow strip).
    The banner at the top of a page is the exception: it is what a visitor waits for, and it keeps the width of the
    box, as in the template."""
    w, h = slot['w'][i], slot['h'][i]
    if not w:
        return 0
    drawn = h * shape
    if slot['fit'] == 'contain':
        return drawn if drawn < 0.97 * w else w
    if slot['fit'] == 'cover' and not slot['first'] and drawn > 1.03 * w:      # (a pixel of rounding is not a cut)
        return min(drawn, 2 * w)
    return w


def _term(points):
    """The width of a picture within one layout range as CSS - '1px' (not shown), '250px', '93vw' or
    'calc(46.2vw - 12px)' - and the same as a function of the screen width.  points = [(screen width, picture width)]
    measured in that range.  Where the layout changes inside the range, so that no straight line fits, the term is
    whichever of 'so many vw' and 'so many px' stays closest above all of the points."""
    pts = [(v, s) for v, s in points if s]
    if not pts:
        return '1px', (lambda v: 1.0)
    (v1, s1), (v2, s2) = pts[0], pts[-1]
    a = (s2 - s1) / (v2 - v1) if v2 > v1 else 0
    b = s1 - a * v1
    px, vw = math.ceil(max(s for v, s in pts)), math.ceil(max(s / v for v, s in pts) * 1000) / 10
    fixed, fluid = (f'{px}px', lambda v: float(px)), (f'{vw:g}vw', lambda v: vw * v / 100)
    if all(abs(a * v + b - s) <= max(2, 0.015 * s) for v, s in pts):
        if abs(a) < 0.004:
            return fixed
        if abs(b) < 6:
            return fluid
        a, b = round(a * 100, 1), round(b)
        return f'calc({a:.1f}vw {"+" if b >= 0 else "-"} {abs(b)}px)', (lambda v: a * v / 100 + b)
    return fixed if sum(px - s for v, s in pts) <= sum(vw * v / 100 - s for v, s in pts) else fluid


def extra(file):
    """How much wider than its box a picture is asked for.  A PNG holds writing and fine lines (the certificates, the
    logos, the accreditation badge): made exactly as wide as its box it turns soft, so the page asks for a file SCAN
    times as wide and the browser scales it down, which keeps it as crisp as the original was.  (The sizes attribute
    then says SCAN times the width of the box.  It only chooses the file: the layout sets the size of these boxes.)"""
    return SCAN if file.lower().endswith('.png') else 1


def terms(slot, shape, more=1):
    """[(upper end of a layout range or None for the widest, the width of the picture there as CSS, as a function)]
    more: see extra()."""
    W = plan()['widths']
    need = [more * shown(slot, i, shape) for i in range(len(W))]
    out, lo = [], 0
    for hi in RANGES + [None]:
        text, fn = _term([(W[i], need[i]) for i in range(len(W)) if W[i] > lo and (hi is None or W[i] <= hi)])
        if out and out[-1][1] == text:
            out[-1] = (hi, text, fn)
        else:
            out.append((hi, text, fn))
        lo = hi
    return out


def sizes(slot, shape, more=1):
    """The sizes attribute: the width of the picture in each of the template's layout ranges."""
    return ', '.join(text if hi is None else f'(max-width: {hi}px) {text}' for hi, text, fn in terms(slot, shape, more))


def widths(file):
    """The widths (px) to make of a source picture.  A browser multiplies what sizes says for its screen width by its
    pixels per CSS px and takes the narrowest file that is at least that wide.  So: first exactly what the most
    common screens will ask for (COMMON: a 1366px laptop, a 412px phone); then, for every other measured screen
    width, plain and 2x, a file wherever none of the files so far is at most STEP wider than what is asked for.
    Never wider than the picture."""
    if file not in _widths:
        W = plan()['widths']
        nw, nh = natural(file)
        top = min(nw, MAX_WIDTH)
        fit = lambda t: top if t > top / 1.04 else max(32, math.ceil(t - 1e-6))
        first, rest = set(), set()
        for slot in _by_file.get(file, []):
            if slot['kind'] == 'natural':
                continue
            ranges = terms(slot, nw / nh, extra(file))
            for i, v in enumerate(W):
                if not slot['w'][i]:
                    continue
                s = next(fn for hi, text, fn in ranges if hi is None or v <= hi)(v)
                rest.update((fit(s), fit(2 * s)))
                first.update(fit(s * d) for d in COMMON.get(v, ()))
        out = sorted(first)
        out = [t for k, t in enumerate(out) if k == len(out) - 1 or out[k + 1] > t * 1.04]      # near-doubles: the wider one
        for t in sorted(rest, reverse=True):
            if not any(t / 1.05 <= c <= t * STEP for c in out):
                out.append(t)
        _widths[file] = sorted(out)
    return _widths[file]


# ------------------------------------------------------------------ making the files
def file_hash(file):
    if file not in _hash:
        h = hashlib.sha1(VERSION.encode())
        h.update(open(where(file), 'rb').read())
        _hash[file] = h.hexdigest()[:6]
    return _hash[file]


def path_of(file, width):
    return f'{FOLDER}/{file[len("images/"):]}.{width}.{file_hash(file)}.webp'


def _webp(im, **kw):
    import io
    b = io.BytesIO()
    im.save(b, 'WEBP', method=6, **kw)
    return b.getvalue()


def encode(im, drawing):
    """WebP bytes of a picture, within a sixth of a byte per pixel where the quality steps allow it (what Lighthouse
    expects of a well compressed picture).
    A photograph: quality 78 for a small file, less for a large one (a large file is for sharp screens, where one
    pixel of it is half a pixel or less of the layout), then down in steps of 6 until it fits, at most three steps.
    A PNG - logos, scans, drawings: without loss when that costs little more than with, else at a high quality that
    keeps writing and edges clean."""
    px = im.width * im.height
    budget = px / 6 + 4096
    if drawing:
        exact = _webp(im, lossless=True, quality=90)
        for q in (88, 82, 76):
            data = _webp(im, quality=q, alpha_quality=100)
            if q == 88 and len(exact) <= len(data) * 1.15:
                return exact
            if len(data) <= budget:
                break
        return data
    first = 78 if px <= 300_000 else 74 if px <= 800_000 else 68 if px <= 1_800_000 else 62
    for q in range(first, first - 19, -6):
        data = _webp(im, quality=q)
        if len(data) <= budget:
            break
    return data


_open = [None, None]                 # the source picture last read, kept for the next width


def _source(file):
    if _open[0] != file:
        from PIL import Image, ImageOps, ImageCms
        with Image.open(where(file)) as im:
            im = ImageOps.exif_transpose(im)
            icc = im.info.get('icc_profile')
            alpha = im.mode in ('RGBA', 'LA', 'PA') or 'transparency' in im.info
            im = im.convert('RGBA' if alpha else 'RGB')
            if icc:                                             # colours as the browser showed the source: in sRGB
                try:
                    import io
                    im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile('sRGB'), outputMode=im.mode)
                except Exception:
                    pass
        _open[:] = [file, im]
    return _open[1]


def make(file, width):
    """The site path of <file> as WebP, <width> px wide; the file is made if it does not exist yet."""
    dst = path_of(file, width)
    USED.add(dst)
    if os.path.isfile(f'{OUT}/{dst}'):
        return dst
    from PIL import Image
    im = _source(file)
    if width < im.width:
        im = im.resize((width, max(1, round(im.height * width / im.width))), Image.LANCZOS, reducing_gap=3.0)
    data = encode(im, drawing=file.lower().endswith('.png'))
    os.makedirs(os.path.dirname(f'{OUT}/{dst}'), exist_ok=True)
    open(f'{OUT}/{dst}', 'wb').write(data)
    return dst


def same_size(file):
    """<file> as WebP in its own size - or None when that would not be lighter by at least a tenth."""
    if file.rsplit('.', 1)[-1].lower() not in ('jpg', 'jpeg', 'png'):
        return None
    dst = make(file, natural(file)[0])
    if os.path.getsize(f'{OUT}/{dst}') > 0.9 * os.path.getsize(where(file)):
        USED.discard(dst)
        return None
    return dst


# ------------------------------------------------------------------ the pages
class _Scan(HTMLParser):
    """Every <img> of a piece of markup: where its tag stands, the tag as written, its attributes, its parent's class."""
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.open, self.imgs = [], []

    def handle_starttag(self, tag, attrs):
        if tag == 'img':
            if not any(t == 'noscript' for t, c in self.open):
                self.imgs.append((self.getpos(), self.get_starttag_text(), dict(attrs), self.open[-1][1] if self.open else ''))
        elif tag not in VOID:
            self.open.append((tag, dict(attrs).get('class') or ''))

    def handle_startendtag(self, tag, attrs):
        if tag == 'img':
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        for k in range(len(self.open) - 1, -1, -1):
            if self.open[k][0] == tag:
                del self.open[k:]
                break


def _without(tag, *names):
    for n in names:
        tag = re.sub(rf'\s+{n}="[^"]*"', '', tag)
    return tag


def _with_src(tag, src, more=''):
    new, n = re.subn(r'(\s)src="[^"]*"', lambda m: f'{m.group(1)}src="{src}"{more}', tag, count=1)
    assert n == 1, tag
    return new


def _rewrite(tag, attrs, parent):
    src = attrs.get('src') or ''
    if not src.startswith(ASSET + 'images/'):
        return tag
    file = unquote(src[len(ASSET):])
    if file.startswith(FOLDER + '/') or file.rsplit('.', 1)[-1].lower() not in SOURCES or not os.path.isfile(where(file)):
        return tag
    key = '|'.join((file, attrs.get('class') or '', parent))
    slot = plan()['slots'].get(key)
    if slot is None:
        UNMEASURED.add(key)
    if slot is None or slot['kind'] == 'natural' or not any(slot['w']):
        if attrs.get('srcset'):
            return tag
        dst = same_size(file)
        return tag if dst is None else _with_src(tag, ASSET + dst)
    ws = widths(file)
    made = [(w, make(file, w)) for w in ws]
    nw, nh = natural(file)
    default = max([m for m in made if m[0] <= 1366] or made[:1])[1]         # for whatever does not read srcset
    more = f' srcset="{", ".join(f"{ASSET}{p} {w}w" for w, p in made)}" sizes="{sizes(slot, nw / nh, extra(file))}"'
    tag = _with_src(_without(tag, 'srcset', 'sizes'), ASSET + default, more)
    if slot['kind'] == 'width':
        # the height of this box follows the picture's shape.  A resized file is a fraction of a pixel off that shape
        # (its height is a whole number), which would move what stands below it: the box keeps the source's shape.
        shape = f'aspect-ratio: {nw} / {nh}'
        if attrs.get('style'):
            tag = re.sub(r'(\sstyle="[^"]*?);?\s*"', lambda m: f'{m.group(1)}; {shape}"', tag, count=1)
        else:
            tag = _with_src(tag, ASSET + default, f'{more} style="{shape}"')
    return tag


def optimise(body):
    """The markup of a page (asset paths start with the ASSET placeholder) with its pictures replaced as described above."""
    plan()
    scan = _Scan()
    scan.feed(body)
    scan.close()
    starts = [0]
    for line in body.split('\n')[:-1]:
        starts.append(starts[-1] + len(line) + 1)
    out, last = [], 0
    for (line, col), tag, attrs, parent in scan.imgs:
        at = starts[line - 1] + col
        assert body[at:at + len(tag)] == tag
        out += [body[last:at], _rewrite(tag, attrs, parent)]
        last = at + len(tag)
    out.append(body[last:])
    return ''.join(out)


def tidy(page_files):
    """After a full build: remove the files in images/webp/ that no page refers to any more.  Returns how many."""
    used = set()
    for f in page_files:
        used.update(re.findall(r'images/webp/[^"\s,)]+\.webp', open(f'{OUT}/{f}', encoding='utf-8').read()))
    n = 0
    for d, _, files in os.walk(f'{OUT}/{FOLDER}', topdown=False):
        for f in files:
            p = os.path.relpath(os.path.join(d, f), OUT).replace(os.sep, '/')
            if p not in used:
                os.remove(os.path.join(d, f)); n += 1
        if not os.listdir(d):
            os.rmdir(d)
    return n


def report():
    """One line for the end of the build."""
    n = size = 0
    for d, _, files in os.walk(f'{OUT}/{FOLDER}'):
        n += len(files); size += sum(os.path.getsize(os.path.join(d, f)) for f in files)
    return f'{n} pictures in {FOLDER}/ ({size / 1048576:.1f} MB)'


if __name__ == '__main__':
    # make what the pages ask for and is not there (the name of a file says what it is made of)
    pages = [p['file'] for p in json.load(open(f'{HERE}/pages.json'))]
    missing = set()
    for f in pages:
        for p in re.findall(r'images/webp/[^"\s,)]+\.webp', open(f'{OUT}/{f}', encoding='utf-8').read()):
            if not os.path.isfile(f'{OUT}/{p}'):
                missing.add(p)
    for p in sorted(missing):
        m = re.fullmatch(rf'{FOLDER}/(.+)\.(\d+)\.([0-9a-f]{{6}})\.webp', p)
        file = 'images/' + m.group(1)
        if file_hash(file) != m.group(3):
            print('the source picture has changed since the pages were built (build again):', file)
            continue
        make(file, int(m.group(2)))
    print(f'{len(missing)} missing pictures made; ' + report())
