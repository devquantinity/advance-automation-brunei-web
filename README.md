# Advance Automation Sdn Bhd – website

Static rebuild of <https://advanceautomationbrunei.com> on the Veltom template.
Every URL of the live site exists here under the same address.

## What is where

| Path | What it is |
| --- | --- |
| `index.html`, `404.html`, `about-us/`, `clients/`, `contact/`, `news-n-events/`, `products-and-services/` | **The site.** One folder per URL of the live site (`/about-us` is `about-us/index.html`), so the clean URLs work on any static host without rewrite rules. |
| `css/`, `js/`, `images/`, `fonts/`, `videos/`, `documents/` | Assets. `css/aab.css` and `js/aab.js` hold everything that is specific to this site; `images/aab/` holds Advance Automation's own pictures. |
| `css/site.<hash>.css`, `js/site.aab.<hash>.js`, `images/webp/` | **Made by the build** from the files above (see "Speed"). Do not edit them. |
| `sitemap.xml`, `robots.txt` | For search engines. `sitemap.xml` is written by the build. |
| `vercel.json`, `.vercelignore` | Hosting on Vercel: redirects of the old site's addresses, how long browsers keep files, what is not uploaded. |
| `_template/` | The Veltom demo pages. Design reference and the source of every section used on the site. **Not part of the site.** |
| `source-site/` | The scrape of the live site (pages, pictures, `CONTENT.md`). Source of every text and picture. **Not part of the site.** |
| `_build/` | The generator that assembles the pages. **Not part of the site.** |

## Preview

Links are root-relative (`/about-us`), so open the pages through a web server, not from the Finder:

```
python3 -m http.server 8000        # in this folder, then http://localhost:8000/
```

## How the pages are made

Each page is a sequence of sections taken unchanged from `_template/`, filled with the text and pictures of the
matching live page from `source-site/`. No section is designed from scratch and no copy is written: a template
section that has no real content to show is left out.

```
python3 _build/build.py            # writes every page (or: build.py home about …)
python3 _build/check.py            # links, assets, leftover template sample content
```

Needs Python 3 with `beautifulsoup4`, `html5lib`, `Pillow` 11.3 or newer (it reads the template's AVIF pictures) and
`numpy`, and Node with `npm install` run once in `_build/` (Prettier 3.3.3, the formatter behind
webformatter.com/html, with the same settings; PurgeCSS and csso for the style sheets).

The pages are generated files: a manual edit is overwritten by the next build. Change the source instead:

| To change | Edit |
| --- | --- |
| Menu, footer, phone numbers, e-mail addresses, address, opening hours | `_build/shared.py` (the structured data for search engines follows by itself) |
| Logo (navigation bar: `images/aab/aab-logo-wide.svg`, footer: `images/aab/aab-logo.svg`; the layout of the client's card, mark and Jawi from their original artwork) | the files; their names in `_build/shared.py`, their sizes in `css/aab.css` |
| Text the client asked to change on top of the live site's text | `_build/client_changes.py` |
| Pictures the client sent that the live site does not have | `_build/client_images/` (same paths as the live site's pictures), used from `_build/client_changes.py` |
| A picture | replace its source - `source-site/images/…` for a picture of the live site, `_build/client_images/…` for one the client sent, `images/…` for the template's own - and build: the files in `images/webp/` are made again |
| Which sections a page uses and what goes into them | `_build/pages.py` |
| Page list, certificate captions, banner pictures | `_build/site_data.py`, `BANNERS` in `_build/shared.py` |
| Spacing or styling of something specific to this site | `css/aab.css`, then build |
| How the live pages are read | `_build/aabcontent.py` |
| An old address that should lead somewhere | `redirects` in `vercel.json` |

## Pages and the template sections they use

| Page | Sections (template page they come from) |
| --- | --- |
| `/` | hero (home-two hero, already on home-one) · logo strip · experts-v3 · exterior band (service-two) · team cards (about-two) for the three certificates · solutions-v4 · about-v1 · complex-v1 counters · blog-v2 |
| `/about-us` | hero-v12 (blog) · experts-v3 (home-one) · about-v3 (about-two) · expertise-v2 (about-two) · complex-v1 counters (home-one) |
| `/products-and-services` | hero-v12 · support-v1 cards (about-three) |
| the 4 category pages | hero-v12 · capabilities-v1 (service-one) |
| the 19 product and service pages | hero-v12 (blog-post) · blog-information rich text (blog-post) |
| `/news-n-events` | hero-v12 · blog-v1 cards (blog) |
| the 8 news items | hero-v12 (blog-post) · blog-information · blog-v3 "Latest news" (blog-post) |
| `/clients` | hero-v12 · complex-v1 tiles (home-one) |
| `/contact` | hero-v12 · contact-v1 · contact-v2 (contact) |
| `404.html` | utility page (404) |

Navigation bar and footer are the template's, with the live site's menu and contact details. The bar is the template's
white version (the one on its 404 page) on every page.

## Speed

The build makes the pages light without changing what they show. Each step is explained at the top of its file.

| What | How | Where |
| --- | --- | --- |
| Pictures | every `<img>` gets WebP files as wide as it is shown (`images/webp/`), with `srcset` and `sizes` | `_build/pictures.py`, `_build/pictures.json` |
| Style sheets | one per kind of page, without the rules that kind cannot use, minified (`css/site.<hash>.css`) | `_build/styles.mjs` |
| Scripts | fetched and run once the first view is on screen; the template's script without the animation data of its other demo pages (`js/site.aab.<hash>.js`) | `_build/perf.py` |
| Font | Source Sans 3 from `fonts/`, not through Google's loader | `css/aab.css`, `_build/perf.py` |
| Home film | lighter copy (`videos/aab-hero.mp4`, needs `ffmpeg` to be made again), fetched after the page has loaded and only from 768px up; the first view is its still picture | `_build/perf.py`, `js/aab.js` |
| Files kept by browsers | a file whose name does not change is asked for with `?v=<fingerprint>`, so `vercel.json` can let browsers keep everything for a year | `_build/core.py`, `vercel.json` |

`_build/pictures.json` holds the box of every picture at each screen width. After a change to a section's layout or
new pictures, measure again and build once more (a picture that was not measured is converted but not resized; the
build lists those):

```
npm install --no-save playwright && npx playwright install chromium     # once, in _build/
node _build/measure.cjs
python3 _build/build.py
```

## Changes to the template's own files

- `js/site.schunk.ef3d838b12b5ed87.js` – four changes, described in the comment on its first line (interactions are
  no longer tied to one page, so a section animates on whichever page uses it; the logo strip keeps its pace with
  eleven logos; the "Our services" cards on the home page no longer react to hover - `js/aab.js` opens them one by
  one as the page scrolls, and on desktop they slide in together). The pages load a copy of it,
  `js/site.aab.<hash>.js`.
- `css/veltom.shared.7640c260e.css` – untouched. All additions are in `css/aab.css`. The pages load neither file
  directly but the sheets the build makes from the two.

## Going live

- The site is deployed by Vercel from this repository. `.vercelignore` keeps `_template/`, `_build/`,
  `source-site/` and this file off the web (`robots.txt` keeps search engines out of those folders if they are
  uploaded anyway). On another host, upload everything except those.
- `vercel.json`: addresses without a trailing slash or `.html`; the old site's leftover addresses that Google still
  lists (`/site/…`, `/index.php/…`, `…/itemlist/…`, the colour pages, `/component/…`) lead to the matching page; a
  visit to `www.` or `site.` leads to `advanceautomationbrunei.com`. For the last one those host names must be added
  to the Vercel project as domains. `/webmail` and `/cpanel` lead to `webmail.` and `cpanel.advanceautomationbrunei.com`
  on the mail server, where those addresses used to be answered.
- Links and canonical tags use the live site's addresses (`/about-us`, no trailing slash).
- `404.html` is picked up automatically by Vercel, Netlify or GitHub Pages; on Apache add
  `ErrorDocument 404 /404.html` to `.htaccess`.
- The contact form has no server behind it yet: it opens the visitor's mail program with the message addressed to
  `sales@advanceautomationbrunei.com` (`js/aab.js` composes it). To use a form handler, set `action` and `method`
  in `build_contact()` in `_build/pages.py` and take `data-aab-mail` away there.
- Copy is taken from the live site as it is, typing mistakes included (for example "devlivery", "Commiting",
  "Callibrates", "Equipmentm"). Correct them in `source-site/pages/` or on the live site and build again.
