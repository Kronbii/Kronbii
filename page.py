"""
Everything in README.md that doesn't change on its own: the header, the links,
the section titles, where I work and what I build, in the look of
ramikronbi.com (look.py). It then writes README.md itself, so the words live in
one place, the [page] tables of profile.toml.

    python page.py

Local only: it needs Pillow, numpy and rsvg-convert, and a checkout of the site
beside this one for its pictures (SITE, default ~/repos/portfolio-website). The
three open-source cards and my committers.top rank are drawn by
open_source.py, which the daily job runs.
"""
import base64
import io
import os
import re
import subprocess
import tomllib

import numpy as np
from PIL import Image, ImageOps

from faces import Sheet
from look import LOOK, P_W, ROUND, W, button, cards, heading, picture, plain, save, svg

SITE = os.environ.get('SITE', os.path.expanduser('~/repos/portfolio-website'))
IMG = f'{SITE}/public/images'
README = 'README.md'


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255


def jpeg(im, quality=80):
    buf = io.BytesIO()
    im.convert('RGB').save(buf, 'JPEG', quality=quality, optimize=True, progressive=True, subsampling=0 if quality > 84 else 2)
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()


def mix(a, b, k):
    return a * k + b * (1 - k)


# ── the header: the site's first screen, without anybody in it ──────────────
SCENE = {'dark': dict(fog=mix(rgb('#cbcf97'), rgb('#191914'), .27), far=.2, sign='#f0f0ec'),
         'light': dict(fog=mix(rgb('#f3f4ea'), rgb('#e0e0d7'), .8), far=.22, sign='#5b5e25')}


def lay(cv, im, x, y, op=1.):
    a = np.asarray(im.convert('RGBA'), np.float32) / 255
    x, y, (H, W_) = round(x), round(y), cv.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + a.shape[1], W_), min(y + a.shape[0], H)
    p = a[y0 - y:y1 - y, x0 - x:x1 - x]
    al = p[..., 3:] * op
    cv[y0:y1, x0:x1] = cv[y0:y1, x0:x1] * (1 - al) + p[..., :3] * al


def wide(path, w):
    im = Image.open(path).convert('RGBA')
    return im.resize((round(w), round(w * im.height / im.width)), Image.LANCZOS)


def scene(theme, w, h, tree, far, glow, ground=(.8, 1)):
    """The forest in fog and the cedar in front of it, at twice the size; tree and far are (x, y, width)."""
    k, t, bg = 2, SCENE[theme], rgb(LOOK[theme]['bg'])
    cv = np.ones((h * k, w * k, 3), np.float32) * bg
    yy, xx = np.mgrid[0:h * k, 0:w * k].astype(np.float32) / k
    d = np.hypot((xx - glow[0]) / glow[2], (yy - glow[1]) / glow[3])
    a = np.interp(d, [0, .3, .7, 1.05], [1, 1, .55, 0]).astype(np.float32)[..., None]
    cv = cv * (1 - a) + t['fog'] * a
    lay(cv, wide(f'{IMG}/vneo/cedar/far.webp', far[2] * k), far[0] * k, far[1] * k, t['far'])
    lay(cv, wide(f'{IMG}/vneo/cedar/tree-1334.webp', tree[2] * k), tree[0] * k, tree[1] * k)
    floor = np.clip((np.arange(h * k) / (h * k) - ground[0]) / (ground[1] - ground[0]), 0, 1).astype(np.float32)[:, None, None]
    floor = floor * floor * (3 - 2 * floor)
    cv = cv * (1 - floor) + bg * floor
    cv += np.random.default_rng(7).normal(0, .006, cv.shape[:2] + (1,))        # a trace of grain, so the fog has no steps in it
    return Image.fromarray((cv.clip(0, 1) * 255).round().astype(np.uint8))


def signature():
    src = open(f'{SITE}/src/components/vneo/signature-strokes.ts', encoding='utf-8').read()
    return ''.join(re.findall(r"\bd: '([^']+)'", src))


def header(c, strokes, phone=False):
    def make(theme, t):
        s = Sheet()
        if phone:
            w, h = P_W, 344
            im = scene(theme, w, h, (-30, -128, 330), (-70, -90, 480), (190, 140, 250, 190), (.5, .74))
            sw, sx, sy = 246, 58, 108
            words = [s.text('name', 20, h - 72, c['name'], 41, t['ink'], -.035)]
            words += [s.text('mid', 21, h - 47 + i * 20, l, 15.5, t['ink'], -.012) for i, l in enumerate(c['what'])]
        else:
            w, h = W, 400
            im = scene(theme, w, h, (18, -196, 560), (-242, -230, 1120), (450, 210, 520, 330))
            sw, sx, sy = 560, 216, 128
            words = [s.text('name', 172, h - 66, c['name'], 50, t['ink'], -.035),
                     s.text('mid', 174, h - 37, ' '.join(c['what']), 18, t['ink'], -.012)]
        r = ROUND + (0 if phone else 2)
        body = (f'<g clip-path="url(#card)"><image href="{jpeg(im, 82)}" width="{w}" height="{h}"/>'
                f'<path transform="translate({sx} {sy}) scale({sw / 4579:.5f})" fill-rule="evenodd" fill="{SCENE[theme]["sign"]}" d="{strokes}"/></g>'
                f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{r - .5}" fill="none" stroke="{t["hair"]}"/>' + ''.join(words))
        return svg(w, h, c['alt'], s, body, f'<clipPath id="card"><rect width="{w}" height="{h}" rx="{r}"/></clipPath>', 2 if phone else 1)
    return make


# ── the cards' pictures ─────────────────────────────────────────────────────
def open_image(path):
    """Pillow has no AVIF here, so the site's own sharp opens those."""
    if not path.endswith('.avif'):
        return Image.open(path)
    out = subprocess.run(['node', '-e', 'require(process.argv[1])(process.argv[2]).png().toBuffer().then(b=>process.stdout.write(b))',
                          f'{SITE}/node_modules/sharp', path], capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(out))


def photo(c):
    """A photograph fills its place; an object with nothing behind it stands on the card, in a little light."""
    src = open_image(f'{IMG}/{c["photo"]}')
    thing = src.mode == 'RGBA' and src.getextrema()[3][0] < 250
    src = src.convert('RGBA' if thing else 'RGB')

    def draw(theme, x, y, w, h):
        W2, H2 = round(w * 2), round(h * 2)
        focus = c.get('focus_phone' if w < 200 else 'focus', c.get('focus', (.5, .5)))
        if thing:
            t = LOOK[theme]
            yy, xx = np.mgrid[0:H2, 0:W2].astype(np.float32)
            d = np.hypot((xx / W2 - .5) / .62, (yy / H2 - .5) / .72)
            a = (np.clip(1 - d, 0, 1) ** 1.2 * (.2 if theme == 'dark' else .16))[..., None]
            cv = rgb(t['sunk'] if theme == 'dark' else t['surface']) * (1 - a) + rgb(t['sage'] if theme == 'dark' else '#8b8f45') * a
            box = src.getchannel('A').point(lambda v: 255 if v > 2 else 0).getbbox()
            im = src.crop(box)
            k = min(W2 * c.get('fill', .9) / im.width, H2 * c.get('fill', .9) / im.height)
            im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
            lay(cv, im, (W2 - im.width) / 2, (H2 - im.height) / 2)
            im = Image.fromarray((cv.clip(0, 1) * 255).round().astype(np.uint8))
        else:
            im = ImageOps.fit(src, (W2, H2), Image.LANCZOS, centering=tuple(focus))
        return '', f'<image href="{jpeg(im, 78)}" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" preserveAspectRatio="none"/>'
    return draw


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


# ── the page ────────────────────────────────────────────────────────────────
def rows(pics):
    """Three to a row, with no space between them: the gaps are in the pictures."""
    return '\n<br/>\n'.join(''.join(pics[i:i + 3]) for i in range(0, len(pics), 3))


def main():
    with open('profile.toml', 'rb') as f:
        p = tomllib.load(f)['page']
    strokes = signature()
    save('page/header', header(p['header'], strokes))
    save('page/header-phone', header(p['header'], strokes, phone=True))
    for s in p['sections']:
        save(f'page/title-{slug(s["title"])}', heading(s['title'], s['hot']))
        save(f'page/title-{slug(s["title"])}-phone', heading(s['title'], s['hot'], True))
    for i, l in enumerate(p['links']):
        save(f'page/link-{slug(l["label"])}', lambda theme, t: button(l['label'], t, main=i == 0))
    for kind in ('work', 'build'):
        cards([(f'page/{kind}-{slug(c["title"])}', c, photo(c)) for c in p[kind]])

    from open_source import PROJECTS, RANK
    title = {s['id']: picture(f'page/title-{slug(s["title"])}', s['title']) for s in p['sections']}
    say = lambda c: ': '.join(filter(None, [c['title'], c.get('role')])) + '. ' + c['line']
    show = lambda kind: rows([picture(f'page/{kind}-{slug(c["title"])}', say(c), c['href']) for c in p[kind]])
    links = '\n'.join(plain(f'page/link-{slug(l["label"])}', l['label'], l['href']) for l in p['links'])
    parts = [
        picture('page/header', p['header']['alt'], 'https://ramikronbi.com'), links,
        title['work'] + '\n<br/>\n' + show('work'),
        title['build'] + '\n<br/>\n' + show('build'),
        title['open'] + '\n<br/>\n' + rows([picture(f'open/{c["key"]}', f'{c["title"]}. {c["line"]}', c['href']) for c in PROJECTS]),
        plain('open/rank', RANK['alt'], RANK['href']),
    ]
    with open(README, 'w', encoding='utf-8') as f:
        f.write('<!-- Written by page.py from profile.toml: change it there. -->\n')
        f.write('\n\n'.join(f'<p align="center">\n{x}\n</p>' for x in parts) + '\n')
    size = sum(os.path.getsize(f'assets/page/{f}') for f in os.listdir('assets/page'))
    print(f'wrote {README} and {len(os.listdir("assets/page"))} pictures, {size // 1024} KB')


if __name__ == '__main__':
    main()
