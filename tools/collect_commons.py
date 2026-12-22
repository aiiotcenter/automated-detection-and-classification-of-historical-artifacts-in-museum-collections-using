"""Collect Creative Commons / public-domain photos of the five Istanbul monuments from Wikimedia Commons.

Downloads 960 px versions into data_raw/commons_istanbul/<class>/ and writes licence_log.csv with the
title, page, licence and author of every file, which the report's references need.

Usage: py -3 collect_commons.py [max_per_class] [Class=max ...]
"""
import csv
import html
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = 'https://commons.wikimedia.org/w/api.php'
UA = 'senior-project-dataset-collector/1.0 (academic project)'
OUT = r'C:\senior project\data_raw\commons_istanbul'
MAX_PER_CLASS = int(sys.argv[1]) if len(sys.argv) > 1 else 90
# Optional per-class caps, e.g. GalataKulesi=140, to top up classes after review.
CLASS_MAX = {a.split('=')[0]: int(a.split('=')[1]) for a in sys.argv[2:] if '=' in a}
MIN_YEAR = 2000          # skip old photographs, which look very different from modern video
THUMB_WIDTH = 960   # a standard Wikimedia thumbnail size; non-standard sizes are rate-limited hard

# Class name (same as the dataset) -> Commons categories that show the outside of the monument.
CATEGORIES = {
    'Ayasofya': ['Exterior of Hagia Sophia'],
    'GalataKulesi': ['Exterior of Galata Tower'],
    'KizKulesi': ["Maiden's Tower"],
    'Sultanahmet': ['Exterior of Sultan Ahmed I Mosque'],
    'TopkapiSarayi': ['Views of Topkapı Palace', 'Gate of Salutation (Topkapı Palace)',
                      'Towers and portal of Gate of Salutation (Topkapı Palace)',
                      'Exterior of the Palace Kitchens (Topkapı Palace)', 'Tower of Justice',
                      'Topkapı Palace Gülhane Park side'],
}
# Subcategories and file titles containing these words are skipped: interiors, artwork, maps, old prints.
EXCLUDE = re.compile(r'interior|inside|ceiling|mosaic|in art|history|historical|views from|video|map|plan|'
                     r'drawing|painting|engraving|postcard|illustration|detail|inscription|calligraph|'
                     r'tile|lithograph|watercolou?r|model|stamp|coin|banknote|\b1[0-9]{3}\b', re.I)
LICENCE_OK = re.compile(r'^(CC BY|CC BY-SA|CC0|Public domain)', re.I)


def fetch(url, timeout=120):
    """GET a URL, waiting and retrying when Wikimedia asks us to slow down (HTTP 429 or 503)."""
    for attempt in range(8):
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503):
                raise
            wait = int(e.headers.get('Retry-After') or 0) or min(120, 10 * 2 ** attempt)
            print(f'    server busy (HTTP {e.code}), waiting {wait}s')
            time.sleep(wait)
    raise RuntimeError(f'Gave up after repeated rate limiting: {url}')


def api(**params):
    params.update(format='json')
    time.sleep(1.0)
    return json.loads(fetch(API + '?' + urllib.parse.urlencode(params), timeout=60))


def subcategories(cat):
    data = api(action='query', list='categorymembers', cmtitle='Category:' + cat, cmtype='subcat', cmlimit=200)
    return [m['title'][len('Category:'):] for m in data.get('query', {}).get('categorymembers', [])]


def files_in(cat):
    """Yield (title, imageinfo) for every file in a category, following continuation."""
    params = dict(action='query', generator='categorymembers', gcmtitle='Category:' + cat, gcmtype='file',
                  gcmlimit=50, prop='imageinfo', iiprop='url|mime|size|extmetadata', iiurlwidth=THUMB_WIDTH)
    while True:
        data = api(**params)
        for page in data.get('query', {}).get('pages', {}).values():
            if page.get('imageinfo'):
                yield page['title'], page['imageinfo'][0]
        if 'continue' not in data:
            break
        params.update(data['continue'])
        time.sleep(0.2)


def meta(info, key):
    value = info.get('extmetadata', {}).get(key, {}).get('value', '')
    return html.unescape(re.sub(r'<[^>]+>', '', str(value))).strip()


def main():
    random.seed(42)
    os.makedirs(OUT, exist_ok=True)
    log_path = os.path.join(OUT, 'licence_log.csv')
    rows = []
    for cls, cats in CATEGORIES.items():
        # Each listed category plus its subcategories (one level), minus excluded ones.
        all_cats = []
        for cat in cats:
            all_cats.append(cat)
            all_cats += [s for s in subcategories(cat) if not EXCLUDE.search(s)]
        candidates, seen = [], set()
        for cat in all_cats:
            for title, info in files_in(cat):
                if title in seen or EXCLUDE.search(title):
                    continue
                seen.add(title)
                if info.get('mime') != 'image/jpeg' or info.get('width', 0) < 800:
                    continue
                licence = meta(info, 'LicenseShortName')
                if not LICENCE_OK.match(licence) or 'NC' in licence or 'ND' in licence:
                    continue
                year = re.search(r'(1[89]\d\d|20\d\d)', meta(info, 'DateTimeOriginal'))
                if year and int(year.group(1)) < MIN_YEAR:
                    continue
                candidates.append((title, info, licence, cat))
        random.shuffle(candidates)
        picked = candidates[:CLASS_MAX.get(cls, MAX_PER_CLASS)]
        print(f'{cls}: {len(all_cats)} categories, {len(candidates)} usable files, downloading {len(picked)}')
        os.makedirs(os.path.join(OUT, cls), exist_ok=True)
        for i, (title, info, licence, cat) in enumerate(picked, 1):
            name = f'{cls}_commons_{i:03d}.jpg'
            dest = os.path.join(OUT, cls, name)
            if not os.path.exists(dest):
                data = fetch(info.get('thumburl') or info['url'])
                with open(dest, 'wb') as f:
                    f.write(data)
                time.sleep(1.5)
                if i % 10 == 0:
                    print(f'    {cls}: {i}/{len(picked)} downloaded', flush=True)
            rows.append({'file': f'{cls}/{name}', 'class': cls, 'commons_title': title,
                         'page': info.get('descriptionurl', ''), 'licence': licence,
                         'author': meta(info, 'Artist')[:200], 'category': cat})
    with open(log_path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f'Done. {len(rows)} files. Licence log: {log_path}')


if __name__ == '__main__':
    main()
