"""High-resolution copies of the game's bitmap font atlases, for sharp text at modern resolutions (docs/features/fonts.md).

The game draws its text from one atlas per font (ui/FFont.cpp): a texture of glyphs and a .fnt of where each is. The
main font (NewFontWithButtons_150) ships only as a 512 x 512 DXT5 texture, about 25 pixels to a capital, and at 1440p
and above the game magnifies it two to four times. This writes the same atlas at 4x (2048 x 2048), every glyph at
exactly four times its place, so the original .fnt still describes it (its u, v are fractions of the texture) and the
engine only swaps the texture.

Every glyph of the main font is white with a black drop shadow (the shading on the white is slight). An atlas pixel is
modelled as the face (white times a shading factor c, coverage f) over the shadow (black, coverage s):
    alpha = f + s (1 - f),  colour * alpha = c f
so f is recovered from the premultiplied luminance, s from what alpha has left. Only f is upscaled, by one of:

  gan    a learned 4x upscaler (Real-ESRGAN family, weights pinned in font_models.lock.toml) on f per glyph, padded with
         empty pixels so no glyph sees its neighbours;
  trace  f supersampled 8x (cubic), thresholded at half coverage, traced to Bezier outlines (potrace) and filled with
         8 x 8 supersampling at the target size.

The shadow is then remade from the upscaled face with the parameters fitted to the original (offset, blur, opacity:
fit_shadow), and c is the original's, smoothed and magnified. The pictures (the four gamepad buttons, the coin) are not
letters: their premultiplied colour and their alpha are upscaled with the GAN in either case. Mipmaps are made here
(alpha-weighted box filter), so the texture is never sampled below its own detail at low resolutions.

    python tools/assets/font_hires.py build [--font main] [--method gan|trace|all] [--model NAME]
    python tools/assets/font_hires.py sheet [--font main]        comparison sheets -> build/font_hires/<font>/
    python tools/assets/font_hires.py ship --font main --method <tag>     -> dist/pirates64_assets/fonts/<fnt name>_hd.dds

Inputs from unpacked/ (tools/fpk). Needs the venv of tools/assets/font_requirements.txt (torch with CUDA for gan).
"""
import argparse
import hashlib
import struct
import sys
import tomllib
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
UNPACKED = ROOT / 'unpacked'
WORK = ROOT / 'build' / 'font_hires'
OUT_DIR = ROOT / 'dist' / 'pirates64_assets' / 'fonts'
MODELS_LOCK = Path(__file__).resolve().parent / 'font_models.lock.toml'
MODELS_DIR = ROOT / 'artifacts' / 'models'

SCALE = 4  # the upscalers'; a font's 'scale' below 4 is the 4x result box-filtered down

# kind: 'white' = white face + black shadow, recoloured at run time (decomposed as above); 'picture' = upscaled as
# colour and alpha (the gold Capt Kidd fonts, whose texture is baked in; the handwriting; the sign-up font). The
# 1024-wide atlases are made at 2x: 2048 x 1024 already has the glyphs at the main font's 4x density or more.
# The game loads all of these (ui/FFont.cpp's callers); newfont18_gold and piratesxmenufontgold3 are never loaded.
FONTS = {
    'main': dict(fnt='Pak5/newfontwithbuttons_150.fnt', tex='Pak0/newfontwithbuttons_150.dds', kind='white', scale=4),
    'kidd30': dict(fnt='Pak0/capt kidd 30pt.fnt', tex='Pak0/capt kidd 30pt.dds', kind='picture', scale=4),
    'kidd48': dict(fnt='Pak7/capt kidd 48pt.fnt', tex='Pak3/capt kidd 48pt.dds', kind='picture', scale=2),
    'hand': dict(fnt='Pak7/pirateshand.fnt', tex='Pak3/pirateshand.dds', kind='picture', scale=4),
    'signup': dict(fnt='Pak4/signupfont_48pt.fnt', tex='Pak0/signupfont_48pt.dds', kind='picture', scale=2),
}
# The button pictures (A B X Y) and the coin: by their character in the .fnt.
PICTURES = '\x0e\x0f\x10\x11\x01'


# --- files -------------------------------------------------------------------------------------------------------

class Fnt:
    """The .fnt (ui/FFont.cpp FFont::Load): count n, n UTF-16 characters, the texture's width and height and the line
    height it was made at, n + 1 glyphs (u, v, width, uWidth, baseline, overhang; the last is the space)."""

    def __init__(self, path):
        d = Path(path).read_bytes()
        n = struct.unpack_from('<I', d, 0)[0]
        self.chars = d[4:4 + 2 * n].decode('utf-16le')
        o = 4 + 2 * n
        self.width, self.height, self.line_height = struct.unpack_from('<IIf', d, o)
        o += 12
        self.glyphs = [struct.unpack_from('<6f', d, o + 24 * i) for i in range(n + 1)]
        self.index = {c: i for i, c in enumerate(self.chars)}
        self.index.setdefault(' ', n)

    def rect(self, i):
        """Glyph i's rectangle in texture pixels: x, y, w, h."""
        u, v, w = self.glyphs[i][:3]
        return int(round(u * self.width)), int(round(v * self.height)), int(w), int(self.line_height)

    def glyph(self, ch):
        """The glyph the game draws for ch (a Unicode character): itself, or '?' (BuildFontText)."""
        i = self.index.get(ch)
        if i is None:
            i = self.index['?']
        return self.glyphs[i]


def load_atlas(path):
    return np.asarray(Image.open(path).convert('RGBA')).astype(np.float32) / 255.0


def mip_chain(rgba):
    """Alpha-weighted 2 x 2 box filter down to 1 x 1 (colour averaged by alpha: the shadow's black does not darken
    a neighbouring face's white more than the coverage says)."""
    levels = [rgba]
    while min(levels[-1].shape[:2]) > 1:
        a = levels[-1]
        h, w = a.shape[0] // 2, a.shape[1] // 2
        b = a[:h * 2, :w * 2].reshape(h, 2, w, 2, 4)
        alpha = b[..., 3].mean(axis=(1, 3))
        prem = (b[..., :3] * b[..., 3:4]).mean(axis=(1, 3))
        rgb = np.where(alpha[..., None] > 1e-6, prem / np.maximum(alpha[..., None], 1e-6), 0.0)
        levels.append(np.concatenate([rgb, alpha[..., None]], axis=2))
    return levels


def write_dds(path, rgba):
    """Uncompressed A8R8G8B8 DDS with the full mip chain."""
    levels = mip_chain(rgba)
    h, w = rgba.shape[:2]
    DDSD_CAPS, DDSD_HEIGHT, DDSD_WIDTH, DDSD_PITCH, DDSD_PIXELFORMAT, DDSD_MIPMAPCOUNT = 1, 2, 4, 8, 0x1000, 0x20000
    flags = DDSD_CAPS | DDSD_HEIGHT | DDSD_WIDTH | DDSD_PITCH | DDSD_PIXELFORMAT | DDSD_MIPMAPCOUNT
    DDPF_ALPHAPIXELS, DDPF_RGB = 1, 0x40
    DDSCAPS_COMPLEX, DDSCAPS_TEXTURE, DDSCAPS_MIPMAP = 8, 0x1000, 0x400000
    header = struct.pack('<4s7I44x', b'DDS ', 124, flags, h, w, w * 4, 0, len(levels))
    header += struct.pack('<8I', 32, DDPF_RGB | DDPF_ALPHAPIXELS, 0, 32, 0x00ff0000, 0x0000ff00, 0x000000ff, 0xff000000)
    header += struct.pack('<5I', DDSCAPS_COMPLEX | DDSCAPS_TEXTURE | DDSCAPS_MIPMAP, 0, 0, 0, 0)
    assert len(header) == 128
    data = [header]
    for lv in levels:
        q = np.clip(np.rint(lv * 255.0), 0, 255).astype(np.uint8)
        data.append(q[..., [2, 1, 0, 3]].tobytes())  # BGRA
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b''.join(data))


def save_png(path, rgba):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(np.rint(rgba * 255.0), 0, 255).astype(np.uint8)).save(path)


# --- models ------------------------------------------------------------------------------------------------------

def model_path(name):
    lock = tomllib.loads(MODELS_LOCK.read_text())['model']
    entry = next(m for m in lock if m['name'] == name)
    path = MODELS_DIR / entry['dir'] / entry['file']
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f'downloading {entry["url"]}')
        urllib.request.urlretrieve(entry['url'], path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest().upper()
    if digest != entry['sha256'].upper():
        sys.exit(f'{path}: sha256 {digest}, the lock says {entry["sha256"]}')
    return path


_models = {}


def upscale_gan(images, name):
    """4x upscale of float images (H, W, 3) in 0..1 with the named model; one at a time (they differ in size)."""
    import torch
    from spandrel import ModelLoader
    if name not in _models:
        m = ModelLoader().load_from_file(str(model_path(name)))
        assert m.scale == SCALE, (name, m.scale)
        _models[name] = m.cuda().eval()
    model = _models[name]
    out = []
    with torch.no_grad():
        for img in images:
            t = torch.from_numpy(np.ascontiguousarray(img.transpose(2, 0, 1)))[None].cuda()
            out.append(model(t)[0].clamp(0, 1).cpu().numpy().transpose(1, 2, 0))
    return out


# --- the face / shadow model -------------------------------------------------------------------------------------

def decompose(atlas, fnt, skip):
    """f (face coverage), s (shadow coverage), c (face shading) of a white-faced atlas, and the shadow's fit.

    The face's edges are darkened (a bevel, darkest up and left), so the premultiplied luminance alone makes the face
    too thin there. Instead: a first f from the luminance gives the shadow's fit; then f is what alpha leaves once
    the modelled shadow is taken out (alpha = f + s (1 - f)), refined twice. Up and left of a glyph the shadow is
    nothing and f is exactly the alpha."""
    a = atlas[..., 3]
    lum = atlas[..., :3].mean(axis=2)
    prem = lum * a
    f = np.clip(prem / 0.9, 0.0, 1.0)
    f = np.minimum(f, a)
    s = np.where(f < 0.999, np.clip((a - f) / np.maximum(1.0 - f, 1e-3), 0.0, 1.0), 0.0)
    shadow = fit_shadow(fnt, f, s, skip)
    for _ in range(3):
        s = shadow_of(f, *shadow)
        f = np.clip((a - s) / np.maximum(1.0 - s, 1e-3), 0.0, 1.0)
    s = np.where(f < 0.999, np.clip((a - f) / np.maximum(1.0 - f, 1e-3), 0.0, 1.0), 0.0)
    shadow = fit_shadow(fnt, f, s, skip)
    # The face's shade: the colour where the face is most of the pixel, spread outwards by normalised convolution.
    # Blurred by more than a pixel: below that it is the DXT5 blocks' noise, which magnified reads as blotches.
    sure = f > 0.5
    c0 = np.where(sure, prem / np.maximum(f, 1e-3), 0.0)
    w = ndimage.gaussian_filter(sure.astype(np.float32), 1.25)
    cs = ndimage.gaussian_filter(c0.astype(np.float32), 1.25)
    c = np.clip(np.where(w > 1e-3, cs / np.maximum(w, 1e-3), 1.0), 0.0, 1.0)
    return f, s, c, shadow


def shadow_of(f, dx, dy, sigma, opacity):
    """The modelled shadow of face coverage f: shifted down-right by (dx, dy), blurred, scaled."""
    g = ndimage.shift(f, (dy, dx), order=1, mode='constant')
    if sigma > 0:
        g = ndimage.gaussian_filter(g, sigma)
    return np.clip(g * opacity, 0.0, 1.0)


def fit_shadow(fnt, f, s, skip):
    """Least-squares (dx, dy, sigma, opacity) of the shadow over the letter glyphs, in original pixels."""
    # Whole plane at once: the glyphs' rectangles (separated by a column of nothing) are the measured area, and only
    # where the face does not cover the shadow.
    inside = np.zeros(f.shape, bool)
    for i, ch in enumerate(fnt.chars):
        if ch not in skip:
            x, y, w, h = fnt.rect(i)
            inside[y:y + h, x:x + w] = True
    m = inside & (f < 0.5)
    best = None
    for dx in np.arange(0.0, 3.01, 0.25):
        for dy in np.arange(0.0, 3.01, 0.25):
            for sigma in (0.0, 0.35, 0.5, 0.75, 1.0, 1.25):
                p = shadow_of(f, dx, dy, sigma, 1.0)[m]
                op = float((p * s[m]).sum()) / max(float((p * p).sum()), 1e-9)
                err = float(((np.clip(p * op, 0, 1) - s[m]) ** 2).sum())
                if best is None or err < best[0]:
                    best = (err, dx, dy, sigma, op)
    return best[1:]


# --- per glyph upscaling -----------------------------------------------------------------------------------------

PAD = 4


def glyph_crops(fnt, plane, indices):
    out = []
    for i in indices:
        x, y, w, h = fnt.rect(i)
        crop = np.zeros((h + 2 * PAD, w + 2 * PAD) + plane.shape[2:], np.float32)
        crop[PAD:PAD + h, PAD:PAD + w] = plane[y:y + h, x:x + w]
        out.append(crop)
    return out


def unpad(hi, k=SCALE):
    return hi[PAD * k:hi.shape[0] - PAD * k, PAD * k:hi.shape[1] - PAD * k]


def face_gan(crops, model):
    ups = upscale_gan([np.repeat(c[..., None], 3, axis=2) for c in crops], model)
    return [unpad(u.mean(axis=2)) for u in ups]


def bezier(p0, p1, p2, p3, n=12):
    t = np.linspace(0, 1, n)[1:, None]
    return ((1 - t) ** 3) * p0 + 3 * ((1 - t) ** 2) * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3


def face_trace(crops, sup=8):
    """Trace of the 1x faces, cubic-supersampled sup times."""
    return [vectorise(ndimage.zoom(c, sup, order=3, mode='grid-constant', grid_mode=True), sup) for c in crops]


def face_gan_trace(crops, model):
    """Trace of the GAN's faces: the upscaler's shapes with the outline's edges exact."""
    ups = upscale_gan([np.repeat(c[..., None], 3, axis=2) for c in crops], model)
    return [vectorise(u.mean(axis=2), SCALE) for u in ups]


def vectorise(big, sup, threshold=0.5, ss=8, alphamax=1.0, opttolerance=0.2):
    """The half-coverage outline of big (a padded glyph at sup times the original's size), traced to Bezier curves
    and filled at SCALE with ss x ss supersampling; unpadded."""
    import potrace
    out = []
    for c in [big]:
        mask = c > threshold
        # potracer traces the False pixels (with holes for True ones inside)
        paths = potrace.Bitmap(~mask).trace(turdsize=sup, alphamax=alphamax, opticurve=True,
                                             opttolerance=opttolerance)
        k = SCALE * ss / sup
        H, W = c.shape[0] * SCALE * ss // sup, c.shape[1] * SCALE * ss // sup
        acc = np.zeros((H, W), bool)
        for curve in paths:
            pts = [np.array([curve.start_point.x, curve.start_point.y])]
            for seg in curve.segments:
                e = np.array([seg.end_point.x, seg.end_point.y])
                if seg.is_corner:
                    pts += [np.array([seg.c.x, seg.c.y]), e]
                else:
                    pts += list(bezier(pts[-1], np.array([seg.c1.x, seg.c1.y]), np.array([seg.c2.x, seg.c2.y]), e))
            poly = Image.new('1', (W, H), 0)
            ImageDraw.Draw(poly).polygon([(float(p[0] * k), float(p[1] * k)) for p in pts], fill=1)
            acc ^= np.asarray(poly, bool)
        cov = acc.astype(np.float32)
        cov = cov.reshape(H // ss, ss, W // ss, ss).mean(axis=(1, 3))
        out.append(unpad(cov))
    return out[0]


def picture_gan(crops, model):
    """Pictures and baked-in colour: premultiplied colour and alpha upscaled apart, then divided again."""
    prem = [c[..., :3] * c[..., 3:4] for c in crops]
    alpha = [np.repeat(c[..., 3:4], 3, axis=2) for c in crops]
    up_p = upscale_gan(prem, model)
    up_a = upscale_gan(alpha, model)
    out = []
    for p, a in zip(up_p, up_a):
        a1 = a.mean(axis=2, keepdims=True)
        rgb = np.clip(p / np.maximum(a1, 1e-3), 0, 1)
        # Where the edge is thin the two upscales disagree and the division darkens it into a rim: the colour there
        # is the nearest well-covered pixel's.
        solid = a1[..., 0] > 0.6
        if solid.any():
            _, (iy, ix) = ndimage.distance_transform_edt(~solid, return_indices=True)
            rgb = np.where(solid[..., None], rgb, rgb[iy, ix])
        out.append(unpad(np.concatenate([rgb, a1], axis=2)))
    return out


def picture_gan_alpha(crops, model):
    """Coloured glyphs, shape and colour apart: the alpha upscaled by the GAN (the edges), the colour (straight, carried
    outwards into the empty pixels, so the edge does not fade to black) magnified cubically. The GAN's colour
    brightens and saturates the Capt Kidd gold and wipes its grain; this keeps the original's colour, the dark
    shadow's included (only the empty pixels take the nearest colour)."""
    up_a = upscale_gan([np.repeat(c[..., 3:4], 3, axis=2) for c in crops], model)
    out = []
    for c, a in zip(crops, up_a):
        solid = c[..., 3] > 0.05
        rgb = c[..., :3]
        if solid.any():
            _, (iy, ix) = ndimage.distance_transform_edt(~solid, return_indices=True)
            rgb = np.where(solid[..., None], rgb, rgb[iy, ix])
        rgb_hi = np.stack([magnify(rgb[..., k]) for k in range(3)], axis=2)
        out.append(unpad(np.concatenate([rgb_hi, a.mean(axis=2, keepdims=True)], axis=2)))
    return out


def compose_white(f_hi, c_hi, shadow):
    dx, dy, sigma, op = shadow
    s_hi = shadow_of(f_hi, dx * SCALE, dy * SCALE, sigma * SCALE, op)
    a = f_hi + s_hi * (1.0 - f_hi)
    rgb = np.where(a > 1e-4, c_hi * f_hi / np.maximum(a, 1e-4), 0.0)
    return np.concatenate([np.repeat(rgb[..., None], 3, axis=2), a[..., None]], axis=2)


def magnify(plane, k=SCALE):
    """Cubic magnification for smooth planes (the shading)."""
    return np.clip(ndimage.zoom(plane, k, order=3, mode='nearest', grid_mode=True), 0, 1)


def build(font, method, model):
    spec = FONTS[font]
    fnt = Fnt(UNPACKED / spec['fnt'])
    atlas = load_atlas(UNPACKED / spec['tex'])
    H, W = atlas.shape[:2]
    assert (W, H) == (fnt.width, fnt.height), 'the .fnt was made for this texture'
    out = np.zeros((H * SCALE, W * SCALE, 4), np.float32)
    # A character listed twice (the text fonts' list has ß twice) maps to its last glyph; the first is never written
    # by the font maker (it holds the debug heap's fill) and never drawn.
    count = len(fnt.chars)
    used = sorted(set(fnt.index[ch] for ch in fnt.chars))
    pics = [i for i in used if fnt.chars[i] in PICTURES] if spec['kind'] == 'white' else used
    letters = [i for i in used if i not in pics]
    log = []

    if letters:
        f, s, c, shadow = decompose(atlas, fnt, PICTURES)
        log.append('shadow dx %.2f dy %.2f sigma %.2f opacity %.3f (original pixels)' % shadow)
        crops = glyph_crops(fnt, f, letters)
        if method == 'trace':
            faces = face_trace(crops)
        elif method == 'gantrace':
            faces = face_gan_trace(crops, model)
        elif method == 'gan':
            faces = face_gan(crops, model)
        else:
            sys.exit(method)
        c_crops = glyph_crops(fnt, c, letters)
        for i, face, cc in zip(letters, faces, c_crops):
            x, y, w, h = fnt.rect(i)
            glyph = compose_white(face, unpad(magnify(cc)), shadow)
            out[y * SCALE:(y + h) * SCALE, x * SCALE:(x + w) * SCALE] = glyph
    if pics:
        crops = glyph_crops(fnt, atlas, pics)
        upscaled = picture_gan_alpha(crops, model) if method == 'ganalpha' else picture_gan(crops, model)
        for i, glyph in zip(pics, upscaled):
            x, y, w, h = fnt.rect(i)
            out[y * SCALE:(y + h) * SCALE, x * SCALE:(x + w) * SCALE] = glyph

    # Fidelity: the result box-filtered back to the original's size against the original, inside the glyphs.
    down = mip_chain(out)[2] if SCALE == 4 else None
    err_a, err_p = {}, {}
    for i in used:
        x, y, w, h = fnt.rect(i)
        o, d = atlas[y:y + h, x:x + w], down[y:y + h, x:x + w]
        err_a[i] = np.sqrt(np.mean((o[..., 3] - d[..., 3]) ** 2))
        err_p[i] = np.sqrt(np.mean((o[..., :3].mean(2) * o[..., 3] - d[..., :3].mean(2) * d[..., 3]) ** 2))
    worst = sorted(used, key=lambda i: -err_a[i])[:8]
    log.append('rms vs original at 1x: alpha %.4f, premultiplied luminance %.4f; worst alpha: %s' % (
        float(np.mean(list(err_a.values()))), float(np.mean(list(err_p.values()))),
        ', '.join('%r %.3f' % (fnt.chars[i], err_a[i]) for i in worst)))
    tag = method if method == 'trace' else f'{method}-{model}'
    scale = spec['scale']
    if scale != SCALE:
        out = mip_chain(out)[int(np.log2(SCALE // scale))]
    path = WORK / font / f'{tag}_x{scale}.png'
    save_png(path, out)
    (WORK / font / f'{tag}_x{scale}.txt').write_text('\n'.join(log) + '\n')
    print(path)
    for line in log:
        print('  ' + line)
    return path


# --- the game's text layout, for the comparison sheets -----------------------------------------------------------

def layout(fnt, text, spacing=1.0):
    """The quads BuildFontText makes for text (FTF_LEFT, no markup): (glyph, left, top) in texture pixels, y down,
    and the advance width."""
    quads, x, line_top = [], 0.5, 0.5
    for ch in text:
        if ch == '\n':
            line_top += fnt.line_height
            x = 0.5
            continue
        g = fnt.glyph(ch)
        if ch != ' ':
            quads.append((g, x, line_top + g[4] - 1.0))
        x += g[2] + spacing - g[5]
    return quads, x


def sample(levels, u, v, lod):
    """Trilinear (bilinear when there is one level) sample of a mip chain at normalised u, v; lod per pixel."""
    def bilinear(img, u, v):
        h, w = img.shape[:2]
        x = u * w - 0.5
        y = v * h - 0.5
        x0 = np.floor(x).astype(int)
        y0 = np.floor(y).astype(int)
        fx, fy = (x - x0)[..., None], (y - y0)[..., None]
        def at(yy, xx):
            return img[np.clip(yy, 0, h - 1), np.clip(xx, 0, w - 1)]
        return (at(y0, x0) * (1 - fx) * (1 - fy) + at(y0, x0 + 1) * fx * (1 - fy) +
                at(y0 + 1, x0) * (1 - fx) * fy + at(y0 + 1, x0 + 1) * fx * fy)
    if len(levels) == 1:
        return bilinear(levels[0], u, v)
    lod = np.clip(lod, 0, len(levels) - 1)
    l0 = int(np.floor(lod))
    l1 = min(l0 + 1, len(levels) - 1)
    t = lod - l0
    a = bilinear(levels[l0], u, v)
    if t == 0 or l1 == l0:
        return a
    return a * (1 - t) + bilinear(levels[l1], u, v) * t


def render(fnt, levels, text, factor, colour, bg):
    """text drawn at factor screen pixels per original texel, over bg (RGB 0..1), as the game's quads would be:
    pixel centres inside a quad take its texture, blended source-alpha over."""
    quads, width = layout(fnt, text)
    lines = text.count('\n') + 1
    W = int(np.ceil((width + 4) * factor)) + 8
    H = int(np.ceil((lines * fnt.line_height + 4) * factor)) + 8
    img = np.ones((H, W, 3), np.float32) * np.array(bg, np.float32)
    tex_scale = levels[0].shape[1] / fnt.width
    lod = float(np.log2(max(tex_scale / factor, 1e-6)))
    pictures = [fnt.glyph(ch) for ch in PICTURES if ch in fnt.index]
    for g, left, top in quads:
        u0, v0, gw = g[0], g[1], g[2]
        X0, Y0 = left * factor + 4, top * factor + 4
        X1, Y1 = X0 + gw * factor, Y0 + fnt.line_height * factor
        xs = np.arange(int(np.ceil(X0 - 0.5)), int(np.ceil(X1 - 0.5)))
        ys = np.arange(int(np.ceil(Y0 - 0.5)), int(np.ceil(Y1 - 0.5)))
        if len(xs) == 0 or len(ys) == 0:
            continue
        tx = (xs + 0.5 - X0) / (X1 - X0)
        ty = (ys + 0.5 - Y0) / (Y1 - Y0)
        U = u0 + tx[None, :] * gw / fnt.width
        V = v0 + ty[:, None] * fnt.line_height / fnt.height
        U, V = np.broadcast_to(U, (len(ys), len(xs))), np.broadcast_to(V, (len(ys), len(xs)))
        texel = sample(levels, U, V, lod)
        # the pictures are drawn white (BuildFontText: a character that is not printable keeps its own colours)
        tint = (1.0, 1.0, 1.0) if g in pictures else colour
        rgb = texel[..., :3] * np.array(tint, np.float32)
        a = texel[..., 3:4]
        yy, xx = np.meshgrid(ys, xs, indexing='ij')
        ok = (yy >= 0) & (yy < H) & (xx >= 0) & (xx < W)
        dst = img[yy[ok], xx[ok]]
        img[yy[ok], xx[ok]] = rgb[ok] * a[ok] + dst * (1 - a[ok])
    return img


def to_image(img):
    return Image.fromarray(np.clip(np.rint(img * 255.0), 0, 255).astype(np.uint8))


SAMPLES = [
    'The English Village of Barbados (pop. 3200)',
    'Talk to the Governor',
    'Divide the Plunder',
    '0123456789  12,500 gold  -3 +4 = 7%  "Yes?" (no!) A&B @ 5:30; x/y',
    'À É Ñ Ö Ü ß Æ æ ç é è ê ñ ö '
    'ü ¿ ¡ «» © ® œ',
    'Press \x0e or \x0f, then \x10 / \x11 for \x01 50',
]
# The game's palette for text: white on the HUD's dark sea, dark brown on parchment.
STYLES = [((1.0, 1.0, 1.0), (0.13, 0.20, 0.30)), ((0.24, 0.13, 0.05), (0.85, 0.76, 0.58))]
DIFFICULT = 'gyQ&@ßÆ,;\'"!.…'


def sheet(font):
    from PIL import ImageFont
    spec = FONTS[font]
    fnt = Fnt(UNPACKED / spec['fnt'])
    original = [load_atlas(UNPACKED / spec['tex'])]
    candidates = [('original (bilinear, as today)', original)]
    for p in sorted((WORK / font).glob(f'*_x[0-9].png')):
        candidates.append((p.stem, mip_chain(load_atlas(p))))
    label_font = ImageFont.load_default(16)
    # the coloured fonts are drawn white (their own colour)
    styles = STYLES if spec['kind'] == 'white' else [((1.0, 1.0, 1.0), bg) for _, bg in STYLES]
    # 1440p and 2160p at text size 100 (one texel = height / 768 pixels: DrawHudText, a 4:3 interface 640 wide)
    for res, factor in (('1440p', 1440 / 768), ('2160p', 2160 / 768), ('768p_size50', 0.5), ('768p', 1.0)):
        blocks = []
        for name, levels in candidates:
            rows = [render(fnt, levels, t, factor, *styles[n % 2]) for n, t in enumerate(SAMPLES)]
            w = max(r.shape[1] for r in rows)
            block = Image.new('RGB', (w, sum(r.shape[0] for r in rows) + 24), (40, 40, 40))
            ImageDraw.Draw(block).text((4, 2), name, fill=(255, 255, 0), font=label_font)
            yy = 24
            for r in rows:
                block.paste(to_image(r), (0, yy))
                yy += r.shape[0]
            blocks.append(block)
        W = max(b.width for b in blocks)
        out = Image.new('RGB', (W, sum(b.height for b in blocks)), (40, 40, 40))
        yy = 0
        for b in blocks:
            out.paste(b, (0, yy))
            yy += b.height
        path = WORK / font / f'sheet_{res}.png'
        out.save(path)
        print(path)
        # at 100%, narrow enough to be seen unscaled: the first two samples of each candidate
        focus = []
        for name, levels in candidates:
            a = render(fnt, levels, SAMPLES[0], factor, *styles[0])
            b = render(fnt, levels, SAMPLES[1], factor, *styles[1])
            block = Image.new('RGB', (1000, a.shape[0] + b.shape[0] + 18), (40, 40, 40))
            ImageDraw.Draw(block).text((4, 1), name, fill=(255, 255, 0), font=label_font)
            block.paste(to_image(a), (0, 18))
            block.paste(to_image(b), (0, 18 + a.shape[0]))
            focus.append(block)
        out = Image.new('RGB', (1000, sum(b.height for b in focus)), (40, 40, 40))
        yy = 0
        for b in focus:
            out.paste(b, (0, yy))
            yy += b.height
        path = WORK / font / f'focus_{res}.png'
        out.save(path)
        print(path)
    # 6x crops of difficult glyphs: the atlas texels themselves, each candidate magnified to the same size (the
    # original by nearest neighbour at 6x, the 4x atlases at 1.5x), over grey so the shadow shows.
    cells = []
    for name, levels in candidates:
        img = levels[0]
        k = img.shape[1] // fnt.width
        row = []
        for ch in DIFFICULT:
            i = fnt.index.get(ch)
            if i is None:
                continue
            x, y, w, h = fnt.rect(i)
            crop = img[y * k:(y + h) * k, x * k:(x + w) * k]
            bg = np.full(crop.shape[:2] + (3,), 0.5, np.float32)
            comp = crop[..., :3] * crop[..., 3:4] + bg * (1 - crop[..., 3:4])
            row.append(to_image(comp).resize((w * 6, h * 6), Image.NEAREST if k == 1 else Image.BICUBIC))
        cells.append((name, row))
    W = max(sum(c.width + 4 for c in row) for _, row in cells)
    H = sum(row[0].height + 24 for _, row in cells)
    out = Image.new('RGB', (W, H), (40, 40, 40))
    d = ImageDraw.Draw(out)
    yy = 0
    for name, row in cells:
        d.text((4, yy + 2), name, fill=(255, 255, 0), font=label_font)
        xx = 0
        for c in row:
            out.paste(c, (xx, yy + 24))
            xx += c.width + 4
        yy += row[0].height + 24
    path = WORK / font / 'crops_6x.png'
    out.save(path)
    print(path)


def ship(font, tag):
    spec = FONTS[font]
    src = WORK / font / f'{tag}_x{spec["scale"]}.png'
    # the name ui/FFont.cpp LoadSharperFontTexture looks for: the .fnt's, with _hd
    name = Path(spec['fnt']).stem.lower()
    dst = OUT_DIR / f'{name}_hd.dds'
    write_dds(dst, load_atlas(src))
    print(dst)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=('build', 'sheet', 'ship'))
    ap.add_argument('--font', default='main', choices=sorted(FONTS))
    ap.add_argument('--method', default='all', help='gan, trace or all (build); for ship the candidate\'s tag')
    ap.add_argument('--model', default='RealESRGAN_x4plus_anime_6B')
    args = ap.parse_args()
    if args.command == 'build':
        if args.method == 'all':
            build(args.font, 'trace', args.model) if FONTS[args.font]['kind'] == 'white' else None
            for m in [m['name'] for m in tomllib.loads(MODELS_LOCK.read_text())['model']]:
                build(args.font, 'gan', m)
        else:
            build(args.font, args.method, args.model)
    elif args.command == 'sheet':
        sheet(args.font)
    else:
        ship(args.font, args.method)


if __name__ == '__main__':
    main()
