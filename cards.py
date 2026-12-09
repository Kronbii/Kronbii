"""
What I build, as still photo cards: a real photo of each project, its
discipline, its name and one line, linking to its page on ramikronbi.com.

    python cards.py

Reads [[readme.build]] from profile.toml and writes, per project,
assets/build-<slug>-{light,dark}.svg (two to a row on desktop) and
assets/build-<slug>-phone-{light,dark}.svg (one to a row on phones, 320 units
stored at 2x), then the card rows between the build markers in README.md.

Photos come from ramikronbi.com's own images: read from a local checkout of
the site (PHOTOS, default ~/repos/portfolio-website/public/images), or
downloaded from the site when there's none. Each is cropped to the card and
embedded as a JPEG, since a README picture can't load anything else. Local
only (needs Pillow); the cards don't change on their own.
"""
import base64
import io
import os
import tomllib

import requests
from PIL import Image, ImageOps

from card import CONFIG, SAGE, esc
from parts import ADVANCE, BLANK, FONT, PHONE_MAX, slug, wrap

PHOTOS = os.environ.get('PHOTOS', os.path.expanduser('~/repos/portfolio-website/public/images'))
SITE = 'https://ramikronbi.com/images'
README = 'README.md'
START, END = '<!-- build:start -->', '<!-- build:end -->'

W, PH = 480, 250              # desktop card, in its own units; shown 405 px wide, two to a row
SHOWN = 405
PW, PPH = 320, 180            # phone card


def photo(path, w, h, focus):
    local = os.path.join(PHOTOS, path)
    if os.path.exists(local):
        im = Image.open(local)
    else:
        r = requests.get(f'{SITE}/{path}', timeout=30)
        r.raise_for_status()
        im = Image.open(io.BytesIO(r.content))
    im.seek(0)
    im = ImageOps.fit(im.convert('RGB'), (w, h), Image.LANCZOS, centering=tuple(focus))
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=72, optimize=True, progressive=True)
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()


def text(x, y, s, size, fill, weight=None, ls=None):
    w = f' font-weight="{weight}"' if weight else ''
    l = f' letter-spacing="{ls}"' if ls else ''
    return f'<text x="{x:g}" y="{y:g}" font-size="{size}" fill="{fill}"{w}{l}>{esc(s)}</text>'


def desktop(b, t, uri):
    lines = wrap(b['line'], int((W - 48) / (13 * ADVANCE)))
    if len(lines) > 3:
        print(f"warning: {b['title']}'s line takes {len(lines)} lines; three fit")
    h = PH + 96 + 20 * 3                      # every card the same height, so a row lines up
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{SHOWN}" height="{round(h * SHOWN / W)}" viewBox="0 0 {W} {h}" font-family="{FONT}" role="img" aria-label="{esc(b['title'])}: {esc(b['line'])}">
<style>text {{ white-space: pre; }}</style>
<defs><clipPath id="c"><rect width="{W}" height="{h}" rx="15"/></clipPath></defs>
<rect width="{W}" height="{h}" rx="15" fill="{t['bg']}"/>
<image href="{uri}" width="{W}" height="{PH}" clip-path="url(#c)" preserveAspectRatio="xMidYMid slice"/>
<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="15" fill="none" stroke="{t['edge']}"/>
{text(24, PH + 34, b['kicker'].upper(), 11, t['key'], ls=1.2)}
{text(24, PH + 62, b['title'], 18, t['ink'], '700')}
{''.join(text(24, PH + 92 + 20 * k, s, 13, t['fg']) for k, s in enumerate(lines))}
</svg>
"""


def phone(b, t, uri):
    pad = 14
    title = wrap(b['title'], int((PW - 2 * pad) / (16 * ADVANCE)))
    lines = wrap(b['line'], int((PW - 2 * pad) / (12 * ADVANCE)))
    y = PPH + 26
    out = [text(pad, y, b['kicker'].upper(), 11, t['key'], ls=1)]
    y += 24
    for s in title:
        out.append(text(pad, y, s, 16, t['ink'], '700'))
        y += 20
    y += 4
    for s in lines:
        out.append(text(pad, y, s, 12, t['fg']))
        y += 16.5
    h = round(y - 16.5 + 18)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{2 * PW}" height="{2 * h}" viewBox="0 0 {PW} {h}" font-family="{FONT}" role="img" aria-label="{esc(b['title'])}: {esc(b['line'])}">
<style>text {{ white-space: pre; }}</style>
<defs><clipPath id="c"><rect width="{PW}" height="{h}" rx="12"/></clipPath></defs>
<rect width="{PW}" height="{h}" rx="12" fill="{t['bg']}"/>
<image href="{uri}" width="{PW}" height="{PPH}" clip-path="url(#c)" preserveAspectRatio="xMidYMid slice"/>
<rect x=".5" y=".5" width="{PW - 1}" height="{h - 1}" rx="12" fill="none" stroke="{t['edge']}"/>
{chr(10).join(out)}
</svg>
"""


def picture(name, alt, href):
    """Desktop card, then its phone twin, as parts.picture() pairs them (blank where the other shows)."""
    d = f'assets/{name}'
    return (f'<a href="{href}"><picture><source media="(max-width: {PHONE_MAX}px)" srcset="{BLANK}">'
            f'<source media="(prefers-color-scheme: dark)" srcset="{d}-dark.svg">'
            f'<img alt="{esc(alt)}" src="{d}-light.svg"></picture>'
            f'<picture><source media="(min-width: {PHONE_MAX + 1}px)" srcset="{BLANK}">'
            f'<source media="(prefers-color-scheme: dark)" srcset="{d}-phone-dark.svg">'
            f'<source media="(prefers-color-scheme: light)" srcset="{d}-phone-light.svg">'
            f'<img alt="" src="{BLANK}"></picture></a>')


def main():
    with open(CONFIG, 'rb') as f:
        builds = tomllib.load(f).get('readme', {}).get('build', [])
    os.makedirs('assets', exist_ok=True)
    pics = []
    for b in builds:
        name = f'build-{slug(b["title"])}'
        big = photo(b['photo'], 2 * 400, round(2 * 400 * PH / W), b.get('focus', (.5, .5)))
        small = photo(b['photo'], 2 * 300, round(2 * 300 * PPH / PW), b.get('focus', (.5, .5)))
        for theme, t in SAGE.items():
            with open(f'assets/{name}-{theme}.svg', 'w', encoding='utf-8') as f:
                f.write(desktop(b, t, big))
            with open(f'assets/{name}-phone-{theme}.svg', 'w', encoding='utf-8') as f:
                f.write(phone(b, t, small))
        pics.append(picture(name, f'{b["title"]}: {b["line"]}', b['href']))
        print(f'card {b["title"]}')
    rows = ['\n'.join(pics[i:i + 2]) for i in range(0, len(pics), 2)]
    with open(README, encoding='utf-8') as f:
        text_ = f.read()
    if START in text_ and END in text_:
        head, rest = text_.split(START, 1)
        _, tail = rest.split(END, 1)
        text_ = f'{head}{START}\n' + '\n<br/>\n'.join(rows) + f'\n{END}{tail}'
        with open(README, 'w', encoding='utf-8') as f:
            f.write(text_)
        print(f'wrote {len(pics)} cards into {README}')
    else:
        print(f'{README} has no {START} ... {END} markers; skipped')


if __name__ == '__main__':
    main()
