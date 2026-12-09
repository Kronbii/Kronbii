"""
The README's top card: my name beside contour lines of an island shaped like
my emblem, its highest ground ringed in green and magenta. Still, no animation.

    python island.py

Writes assets/header-{light,dark}.svg (985 wide) and
assets/header-phone-{light,dark}.svg (320 units, stored at 2x for phones).
Local only (needs numpy, opencv and fontTools); the drawing never changes on
its own, so the daily workflow doesn't run it.

The other header ideas explored on 2026-12-09 (focus pull, type specimen,
emblem constellation, lens, diagrams and more) are kept, with screenshots
and their scripts, in ramikronbi.com's design library:
docs/design-ideas/README.md, "GitHub profile header".
"""
import os
import re

import cv2
import numpy as np

from card import MARK, SAGE, WIDTH, esc
from serif import NAME_FACE, TEXT_FACE

OUT = 'assets/header{}-{}.svg'
MONO = 'ConsolasFallback,Consolas,Menlo,monospace'
NAME = 'Rami Kronbi'
CAPS = 'EMBEDDED ROBOTICS · VISION'
LINE = 'I build for society.'
NOW = 'Oreyeon · CNRS-L · Chronos'
LABEL = (f'{NAME}. Embedded robotics and vision engineer. {LINE} Now at Oreyeon, CNRS-L and Chronos. '
         'Beside it, contour lines of an island shaped like my emblem.')
H = 360
PW, PH = 320, 356


def emblem_polys(x, y, width, n=24):
    """The emblem's outline as polygons (its cubic segments flattened), placed at (x, y), `width` wide."""
    s = width / 108
    polys = []
    for sub in re.findall(r'd="([^"]+)"', MARK):
        pts, cur = [], None
        for seg in re.findall(r'[MCLZ][^MCLZ]*', sub):
            nums = [float(v) for v in re.findall(r'-?\d+\.?\d*', seg[1:])]
            if seg[0] in 'ML':
                cur = (nums[0], nums[1])
                pts.append(cur)
            elif seg[0] == 'C':
                for j in range(0, len(nums), 6):
                    p0, p1, p2, p3 = cur, nums[j:j + 2], nums[j + 2:j + 4], nums[j + 4:j + 6]
                    for k in range(1, n + 1):
                        u = k / n
                        pts.append(tuple((1 - u) ** 3 * p0[i] + 3 * (1 - u) ** 2 * u * p1[i]
                                         + 3 * (1 - u) * u * u * p2[i] + u ** 3 * p3[i] for i in range(2)))
                    cur = tuple(p3)
        polys.append(np.array([(x + (px - 8) * s, y + (py - 14) * s) for px, py in pts]))
    return polys


def noise(shape, seed, scales, weights):
    rng = np.random.default_rng(seed)
    out = np.zeros(shape)
    for s, w in zip(scales, weights):
        small = rng.random((shape[0] // s + 2, shape[1] // s + 2))
        out += w * cv2.resize(small, (shape[1], shape[0]), interpolation=cv2.INTER_CUBIC)
    return (out - out.min()) / (out.max() - out.min())


def island(w, h, ex, ey, ew, scale):
    """
    Contour paths of the island: (summit rings, the rest). The height is the
    emblem's shape blurred at two scales, plus a little terrain noise; worked
    out at `scale` times the canvas for smooth lines.
    """
    W2, H2 = round(w * scale), round(h * scale)
    mask = np.zeros((H2, W2), np.uint8)
    for p in emblem_polys(ex * scale, ey * scale, ew * scale):
        cv2.fillPoly(mask, [np.round(p).astype(np.int32)], 255)
    m = mask.astype(float) / 255
    k = ew * scale / 300                       # blur and noise follow the emblem's size
    f = (cv2.GaussianBlur(m, (0, 0), 22 * k) + .55 * cv2.GaussianBlur(m, (0, 0), 7 * k)
         + .07 * noise((H2, W2), 21, [max(2, round(s * k)) for s in (60, 24, 9)], (.6, .3, .1)))
    f = cv2.GaussianBlur(f, (0, 0), 1.5 * k)
    lo, hi = np.percentile(f, 62), f.max()
    levels = np.linspace(lo, hi - .03 * (hi - lo), 16)
    top, rest = [], []
    for i, lv in enumerate(levels):
        cs, _ = cv2.findContours((f > lv).astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        for c in cs:
            if cv2.arcLength(c, True) < 24 * k:
                continue
            c = cv2.approxPolyDP(c, .8 * k, True)[:, 0, :] / scale
            d = 'M' + ' '.join(f'{x:.1f} {y:.1f}'.replace('.0 ', ' ') for x, y in c) + 'Z'
            (top if i >= len(levels) - 2 else rest).append(d)
    return ''.join(top), ''.join(rest)


def fringe(d, t, dx, width):
    m, g = t['fringe'][1], t['fringe'][0]
    return (f'<g style="mix-blend-mode:{t["blend"]}" opacity=".9" fill="none" stroke-width="{width}">'
            f'<path d="{d}" stroke="{m}" transform="translate({-dx} 0)"/><path d="{d}" stroke="{g}" transform="translate({dx} 0)"/></g>')


def ink(t):
    return t['ink'] if t is SAGE['light'] else '#e3ebde'


def mono(x, y, s, size, fill, ls=0, anchor='start'):
    a = f' text-anchor="{anchor}"' if anchor != 'start' else ''
    return (f'<text x="{x:g}" y="{y:g}" font-family="{MONO}" font-size="{size}" fill="{fill}" '
            f'letter-spacing="{ls}"{a} style="white-space:pre">{esc(s)}</text>')


def svg(w, h, t, body, scale=1):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w * scale}" height="{h * scale}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{esc(LABEL)}">\n'
            f'<defs><clipPath id="card"><rect width="{w}" height="{h}" rx="15"/></clipPath>{body[0]}</defs>\n'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="15" fill="{t["bg"]}"/>\n'
            f'<g clip-path="url(#card)">{body[1]}</g>\n'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="15" fill="none" stroke="{t["edge"]}"/>\n</svg>\n')


def desktop(t, top, rest):
    defs = ('<linearGradient id="fadeg" gradientUnits="userSpaceOnUse" x1="500" y1="0" x2="660" y2="0">'
            '<stop offset="0" stop-color="#000"/><stop offset="1" stop-color="#fff"/></linearGradient>'
            f'<mask id="fade"><rect width="{WIDTH}" height="{H}" fill="url(#fadeg)"/></mask>')
    x = 64
    body = (f'<g mask="url(#fade)"><path d="{rest}" fill="none" stroke="{ink(t)}" stroke-width=".7" opacity=".55"/></g>'
            + fringe(top, t, 1.6, 1.2) + f'<path d="{top}" fill="none" stroke="{t["key"]}" stroke-width="1.2"/>'
            + mono(x + 2, 118, CAPS, 12, t['key'], ls=2.6)
            + f'<path d="{NAME_FACE.path(NAME, x, 198, 86)}" fill="{ink(t)}"/>'
            + f'<line x1="{x + 2}" y1="232" x2="{x + 120}" y2="232" stroke="{t["key"]}" stroke-width="1.2"/>'
            + f'<path d="{TEXT_FACE.path(LINE, x + 1, 274, 27)}" fill="{t["fg"]}"/>'
            + mono(x + 2, 306, NOW, 13, t['muted'], ls=.4))
    return svg(WIDTH, H, t, (defs, body))


def phone(t, top, rest):
    defs = ('<linearGradient id="fadeg" gradientUnits="userSpaceOnUse" x1="0" y1="168" x2="0" y2="200">'
            '<stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
            f'<mask id="fade"><rect width="{PW}" height="{PH}" fill="url(#fadeg)"/></mask>')
    cx = PW / 2
    body = (f'<g mask="url(#fade)"><path d="{rest}" fill="none" stroke="{ink(t)}" stroke-width=".6" opacity=".55"/></g>'
            + fringe(top, t, 1.1, 1) + f'<path d="{top}" fill="none" stroke="{t["key"]}" stroke-width="1"/>'
            + mono(cx, 222, CAPS, 11, t['key'], ls=1.6, anchor='middle')
            + f'<path d="{NAME_FACE.path(NAME, cx, 268, 46, anchor="middle")}" fill="{ink(t)}"/>'
            + f'<line x1="{cx - 30}" y1="286" x2="{cx + 30}" y2="286" stroke="{t["key"]}" stroke-width="1"/>'
            + f'<path d="{TEXT_FACE.path(LINE, cx, 314, 20, anchor="middle")}" fill="{t["fg"]}"/>'
            + mono(cx, 338, NOW, 11, t['muted'], ls=.3, anchor='middle'))
    return svg(PW, PH, t, (defs, body), scale=2)


def main():
    os.makedirs('assets', exist_ok=True)
    d_top, d_rest = island(WIDTH, H, 628, 26, 300, 1)
    p_top, p_rest = island(PW, PH, 52, 12, 216, 2)
    for theme, t in SAGE.items():
        for kind, s in (('', desktop(t, d_top, d_rest)), ('-phone', phone(t, p_top, p_rest))):
            with open(OUT.format(kind, theme), 'w', encoding='utf-8') as f:
                f.write(s)
            print(f'wrote {OUT.format(kind, theme)} ({len(s) // 1024} KB)')


if __name__ == '__main__':
    main()
