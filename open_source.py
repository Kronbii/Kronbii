"""
The three open-source cards and my committers.top rank, in the look of
ramikronbi.com. The daily job runs it, so a newly merged fix or a new release
of easyPID shows up the next morning.

    ACCESS_TOKEN=... USER_NAME=Kronbii python open_source.py

The facts and the drawings' sums come from upstream.py, which drew the earlier
cards: easyPID's trace is its own update step run against a simulated motor;
the gyro log and the map are illustrations of the projects, not data from them.
If GitHub or committers.top can't be read, the last cards stay as they were.
"""
import math
import os
import random
import re
import sys

import requests

from look import LOOK, button, cards, save
from upstream import BAKED, RANK_BAKED, RANK_URL, STEPS, fetch, merged_with_baked, simulate, world

PROJECTS = [
    dict(key='easypid', title='easyPID', href='https://github.com/Kronbii/easyPID',
         line='My Arduino library that keeps a motor, an arm or a reading on target.'),
    dict(key='betaflight', title='Betaflight', href='https://github.com/betaflight/betaflight/pulls?q=is%3Apr+author%3AKronbii',
         line='The firmware that flies FPV drones, fixed where I found it broken.'),
    dict(key='openfront', title='OpenFront', href='https://github.com/openfrontio/OpenFrontIO/pulls?q=is%3Apr+author%3AKronbii',
         line='A real-time strategy game played in the browser.'),
]
RANK = dict(href='https://committers.top/lebanon', alt='My rank among the most active GitHub users in Lebanon by public commits, on committers.top')


def path(points):
    return 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in points)


def ground(t, x, y, w, h):
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{t["sunk"]}"/>'


def step(theme, x, y, w, h):
    """easyPID's step response: where it was asked to go, dashed, and how it got there, with anti-windup and without."""
    t, pad = LOOK[theme], w * .07
    on, off = simulate(True), simulate(False)
    values = [r[2] for r in on + off]
    lo, hi = min(values), max(values)
    px = lambda s: x + pad + (w - 2 * pad) * s / on[-1][0]
    py = lambda v: y + h * .8 - h * .6 * (v - lo) / (hi - lo)
    asked, last = [(px(0), py(0))], 0
    for at, v in STEPS:
        asked += [(px(at), py(last)), (px(at), py(v))]
        last = v
    asked.append((px(on[-1][0]), py(last)))
    line = lambda rows: path([(px(r[0]), py(r[2])) for r in rows[::4]])
    return '', (ground(t, x, y, w, h)
                + f'<path d="{path(asked)}" fill="none" stroke="{t["ink3"]}" stroke-width="1.2" stroke-dasharray="4 4"/>'
                + f'<path d="{line(off)}" fill="none" stroke="{t["amber"]}" stroke-width="1.4" opacity=".7"/>'
                + f'<path d="{line(on)}" fill="none" stroke="{t["sage"]}" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>')


def gyro(theme, x, y, w, h):
    """Three axes of a gyro log, each chasing the stick."""
    t, rnd, out = LOOK[theme], random.Random(15705), []
    for i, colour in enumerate((t['leaf'], t['sage'], t['amber'])):
        waves = [(k, rnd.uniform(.3, 1) / k ** .7, rnd.uniform(0, 2 * math.pi)) for k in (1, 2, 3, 5)]
        norm = sum(a for _, a, _ in waves)
        stick = lambda u: sum(a * math.sin(2 * math.pi * k * u / 300 + ph) for k, a, ph in waves) / norm
        real = lambda u: stick(u - 7) + .2 * (stick(u - 7) - stick(u - 14))
        mid, amp = y + h * (.22 + .28 * i), h * .115
        draw = lambda f: path([(x + u, mid - amp * f(u)) for u in range(0, int(w) + 3, 3)])
        out.append(f'<path d="{draw(stick)}" fill="none" stroke="{colour}" stroke-width="1.1" opacity=".45"/>'
                   f'<path d="{draw(real)}" fill="none" stroke="{colour}" stroke-width="2" stroke-linejoin="round"/>')
    return '', ground(t, x, y, w, h) + ''.join(out)


def land(theme, x, y, w, h):
    """Three territories that have spread over a pixel map until they met."""
    t, cell = LOOK[theme], 8
    cols, rows = int(w // cell) + 1, int(h // cell) + 1
    ground_, _, arrival, owner = min((world(cols, rows, n) for n in range(24)), key=lambda m: m[4])[:4]
    late = sorted(arrival.values())[int(len(arrival) * .9)]
    held = {k: owner[k] for k, v in arrival.items() if v <= late}
    square = lambda cells: ''.join(f'M{x + c * cell + .6:.1f} {y + r * cell + .6:.1f}h{cell - 1.2:g}v{cell - 1.2:g}h-{cell - 1.2:g}z' for c, r in sorted(cells))
    out = [f'<path d="{square(k for k in ground_ if k not in held)}" fill="{t["hair"]}"/>']
    for p, colour in enumerate((t['leaf'], t['sage'], t['amber'])):
        mine = {k for k, o in held.items() if o == p}
        edge = {k for k in mine if any((k[0] + a, k[1] + b) not in mine for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))}
        out.append(f'<path d="{square(mine - edge)}" fill="{colour}" opacity=".42"/><path d="{square(edge)}" fill="{colour}" opacity=".9"/>')
    return '', ground(t, x, y, w, h) + ''.join(out)


DRAW = {'easypid': step, 'betaflight': gyro, 'openfront': land}


def missing(names):
    return [n for n in names if not os.path.exists(f'assets/open/{n}-dark.svg')]


def rank():
    try:
        r = requests.get(RANK_URL, timeout=20)
        r.raise_for_status()
        n = int(re.search(r'Lebanon #(\d+)', r.text).group(1))
    except Exception as e:                  # the site, the network, or a new badge layout
        print(f'open_source.py: could not read the committers.top rank ({e})')
        if not missing(['rank']):
            return
        n = RANK_BAKED
    save('open/rank', lambda theme, t: button(f'#{n} in Lebanon by public commits', t))
    print(f'committers.top  #{n} in Lebanon')


def main():
    rank()
    try:
        live = fetch()
    except Exception as e:                  # the API, the network, or no token
        print(f'open_source.py: could not read GitHub ({e})')
        if not missing([p['key'] for p in PROJECTS]) and '--baked' not in sys.argv:
            return
        live = {}
    facts, group = merged_with_baked(live), []
    for p in PROJECTS:
        f = facts[p['key']]
        role = f'Author, version {f}' if p['key'] == 'easypid' else f'{len(f)} {"fix" if len(f) == 1 else "fixes"} merged by its maintainers'
        group.append((f'open/{p["key"]}', dict(p, role=role), DRAW[p['key']]))
        print(f'{p["title"]:11} {role}')
    cards(group)


if __name__ == '__main__':
    main()
