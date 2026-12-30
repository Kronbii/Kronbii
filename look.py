"""
The look of ramikronbi.com, for the pictures in README.md: olive on a warm
near-black or a warm light grey, 12 px corners, one card for everything.

page.py draws the header, titles, links, jobs and projects with it, and
open_source.py the three open-source cards, every day.

A README on a wide screen has 846 px, a little less with a scrollbar, so a row
is W = 828: three cards and the gaps between them, which are part of the
pictures because README.md can't space them. On screens up to 640 px each
picture gives way to its -phone twin, 320 units wide and stored at twice that.
"""
import os

from faces import Sheet, width, wrap

W, SLOT, CARD, GAP = 828, 276, 268, 12
PIC, ROUND = 160, 12                 # a card's picture is CARD x PIC
P_W, P_PIC = 320, 116                # the phone card and its picture's width
PHONE_MAX = 640
BLANK = 'assets/blank.svg'

# The site's own numbers (src/components/vneo/theme.css there).
LOOK = {
    'dark': dict(bg='#191914', surface='#22221e', sunk='#12120e', ink='#f0f0ec', ink2='#bbbbb7', ink3='#8c8c87',
                 hair='#3b3b37', sage='#cbcf97', sage_ink='#16170f', leaf='#94e282', amber='#f3ae5f', quiet='#33332e'),
    'light': dict(bg='#e0e0d7', surface='#eaebe1', sunk='#d4d4cb', ink='#20201b', ink2='#494943', ink3='#5f5f58',
                  hair='#cacbc1', sage='#54571d', sage_ink='#f3f4ea', leaf='#4f8c37', amber='#bf7118', quiet='#dcddd2'),
}
# Rami's emblem, in the box 8 14 108 96: its beak is at 111 54.
EMBLEM = ('M12 19 C20 36 46 49.5 111 54 C66 57.5 40 56 26 44 C20 38.5 15.5 30 12 19 Z'
          'M12 98 C20 76.6 46 59.7 111 54 C66 49.6 40 51.5 26 66.6 C20 73.5 15.5 84.2 12 98 Z'
          'M44.5 76 L51 79.5 C50 87.5 44 93.5 36 98 C32.5 100 29.5 102.5 26.5 106 C29 98 33 92.5 38.5 87.5 C42.5 84 44.6 80.5 44.5 76 Z')


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def svg(w, h, label, sheet, body, defs='', scale=1):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w * scale:g}" height="{h * scale:g}" viewBox="0 0 {w:g} {h:g}" '
            f'role="img" aria-label="{esc(label)}">\n<defs>{defs}{sheet.defs()}</defs>\n{body}\n</svg>\n')


def save(name, make):
    """make(theme, colours) -> the SVG, for both looks."""
    for theme, t in LOOK.items():
        path = f'assets/{name}-{theme}.svg'
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(make(theme, t))


def arrow(x, y, fill, size=13, stroke=20):
    """The site's arrow, ending at x: the emblem at the end of a stroke that thins towards it."""
    k = size / 108
    return (f'<g fill="{fill}"><path d="M{x - size - stroke + 5:g} {y - 1.2:g}L{x - size * .5:g} {y - .5:g}V{y + .5:g}L{x - size - stroke + 5:g} {y + 1.2:g}Z"/>'
            f'<path transform="translate({x - size:g} {y - 40 * k:g}) scale({k:.4f}) translate(-8 -14)" d="{EMBLEM}"/></g>')


# ── one card for everything ─────────────────────────────────────────────────
def desktop(c, place, pic, theme, t, lines):
    """c: title, line, and maybe role and credit. place: 0, 1 or 2 in its row. pic(theme, x, y, w, h) -> (defs, body)."""
    s, x = Sheet(), place * (GAP + CARD) - place * SLOT
    defs, art = pic(theme, x, 0, CARD, PIC)
    y = PIC + 28
    out = [s.text('head', x + 16, y, c['title'], 16.5, t['ink'], -.02)]
    if c.get('role'):
        y += 19
        out.append(s.text('mid', x + 16, y, c['role'], min(12.5, 12.5 * (CARD - 32) / width('mid', c['role'], 12.5)), t['sage'], -.005))
    y += 23
    for i, l in enumerate(wrap('body', c['line'], 13, CARD - 32)):
        out.append(s.text('body', x + 16, y + i * 18, l, 13, t['ink2']))
    h = PIC + (70 if c.get('role') else 51) + (lines - 1) * 18 + 18
    credit = ''
    if c.get('credit'):
        w = width('mid', c['credit'], 9.5)
        credit = (f'<rect x="{x + CARD - w - 18:.1f}" y="{PIC - 21}" width="{w + 12:.1f}" height="15" rx="5" fill="#12120e" opacity=".62"/>'
                  + s.text('mid', x + CARD - w - 12, PIC - 10.2, c['credit'], 9.5, '#f0f0ec'))
    body = (f'<g clip-path="url(#card)"><rect x="{x}" width="{CARD}" height="{h}" fill="{t["surface"]}"/>{art}{credit}</g>'
            f'<rect x="{x + .5}" y=".5" width="{CARD - 1}" height="{h - 1}" rx="{ROUND - .5}" fill="none" stroke="{t["hair"]}"/>' + ''.join(out))
    defs = f'<clipPath id="card"><rect x="{x}" width="{CARD}" height="{h}" rx="{ROUND}"/></clipPath>' + defs
    return svg(SLOT, h + 6, label(c), s, body, defs)


def phone(c, pic, theme, t):
    """The same card lying down: the picture on the left, as the site has it on a phone."""
    s, x, room = Sheet(), P_PIC + 14, P_W - P_PIC - 26
    title, line = wrap('head', c['title'], 15.5, room, -.02), wrap('body', c['line'], 12.2, room)
    tall = len(title) * 18.5 + (17 if c.get('role') else 0) + 5 + len(line) * 16.2
    h = round(max(118, tall + 30))
    y = (h - tall) / 2 + 13
    out = []
    for l in title:
        out.append(s.text('head', x, y, l, 15.5, t['ink'], -.02))
        y += 18.5
    if c.get('role'):
        out.append(s.text('mid', x, y, c['role'], min(11, 11 * room / width('mid', c['role'], 11)), t['sage']))
        y += 17
    y += 4
    for l in line:
        out.append(s.text('body', x, y, l, 12.2, t['ink2']))
        y += 16.2
    defs, art = pic(theme, 0, 0, P_PIC, h)
    body = (f'<g clip-path="url(#card)"><rect width="{P_W}" height="{h}" fill="{t["surface"]}"/>{art}</g>'
            f'<rect x=".5" y=".5" width="{P_W - 1}" height="{h - 1}" rx="{ROUND - 1.5}" fill="none" stroke="{t["hair"]}"/>' + ''.join(out))
    return svg(P_W, h + 4, label(c), s, body, f'<clipPath id="card"><rect width="{P_W}" height="{h}" rx="{ROUND - 1}"/></clipPath>' + defs, 2)


def label(c):
    return ': '.join(filter(None, [c['title'], c.get('role')])) + '. ' + c['line'] + (f' {c["credit"]}.' if c.get('credit') else '')


def cards(group):
    """group: [(name, card, picture)]. Writes them three to a row, each row as tall as its longest line needs."""
    for i, (name, c, pic) in enumerate(group):
        row = [g[1] for g in group[i // 3 * 3:i // 3 * 3 + 3]]
        lines = max(len(wrap('body', r['line'], 13, CARD - 32)) for r in row)
        save(name, lambda theme, t: desktop(c, i % 3, pic, theme, t, lines))
        save(name + '-phone', lambda theme, t: phone(c, pic, theme, t))


def button(text, t, main=False, gap=0):
    """A link: olive for the first, quiet for the rest. `gap` is the clear space after it."""
    s, h, size = Sheet(), 34, 13.5
    tw = width('ui', text, size)
    w = round(tw + 28 + (30 if main else 0))
    body = (f'<rect width="{w}" height="{h}" rx="9" fill="{t["sage"] if main else t["quiet"]}"/>'
            + s.text('ui', 14, 21.8, text, size, t['sage_ink'] if main else t['ink']) + (arrow(w - 13, h / 2, t['sage_ink']) if main else ''))
    return svg(w + gap, h, text, s, body)


def poster(im, w, h, title='', hot='', phone_=False, label_=''):
    """
    A printed poster across the page, the section's title on its dark foot, as
    the site opens each part. The same in both looks: it is a print. `im` is
    the picture as a data address; the space around it is part of the drawing.
    """
    s, (size, x, y), over, under = Sheet(), ((32, 18, 20) if phone_ else (50, 26, 26)), 18 if phone_ else 30, 6 if phone_ else 10
    r, out, at = ROUND + (0 if phone_ else 2), [], x
    a, b = title.split(hot) if hot else ('', '')
    for part, fill in ((a, '#f0f0ec'), (hot, '#cbcf97'), (b, '#f0f0ec')):
        if part:
            out.append(s.text('title', at, over + h - y, part, size, fill, -.04))
            at += width('title', part, size, -.04)
    foot = f'<rect y="{h * .42:g}" width="{w}" height="{h * .58:g}" fill="url(#foot)"/>' if title else ''
    body = (f'<g transform="translate(0 {over})" clip-path="url(#card)"><image href="{im}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice"/>{foot}</g>'
            + ''.join(out))
    defs = (f'<clipPath id="card"><rect width="{w}" height="{h}" rx="{r}"/></clipPath>'
            '<linearGradient id="foot" x2="0" y2="1"><stop stop-color="#14150f" stop-opacity="0"/><stop offset="1" stop-color="#14150f" stop-opacity=".72"/></linearGradient>')
    return svg(w, over + h + under, label_ or title, s, body, defs, 2 if phone_ else 1)


# ── what README.md says to show them ────────────────────────────────────────
def picture(name, alt, href=None):
    """
    The light or dark copy, and the phone twin in its place on a small screen.
    They are two pictures, and each shows a blank where the other belongs: for
    a viewer who has picked light or dark in GitHub's settings, GitHub rewrites
    any media query that mentions the colour scheme, so the width test needs a
    source of its own.
    """
    d = f'assets/{name}'
    pic = (f'<picture><source media="(max-width: {PHONE_MAX}px)" srcset="{BLANK}">'
           f'<source media="(prefers-color-scheme: dark)" srcset="{d}-dark.svg"><img alt="{esc(alt)}" src="{d}-light.svg"></picture>'
           f'<picture><source media="(min-width: {PHONE_MAX + 1}px)" srcset="{BLANK}">'
           f'<source media="(prefers-color-scheme: dark)" srcset="{d}-phone-dark.svg">'
           f'<source media="(prefers-color-scheme: light)" srcset="{d}-phone-light.svg"><img alt="" src="{BLANK}"></picture>')
    return f'<a href="{href}">{pic}</a>' if href else pic


def plain(name, alt, href):
    """One size for every screen (the buttons)."""
    return (f'<a href="{href}"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">'
            f'<img alt="{esc(alt)}" src="assets/{name}-light.svg"></picture></a>')


def still(name, alt, href=None):
    """The same in light and dark, with a phone twin."""
    pic = (f'<picture><source media="(max-width: {PHONE_MAX}px)" srcset="assets/{name}-phone.svg">'
           f'<img alt="{esc(alt)}" src="assets/{name}.svg"></picture>')
    return f'<a href="{href}">{pic}</a>' if href else pic
