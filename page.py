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

from faces import Sheet, width
from look import LOOK, P_W, ROUND, W, arrow, button, cards, picture, plain, poster, save, still, svg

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


def lay(cv, im, x, y, op=1.):
    a = np.asarray(im.convert('RGBA'), np.float32) / 255
    x, y, (H, W_) = round(x), round(y), cv.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + a.shape[1], W_), min(y + a.shape[0], H)
    p = a[y0 - y:y1 - y, x0 - x:x1 - x]
    al = p[..., 3:] * op
    cv[y0:y1, x0:x1] = cv[y0:y1, x0:x1] * (1 - al) + p[..., :3] * al


# ── the header: the site's first screen ─────────────────────────────────────
def signature():
    src = open(f'{SITE}/src/components/vneo/signature-strokes.ts', encoding='utf-8').read()
    return ''.join(re.findall(r"\bd: '([^']+)'", src))


def header(c, strokes, phone=False):
    """
    My name and my signature as land on a map (first.tsx there): level lines
    are the edges of wide strokes laid on each other from the outside in, and
    what I stand for is written on one of them, in a gap.
    """
    hexa = lambda v: '#' + ''.join(f'{round(x * 255):02x}' for x in v)

    def make(theme, t):
        s = Sheet()
        ink, bg = rgb(t['ink']), rgb(t['bg'])
        if phone:
            w, h, wide, x0, y0, gap, last, at, base, small = P_W, 326, 248, 36, 62, 270, 10, 2520 + 270 * 3, 2520, 14.5
            around = '<use href="#sig"/><path d="M0 1826H4579V2520H0Z"/>'
            k, land = wide / 4579, '<use href="#sig"/>'
        else:
            w, h, wide, x0, y0, gap, last, at, base, small = W, 384, 640, 94, 134, 196, 15, 884 + 196 * 3, 884, 14
            around = ('<path d="M0 190H4540V884H0Z"/><g transform="translate(5485 0)"><use href="#sig"/>'
                      '<path d="M420 380L1760 420V860L1387 960H895Z"/></g>')
            k, land = wide / 10064, '<use href="#sig" x="5485"/>'
        lines = ''.join(
            f'<use href="#land" fill="none" stroke="{hexa(mix(ink, bg, .56 * (1 - n / (last + 1))))}" stroke-width="{2 * gap * n}"/>'
            f'<use href="#land" fill="{t["bg"]}" stroke="{t["bg"]}" stroke-width="{2 * (gap * n - .5 / k):.0f}"/>'
            for n in range(last, 0, -1))
        size, y = .2165 * 4579 * k, y0 + at * k
        room = width('motto', c['motto'], small, -.012)
        r = ROUND + (0 if phone else 2)
        words = [s.text('big', x0 - .045 * size, y0 + base * k, c['name'], size, t['ink'], -.05),
                 f'<rect x="{x0 - 7}" y="{y - gap * k * .8:.1f}" width="{room + 14:.1f}" height="{gap * k * 1.6:.1f}" fill="{t["bg"]}"/>',
                 s.text('motto', x0, y + small * .34, c['motto'], small, t['ink'], -.012)]
        does = 13 if phone else 15.5
        words.append(s.text('body', 20 if phone else 26, h - (20 if phone else 25), c['what'], does, t['ink2'], -.008))
        if not phone:
            words += [s.text('ui', w - 26 - 42, h - 25, c['go'], 13.5, t['ink'], anchor='end'), arrow(w - 26, h - 29.5, t['ink'])]
        body = (f'<g clip-path="url(#card)"><rect width="{w}" height="{h}" fill="{t["bg"]}"/>'
                f'<g transform="translate({x0} {y0}) scale({k:.5f})" stroke-linejoin="round">{lines}<g fill="{t["ink"]}">{land}</g></g>{"".join(words)}</g>'
                f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{r - .5}" fill="none" stroke="{t["hair"]}"/>')
        defs = (f'<clipPath id="card"><rect width="{w}" height="{h}" rx="{r}"/></clipPath>'
                f'<path id="sig" d="{strokes}"/><g id="land">{around}</g>')
        return svg(w, h, c['alt'], s, body, defs, 2 if phone else 1)
    return make


# ── the posters: one opens each section, and the last says hello ────────────
def posters(sections, hello):
    """The pictures in posters/ are drawn by the site's docs/design-ideas/code/posters, cut wide for this page."""
    for s in [*sections, hello]:
        for phone, w, h in ((False, W, 300 if s is hello else 280), (True, P_W, 200)):
            twin = '-phone' if phone else ''
            with open(f'posters/{s["poster"]}{twin}.webp', 'rb') as f:
                im = 'data:image/webp;base64,' + base64.b64encode(f.read()).decode()
            with open(f'assets/page/poster-{s["poster"]}{twin}.svg', 'w', encoding='utf-8') as f:
                f.write(poster(im, w, h, s.get('title', ''), s.get('hot', ''), phone, s.get('alt', '')))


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
    posters(p['sections'], p['hello'])
    for i, l in enumerate(p['links']):
        save(f'page/link-{slug(l["label"])}', lambda theme, t: button(l['label'], t, main=i == 0))
    for kind in ('work', 'build'):
        cards([(f'page/{kind}-{slug(c["title"])}', c, photo(c)) for c in p[kind]])

    from open_source import PROJECTS, RANK
    title = {s['id']: still(f'page/poster-{s["poster"]}', s['title']) for s in p['sections']}
    say = lambda c: ': '.join(filter(None, [c['title'], c.get('role')])) + '. ' + c['line']
    show = lambda kind: rows([picture(f'page/{kind}-{slug(c["title"])}', say(c), c['href']) for c in p[kind]])
    links = '\n'.join(plain(f'page/link-{slug(l["label"])}', l['label'], l['href']) for l in p['links'])
    parts = [
        picture('page/header', p['header']['alt'], 'https://ramikronbi.com'), links,
        title['work'] + '\n<br/>\n' + show('work'),
        title['build'] + '\n<br/>\n' + show('build'),
        title['open'] + '\n<br/>\n' + rows([picture(f'open/{c["key"]}', f'{c["title"]}. {c["line"]}', c['href']) for c in PROJECTS]),
        plain('open/rank', RANK['alt'], RANK['href']),
        still(f'page/poster-{p["hello"]["poster"]}', p['hello']['alt'], p['hello']['href']),
    ]
    with open(README, 'w', encoding='utf-8') as f:
        f.write('<!-- Written by page.py from profile.toml: change it there. -->\n')
        f.write('\n\n'.join(f'<p align="center">\n{x}\n</p>' for x in parts) + '\n')
    size = sum(os.path.getsize(f'assets/page/{f}') for f in os.listdir('assets/page'))
    print(f'wrote {README} and {len(os.listdir("assets/page"))} pictures, {size // 1024} KB')


if __name__ == '__main__':
    main()
