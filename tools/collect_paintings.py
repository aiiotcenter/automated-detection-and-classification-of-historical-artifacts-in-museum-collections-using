"""Collect free-licence photos from Wikimedia Commons and Openverse.
Two collections: 'paintings' (five famous paintings, Pdata) and 'artifacts' (five Turkish museum artifacts, Tdata3).

Commons: walks each painting's category and its subcategories (2 levels), skipping details, copies,
derivative works, tiles and sketches. Keeps JPEGs >= 600 px with a free licence (CC BY, CC BY-SA, CC0,
public domain) and downloads the 960 px version.
Openverse (api.openverse.org): adds Creative Commons photos, mostly from Flickr, when Commons has too few.
NoDerivatives (ND) licences are skipped. Photos are resized to 960 px wide.

Files go to data_raw/commons_paintings/<class>/ and licence_log.csv lists title, page, licence and author
of every file for the report's references.

Usage:
    py -3 -I collect_paintings.py count         # only count usable Commons files per class
    py -3 -I collect_paintings.py download 200  # download up to 200 per class (Commons first, then Openverse)
    py -3 -I collect_paintings.py download 400 artifacts   # same for the Turkish museum artifacts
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
from io import BytesIO

sys.stdout.reconfigure(encoding='utf-8')   # titles contain non-English letters
API = 'https://commons.wikimedia.org/w/api.php'
UA = 'senior-project-dataset-collector/1.0 (academic project)'
THUMB_WIDTH = 960
# Which collection to work on: 'paintings' (Pdata) or 'artifacts' (Tdata3, Turkish museum artifacts).
# Chosen by the 3rd command-line argument; the default is 'paintings'.
SET = sys.argv[3] if len(sys.argv) > 3 else 'paintings'
assert SET in ('paintings', 'artifacts'), SET
OUT = {'paintings': r'C:\senior project\data_raw\commons_paintings',
       'artifacts': r'C:\senior project\data_raw\commons_artifacts'}[SET]

if SET == 'paintings':
    CATEGORIES = {
        'MonaLisa': ['Mona Lisa'],
        'StarryNight': ['The Starry Night by van Gogh'],
        'NightWatch': ['The Night Watch by Rembrandt'],
        'LastSupper': ['Last Supper by Leonardo da Vinci'],
        'BirthOfVenus': ['The Birth of Venus (Botticelli)'],
    }
    OPENVERSE = {
        'MonaLisa': ['mona lisa louvre'],
        'StarryNight': ['starry night moma', 'starry night van gogh'],
        'NightWatch': ['night watch rijksmuseum'],
        'LastSupper': ['last supper leonardo', 'cenacolo vinciano'],
        'BirthOfVenus': ['birth of venus uffizi', 'birth of venus botticelli'],
    }
    # Skip subcategories and files that are not a view of the whole original painting.
    EXCLUDE = re.compile(r'detail|tile|cop(y|ies)|derivative|works based|parod|replica|sketch|stud(y|ies)|'
                         r'drawing|engraving|print|stamp|coin|banknote|poster|fan art|graffiti|mural|cosplay|'
                         r'costume|film|premiere|reconstruct|x-ray|infrared|ultraviolet|reflectogra|crop|'
                         r'animation|3d|lego|cake|tattoo|statue|sculpture|mosaic|pastiche|homage|caricature|'
                         r'meme|smile|given name|rosa |street|promenade|esplanade|ship|book|cover', re.I)
else:
    # Turkish museum artifacts: Istanbul Archaeological Museums and Hagia Sophia.
    # The three Istanbul sarcophagi (Alexander, Mourning Women, Sidamara) were tried first and dropped: almost all
    # free photos are close-ups of the carvings, so fewer than 100 whole-object photos per class were available.
    CATEGORIES = {
        'IshtarGatePanel': ['Fragments of the Ishtar Gate (Istanbul Archaeological Museums)'],
        'DeesisMosaic': ['Deesis mosaic (Hagia Sophia)'],
        'ZoeMosaic': ['Hagia Sophia (Istanbul) - Empress Zoe mosaic'],
        'ObeliskOfTheodosius': ['Obelisk of Theodosius'],
        'MedusaHead': ['Upside down Gorgoneion in the Basilica Cistern'],
    }
    OPENVERSE = {
        'IshtarGatePanel': ['ishtar gate lion istanbul', 'ishtar gate lion', 'ishtar gate bull', 'ishtar gate dragon'],
        'DeesisMosaic': ['hagia sophia deesis mosaic', 'deesis mosaic'],
        'ZoeMosaic': ['empress zoe mosaic', 'zoe mosaic hagia sophia'],
        'ObeliskOfTheodosius': ['obelisk theodosius', 'obelisk of theodosius istanbul', 'egyptian obelisk hippodrome'],
        'MedusaHead': ['medusa basilica cistern', 'medusa head cistern istanbul'],
    }
    # Skip replicas, copies, drawings and the close-up categories of the obelisk's pedestal reliefs.
    EXCLUDE = re.compile(r'cop(y|ies)|derivative|replica|coloured|colored|reconstruct|sketch|drawing|engraving|'
                         r'print|stamp|coin|banknote|poster|lego|cake|tattoo|book|cover|souvenir|plaster cast|'
                         r' face - |pedestal|in art', re.I)
OV_LICENCES = 'by,by-sa,cc0,pdm,by-nc,by-nc-sa'
LICENCE_OK = re.compile(r'^(CC BY|CC BY-SA|CC0|Public domain|PD)', re.I)


def fetch(url, timeout=120):
    for attempt in range(8):
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503):
                raise
            wait = int(e.headers.get('Retry-After') or 0) or min(120, 10 * 2 ** attempt)
            print(f'    server busy (HTTP {e.code}), waiting {wait}s', flush=True)
            time.sleep(wait)
        except (TimeoutError, ConnectionError, urllib.error.URLError) as e:   # network hiccup: retry
            if attempt >= 3:
                raise
            print(f'    network error ({e}), retrying', flush=True)
            time.sleep(15)
    raise RuntimeError(f'Gave up after repeated rate limiting: {url}')


def api(**params):
    params.update(format='json')
    time.sleep(1.5)
    return json.loads(fetch(API + '?' + urllib.parse.urlencode(params), timeout=60))


def subcategories(cat):
    data = api(action='query', list='categorymembers', cmtitle='Category:' + cat, cmtype='subcat', cmlimit=200)
    return [m['title'][len('Category:'):] for m in data.get('query', {}).get('categorymembers', [])]


def files_in(cat):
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


def meta(info, key):
    value = info.get('extmetadata', {}).get(key, {}).get('value', '')
    return html.unescape(re.sub(r'<[^>]+>', '', str(value))).strip()


def candidates_for(cls):
    """Usable Commons files for one class: (title, imageinfo, licence, category)."""
    cats, frontier = [], list(CATEGORIES[cls])
    for depth in range(3):                      # the category itself + 2 levels of subcategories
        nxt = []
        for c in frontier:
            if c in cats:
                continue
            cats.append(c)
            if depth < 2:
                nxt += [s for s in subcategories(c) if not EXCLUDE.search(s)]
        frontier = nxt
    found, seen = [], set()
    for cat in cats:
        for title, info in files_in(cat):
            if title in seen or EXCLUDE.search(title):
                continue
            seen.add(title)
            if info.get('mime') != 'image/jpeg' or min(info.get('width', 0), info.get('height', 0)) < 600:
                continue
            licence = meta(info, 'LicenseShortName')
            if not LICENCE_OK.match(licence) or 'NC' in licence or 'ND' in licence:
                continue
            found.append((title, info, licence, cat))
    return cats, found


def openverse_candidates(cls):
    """Openverse search results for one class (anonymous access: 20 per page, 240 results maximum per query)."""
    found, seen = [], set()
    for q in OPENVERSE[cls]:
        for page in range(1, 13):
            url = 'https://api.openverse.org/v1/images/?' + urllib.parse.urlencode(
                {'q': q, 'license': OV_LICENCES, 'page_size': 20, 'page': page})
            try:
                data = json.loads(fetch(url, timeout=60))
            except urllib.error.HTTPError:
                break
            time.sleep(2)
            for r in data.get('results', []):
                if r['id'] in seen or EXCLUDE.search(r.get('title') or ''):
                    continue
                seen.add(r['id'])
                found.append(r)
            if page >= data.get('page_count', 0):
                break
    return found


def save_resized(data, dest):
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(BytesIO(data))).convert('RGB')
    if min(im.size) < 400:
        return False
    if im.width > THUMB_WIDTH:
        im = im.resize((THUMB_WIDTH, round(im.height * THUMB_WIDTH / im.width)))
    im.save(dest, quality=92)
    return True


LOG_FIELDS = ['file', 'class', 'source', 'title', 'page', 'licence', 'author']


def write_log(rows):
    """Write the licence log, keeping rows of files from earlier runs. Called after every file, so stopping
    the script never loses licence records."""
    path = os.path.join(OUT, 'licence_log.csv')
    old = list(csv.DictReader(open(path, encoding='utf-8'))) if os.path.exists(path) else []
    merged = {r['file']: r for r in old}
    merged.update({r['file']: r for r in rows})
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        w.writeheader()
        w.writerows(sorted(merged.values(), key=lambda r: r['file']))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'count'
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    random.seed(42)
    rows = []
    only = sys.argv[4].split(',') if len(sys.argv) > 4 else list(CATEGORIES)   # optional: only these classes
    for cls in CATEGORIES:
        if cls not in only:
            continue
        cats, found = candidates_for(cls)
        print(f'{cls}: {len(cats)} Commons categories, {len(found)} usable Commons files', flush=True)
        if mode != 'download':
            continue
        found.sort(key=lambda x: x[0])
        random.Random(cls).shuffle(found)
        os.makedirs(os.path.join(OUT, cls), exist_ok=True)
        # Commons files already downloaded (known from the licence log by their page) are kept and counted;
        # new ones get the next free number, so names already in the log never change meaning.
        log_path = os.path.join(OUT, 'licence_log.csv')
        logged = [r for r in csv.DictReader(open(log_path, encoding='utf-8'))] if os.path.exists(log_path) else []
        have_commons = {r['page'] for r in logged if r['class'] == cls and r['source'] == 'commons'}
        n = len([f for f in os.listdir(os.path.join(OUT, cls)) if '_commons_' in f])
        for title, info, licence, cat in found:
            if n >= limit:
                break
            if info.get('descriptionurl', '') in have_commons:
                continue
            name = f'{cls}_commons_{n + 1:03d}.jpg'
            dest = os.path.join(OUT, cls, name)
            try:
                with open(dest, 'wb') as f:
                    f.write(fetch(info.get('thumburl') or info['url']))
                time.sleep(1.5)
            except Exception as e:
                if os.path.exists(dest):
                    os.remove(dest)
                print(f'    skip {title[:60]}: {e}', flush=True)
                continue
            n += 1
            rows.append({'file': f'{cls}/{name}', 'class': cls, 'source': 'commons', 'title': title,
                         'page': info.get('descriptionurl', ''), 'licence': licence,
                         'author': meta(info, 'Artist')[:200]})
            write_log(rows[-1:])
        n_commons = n
        # Same for Openverse photos.
        have_pages = {r['page'] for r in logged if r['class'] == cls and r['source'].startswith('openverse')}
        n_ov = len([f for f in os.listdir(os.path.join(OUT, cls)) if '_openverse_' in f])
        n += n_ov
        if n < limit:
            for r in openverse_candidates(cls):
                if n >= limit:
                    break
                # Wikimedia-hosted results duplicate Commons and download as huge originals: skip them.
                if r.get('provider') == 'wikimedia' or (r.get('foreign_landing_url') or '') in have_pages:
                    continue
                name = f'{cls}_openverse_{n_ov + 1:03d}.jpg'
                dest = os.path.join(OUT, cls, name)
                try:
                    if not save_resized(fetch(r['url'], timeout=60), dest):
                        continue
                except Exception as e:
                    print(f'    skip {r["url"][:60]}: {e}', flush=True)
                    continue
                n += 1
                n_ov += 1
                rows.append({'file': f'{cls}/{name}', 'class': cls, 'source': 'openverse/' + (r.get('provider') or ''),
                             'title': r.get('title') or '', 'page': r.get('foreign_landing_url') or '',
                             'licence': f"CC {(r.get('license') or '').upper()} {r.get('license_version') or ''}".strip(),
                             'author': (r.get('creator') or '')[:200]})
                write_log(rows[-1:])
                time.sleep(1)
        print(f'    {cls}: {n_commons} from Commons + {n - n_commons} from Openverse = {n}', flush=True)
    print('Done.')


if __name__ == '__main__':
    main()
