"""Graphics-text editor for SLW texture archives.

  python tools/gfx.py sheet NAME OUT.png [--tex N] [--grid] [--crop x,y,w,h] [--zoom Z]
  python tools/gfx.py preview NAME OUT.png [same options]   (after applying edits)
  python tools/gfx.py build [NAME ...]                  apply gfx/edits/NAME.json -> gfx/out/NAME.SLW

Textures come from gfx/layout.json (offset, size, format of each texture in the decompressed
archive; found with tools/texmatch.py from Flycast texture dumps + tools/texlayout.py guesses).
Coordinates are per texture, in display orientation (as the game shows it).

Edit file: {"edits": [ ... ]}, each:
  {"tex": N, "box":[x,y,w,h] | "find":[x,y,w,h], "text":"English", "style":"shadow", "font":"arialbd", "size":18,
  - find: region to search; box = tight bbox of the existing glyphs (alpha>40) in it, +pad 1.
  - grad: "h" for a horizontal fill->fill2 gradient (default vertical).
   "fill":"#ffffff", "fill2":"#88ccff", "edge":"#404040", "shadow":"#606060",
   "align":"center", "valign":"center", "clear":"auto", "fmt":"4444", "lines":["a","b"],
   "tracking":0, "squeeze":true}
  - box: area the original text occupies (and the English may use).
  - clear: "auto" (alpha 0 with the area's transparent colour), "none", "rows" (copy each row's
    colour from column box.x-1: for text on an opaque bar), "cols" (from row box.y-1) or "#rrggbbaa".
  - style: plain | shadow | outline | title (gradient fill+outline+shadow) | outline_shadow
  - text may contain "\n" for several lines; size = pixel height of a capital letter (cap height).
  - orient: "flipv" (stored upside-down), "cw" / "ccw" (sideways text, rotated clockwise /
    counter-clockwise from normal reading), "transpose" / "transverse" (mirrored across the main /
    anti-diagonal; SOFTKEY's sideways key labels are transverse);
    box stays in sheet coordinates.
  - "copy": {"from":[x,y,w,h], "to":[x,y]}  raw pixel block copy (for reusing art), no text.
"""
import argparse, json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import pvrtex, slw

TILE = 512 * 512 * 2
FONTDIR = 'C:/Windows/Fonts'
FONTS = {
    'arialbd': 'arialbd.ttf', 'arial': 'arial.ttf', 'arialnb': 'ARIALNB.TTF', 'arialn': 'ARIALN.TTF',
    'verdanab': 'verdanab.ttf', 'verdana': 'verdana.ttf', 'segoeb': 'segoeuib.ttf', 'segoe': 'segoeui.ttf',
    'segoeblk': 'seguibl.ttf', 'comicbd': 'comicbd.ttf', 'impact': 'impact.ttf', 'tahomabd': 'tahomabd.ttf',
    'trebucbd': 'trebucbd.ttf', 'bahn': 'bahnschrift.ttf', 'calibrib': 'calibrib.ttf',
    'ariblk': 'ariblk.ttf', 'segoesb': 'seguisb.ttf',
}


def raw_of(name):
    return open(os.path.join(ROOT, 'work', 'slw', name + '.bin'), 'rb').read()


def layout_of(name):
    lay = json.load(open(os.path.join(ROOT, 'gfx', 'layout.json')))
    return lay[name]


def load_tex(raw, t):
    """Texture t (layout entry) as RGBA image in display orientation (v-flipped)."""
    need = t['off'] + t['w'] * t['h'] * 2
    buf = raw if need <= len(raw) else raw + b'\0' * (need - len(raw))
    return pvrtex.read_tex(buf, t['off'], t['w'], t['h'], t['fmt'], 'tw').transpose(Image.FLIP_TOP_BOTTOM)


def encode_into(out, orig_img, new_img, t):
    """Write only the changed pixels of new_img (display orientation) into bytearray out."""
    w, h = t['w'], t['h']
    o = np.array(orig_img.transpose(Image.FLIP_TOP_BOTTOM))
    n = np.array(new_img.transpose(Image.FLIP_TOP_BOTTOM))
    ch = (o != n).any(-1).ravel()
    if not ch.any():
        return 0
    enc = bytearray(w * h * 2)
    pvrtex.write_tex(enc, 0, new_img.transpose(Image.FLIP_TOP_BOTTOM), t['fmt'], 'tw')
    idx = pvrtex.twiddle_index(w, h)        # linear -> twiddled position
    mask = np.zeros(w * h, bool)
    mask[idx[ch]] = True
    cur = np.frombuffer(bytes(out[t['off']:t['off'] + w * h * 2]), '<u2').copy()
    if len(cur) < w * h:
        cur = np.concatenate([cur, np.zeros(w * h - len(cur), np.uint16)])
    e16 = np.frombuffer(bytes(enc), '<u2')
    cur[mask] = e16[mask]
    end = min(len(out), t['off'] + w * h * 2)
    out[t['off']:end] = cur.astype('<u2').tobytes()[:end - t['off']]
    return int(ch.sum())


def font(name, px):
    return ImageFont.truetype(os.path.join(FONTDIR, FONTS.get(name, name)), px)


def hexc(c, default=None):
    if c is None:
        return default
    if isinstance(c, (list, tuple)):
        return tuple(c) + ((255,) if len(c) == 3 else ())
    c = c.lstrip('#')
    v = tuple(int(c[i:i + 2], 16) for i in range(0, len(c), 2))
    return v + ((255,) if len(v) == 3 else ())


def render_text(e, box_w, box_h):
    """Render the English text into an RGBA image of exactly box size."""
    SS = 4
    text = e['text']
    lines = text.split('\n')
    fname = e.get('font', 'arialbd')
    cap = e.get('size') or max(6, int(box_h / len(lines) * 0.62))
    # font px size so that cap height == cap
    probe = font(fname, 100)
    cb = probe.getbbox('H')
    cap_ratio = (cb[3] - cb[1]) / 100.0
    px = int(round(cap / cap_ratio * SS))
    f = font(fname, px)
    style = e.get('style', 'shadow')
    fill = hexc(e.get('fill'), (255, 255, 255, 255))
    fill2 = hexc(e.get('fill2'))
    edge = hexc(e.get('edge'), (40, 40, 40, 255))
    shadow = hexc(e.get('shadow'), (90, 90, 90, 255))
    ew = int(round(e.get('edge_w', 1.0 if style != 'title' else 1.5) * SS))
    so = e.get('shadow_off', [1, 1])
    track = e.get('tracking', 0) * SS
    asc, desc = f.getmetrics()
    lh = int((e.get('line_h') or (box_h / len(lines))) * SS)
    pad = 6 * SS
    # measure
    def line_w(s):
        if not track:
            return f.getlength(s)
        return sum(f.getlength(ch) for ch in s) + track * (len(s) - 1)
    W = int(max(line_w(s) for s in lines)) + 2 * pad
    H = lh * len(lines) + 2 * pad
    big = Image.new('RGBA', (W, H), (0, 0, 0, 0))

    def draw_text(img, color, stroke=0, stroke_fill=None, dx=0, dy=0):
        d = ImageDraw.Draw(img)
        for i, s in enumerate(lines):
            lw = line_w(s)
            align = e.get('align', 'center')
            x = pad + (W - 2 * pad - lw) / 2 if align == 'center' else (pad if align == 'left' else W - pad - lw)
            # vertically centre cap height in line box
            y = pad + i * lh + (lh - cap * SS) / 2 - (asc - f.getbbox('H')[3] + cap * SS) + cap * SS
            y = pad + i * lh + (lh - cap * SS) / 2 - f.getbbox('H')[1]
            if not track:
                d.text((x + dx, y + dy), s, font=f, fill=color, stroke_width=stroke, stroke_fill=stroke_fill)
            else:
                cx = x
                for ch in s:
                    d.text((cx + dx, y + dy), ch, font=f, fill=color, stroke_width=stroke, stroke_fill=stroke_fill)
                    cx += f.getlength(ch) + track

    if style in ('shadow', 'outline_shadow', 'title'):
        sw = ew if style != 'shadow' else 0
        draw_text(big, shadow, stroke=sw, stroke_fill=shadow, dx=so[0] * SS, dy=so[1] * SS)
    if style in ('outline', 'outline_shadow', 'title'):
        draw_text(big, edge, stroke=ew, stroke_fill=edge)
    if fill2 and style in ('title', 'outline', 'outline_shadow', 'plain', 'shadow'):
        mask = Image.new('L', (W, H), 0)
        ImageDraw.Draw(mask)
        tmp = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        draw_text(tmp, (255, 255, 255, 255))
        mask = tmp.split()[3]
        grad = Image.new('RGBA', (W, H))
        gd = ImageDraw.Draw(grad)
        if e.get('grad') == 'h':
            bb = mask.getbbox() or (0, 0, W, H)
            for xx in range(W):
                t = min(1, max(0, (xx - bb[0]) / max(1, bb[2] - bb[0])))
                c = tuple(int(fill[k] + (fill2[k] - fill[k]) * t) for k in range(4))
                gd.line([(xx, 0), (xx, H)], fill=c)
            lines_v = []
        else:
            lines_v = lines
        for i, s in enumerate(lines_v):
            y0 = pad + i * lh + (lh - cap * SS) / 2
            y1 = y0 + cap * SS
            for yy in range(int(pad + i * lh), int(pad + (i + 1) * lh)):
                t = min(1, max(0, (yy - y0) / max(1, y1 - y0)))
                c = tuple(int(fill[k] + (fill2[k] - fill[k]) * t) for k in range(4))
                gd.line([(0, yy), (W, yy)], fill=c)
        big = Image.composite(grad, big, mask) if True else big
        # composite keeps outline where mask==0
    else:
        draw_text(big, fill)
    # crop to content horizontally, keep line boxes vertically
    bb = big.getbbox()
    if bb is None:
        return Image.new('RGBA', (box_w, box_h))
    x0, x1 = bb[0], bb[2]
    big = big.crop((x0, pad, x1, H - pad + 0))
    # target size: height = box_h (line boxes), width scaled by same factor, squeeze if too wide
    tw = big.width / SS
    th = big.height / SS
    sx = 1.0
    maxw = box_w - e.get('margin', 0) * 2
    if tw > maxw:
        sx = maxw / tw
    out_w = max(1, int(round(tw * sx)))
    out_h = max(1, int(round(th)))
    small = big.resize((out_w, out_h), Image.LANCZOS)
    res = Image.new('RGBA', (box_w, box_h))
    align = e.get('align', 'center')
    ox = (box_w - out_w) // 2 if align == 'center' else (e.get('margin', 0) if align == 'left' else box_w - out_w - e.get('margin', 0))
    oy = (box_h - out_h) // 2 + e.get('dy', 0)
    ox += e.get('dx', 0)
    res.alpha_composite(small, (max(0, ox), max(0, oy)) if oy >= 0 else (max(0, ox), 0))
    return res


def tight_box(a, region, thr=40, pad=1):
    """Tight bbox of pixels with alpha > thr inside region [x,y,w,h] (+pad)."""
    x, y, w, h = region
    m = a[y:y + h, x:x + w, 3] > thr
    ys, xs = np.nonzero(m)
    if len(xs) == 0:
        return list(region)
    H, W = a.shape[:2]
    bx0 = max(0, x + xs.min() - pad)
    by0 = max(0, y + ys.min() - pad)
    bx1 = min(W, x + xs.max() + 1 + pad)
    by1 = min(H, y + ys.max() + 1 + pad)
    return [int(bx0), int(by0), int(bx1 - bx0), int(by1 - by0)]


def apply_edits(sheet, edits):
    a = np.array(sheet)
    a0 = a.copy()      # find boxes are measured on the original pixels, not on earlier edits
    for e in edits:
        if 'find' in e:
            e = dict(e)
            e['box'] = tight_box(a0, e['find'], e.get('thr', 40), e.get('pad', 1))
            if 'grow' in e:
                g = e['grow']
                b = e['box']
                e['box'] = [b[0] - g[0], b[1] - g[1], b[2] + g[0] + g[2], b[3] + g[1] + g[3]]
            if 'textbox' in e:   # where the English goes, if different from the cleared box
                pass
        if 'copy' in e:
            fx, fy, fw, fh = e['copy']['from']
            tx, ty = e['copy']['to']
            a[ty:ty + fh, tx:tx + fw] = a[fy:fy + fh, fx:fx + fw].copy()
            continue
        x, y, w, h = e['box']
        clr = e.get('clear', 'auto')
        reg = a[y:y + h, x:x + w]
        if clr == 'auto':
            # transparent colour of the area: most common rgb among alpha==0 pixels around
            ring = np.concatenate([a[max(0, y - 2):y, x:x + w].reshape(-1, 4), a[y + h:y + h + 2, x:x + w].reshape(-1, 4),
                                   reg.reshape(-1, 4)])
            z = ring[ring[:, 3] == 0]
            col = np.array([0, 0, 0, 0], np.uint8)
            if len(z):
                vals, cnt = np.unique(z[:, :3], axis=0, return_counts=True)
                col[:3] = vals[cnt.argmax()]
            reg[:] = col
        elif clr == 'rows':
            src = a[y:y + h, x - 1:x].copy()
            reg[:] = src
        elif clr == 'rows_r':
            src = a[y:y + h, x + w:x + w + 1].copy()
            reg[:] = src
        elif clr == 'cols':
            src = a[y - 1:y, x:x + w].copy()
            reg[:] = src
        elif clr == 'none':
            pass
        else:
            reg[:] = np.array(hexc(clr), np.uint8)
        if e.get('text'):
            o = e.get('orient')
            turns = {'cw': Image.ROTATE_270, 'ccw': Image.ROTATE_90,
                     'transpose': Image.TRANSPOSE, 'transverse': Image.TRANSVERSE}
            if o in turns:            # sideways: lay out in the swapped box, then turn it
                img = render_text(e, h, w).transpose(turns[o])
            else:
                img = render_text(e, w, h)
                if o == 'flipv':      # stored upside-down (the game samples it with flipped V)
                    img = img.transpose(Image.FLIP_TOP_BOTTOM)
            base = Image.fromarray(a[y:y + h, x:x + w].copy(), 'RGBA')
            if e.get('over', True):
                base.alpha_composite(img)
            a[y:y + h, x:x + w] = np.array(base)
    return Image.fromarray(a, 'RGBA')


def flat(img):
    bg = Image.new('RGBA', img.size, (70, 70, 70, 255))
    d = ImageDraw.Draw(bg)
    for yy in range(0, img.height, 8):
        for xx in range(0, img.width, 8):
            if (xx // 8 + yy // 8) % 2:
                d.rectangle([xx, yy, xx + 7, yy + 7], fill=(100, 100, 100, 255))
    bg.alpha_composite(img)
    return bg.convert('RGB')


def grid(img, step=32, x0=0, y0=0, z=1):
    pad = 24
    out = Image.new('RGB', (img.width + pad, img.height + pad))
    out.paste(img, (pad, pad))
    d = ImageDraw.Draw(out)
    for gx in range(0, img.width, step):
        v = x0 + gx // z
        d.line([pad + gx, pad, pad + gx, out.height], fill=(255, 255, 0) if v % 128 == 0 else (90, 90, 0))
        if v % (64 if z == 1 else 32) == 0:
            d.text((pad + gx + 1, 2), str(v), fill=(255, 255, 0))
    for gy in range(0, img.height, step):
        v = y0 + gy // z
        d.line([pad, pad + gy, out.width, pad + gy], fill=(0, 255, 255) if v % 128 == 0 else (0, 90, 90))
        d.text((1, pad + gy + 1), str(v), fill=(0, 255, 255))
    return out


def edits_of(name):
    p = os.path.join(ROOT, 'gfx', 'edits', name + '.json')
    if not os.path.exists(p):
        return None
    j = json.load(open(p, encoding='utf-8'))
    return j


def build(name, write=True):
    """Apply gfx/edits/NAME.json. Returns {tex_index: new image} (all textures)."""
    raw = raw_of(name)
    lay = layout_of(name)
    spec = edits_of(name) or []
    edits = spec['edits'] if isinstance(spec, dict) else spec
    origs = [load_tex(raw, t) for t in lay]
    news = list(origs)
    by_tex = {}
    for e in edits:
        by_tex.setdefault(e.get('tex', 0), []).append(e)
    for ti, es in sorted(by_tex.items()):
        news[ti] = apply_edits(origs[ti], es)
    out = bytearray(raw)
    changed = 0
    for ti in by_tex:
        changed += encode_into(out, origs[ti], news[ti], lay[ti])
    if write:
        os.makedirs(os.path.join(ROOT, 'gfx', 'out'), exist_ok=True)
        comp = slw.compress(bytes(out))
        assert slw.decompress(comp)[0] == bytes(out)
        open(os.path.join(ROOT, 'gfx', 'out', name + '.SLW'), 'wb').write(comp)
        print('%s: %d edits, %d px -> %d bytes' % (name, len(edits), changed, len(comp)))
    return news


def sheet_img(imgs, labels=None):
    W = sum(i.width for i in imgs) + 6 * (len(imgs) - 1)
    H = max(i.height for i in imgs)
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    x = 0
    for i in imgs:
        out.paste(i, (x, 0))
        x += i.width + 6
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd')
    ap.add_argument('args', nargs='*')
    ap.add_argument('--grid', action='store_true')
    ap.add_argument('--tex', type=int, help='only this texture index')
    ap.add_argument('--crop')
    ap.add_argument('--zoom', type=int, default=1)
    a = ap.parse_args()
    os.chdir(ROOT)
    if a.cmd in ('sheet', 'preview'):
        name, out = a.args
        lay = layout_of(name)
        raw = raw_of(name)
        imgs = [load_tex(raw, t) for t in lay] if a.cmd == 'sheet' else build(name, write=False)
        img = imgs[a.tex] if a.tex is not None else sheet_img(imgs)
        img = flat(img)
        x = y = 0
        if a.crop:
            x, y, w, h = map(int, a.crop.split(','))
            img = img.crop((x, y, x + w, y + h))
        if a.zoom > 1:
            img = img.resize((img.width * a.zoom, img.height * a.zoom), Image.NEAREST)
        if a.grid:
            img = grid(img, (32 if a.zoom == 1 else 16) * a.zoom, x, y, a.zoom)
        img.save(out)
    elif a.cmd == 'build':
        names = a.args or sorted(os.path.splitext(f)[0] for f in os.listdir('gfx/edits') if f.endswith('.json'))
        for n in names:
            build(n)


if __name__ == '__main__':
    main()
