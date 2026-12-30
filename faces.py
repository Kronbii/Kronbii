"""
ramikronbi.com's typefaces as outlines, so a README picture shows them exactly
as the site does without depending on the viewer's fonts.

    python faces.py        rebuild fonts/outlines.json from the .woff2 files

Rebuilding needs fontTools and brotli and is only for a change of face or size.
Drawing with them (Sheet, below) reads the JSON and needs nothing, so the daily
job can do it. Bricolage Grotesque has an optical size, so each use is cut at
the size it is set at. Both are under the SIL Open Font License.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
JSON = os.path.join(HERE, 'fonts', 'outlines.json')
CHARS = ''.join(map(chr, range(32, 127))) + '·’‘“”–—×°é…'
CUTS = {
    'name':  ('bricolage-grotesque.woff2', dict(wght=700, opsz=60)),
    'big':   ('bricolage-grotesque.woff2', dict(wght=560, opsz=96)),
    'title': ('bricolage-grotesque.woff2', dict(wght=650, opsz=36)),
    'motto': ('bricolage-grotesque.woff2', dict(wght=560, opsz=18)),
    'head':  ('bricolage-grotesque.woff2', dict(wght=620, opsz=18)),
    'mid':   ('bricolage-grotesque.woff2', dict(wght=520, opsz=14)),
    'body':  ('bricolage-grotesque.woff2', dict(wght=400, opsz=14)),
    'ui':    ('spline-sans-medium.woff2', None),
}


def build():
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont

    def pairs(font, wanted):
        out = {}
        for lookup in font['GPOS'].table.LookupList.Lookup:
            for st in lookup.SubTable:
                if lookup.LookupType == 9:
                    st = st.ExtSubTable
                if st.LookupType != 2:
                    continue
                cov = st.Coverage.glyphs
                if st.Format == 1:
                    for g1, ps in zip(cov, st.PairSet):
                        for r in ps.PairValueRecord:
                            v = getattr(r.Value1, 'XAdvance', 0) if r.Value1 else 0
                            if v and g1 in wanted and r.SecondGlyph in wanted:
                                out.setdefault((g1, r.SecondGlyph), v)
                else:
                    seconds = {}
                    for g in wanted:
                        seconds.setdefault(st.ClassDef2.classDefs.get(g, 0), []).append(g)
                    for g1 in cov:
                        if g1 not in wanted:
                            continue
                        rec = st.Class1Record[st.ClassDef1.classDefs.get(g1, 0)].Class2Record
                        for ci, r2 in enumerate(rec):
                            v = getattr(r2.Value1, 'XAdvance', 0) if r2.Value1 else 0
                            for g2 in seconds.get(ci, []) if v else []:
                                out.setdefault((g1, g2), v)
        return out

    faces = {}
    for name, (file, at) in CUTS.items():
        font = TTFont(os.path.join(HERE, 'fonts', file))
        if at:
            font = instantiateVariableFont(font, at)
        cmap, glyphs = font.getBestCmap(), font.getGlyphSet()
        have = [c for c in CHARS if ord(c) in cmap]
        char = {cmap[ord(c)]: c for c in have}
        out = {}
        for c in have:
            pen = SVGPathPen(glyphs, ntos=lambda v: str(round(v)))
            glyphs[cmap[ord(c)]].draw(pen)
            out[c] = [round(font['hmtx'][cmap[ord(c)]][0]), pen.getCommands()]
        kern = {char[a] + char[b]: v for (a, b), v in pairs(font, set(char)).items()} if 'GPOS' in font else {}
        faces[name] = dict(upm=font['head'].unitsPerEm, glyphs=out, kern=kern)
        print(f'{name:6} {len(out)} glyphs, {len(kern)} pairs, without {"".join(c for c in CHARS if c not in have)!r}')
    with open(JSON, 'w', encoding='utf-8') as f:
        json.dump(faces, f, ensure_ascii=False, separators=(',', ':'))


FACES = json.load(open(JSON, encoding='utf-8')) if os.path.exists(JSON) else {}


def width(face, s, size, ls=0):
    """How wide s is at `size`; ls is the letter-spacing in em, as in CSS."""
    f = FACES[face]
    u = sum(f['glyphs'].get(c, f['glyphs']['?'])[0] for c in s) + sum(f['kern'].get(s[i:i + 2], 0) for i in range(len(s) - 1))
    return u * size / f['upm'] + ls * size * len(s)


def wrap(face, s, size, room, ls=0):
    """s in lines no wider than `room`, evened out so the last is never one word alone."""
    def lines(limit):
        out, line = [], ''
        for word in s.split():
            if line and width(face, f'{line} {word}', size, ls) > limit:
                out.append(line)
                line = word
            else:
                line = f'{line} {word}'.strip()
        return out + [line]
    n, limit = len(lines(room)), room
    while limit > room * .8 and len(lines(limit - 2)) == n:
        limit -= 2
        if width(face, lines(limit)[-1], size, ls) > limit * .55:
            break
    return lines(limit)


class Sheet:
    """Text for one SVG: every glyph is drawn once in <defs> and placed from there."""

    def __init__(self):
        self.used = {}

    def text(self, face, x, y, s, size, fill, ls=0, anchor='start'):
        f = FACES[face]
        k, step = size / f['upm'], ls * f['upm']
        if anchor != 'start':
            x -= (width(face, s, size, ls) - ls * size) / (2 if anchor == 'middle' else 1)
        out, cx = [], 0
        for i, c in enumerate(s):
            c = c if c in f['glyphs'] else '?'
            adv, d = f['glyphs'][c]
            if d:
                gid = f'{face}{ord(c):x}'
                self.used[gid] = d
                out.append(f'<use href="#{gid}" x="{cx:.0f}"/>')
            cx += adv + step + f['kern'].get(s[i:i + 2], 0)
        return f'<g fill="{fill}" transform="translate({x:.2f} {y:.2f}) scale({k:.5f} {-k:.5f})">{"".join(out)}</g>'

    def defs(self):
        return ''.join(f'<path id="{i}" d="{d}"/>' for i, d in self.used.items())


if __name__ == '__main__':
    build()
