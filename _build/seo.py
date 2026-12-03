"""What a search engine reads and a visitor does not see: structured data in every page, and sitemap.xml.

Everything stated here is taken from what the pages show - company name, address, phone numbers and opening hours
from shared.py, titles and descriptions from the pages themselves, the dates of the news items from the live site -
so the two cannot drift apart.

    home            the company (LocalBusiness: address, phones, e-mail, opening hours, logo) and the site
    news items      Article with the dates the live site gave them
    every page      what kind of page it is and its breadcrumb trail (Home > Products and Services > ...)
"""
import datetime, hashlib, html, json, os, re
from core import DOMAIN, OUT, SRC, HERE, SITE_NAME

HOME = DOMAIN + '/'
BUSINESS = HOME + '#business'
WEBSITE = HOME + '#website'
DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']


# ------------------------------------------------------------------ the company
def _clock(h, m, half):
    h = int(h) % 12 + (12 if half == 'pm' else 0)
    return f'{h:02d}:{m}'


def opening_hours():
    """shared.HOURS (as shown in the footer and on the contact page) in schema.org form.  Rows that say 'Closed' are
    left out: a day without opening hours is a closed day."""
    import shared as S
    out = []
    for label, times in S.HOURS:
        days = []
        for part in re.split(r',| and ', label):
            part = part.strip()
            m = re.fullmatch(r'(\w+) to (\w+)', part)
            if m and m.group(1) in DAYS and m.group(2) in DAYS:
                days += DAYS[DAYS.index(m.group(1)):DAYS.index(m.group(2)) + 1]
            elif part in DAYS:
                days.append(part)
            elif part not in ('PH', ''):                        # PH: public holidays, which a weekly table cannot say
                raise ValueError(f'opening hours: cannot read the days in "{label}" (seo.opening_hours)')
        for t in times:
            if t.strip().lower() == 'closed':
                continue
            m = re.fullmatch(r'(\d+):(\d\d)(am|pm) - (\d+):(\d\d)(am|pm)', t.strip())
            if not m:
                raise ValueError(f'opening hours: cannot read the times in "{t}" (seo.opening_hours)')
            out.append({'@type': 'OpeningHoursSpecification', 'dayOfWeek': days if len(days) > 1 else days[0],
                        'opens': _clock(*m.group(1, 2, 3)), 'closes': _clock(*m.group(4, 5, 6))})
    return out


def business(full):
    """The company.  full: with address, phones and opening hours (home, about, contact); otherwise name and logo."""
    import shared as S
    b = {'@type': 'LocalBusiness' if full else 'Organization', '@id': BUSINESS, 'name': S.COMPANY, 'url': HOME,
         'logo': {'@type': 'ImageObject', 'url': f'{DOMAIN}/{S.LOGO_FULL[0]}', 'width': S.LOGO_FULL[1], 'height': S.LOGO_FULL[2]}}
    if full:
        street, place = S.ADDRESS[0].rstrip(',') + ', ' + S.ADDRESS[1].rstrip('.'), S.ADDRESS[2]
        m = re.fullmatch(r'(.+?), ([A-Z]{2}\d{4}), (.+)', place)        # 'Spg 114, KA3131, Kuala Belait'
        if not m:
            raise ValueError(f'address: cannot read "{place}" (seo.business)')
        b.update({'image': f'{DOMAIN}/images/aab/og-image.jpg', 'slogan': S.MOTTO,
                  'telephone': S.PHONES[0][1], 'faxNumber': '+' + re.sub(r'\D', '', S.FAX), 'email': S.EMAIL,
                  'address': {'@type': 'PostalAddress', 'streetAddress': f'{street}, {m.group(1)}', 'addressLocality': m.group(3),
                              'postalCode': m.group(2), 'addressCountry': 'BN'},
                  'contactPoint': [{'@type': 'ContactPoint', 'telephone': tel, 'contactType': 'customer service'} for _, tel in S.PHONES],
                  'openingHoursSpecification': opening_hours()})
    return b


# ------------------------------------------------------------------ one page
def trail(url, title):
    """[(name, url)] from Home down to this page: the menu items and product groups that are pages above it."""
    import shared as S
    names = {href: label for _, label, href in S.MENU}
    names.update({f'/products-and-services/{slug}': label for slug, label in S.CATEGORIES})
    out, parts = [('Home', '/')], url.strip('/').split('/')
    if url == '/':
        return out
    for k in range(1, len(parts)):
        up = '/' + '/'.join(parts[:k])
        if up in names:
            out.append((names[up], up))
    return out + [(title, url)]


def _live_dates(url):
    """(published, modified) of a page as the live site states them in its own structured data, or (None, None)."""
    p = f'{SRC}/pages{url}.html'
    if not os.path.isfile(p):
        return None, None
    h = open(p, encoding='utf-8', errors='replace').read()
    get = lambda k: (re.search(rf'"{k}"\s*:\s*"([0-9T:+-]+)"', h) or [None, None])[1]
    return get('datePublished'), get('dateModified')


def head(url, title, full_title, description, image, og_type):
    """The <script type="application/ld+json"> of a page, as one line for <head>."""
    if url == '/404':
        return ''
    here = DOMAIN + url
    graph = []
    if url == '/':
        kind = 'WebPage'
    elif url == '/about-us':
        kind = 'AboutPage'
    elif url == '/contact':
        kind = 'ContactPage'
    elif og_type == 'article':
        kind = 'WebPage'                                           # a product or service page, or a news item
    elif url == '/clients':
        kind = 'WebPage'
    else:
        kind = 'CollectionPage'                                    # products and services, a product group, the news list
    page = {'@type': kind, '@id': here + '#webpage', 'url': here, 'name': full_title, 'description': description, 'inLanguage': 'en',
            'isPartOf': {'@id': WEBSITE}, 'primaryImageOfPage': {'@type': 'ImageObject', 'url': image}}
    if url in ('/', '/about-us', '/contact'):
        page['about'] = {'@id': BUSINESS}
    crumbs = trail(url, title)
    if len(crumbs) > 1:
        page['breadcrumb'] = {'@id': here + '#breadcrumb'}
    graph.append(page)
    if url.startswith('/news-n-events/item/'):
        published, modified = _live_dates(url)
        article = {'@type': 'Article', '@id': here + '#article', 'headline': title, 'description': description, 'image': [image],
                   'mainEntityOfPage': {'@id': here + '#webpage'}, 'author': {'@id': BUSINESS}, 'publisher': {'@id': BUSINESS}, 'inLanguage': 'en'}
        if published:
            article['datePublished'] = published
            article['dateModified'] = modified or published
        graph.append(article)
    if len(crumbs) > 1:
        graph.append({'@type': 'BreadcrumbList', '@id': here + '#breadcrumb',
                      'itemListElement': [{'@type': 'ListItem', 'position': k + 1, 'name': name, 'item': DOMAIN + (u if u != '/' else '/')}
                                          for k, (name, u) in enumerate(crumbs)]})
    graph.append({'@type': 'WebSite', '@id': WEBSITE, 'url': HOME, 'name': SITE_NAME, 'publisher': {'@id': BUSINESS}, 'inLanguage': 'en'})
    graph.append(business(full=url in ('/', '/about-us', '/contact')))
    data = json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False).replace('</', '<\\/')
    return f'<script type="application/ld+json">{data}</script>'


# ------------------------------------------------------------------ sitemap.xml
def sitemap(pages):
    """Write sitemap.xml: every page with the day its content last changed.  _build/sitemap.json remembers, per page,
    a fingerprint of the text between <main> and </main> and that day, so a build that changes nothing changes no date.
    pages: [{'url', 'file'}] as in pages.json."""
    memo_file = f'{HERE}/sitemap.json'
    memo = json.load(open(memo_file, encoding='utf-8')) if os.path.isfile(memo_file) else {}
    today = datetime.date.today().isoformat()
    rows, new = [], {}
    for p in pages:
        if p['file'] == '404.html':
            continue
        h = open(f'{OUT}/{p["file"]}', encoding='utf-8').read()
        main = re.search(r'<main\b.*?</main>', h, re.S)
        text = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', main.group(0) if main else h))).strip()
        mark = hashlib.sha1(text.encode('utf-8')).hexdigest()[:12]
        was = memo.get(p['url'])
        day = was['changed'] if was and was['text'] == mark else today
        new[p['url']] = {'text': mark, 'changed': day}
        rows.append((p['url'], day))
    rows.sort(key=lambda r: (r[0].count('/') if r[0] != '/' else 0, r[0]))
    xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    xml += [f'  <url><loc>{html.escape(DOMAIN + u)}</loc><lastmod>{day}</lastmod></url>' for u, day in rows]
    open(f'{OUT}/sitemap.xml', 'w', encoding='utf-8').write('\n'.join(xml + ['</urlset>']) + '\n')
    json.dump(new, open(memo_file, 'w', encoding='utf-8'), indent=1, sort_keys=True)
    return len(rows)
