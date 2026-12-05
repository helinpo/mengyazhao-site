#!/usr/bin/env python3
"""Static site generator for mengyazhao.com. Usage: build.py <images_dir> <out_dir>"""
import sys, os, csv, re, html, shutil
from PIL import Image, ImageFilter, ImageOps
import numpy as np
from scipy import ndimage as ndi

SRC, OUT = sys.argv[1], sys.argv[2]
IMG = os.path.join(OUT, 'img')
os.makedirs(IMG, exist_ok=True)
E = html.escape

# ---------------------------------------------------------------- images
def _open(path):
    im = ImageOps.exif_transpose(Image.open(path))
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA'); bg = Image.new('RGB', im.size, (255, 255, 255)); bg.paste(im, mask=im.split()[3]); im = bg
    return im.convert('RGB')

def web(rel, key):
    """Write large + thumb JPEGs once; return (thumb_w, thumb_h)."""
    big, th = os.path.join(IMG, key + '.jpg'), os.path.join(IMG, key + '-t.jpg')
    if not (os.path.exists(big) and os.path.exists(th)):
        im = _open(os.path.join(SRC, rel))
        a = im.copy(); a.thumbnail((1600, 1600), Image.LANCZOS); a.save(big, quality=83, optimize=True, progressive=True)
        b = im.copy(); b.thumbnail((720, 720), Image.LANCZOS); b.save(th, quality=80, optimize=True)
    with Image.open(th) as t:
        return t.size

def cutout(rel, key):
    out = os.path.join(IMG, key + '-cut.webp')
    if os.path.exists(out): return
    im = _open(os.path.join(SRC, rel)); im.thumbnail((1500, 1500), Image.LANCZOS)
    a = np.asarray(im).astype(np.int16); mx, mn = a.max(2), a.min(2)
    lum = a.mean(2); m1 = ndi.uniform_filter(lum, 7); lstd = np.sqrt(np.maximum(ndi.uniform_filter(lum * lum, 7) - m1 * m1, 0))
    cand = ((mx - mn < 17) & (mn > 186)) | ((mx - mn < 14) & (mn > 150) & (lstd < 4.5))
    lab, _ = ndi.label(cand)
    border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    bg = ndi.binary_closing(np.isin(lab, border[border > 0]), iterations=3)
    fg = ndi.binary_opening(~bg, iterations=3)
    l2, n2 = ndi.label(fg); sizes = ndi.sum(fg, l2, range(1, n2 + 1))
    fg = ndi.binary_fill_holes(np.isin(l2, [i + 1 for i, s in enumerate(sizes) if s > 0.004 * fg.size]))
    bgcol = np.median(a[bg], axis=0)
    inner = fg & ~ndi.binary_dilation(~fg, iterations=2)
    like = inner & (mx - mn < 18) & (mn > bgcol.min() - 80) & (lstd < 7)
    hl, hn = ndi.label(ndi.binary_opening(like, iterations=1))
    if hn:
        idx = np.arange(1, hn + 1)
        area = ndi.sum(np.ones_like(lum), hl, idx); sd = ndi.standard_deviation(lum, hl, idx)
        holes = np.isin(hl, idx[(area >= 90) & (sd < 13)])
        fg = fg & ~ndi.binary_dilation(holes, iterations=2)
    fg = ndi.binary_erosion(fg, iterations=2)
    alpha = Image.fromarray((fg * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.6))
    o = im.convert('RGBA'); o.putalpha(alpha)
    o = o.crop(alpha.point(lambda v: 255 if v > 8 else 0).getbbox()); o.thumbnail((1000, 1000), Image.LANCZOS)
    o.save(out, quality=88, method=6)

CAPS = {}
with open(os.path.join(SRC, 'captions.csv'), encoding='utf-8-sig') as f:
    for r in list(csv.reader(f))[1:]:
        CAPS[r[2]] = r[3]

CAMERA = re.compile(r'^(IMG_|DSCF|DSC_|MS__|HPM_|[0-9A-Fa-f]{8}-|\d+[_ ]?[A-Za-z]?$|\d+$|photo\d|mushroom\d|ceramic\d|character|illl|series\d|cover$|作业|W5A)')
def raw_caption(rel):
    fn = os.path.splitext(os.path.basename(rel))[0].split('_', 1)[1]
    c = (CAPS.get(rel) or '').strip()
    if c and os.path.splitext(c)[0] != fn and not re.search(r'\.(jpe?g|png|gif)$', c, re.I):
        return c
    name = fn.replace('+', ' ').replace('_', ' ').strip()
    if CAMERA.match(fn) or len(name) < 4: return ''
    name = re.sub(r',?\s*Mengya ?Zhao.*$', '', name, flags=re.I)
    name = re.sub(r'\s+\d$', '', name)
    return name.strip()

def folder(name, lo=1, hi=10**6, skip=()):
    out = []
    for fn in sorted(os.listdir(os.path.join(SRC, name))):
        n = int(fn.split('_', 1)[0])
        if lo <= n <= hi and n not in skip: out.append(name + '/' + fn)
    return out

# ---------------------------------------------------------------- layout
FONT = 'https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,200..800&family=Inter:wght@400;500;600&display=swap'
NAV = [('sculpture', 'Sculpture', 'sculpture/the-cost-of-passing/'), ('print', 'Print & Digital', 'print-digital/printmaking/'),
       ('public', 'Public Art', 'public-art/'), ('about', 'About', 'about/'), ('cv', 'CV', 'cv/')]
SUB = {'sculpture': [('The Cost of Passing', 'sculpture/the-cost-of-passing/'), ('Minor Discomfort', 'sculpture/minor-discomfort/'),
                     ('Earlier Work', 'sculpture/earlier-work/'), ('Functional Ceramics', 'sculpture/functional-ceramics/')],
       'print': [('Printmaking', 'print-digital/printmaking/'), ('Illustration', 'print-digital/illustration/'),
                 ('One Hundred Dogs', 'print-digital/one-hundred-dogs/'), ('Paper', 'print-digital/paper/')]}
EMAIL, IG = 'hello@mengyazhao.com', 'https://www.instagram.com/mengyazhaoo/'
LD = '<script type="application/ld+json">{"@context":"https://schema.org","@type":"Person","name":"Mengya Zhao","url":"https://www.mengyazhao.com/","jobTitle":"Artist","description":"Multidisciplinary artist based in Vancouver, Canada, with a primary focus on ceramic sculpture.","knowsAbout":["Ceramic sculpture","Hand-built ceramics","Printmaking"],"homeLocation":{"@type":"Place","name":"Vancouver, British Columbia, Canada"},"sameAs":["https://www.instagram.com/mengyazhaoo/"],"image":"https://www.mengyazhao.com/img/cop-the-robber-bridegroom.jpg"}</script>'
GSV = '<meta name="google-site-verification" content="yMjxFf4US1Cp-qFstnL_E4fCUndC6EJeBmaIDpo9GsY">'
DESC = 'Mengya Zhao is a multidisciplinary artist based in Vancouver, Canada, with a primary focus on ceramic sculpture.'
SITE = 'https://www.mengyazhao.com/'
PAGES = []

def write(path, s):
    p = os.path.join(OUT, path); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w', encoding='utf-8').write(s)

def page(path, title, sec, body, home=False):
    depth = path.count('/'); R = '../' * depth; PAGES.append(path)
    ser = 'cop' if path.startswith('sculpture/the-cost-of-passing/') else 'md' if path.startswith('sculpture/minor-discomfort/') else ''
    SF = {'cop': 'chokokutai-latin-400-normal.woff2', 'md': 'bitcount-grid-double-latin-wght-normal.woff2'}
    pf = SF.get(ser) or SF['cop']  # Chokokutai is used for the name on every page
    if ser == 'md': pf = SF['md']
    pre = f'<link rel="preload" href="{R}fonts/{pf}" as="font" type="font/woff2" crossorigin>' if pf else ''
    if ser == 'md': pre += f'<link rel="preload" href="{R}fonts/{SF["cop"]}" as="font" type="font/woff2" crossorigin>'
    pre += f'<link rel="preload" href="{R}fonts/syne-mono-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>'
    head = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(DESC)}">
<link rel="icon" href="{R}favicon.svg" type="image/svg+xml"><link rel="alternate icon" href="{R}favicon.ico" sizes="any"><link rel="apple-touch-icon" href="{R}apple-touch-icon.png"><link rel="preload" href="{R}fonts/inter-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin><link rel="canonical" href="{SITE}{path}">
<meta property="og:type" content="website"><meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(DESC)}"><meta property="og:url" content="{SITE}{path}"><meta property="og:image" content="{SITE}img/cop-the-robber-bridegroom.jpg">
{pre}<link rel="stylesheet" href="{R}style.css">{LD if path in ("", "about/") else ""}{GSV if path == "" else ""}</head>'''
    if home:
        write(path + 'index.html', head + f'<body class="home">{body.replace("{R}", R)}</body></html>'); return
    nav = ''.join(f'<a href="{R}{h}"{" aria-current=\"page\"" if k == sec else ""}>{E(l)}</a>' for k, l, h in NAV) + f'<a href="mailto:{EMAIL}">Email</a>'
    sub = ''
    if sec in SUB:
        sub = '<nav class="sub" aria-label="Section">' + ''.join(f'<a href="{R}{h}"{" aria-current=\"page\"" if h == path else ""}>{E(l)}</a>' for l, h in SUB[sec]) + '</nav>'
    write(path + 'index.html', head + f'''<body class="s-{sec}{" t-" + ser if ser else ""}"><header class="top"><a class="name" href="{R}">Mengya Zhao</a><nav aria-label="Main">{nav}</nav></header>
{sub}<main>{body.replace("{R}", R)}</main>
<footer class="foot"><span>© Mengya Zhao</span><span><a href="mailto:{EMAIL}">{EMAIL}</a> <a href="{IG}">Instagram</a></span></footer></body></html>''')

import unicodedata
JUNK = re.compile(r"^(\d{3}|FullSizeRender.*|Screen Shot.*|image|design|shoe|playground|luojizao|articure1|mengya ceramic|installation mengya|mengya installation ceramic|mengya negroni|作.*|[\d ]+[0-9a-f]{6,}|safdfgjgk|sdgfk|sdg +ajjhlllll|sdfh yhkfi;|sfh dg ghk|sddfghfgjk +ghkl|sahgkkl)$", re.I)
KEEP = {'Spring', 'Summer', 'Sake Cup', 'Stars. Monotype.'}
FIX = {'mengya-icmino-2': 'Candle Holder with Lid', 'mengya negroni': 'Cup', 'blue pea mug image': 'Blue Pea Mug', 'sake sushi mug': 'Sake Sushi Mug', 'mengya sake cup': 'Sake Cup',
       'dessert cup': 'Dessert Cup', 'coffee cup blue': 'Coffee Cup', 'mengya mug3 with lid': 'Mug with Lid', 'Rabbit Face copy': 'Rabbit Face',
       'Excus(h)e Me 2025  Porcelain Wire  40x34x45cm': 'Excus(h)e Me, 40 × 34 × 45 cm, porcelain and wire, 2025', 'Homecoming 1.Linocut..': 'Homecoming 1. Linocut.',
       'Mosquito.2016.': 'Mosquito. 2016.', 'Wine Mug/ Cocktail Mug': 'Wine Mug / Cocktail Mug'}
def tidy(c):
    c = unicodedata.normalize('NFKC', c).strip()
    if c in FIX: return FIX[c]
    if c not in KEEP and JUNK.match(c): return ''
    c = re.sub(r'\s*\(\s*SOLD\s*\)', '', c, flags=re.I)
    c = re.sub(r'\*Might replace to a new version', '', c)
    c = re.sub(r'\s*\(\s*on display at[^)]*\)', '', c, flags=re.I)
    c = c.replace('Linoieum', 'Linoleum').replace('incense Burner / Candle holder', 'Incense Burner / Candle Holder').replace('Mother goddess', 'Mother Goddess')
    c = re.sub(r'\)(?=[A-Z])', ') ', c); c = re.sub(r'\s+([,.])(?=\s|$)', r'\1', c); c = re.sub(r'\(\s+', '(', c); c = re.sub(r'\s{2,}', ' ', c)
    return c.strip().rstrip(',').strip()
CAPLOG = []; _CUR = ['']
def caption(rel):
    raw = raw_caption(rel); new = tidy(raw) if raw else ''
    return new

def figs(items, cls='grid'):
    out = [f'<section class="{cls}">']
    for i, rel in enumerate(items):
        key = re.sub(r'[^a-z0-9]+', '-', os.path.splitext(rel)[0].lower()).strip('-')[:60]
        w, h = web(rel, key); c = caption(rel); CAPLOG.append((_CUR[0], i + 1, key, raw_caption(rel), c))
        out.append(f'<figure><a href="{{R}}img/{key}.jpg"><img src="{{R}}img/{key}-t.jpg" width="{w}" height="{h}" loading="lazy" alt="{E(c) if c else "Ceramic sculpture by Mengya Zhao, Vancouver, Canada" if rel.startswith(("00-", "01-", "02-", "11-", "12-")) else "Artwork by Mengya Zhao"}"></a>' + (f'<figcaption>{E(c)}</figcaption>' if c else '') + '</figure>')
    out.append('</section>'); return '\n'.join(out)

def gallery(path, title, sec, kicker, intro, items, credit=None, extra='', numbered=False, rows=False):
    _CUR[0] = path
    items = [i for i in items if i not in DROP]
    body = f'<div class="intro"><p class="kicker">{E(kicker)}</p><h1>{E(title)}</h1>' + ''.join(f'<p>{p}</p>' for p in intro) + (f'<p class="credit">{credit}</p>' if credit else '') + '</div>' + extra + figs(items, ('grid numbered' if numbered else 'grid') + (' rows' if rows else '')) + ("<script>if(/[?&]review/.test(location.search))document.documentElement.className+=' review'</script>" if numbered else '')
    page(path, f'{title} | Mengya Zhao', sec, body)

# Duplicate photos (identical files uploaded twice on the old site). Dec 2026: she asked for same-angle duplicates to be removed.
# Kept copy = the one sitting next to the other angles of the same piece; its caption is carried over when only the dropped copy had one.
def _byn(folder_, nums): return {folder_ + '/' + f for f in os.listdir(os.path.join(SRC, folder_)) if int(f.split('_', 1)[0]) in nums}
DROP = (_byn('02-Functional-Ceramics', {20, 25, 26, 27, 30, 31, 32, 35, 36, 37, 38, 39, 40, 41, 42, 53, 59, 61})
        | _byn('01-Ceramic-Sculptures', {10, 11, 14, 16}) | _byn('00-Homepage', {26})
        | _byn('05-One-Hundred-Dogs', {96}))
def _one(folder_, n): return next(iter(_byn(folder_, {n})))
# ---------------------------------------------------------------- content
H = '00-Homepage/'
WORKS = [
 dict(slug='the-little-mermaid', title='The Little Mermaid', src='Hans Christian Andersen', img=folder('00-Homepage', 6, 6)[0], materials='Stoneware, wire', size='23 × 48 × 42 cm', photo='Byron Dauncey (first image)'),
 dict(slug='the-wild-swans', title='The Wild Swans', src='Hans Christian Andersen', img=folder('00-Homepage', 3, 3)[0], materials='Stoneware, porcelain, glaze, wire', size='36 × 43 × 38 cm'),
 dict(slug='the-singing-bone', title='The Singing Bone', src='Brothers Grimm', img=folder('00-Homepage', 4, 4)[0], materials='Stoneware, glaze, wire', size='33 × 46 × 40 cm'),
 dict(slug='the-goose-girl', title='The Goose Girl', src='Brothers Grimm', img=folder('00-Homepage', 2, 2)[0], materials='Stoneware, colour stains, glaze, wire', size='54 × 52 × 53 cm'),
 dict(slug='the-robber-bridegroom', title='The Robber Bridegroom', src='Brothers Grimm', img=folder('00-Homepage', 1, 1)[0], materials='Stoneware, glaze, wire', size='50 × 54 × 56 cm'),
]
LATER = [('06', 'Jorinde and Joringel', 'Photographs to come'), ('07', 'Maiden Maleen', 'Photographs to come'), ('08', 'Brother and Sister', 'In the studio'),
         ('09', 'The Three Languages', 'In the studio'), ('10', 'Faithful John', 'In the studio')]
for w in WORKS:
    w['key'] = 'cop-' + w['slug']; w['tw'], w['th'] = web(w['img'], w['key']); cutout(w['img'], w['key'])

COP_INTRO = ['<i>The Cost of Passing</i> rebuilds the fairy tales of the Brothers Grimm and Hans Christian Andersen, the two books Zhao read and remembers most from her childhood. Every tale she chooses turns on a voice that runs into trouble, and each one fails differently.',
 'The Little Mermaid trades her voice for legs. In The Wild Swans the voice is intact but sealed from inside. In The Singing Bone a dead man\'s voice returns only after a stranger carves his bone into the mouthpiece of a horn. The Goose Girl may tell the truth only to an iron stove. The bride in The Robber Bridegroom may describe a murder only by calling it a dream.']
BIO = ['Mengya Zhao is a Vancouver-based multidisciplinary artist, born in Sichuan, China, with a primary focus on ceramic sculpture. Trained in animation and printmaking, she turned to clay in 2018. Her work examines voice: how people speak or stay silent, and what carries the words that go unsaid. Her current series, <i>The Cost of Passing</i>, rebuilds European fairy tales as studies of how a voice is traded, withheld, or allowed only in a permitted form.',
 'Her work is held in the collections of the Victoria and Albert Museum, London, and the Museu de Ceràmica de Manises, Spain. She received the Craft Ontario Craft Award in 2025.']
STATEMENT = ['I make hand-built ceramic sculptures about voice: how it is blocked, traded, withheld, or carried by something other than the speaker.',
 'I do not throw. I work slowly, in parts, and each piece is built around something that is not there: an edge, a rim, a place where a load-bearing element should be and is not.',
 'I call the larger subject minor discomfort: the small daily frictions too slight to complain about and too persistent to forget. Alone, each moment is trivial. Together, they decide who moves through public life with ease and who is always quietly adjusting.',
 'I have spent my life receiving edges. In clay, I build the part that went missing and make it carry the weight.']
# Lines she took off the website CV on Dec 5, 2026. Not shown anywhere; kept so a full CV can still be produced.
CV_ARCHIVE = [('Group exhibitions', ['2025|Group Exhibition, Lilburn Art Gallery, Vancouver, BC, Canada', '2025|Slice of Life Collective Show, Slice of Life Gallery, Vancouver, BC, Canada', '2024|Get Lucky Art Show, 312 Main, Vancouver, BC, Canada', '2023|Winter Art Market, This Gallery, Vancouver, BC, Canada', '2017|Sunday Afternoon in the Park, Vancouver Mural Festival, Vancouver, BC, Canada', '2017|Art Battle International, Vancouver, BC, Canada', '2020|Vancouver Mural Festival Online Exhibition, Vancouver, BC, Canada', '2019|Vancouver Mural Festival Group Show, Vancouver, BC, Canada', '2017|Vancouver Mural Festival, Burrard Arts Foundation, Vancouver, BC, Canada', "2015|Applied Arts Winners' Exhibition, Ontario Science Centre, Toronto, ON, Canada"]),
              ('Awards & grants', ['2017|Runner-up, VMS Annual Mushroom Show Poster Design Competition', '2015|Applied Arts Student Award, Ontario Science Centre, Toronto, ON, Canada', '2010|Monthly Illustrator, eYeka.com, Singapore']),
              ('Press & publications', ['2015|Little Lantern Cultural Magazine, Vancouver, BC, Canada'])]
CV = [('Upcoming', ['2027|Clay City Winter Residency, Throwing Shapes, Dublin, Ireland', '2027|Medalta in the Historic Clay District, Medicine Hat, AB, Canada']),
 ('Residencies', ['2026|Deer Lake Artist Residencies Program, Shadbolt Centre for the Arts, Burnaby, BC, Canada', '2026|Medalta in the Historic Clay District, Medicine Hat, AB, Canada', '2025–26|Residency 4.0, Höchster Porzellan-Manufaktur, Frankfurt am Main, Germany', '2025|TD Residency, Canadian Clay and Glass Gallery, Waterloo, ON, Canada', '2024|Medalta in the Historic Clay District, Medicine Hat, AB, Canada']),
 ('Collections', ['2026|Museu de Ceràmica de Manises, Valencia, Spain', '2025|Victoria and Albert Museum, London, UK']),
 ('Awards & grants', ['2026|Artistic Creation Grant, Canada Council for the Arts', '2025|Research and Creation Grant, Canada Council for the Arts', '2025|Craft Award, Craft Ontario, Toronto, ON, Canada', '2025|Emma Award, Britannia Art Gallery, Vancouver, BC, Canada', '2025|Shortlist, International Emerging to Mid-career Art Awards, CICA Vancouver (Centre of International Contemporary Art), Vancouver, BC, Canada', '2018|Featured Artist, Vancouver Mural Festival, Vancouver, BC, Canada']),
 ('Solo & duo exhibitions', ['2026|<i>Delve into the Unspoken</i>, Dr. Sun Yat-Sen Classical Chinese Garden, Vancouver, BC, Canada', '2025|<i>Muted Tensions</i>, Emma Award Exhibition, Britannia Art Gallery, Vancouver, BC, Canada', '2025|<i>Maybe Mirror</i>, duo exhibition, M.O.L.D. Gallery, Vancouver, BC, Canada', '2024|<i>A Whimsical Dance of Porcelain</i>, The Fifty Fifty Arts Collective, Victoria, BC, Canada', '2023|<i>Super Safe</i>, This Gallery, Vancouver, BC, Canada', '2021|<i>The Encounter Calms Her Down</i>, Slice of Life Gallery, Vancouver, BC, Canada']),
 ('Selected group exhibitions', ['2026|<i>Porzellan im Fokus: 280 Jahre HPM</i>, Höchster Porzellan-Manufaktur, Frankfurt am Main, Germany', '2026|XVII Bienal Internacional de Cerámica de Manises, Valencia, Spain', '2025–27|<i>Dimensions</i>, Victoria and Albert Museum, London, UK', '2025|Perspectives Triennial, Cultural Center of Andenne, Andenne, Belgium', '2025|Craft Awards Exhibition, Craft Ontario, Toronto, ON, Canada', '2025|Residency Exhibition, Canadian Clay and Glass Gallery, Waterloo, ON, Canada', '2025|Emerging &amp; Midcareer International Art Awards Exhibition, CICA Vancouver (Centre of International Contemporary Art), Vancouver, BC, Canada', '2025|<i>Calisse de Goblet</i>, Entretemps Gallery, Montréal, QC, Canada', '2024|Slice of Life Collective Show, Slice of Life Gallery, Vancouver, BC, Canada', "2024|Special Exhibition: Suzhou Alley Women's Mural, Richmond Public Library, Brighouse Branch, Richmond, BC, Canada", '2023|<i>LIFE = ABSURD</i>, This Gallery, Vancouver, BC, Canada', '2022|Tropical Cafe, Centre A: Vancouver International Centre for Contemporary Asian Art, Vancouver, BC, Canada', '2022|Art Auction Fundraiser for Working Gear, This Gallery, Vancouver, BC, Canada', '2018|International Ceramic Art Competition, Blue Line Arts, Roseville, CA, USA', '2018|10x10x10xTieton, Tieton Arts & Humanities, Tieton, WA, USA', '2018|<i>Living Mark</i>, Verum Ultimum Gallery, Portland, OR, USA', '2018|Footprint Biennial, Center for Contemporary Printmaking, Norwalk, CT, USA', '2018|<i>Pressure Points</i>, M. Rosetta Hunter Art Gallery, Seattle, WA, USA']),
 ('Public art & community', ['2026|<i>Axolotl</i>, kinetic illuminated lantern, Still Moon Moon Festival, Vancouver, BC, Canada', '2020–25|Suzhou Alley Women\'s Mural, Dr. Sun Yat-Sen Classical Chinese Garden, Vancouver, BC, Canada', '2023|Parade of Lost Souls, installation, Britannia Community Centre, Vancouver, BC, Canada', '2020–22|Lantern installations, Still Moon Moon Festival, Vancouver, BC, Canada', '2020|Sarah Ross House Community Mural Painting, Vancouver, BC, Canada', '2020|Mixed Gem Live Stream, Red Gate Arts Society, Vancouver, BC, Canada', '2017|<i>Sunday Afternoon in the Park</i>, mural, Vancouver Mural Festival, Vancouver, BC, Canada']),
 ('Press & publications', ['2026|<i>SKIDMARX</i>, anthology zine, Moniker Press Studio, Vancouver, BC, Canada', '2025|Clay Spotlight feature, FUSION Magazine, Canada', '2021|2022 MAU (Makers Artists United) Calendar, Vancouver, BC, Canada', '2020|<i>Confetti</i>, zine, Sicily, Italy', '2019|Moniker Press Annual Calendar, Vancouver, BC, Canada'])]

# ---------------------------------------------------------------- pages
# Home "Sculpture" row: prepared cutouts of other works (not the fairy-tale series, which is already in the hero)
_hd = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'homecuts')
_all = sorted(f for f in os.listdir(_hd) if f.endswith('.webp'))
_hc = [f for f in _all if f.startswith('home-sc-')]; _hi = [f for f in _all if f.startswith('home-il-')]
for _f in _hi: shutil.copy(os.path.join(_hd, _f), os.path.join(IMG, _f))
ILLCUTS = ''.join(f'<a class="cut" href="{{R}}print-digital/illustration/"><img src="{{R}}img/{_f}" alt="Character illustration by Mengya Zhao" loading="lazy"></a>' for _f in _hi)
for _f in _hc: shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'homecuts', _f), os.path.join(IMG, _f))
HOMECUTS = ''.join(f'<span class="cut"><img src="{{R}}img/{_f}" alt="Ceramic sculpture by Mengya Zhao" loading="lazy"></span>' for _f in _hc)
def cut(w, cls=''):
    return f'<a class="cut {cls}" href="{{R}}sculpture/the-cost-of-passing/{w["slug"]}/"><img src="{{R}}img/{w["key"]}-cut.webp" alt="{E(w["title"])}, ceramic sculpture"></a>'
W = {w['slug']: w for w in WORKS}
portrait = folder('10-About')[0]; web(portrait, 'portrait')
home = f'''<section class="band b1"><div class="hero"><nav class="big" aria-label="Main">
<a href="{{R}}sculpture/the-cost-of-passing/">Sculpture</a><a href="{{R}}print-digital/printmaking/">Print &amp; Digital</a><a href="{{R}}public-art/">Public Art</a><a href="{{R}}about/">About</a><a href="{{R}}cv/">CV</a><a href="mailto:{EMAIL}">Email</a></nav>
<div class="cluster">{cut(W['the-singing-bone'],'c1')}{cut(W['the-little-mermaid'],'c2')}{cut(W['the-goose-girl'],'c3')}{cut(W['the-wild-swans'],'c4')}{cut(W['the-robber-bridegroom'],'c5')}</div></div>
<h1 class="giant">Mengya Zhao</h1></section><div class="fade f12"></div>
<section class="band b2"><h2>Sculpture</h2><div class="row"><div class="links">
<a href="{{R}}sculpture/the-cost-of-passing/">The Cost of Passing <small>2026 to now</small></a><a href="{{R}}sculpture/minor-discomfort/">Minor Discomfort <small>2024 to 2026</small></a><a href="{{R}}sculpture/earlier-work/">Earlier Work <small>2018 to 2023</small></a><a href="{{R}}sculpture/functional-ceramics/">Functional Ceramics</a></div>
<div class="trio many">{HOMECUTS}</div></div></section><div class="fade f23"></div>
<section class="band b3"><h2>Print &amp; Digital</h2><div class="row"><div class="links">''' + ''.join(f'<a href="{{R}}{h}">{E(l)}</a>' for l, h in SUB['print']) + f'''</div><div class="trio tall">{ILLCUTS}</div></div></section><div class="fade f34"></div>
<section class="band b4"><h2>Public Art</h2><p class="lead">The Suzhou Alley Women's Mural, the Vancouver Mural Festival, and lanterns for the Still Moon Moon Festival.</p><div class="links wide"><a href="{{R}}public-art/">See the projects</a></div></section><div class="fade f45"></div>
<section class="band b5"><h2>About</h2><div class="row"><img class="me" src="{{R}}img/portrait-t.jpg" alt="Mengya Zhao in the studio" loading="lazy">
<div><p class="lead">Mengya Zhao is a Vancouver-based multidisciplinary artist with a primary focus on ceramic sculpture. Her work examines voice: how people speak or stay silent, and what carries the words that go unsaid.</p>
<div class="links wide"><a href="{{R}}about/">Read more</a><a href="{{R}}cv/">CV</a><a href="mailto:{EMAIL}">Email</a><a href="{IG}">Instagram</a></div></div></div><p class="small rule">© Mengya Zhao</p></section>'''
page('', 'Mengya Zhao | Ceramic sculpture', 'home', home, home=True)

# series + works
tiles = ''.join(f'<a class="cut tile" href="{{R}}sculpture/the-cost-of-passing/{w["slug"]}/"><img src="{{R}}img/{w["key"]}-cut.webp" alt="{E(w["title"])}, ceramic sculpture" loading="lazy"><span><b>{i:02d}</b><span><strong>{E(w["title"])}</strong><br><small>{E(w["src"])}, 2026</small></span></span></a>' for i, w in enumerate(WORKS, 1))
later = ''.join(f'<li><b>{n}</b><strong>{E(t)}</strong><small>{E(s)}</small></li>' for n, t, s in LATER)
page('sculpture/the-cost-of-passing/', 'The Cost of Passing | Mengya Zhao', 'sculpture',
     '<div class="intro split"><div><p class="kicker">Sculpture, 2026 to now</p><h1>The Cost of Passing</h1></div><div>' + ''.join(f'<p>{p}</p>' for p in COP_INTRO) +
     '<p class="credit">Supported by the Canada Council for the Arts.</p></div></div><section class="tiles">' + tiles + '</section><section class="later"><h2 class="kicker">Also in the series</h2><ul>' + later + '</ul></section>')
for i, w in enumerate(WORKS):
    rows = [('After', w['src']), ('Year', '2026')] + [(k.title(), w[k]) for k in ('materials', 'size') if w.get(k)] + [('Photo', 'Byron Dauncey')]
    nxt = WORKS[(i + 1) % len(WORKS)]
    vdir = os.path.join(SRC, '11-Views', w['slug'])
    vrels = [f'11-Views/{w["slug"]}/{f}' for f in sorted(os.listdir(vdir)) if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))] if os.path.isdir(vdir) and w['slug'] not in ('the-little-mermaid',) else []  # Little Mermaid: single image only, by her choice
    views = ''
    for n, rel in enumerate(vrels):
        vk = f'cop-{w["slug"]}-view-{n + 2}'; vw, vh = web(rel, vk)
        views += f'<figure><a href="{{R}}img/{vk}.jpg"><img src="{{R}}img/{vk}-t.jpg" width="{vw}" height="{vh}" loading="lazy" alt="{E(w["title"])}, view {n + 2}, ceramic sculpture by Mengya Zhao"></a></figure>'
    if views: views = f'<section class="views">{views}</section>'
    page(f'sculpture/the-cost-of-passing/{w["slug"]}/', f'{w["title"]} | Mengya Zhao', 'sculpture',
         f'<p class="crumb"><a href="{{R}}sculpture/the-cost-of-passing/">The Cost of Passing</a> / {i+1:02d} of {len(WORKS):02d}</p><div class="work"><a href="{{R}}img/{w["key"]}.jpg"><img src="{{R}}img/{w["key"]}.jpg" alt="{E(w["title"])}, ceramic sculpture by Mengya Zhao"></a><div><h1>{E(w["title"])}</h1><dl>' +
         ''.join(f'<div><dt>{E(k)}</dt><dd>{E(v)}</dd></div>' for k, v in rows) + f'</dl><p class="links wide"><a href="{{R}}sculpture/the-cost-of-passing/">All works</a><a class="next" href="{{R}}sculpture/the-cost-of-passing/{nxt["slug"]}/">Next: {E(nxt["title"])}</a></p></div></div>' + views)

MD_TO_EARLIER = [17, 19, 23]  # 13, 26, 29 are 2025 works (she confirmed Dec 2026), back in Minor Discomfort
MD_TO_FUNCTIONAL = [32]; LANTERN = [7, 900]
CAPS[_one('02-Functional-Ceramics', 46)] = 'Cup'; CAPS[_one('02-Functional-Ceramics', 60)] = 'Coffee Cup'  # carried over from the dropped duplicate copies
CAPS['00-Homepage/005_W5A.jpg'] = 'I Imagine a Process of Continuous Slipping, 43 × 39 × 38 cm, stoneware, colour stains, recycled glazes, image transfer and wire, 2026. Photo: Byron Dauncey'
for _n in ('007_DSCF3020.jpg', '900_DSCF3022.jpg'): CAPS['00-Homepage/' + _n] = 'Lantern, 2026'
def pick(name, nums):
    return [x for n in nums for x in folder(name, n, n)]
VDIR = os.path.join(OUT, 'video')
VID = sorted(f[:-4] for f in os.listdir(VDIR) if f.endswith('.mp4') and f.startswith('cup-')) if os.path.isdir(VDIR) else []
def _vdim(k):
    with Image.open(os.path.join(VDIR, k + '.jpg')) as im: return im.size
REEL_JS = "<script>(function(){var v=document.querySelectorAll('.reel video');var still=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;if(still||!('IntersectionObserver' in window)){v.forEach(function(x){x.controls=true});return}var o=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){var p=e.target.play();if(p&&p.catch){p.catch(function(){e.target.controls=true})}}else{e.target.pause()}})},{threshold:0.4});v.forEach(function(x){o.observe(x)})})();</script>"
REEL = ('<section class="reel" aria-label="Videos of the cups in use">' + ''.join(
    f'<video muted loop playsinline preload="none" poster="{{R}}video/{k}.jpg" width="{_vdim(k)[0]}" height="{_vdim(k)[1]}" src="{{R}}video/{k}.mp4" aria-label="A barista makes a drink in a ceramic cup by Mengya Zhao"></video>' for k in VID) + '</section>' + REEL_JS) if VID else ''
# works documented at the Canadian Clay and Glass Gallery residency, 2025
CAPS['12-CCGG/01_Warrior front.jpg'] = CAPS['00-Homepage/008_IMG_4334.jpg'] = 'How I Stand, 41 × 37 × 24 cm, stoneware, porcelain and wire, 2025'
CAPS['00-Homepage/008_IMG_4334.jpg'] = 'How I Stand, back view'
CAPS['00-Homepage/012_Where Dust Learns to Bloom 4.jpg'] = 'From Stardust to Lush Sprouts, 17 × 43 × 46 cm, stoneware, porcelain and wire, 2025'
CAPS['12-CCGG/02_Rowing in Place.jpg'] = 'Rowing in Place, 37 × 48 × 52 cm, stoneware and wire, 2025'
CAPS['12-CCGG/03_Wonderland Ox.jpg'] = 'Wonderland Ox, 13 × 11 × 23 cm, 2025'
CAPS['12-CCGG/04_Amphibian Swirl.jpg'] = 'Amphibian Swirl, 11 × 14 × 19 cm, stoneware, 2025'
CAPS['00-Homepage/016_Softly, We Vanish 3.jpg'] = 'Softly, We Vanish, 25 × 43 × 41 cm, stoneware and porcelain, 2025'
CAPS['00-Homepage/020_IMG_5303 2.jpg'] = 'Glitch Ritual, 29 × 33 × 42 cm, stoneware, 2025'
for _n in ('010_MS__T8A9996.jpg', '014_MS__T8A0001.jpg', '025_MS__T8A0112.jpg'): CAPS['00-Homepage/' + _n] = 'Photo: Marie Schwarze'
# Minor Discomfort (Dec 2026): index of works like the fairy-tale series, one page per work. Titles for the last ten came from her on Dec 5, 2026.
MD_INTRO = ['The small daily frictions too slight to complain about and too persistent to forget. A conversation half heard. A joke that arrives a second late. A room arranged for someone else. Alone, each moment is trivial. Together, they decide who moves through public life with ease and who is always quietly adjusting.']
def _mdw(slug, title, fo, n, year='', size='', materials='', photo='', collection='', views=()):
    return dict(slug=slug, title=title, img=_one(fo, n), year=year, size=size, materials=materials, photo=photo, collection=collection, views=[_one(f, m) for f, m in views])
MDW = [
 _mdw('i-imagine-a-process-of-continuous-slipping', 'I Imagine a Process of Continuous Slipping', '00-Homepage', 5, '2026', '43 × 39 × 38 cm', 'Stoneware, colour stains, recycled glazes, image transfer, wire', photo='Byron Dauncey'),
 _mdw('bow-before-the-curtain-falls', 'Bow Before the Curtain Falls', '00-Homepage', 33, '2024'),
 _mdw('excus-h-e-me', 'Excus(h)e Me', '00-Homepage', 15, '2025', '40 × 34 × 45 cm', 'Porcelain, wire'),
 _mdw('how-i-stand', 'How I Stand', '12-CCGG', 1, '2025', '41 × 37 × 24 cm', 'Stoneware, porcelain, wire', views=[('00-Homepage', 8)]),
 _mdw('splash', 'Splash', '00-Homepage', 11, '2025', '32 × 40 × 45 cm', 'Porcelain, wire'),
 _mdw('from-stardust-to-lush-sprouts', 'From Stardust to Lush Sprouts', '00-Homepage', 12, '2025', '17 × 43 × 46 cm', 'Stoneware, porcelain, wire'),
 _mdw('softly-we-vanish', 'Softly, We Vanish', '00-Homepage', 16, '2025', '25 × 43 × 41 cm', 'Stoneware, porcelain'),
 _mdw('rowing-in-place', 'Rowing in Place', '12-CCGG', 2, '2025', '37 × 48 × 52 cm', 'Stoneware, wire'),
 _mdw('glitch-ritual', 'Glitch Ritual', '00-Homepage', 20, '2025', '29 × 33 × 42 cm', 'Stoneware'),
 _mdw('double-visage', 'Double Visage', '00-Homepage', 18, '2025'),
 _mdw('moms-daughter', "Mom's Daughter", '00-Homepage', 13, '2025'),
 _mdw('where-is-turtle', 'Where Is Turtle', '00-Homepage', 29, '2025'),
 _mdw('what-if-i-say-no', 'What If I Say No', '00-Homepage', 27, '2025'),
 _mdw('constant-contrast', 'Constant Contrast', '00-Homepage', 24, '2025'),
 _mdw('the-waiting-season', 'The Waiting Season', '00-Homepage', 30, '2025'),
 _mdw('downward', 'Downward', '00-Homepage', 21, '2024'),
 _mdw('not-yet-at-rest', 'Not Yet at Rest', '00-Homepage', 9, '2025'),
 _mdw('minor-discomfort-wrist', 'Minor Discomfort: Wrist', '00-Homepage', 31, '2024'),  # her words: "minor discomfort 之 手腕"; English title provisional
 _mdw('wonderland-ox', 'Wonderland Ox', '12-CCGG', 3, '2025', '13 × 11 × 23 cm'),
 _mdw('amphibian-swirl', 'Amphibian Swirl', '12-CCGG', 4, '2025', '11 × 14 × 19 cm', 'Stoneware'),
]
# Dec 5, 2026: she asked for year order (oldest first) and no collection line on the work pages. Undated works sit at the end of 2025.
MDW.sort(key=lambda w: float(w['year'] or 2025.5))
_mdc = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mdcuts')
for w in MDW:
    w['key'] = 'md-' + w['slug']; web(w['img'], w['key']); shutil.copy(os.path.join(_mdc, w['slug'] + '.webp'), os.path.join(IMG, w['key'] + '-cut.webp'))
_MDP = 'sculpture/minor-discomfort/'
mdtiles = ''.join(f'<a class="cut tile" href="{{R}}{_MDP}{w["slug"]}/"><img src="{{R}}img/{w["key"]}-cut.webp" alt="{E(w["title"])}, ceramic sculpture by Mengya Zhao" loading="lazy"><span><b>{i:02d}</b><span><strong>{E(w["title"])}</strong>' + (f'<br><small>{w["year"]}</small>' if w['year'] else '') + '</span></span></a>' for i, w in enumerate(MDW, 1))
_CUR[0] = _MDP
MD_STUDIO = [_one('00-Homepage', n) for n in (25, 10, 14, 22)]  # three by Marie Schwarze (captioned), one of her own
page(_MDP, 'Minor Discomfort | Mengya Zhao', 'sculpture',
     '<div class="intro"><p class="kicker">Sculpture, 2024 to 2026</p><h1>Minor Discomfort</h1>' + ''.join(f'<p>{p}</p>' for p in MD_INTRO) + '<p class="credit">Supported by the Canada Council for the Arts.</p></div>' +
     '<section class="tiles even">' + mdtiles + '</section><section class="studio"><h2 class="kicker">In the studio</h2>' + figs(MD_STUDIO, 'grid rows') + '</section>')
for i, w in enumerate(MDW):
    rows = [(k, v) for k, v in (('Year', w['year']), ('Materials', w['materials']), ('Size', w['size']), ('Collection', w['collection']), ('Photo', w['photo'])) if v]
    nxt = MDW[(i + 1) % len(MDW)]; views = ''
    for n, rel in enumerate(w['views']):
        vk = f'{w["key"]}-view-{n + 2}'; vw, vh = web(rel, vk)
        views += f'<figure><a href="{{R}}img/{vk}.jpg"><img src="{{R}}img/{vk}-t.jpg" width="{vw}" height="{vh}" loading="lazy" alt="{E(w["title"])}, view {n + 2}, ceramic sculpture by Mengya Zhao"></a></figure>'
    if views: views = f'<section class="views">{views}</section>'
    page(f'{_MDP}{w["slug"]}/', f'{w["title"]} | Mengya Zhao', 'sculpture',
         f'<p class="crumb"><a href="{{R}}{_MDP}">Minor Discomfort</a> / {i+1:02d} of {len(MDW):02d}</p><div class="work"><a href="{{R}}img/{w["key"]}.jpg"><img src="{{R}}img/{w["key"]}.jpg" alt="{E(w["title"])}, ceramic sculpture by Mengya Zhao"></a><div><h1>{E(w["title"])}</h1><dl>' +
         ''.join(f'<div><dt>{E(k)}</dt><dd>{E(v)}</dd></div>' for k, v in rows) + f'</dl><p class="links wide"><a href="{{R}}{_MDP}">All works</a><a class="next" href="{{R}}{_MDP}{nxt["slug"]}/">Next: {E(nxt["title"])}</a></p></div></div>' + views)
# "If It Is in Your Heart, It Is Everywhere" is a 2023 work (she said Dec 5, 2026): shown in Earlier Work, not Minor Discomfort.
CAPS[_one('01-Ceramic-Sculptures', 5)] = 'If It Is in Your Heart, It Is Everywhere, 2023'
gallery('sculpture/earlier-work/', 'Earlier Work', 'sculpture', 'Sculpture and installation, 2018 to 2023', [], pick('00-Homepage', MD_TO_EARLIER) + folder('01-Ceramic-Sculptures'), numbered=True)
gallery('sculpture/functional-ceramics/', 'Functional Ceramics', 'sculpture', 'Cups, vessels and objects',
        ['Ceramics made for the table: mugs, cups, teapots, vases and candle holders, first taken to coffee shops, restaurants and dessert stores to test the boundary between everyday food ware and art.'], pick('00-Homepage', LANTERN + MD_TO_FUNCTIONAL) + folder('02-Functional-Ceramics'), numbered=True,
        extra=REEL)
gallery('print-digital/printmaking/', 'Printmaking', 'print', 'Monotype, linocut, woodblock, etching', [], folder('03-Printmaking'))
gallery('print-digital/illustration/', 'Illustration', 'print', 'Digital illustration', [], folder('04-Illustration'))
# rows=True: left-to-right reading order (1 2 3 / 4 5 6). Order = folder order, which matches the numbers in her captions (001-105).
gallery('print-digital/one-hundred-dogs/', 'One Hundred Dogs', 'print', 'One hundred dogs in my neighbourhood', [], folder('05-One-Hundred-Dogs'), rows=True)
# Digital Collage section removed Dec 2026 at her request (unsure about rights in the source elements). Do not re-add.
gallery('print-digital/paper/', 'Paper', 'print', 'Paper works, 2016 to 2017', [], folder('06-Craft-Paper'))

pub = [x for t, xs in CV if t.startswith('Public') for x in xs]
# documented projects: (year, title, line, [video keys], [image rels], video alt)
PUB_MEDIA = [('2026', 'Axolotl', 'Kinetic illuminated lantern, Still Moon Moon Festival, Vancouver, Canada', ['public-axolotl-01', 'public-axolotl-02'], [],
              'Axolotl, an illuminated lantern by Mengya Zhao, glowing on a log among trees at night'),
             ('2023', 'Parade of Lost Souls', 'Installation, Britannia Community Centre, Vancouver, Canada', ['public-parade-02', 'public-parade-01'], [],
              'Installation by Mengya Zhao for Parade of Lost Souls, standing among plants outside Britannia Community Centre'),
             ('2022', 'Lantern installations', 'Still Moon Moon Festival, Vancouver, Canada', ['public-lantern-2022-01'], [],
              'Lit lantern by Mengya Zhao hanging in a garden at night at the Still Moon Moon Festival')]
def _pubproj(y, t, line, vids, imgs, alt):
    v = ''.join(f'<video muted loop playsinline preload="none" poster="{{R}}video/{k}.jpg" width="{_vdim(k)[0]}" height="{_vdim(k)[1]}" src="{{R}}video/{k}.mp4" aria-label="{E(alt)}"></video>' for k in vids if os.path.exists(os.path.join(VDIR, k + '.mp4')))
    return f'<section class="pubproj"><p class="kicker">{E(y)}</p><h2>{E(t)}</h2><p class="credit">{E(line)}</p>' + (f'<div class="reel">{v}</div>' if v else '') + (figs(imgs) if imgs else '') + '</section>'
page('public-art/', 'Public Art | Mengya Zhao', 'public', '<div class="intro"><p class="kicker">Murals, lanterns, installations</p><h1>Public Art</h1></div>' +
     ''.join(_pubproj(*x) for x in PUB_MEDIA) + '<h2 class="kicker">All projects</h2><ul class="cvlist wide">' +
     ''.join(f'<li><b>{y}</b><span>{t}</span></li>' for y, t in (x.split('|') for x in pub)) + '</ul>' + REEL_JS)
page('about/', 'About | Mengya Zhao', 'about', '<div class="about"><figure><img src="{R}img/portrait.jpg" alt="Mengya Zhao in the studio, smiling, wearing a blue hooded sweatshirt"><figcaption>Photo: Marie Schwarze</figcaption></figure><div><h1>About</h1><p class="credit">Mengya, pronounced /ˈmʌŋ.jɑː/. Based in Vancouver, Canada.</p>' +
     ''.join(f'<p>{p}</p>' for p in BIO) + '<p class="links wide"><a class="next" href="{R}cv/">Read the full CV</a></p></div></div>')
def cvsec(t, xs):
    return f'<section><h2 class="kicker">{E(t)}</h2><ul class="cvlist">' + ''.join(f'<li><b>{y}</b><span>{x}</span></li>' for y, x in (i.split('|') for i in xs)) + '</ul></section>'
page('cv/', 'CV | Mengya Zhao', 'cv', '<div class="intro"><h1>CV</h1></div><div class="cv"><div>' + ''.join(cvsec(*s) for s in CV[:5]) + '</div><div>' + ''.join(cvsec(*s) for s in CV[5:]) + '</div></div>')

def redirect(old, new):
    R = '../' * (old.count('/') + 1)
    write(old + '/index.html', f'<!doctype html><meta charset="utf-8"><title>Moved</title><meta http-equiv="refresh" content="0; url={R}{new}"><link rel="canonical" href="{SITE}{new}"><p><a href="{R}{new}">This page has moved.</a></p>')
for old, new in [('new-page-2', 'sculpture/earlier-work/'), ('new-page-4', 'sculpture/functional-ceramics/'), ('printmaking', 'print-digital/printmaking/'), ('illustration', 'print-digital/illustration/'),
                 ('100dogsinmyneighbourhood', 'print-digital/one-hundred-dogs/'), ('craft', 'print-digital/paper/'), ('collage', ''), ('photography', ''), ('sketches', ''),
                 ('contact', 'about/'), ('contact-1', 'about/')]:
    redirect(old, new)
write('404.html', '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Page not found | Mengya Zhao</title><body style="margin:0;min-height:100vh;display:flex;flex-direction:column;justify-content:center;padding:40px;background:#F6E7A1;color:#18181A;font:17px/1.5 system-ui,sans-serif"><h1 style="margin:0 0 12px;font-size:clamp(40px,9vw,96px);line-height:.95;letter-spacing:-.04em;color:#2437A8">Not here.</h1><p style="margin:0 0 20px">This page has moved or never existed.</p><p style="margin:0"><a href="/" style="color:#2437A8;font-weight:700">Go to the home page</a></p></body></html>')
_here = os.path.dirname(os.path.abspath(__file__))
write('favicon.svg', open(os.path.join(_here, 'favicon.svg'), encoding='utf-8').read())
import shutil
for _f in ('favicon.ico', 'apple-touch-icon.png'): shutil.copyfile(os.path.join(_here, _f), os.path.join(OUT, _f))
os.makedirs(os.path.join(OUT, 'fonts'), exist_ok=True)
for _f in os.listdir(os.path.join(_here, 'fonts')): shutil.copyfile(os.path.join(_here, 'fonts', _f), os.path.join(OUT, 'fonts', _f))
write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(f'<url><loc>{SITE}{p}</loc></url>' for p in PAGES) + '</urlset>')
write('robots.txt', f'User-agent: *\nAllow: /\nSitemap: {SITE}sitemap.xml\n')
write('style.css', open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'style.css'), encoding='utf-8').read())
import json
json.dump(CAPLOG, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'caplog.json'), 'w', encoding='utf-8'), ensure_ascii=False)
write('.nojekyll', '')
write('CNAME', 'www.mengyazhao.com\n')
n = sum(len(f) for _, _, f in os.walk(OUT)); size = sum(os.path.getsize(os.path.join(d, x)) for d, _, f in os.walk(OUT) for x in f)
print(f'{n} files, {size/1e6:.0f} MB')
