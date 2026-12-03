// Measures the box every picture is shown in, on every page, at a range of screen widths, and writes
// _build/pictures.json.  pictures.py reads that file to give each <img> files of the right size (srcset) and to tell
// the browser how wide the picture will be shown (sizes).
//
//     node _build/measure.cjs            (after: python3 _build/build.py)
//
// Run it again when a section's layout changes or pictures are added; then build once more.  A picture that is not in
// pictures.json is still converted to WebP, only not resized.  Needs Playwright with Chromium
// (npm install --no-save playwright && npx playwright install chromium); nothing else in the build needs it.
const fs = require('fs'), path = require('path'), http = require('http');
const { chromium } = require('playwright');

const ROOT = path.dirname(__dirname);
// The screen widths: both ends of each range between the template's breakpoints (479 / 767 / 991 / 1280 / 1440 / 1920)
// and common device widths in between (a section can also change its layout between two breakpoints).
const WIDTHS = [320, 360, 390, 412, 430, 479, 480, 540, 600, 680, 744, 767, 768, 820, 912, 991, 992, 1024, 1180, 1279, 1280, 1366, 1439, 1440, 1536, 1680, 1919, 1920, 2560];
const height = w => (w < 480 ? 800 : w < 992 ? 1024 : w < 1440 ? 800 : w < 2560 ? 1000 : 1440);
const RANK = { box: 0, width: 1, height: 2, natural: 3 };      // when a picture's box behaves differently from one width to the next, the freest kind counts
const RASTER = /\.(jpe?g|png|webp|avif)$/i;
// a picture pictures.py made: images/webp/<the source's path below images/>.<width>.<hash>.webp
const MADE = /^images\/webp\/(.+)\.\d+\.[0-9a-f]{6}\.webp$/;
// 24 x 8 px, stands in for a picture to see whether its box depends on the picture's own size
const PROBE = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABgAAAAICAYAAADjoT9jAAAAD0lEQVR42mNgGAWjYBQAAAMIAAEd8YG6AAAAAElFTkSuQmCC';

const TYPES = { html: 'text/html; charset=utf-8', css: 'text/css', js: 'application/javascript', svg: 'image/svg+xml', png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg',
    webp: 'image/webp', avif: 'image/avif', ico: 'image/x-icon', mp4: 'video/mp4', woff2: 'font/woff2', json: 'application/json' };
const server = http.createServer((req, res) => {
    let p = decodeURIComponent(new URL(req.url, 'http://x').pathname).replace(/^\/+/, '');
    let file = path.join(ROOT, p);
    if (!file.startsWith(ROOT)) { res.writeHead(403); return res.end(); }
    if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, 'index.html');
    if (!fs.existsSync(file)) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'content-type': TYPES[path.extname(file).slice(1).toLowerCase()] || 'application/octet-stream' });
    fs.createReadStream(file).pipe(res);
});

// runs in the page: every <img> with its box, then - with a stand-in picture of another size and shape - its box again
async function inPage(probe) {
    const first = img => { const r = img.getBoundingClientRect(); return r.top < innerHeight && r.bottom > 0 && r.left < innerWidth && r.right > 0; };
    const shown = img => { for (let e = img; e && e !== document.documentElement; e = e.parentElement) if (getComputedStyle(e).display === 'none') return false; return true; };
    const imgs = [...document.images].filter(i => !i.closest('noscript'));
    const rows = imgs.map(i => ({ src: i.getAttribute('src') || '', cls: i.getAttribute('class') || '', parent: i.parentElement.getAttribute('class') || '', lazy: i.getAttribute('loading') === 'lazy',
        first: first(i) && shown(i) && i.offsetWidth > 0 }));
    // everything loaded, also what is still waiting to come into view
    imgs.forEach(i => { i.loading = 'eager'; });
    await Promise.all(imgs.map(i => (i.complete ? null : new Promise(r => { i.addEventListener('load', r); i.addEventListener('error', r); setTimeout(r, 8000); }))));
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    imgs.forEach((i, n) => { const s = shown(i); Object.assign(rows[n], { w: s ? i.offsetWidth : 0, h: s ? i.offsetHeight : 0, fit: getComputedStyle(i).objectFit }); });
    // the stand-in goes in without the shape pictures.py writes into the tag of a picture whose height follows it
    // (style="aspect-ratio: ..."), so that such a picture shows as what it is
    for (const i of imgs) { i.style.aspectRatio = ''; i.removeAttribute('srcset'); i.removeAttribute('sizes'); i.src = probe; }
    await Promise.all(imgs.map(i => i.decode().catch(() => {})));
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    imgs.forEach((i, n) => {
        const r = rows[n]; if (!r.w) { r.kind = ''; return; }
        const dw = Math.abs(i.offsetWidth - r.w) > 1, dh = Math.abs(i.offsetHeight - r.h) > 1;
        // box: both sides set by the layout; width / height: that side is set, the other follows the picture's shape; natural: the picture's own size
        r.kind = !dw && !dh ? 'box' : dw && dh ? 'natural' : dh ? 'width' : 'height';
    });
    return rows;
}

(async () => {
    await new Promise(r => server.listen(0, '127.0.0.1', r));
    const base = 'http://127.0.0.1:' + server.address().port;
    const pages = JSON.parse(fs.readFileSync(path.join(__dirname, 'pages.json'), 'utf8')).map(p => p.file);
    const browser = await chromium.launch();
    const slots = {};
    for (let k = 0; k < WIDTHS.length; k++) {
        const w = WIDTHS[k];
        const ctx = await browser.newContext({ viewport: { width: w, height: height(w) }, deviceScaleFactor: 1, isMobile: w < 768, hasTouch: w < 768 });
        const queue = pages.slice();
        await Promise.all([0, 1, 2, 3].map(async () => {
            for (let file; (file = queue.shift()) !== undefined;) {
                const page = await ctx.newPage();
                await page.goto(base + '/' + file.replace(/index\.html$/, ''), { waitUntil: 'load' });
                await page.evaluate(() => document.fonts.ready);
                await page.waitForTimeout(400);                       // the scripts start after the first view is on screen
                const rows = await page.evaluate(inPage, PROBE);
                const dir = path.posix.dirname(file);
                for (const r of rows) {
                    if (!r.src || /^(data:|https?:)/.test(r.src)) continue;
                    let f = path.posix.normalize(path.posix.join(dir, decodeURIComponent(r.src.split('?')[0]))).replace(/^\/+/, '');
                    const m = MADE.exec(f); if (m) f = 'images/' + m[1];
                    if (!RASTER.test(f)) continue;
                    const key = [f, r.cls, r.parent].join('|');
                    const s = slots[key] || (slots[key] = { w: WIDTHS.map(() => 0), h: WIDTHS.map(() => 0), kind: 'box', fit: r.fit, first: false, pages: new Set() });
                    if (r.w > s.w[k] || (r.w === s.w[k] && r.h > s.h[k])) { s.w[k] = r.w; s.h[k] = r.h; }
                    if (r.kind && RANK[r.kind] > RANK[s.kind]) s.kind = r.kind;
                    if (r.first && !r.lazy) s.first = true;
                    s.pages.add(file);
                }
                await page.close();
            }
        }));
        await ctx.close();
        process.stderr.write(`${w}px `);
    }
    await browser.close(); server.close();
    const out = { note: 'Written by measure.cjs: the box of every picture at each screen width (0 = not shown). Read by pictures.py.', widths: WIDTHS, slots: {} };
    for (const key of Object.keys(slots).sort()) { const s = slots[key]; out.slots[key] = { kind: s.kind, fit: s.fit, first: s.first, w: s.w, h: s.h, pages: s.pages.size }; }
    // one slot per line: the file stays readable and its changes reviewable
    const lines = Object.entries(out.slots).map(([k, v]) => `    ${JSON.stringify(k)}: ${JSON.stringify(v)}`);
    fs.writeFileSync(path.join(__dirname, 'pictures.json'), `{\n  "note": ${JSON.stringify(out.note)},\n  "widths": ${JSON.stringify(WIDTHS)},\n  "slots": {\n${lines.join(',\n')}\n  }\n}\n`);
    console.log(`\n${Object.keys(out.slots).length} picture slots on ${pages.length} pages written to _build/pictures.json`);
})().catch(e => { console.error(e); process.exit(1); });
