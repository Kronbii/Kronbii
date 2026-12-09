"""
Newsreader italic (ramikronbi.com's serif) as SVG outlines, so a README picture
shows it exactly as drawn without depending on the viewer's fonts.

    from serif import NAME_FACE, TEXT_FACE
    d = NAME_FACE.path('Rami Kronbi', x, baseline, size)

The font is fonts/newsreader-italic.woff2 (SIL Open Font License, in
fonts/OFL-Newsreader.txt). Needs fontTools and brotli; used by local scripts
only, not by the daily workflow.
"""
import os
import re

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts', 'newsreader-italic.woff2')


class Face:
    """One weight and optical size of the variable font, with its pair kerning."""

    def __init__(self, wght, opsz):
        self.font = instantiateVariableFont(TTFont(FONT), {'wght': wght, 'opsz': opsz})
        self.upm = self.font['head'].unitsPerEm
        self.cmap = self.font.getBestCmap()
        self.glyphs = self.font.getGlyphSet()
        self.hmtx = self.font['hmtx']
        self.kern = self._pairs()

    def _pairs(self):
        """Pair kerning from GPOS (PairPos formats 1 and 2, through Extension lookups)."""
        out = {}
        for lookup in self.font['GPOS'].table.LookupList.Lookup:
            for st in lookup.SubTable:
                if lookup.LookupType == 9:
                    st = st.ExtSubTable
                if lookup.LookupType not in (2, 9) or not hasattr(st, 'Coverage'):
                    continue
                cov = st.Coverage.glyphs
                if st.Format == 1:
                    for g1, ps in zip(cov, st.PairSet):
                        for r in ps.PairValueRecord:
                            v = getattr(r.Value1, 'XAdvance', 0) if r.Value1 else 0
                            if v:
                                out.setdefault((g1, r.SecondGlyph), v)
                elif st.Format == 2:
                    c1, seconds = st.ClassDef1.classDefs, {}
                    for g, c in st.ClassDef2.classDefs.items():
                        seconds.setdefault(c, []).append(g)
                    for g1 in cov:
                        for ci, r2 in enumerate(st.Class1Record[c1.get(g1, 0)].Class2Record):
                            v = getattr(r2.Value1, 'XAdvance', 0) if r2.Value1 else 0
                            if v and ci in seconds:
                                for g2 in seconds[ci]:
                                    out.setdefault((g1, g2), v)
        return out

    def width(self, s, size):
        names = [self.cmap[ord(c)] for c in s]
        u = sum(self.hmtx[n][0] for n in names) + sum(self.kern.get(p, 0) for p in zip(names, names[1:]))
        return u * size / self.upm

    def path(self, s, x, y, size, anchor='start'):
        """SVG path data for s with its baseline at y; anchor 'middle' centres it on x."""
        if anchor == 'middle':
            x -= self.width(s, size) / 2
        k = size / self.upm
        names = [self.cmap[ord(c)] for c in s]
        pen = SVGPathPen(self.glyphs)
        cx = 0
        for i, n in enumerate(names):
            self.glyphs[n].draw(TransformPen(pen, (k, 0, 0, -k, x + cx * k, y)))
            cx += self.hmtx[n][0] + (self.kern.get((n, names[i + 1]), 0) if i + 1 < len(names) else 0)
        return re.sub(r'-?\d+\.\d+', lambda m: f'{float(m.group()):.1f}'.rstrip('0').rstrip('.'), pen.getCommands())


NAME_FACE = Face(340, 72)      # the name, set large
TEXT_FACE = Face(380, 24)      # a line of text
