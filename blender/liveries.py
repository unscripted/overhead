"""Airline paint schemes for the HD models.

Each livery lists the aircraft types it is built for, a palette for the generic fuselage details (base,
belly, panel seams, door outlines, window frames), material color overrides, and paint functions:

  fuselage(P, sp, F)      painted on the full-wrap fuselage texture after the base coat, before windows
  fuselage_top(P, sp, F)  painted after windows and doors (titles, logos)
  fin(m, sp, F, path)     writes the vertical fin texture (fin UV: u = span, v = 0 / 1 trailing edge,
                          0.5 leading edge)

  python blender/build.py --livery SWA           every type in the livery
  python blender/build.py --livery SWA B738      one type

Output goes to blender/out/livery/<ICAO airline>/<type>.glb; tools/build-hd-models.mjs compresses it to
public/models/hd/livery/. The app uses these files for flights whose callsign starts with the airline code.

These are artistic approximations of the airlines' current schemes, drawn from public descriptions. Titles
use the Inter typeface (SIL Open Font License), not the airlines' own lettering.
"""
import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from paint import Canvas, srgb

FONT = next((p for p in ('/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf',
                         '/usr/share/fonts/opentype/inter/Inter-Bold.otf',
                         '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf') if os.path.exists(p)), None)


def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def to_u8(c):
    return np.array(srgb(c), np.uint8)


# ---------------------------------------------------------------------------------------------
# shared helpers
# ---------------------------------------------------------------------------------------------
def heart_inside(x, y):
    """Classic implicit heart, about 2.3 wide and 2.4 tall, centered near (0, 0), point toward -y."""
    a = x * x + y * y - 1
    return a * a * a - x * x * y * y * y <= 0


def heart_layers(x, y, cols, outline=0.10):
    """A heart split into three diagonal bands (lower left to upper right) inside an outline.
    Returns a list of (mask, color) to paint in order. x, y in heart units (see heart_inside)."""
    out = heart_inside(x, y)
    k = 1 + outline
    inner = heart_inside(x * k, (y - 0.05) * k)
    t = (x - 0.25 * y) / 1.3  # diagonal coordinate, -1..1
    gap = 0.045
    layers = [(out, cols['outline'])]
    layers.append((inner & (t < -0.22 - gap), cols['a']))
    layers.append((inner & (t >= -0.22 + gap) & (t < 0.30 - gap), cols['b']))
    layers.append((inner & (t >= 0.30 + gap), cols['c']))
    return layers


def text_mask(text, length_m, height_m, px_per_m=120):
    """Rasterize a title no longer than length_m; returns (mask float 0..1, meters per pixel)."""
    W, H = int(length_m * px_per_m), int(height_m * px_per_m * 1.6)
    size = int(height_m * px_per_m)
    font = ImageFont.truetype(FONT, size)
    while True:
        l, t, r, b = font.getbbox(text)
        if r - l <= W or size < 10:
            break
        size = int(size * 0.97)
        font = ImageFont.truetype(FONT, size)
    l, t, r, b = font.getbbox(text)
    img = Image.new('L', (r - l + 4, b - t + 4), 0)
    ImageDraw.Draw(img).text((2 - l, 2 - t), text, font=font, fill=255)
    return np.asarray(img, np.float32) / 255.0, 1.0 / px_per_m


def paste_title(arr, s, z, side, mask, mpp, s0, zc, both_sides=True):
    """Paint a title mask (rows top-down) on the fuselage, reading nose-to-tail on the left side and
    tail-to-nose on the right side, centered at height zc, starting at s0 (meters from the nose)."""
    h, w = mask.shape
    length = w * mpp
    col = (s - s0) / mpp
    col = np.where(side > 0, col, (length - (s - s0)) / mpp)
    row = (zc + h * mpp / 2 - z) / mpp
    ok = (col >= 0) & (col < w - 1) & (row >= 0) & (row < h - 1)
    if not both_sides:
        ok &= side > 0
    a = np.zeros(s.shape, np.float32)
    ci, ri = col[ok].astype(np.int32), row[ok].astype(np.int32)
    a[ok] = mask[ri, ci]
    return a


def blend(arr, alpha, color):
    c = to_u8(color).astype(np.float32)
    al = alpha[..., None]
    arr[:] = (arr.astype(np.float32) * (1 - al) + c * al).round().astype(np.uint8)


def with_pixels(P, fn):
    """Run fn(arr, s, z, phi, side) on the full-wrap fuselage canvas pixels, then write them back."""
    from PIL import ImageDraw as D
    c = P.c.c
    arr = np.array(c.img)
    s, z, phi, side = P.grid()
    fn(arr, s, z, phi, side)
    c.img = Image.fromarray(arr)
    c.d = D.Draw(c.img)


def fin_pixels(m, F, path, color_at, size=1024):
    """Write a fin texture: color_at(s, z) -> uint8 (..., 3) for physical points on the fin."""
    st, fu = m.info['fin_st']
    lex = np.array([d['le'][0] for d in st])
    lez = np.array([d['le'][2] for d in st])
    ch = np.array([d['chord'] for d in st])
    W = H = size * 2
    u = (np.arange(W) + 0.5) / W
    v = 1 - (np.arange(H) + 0.5) / H
    xc = np.where(v < 0.5, 1 - 2 * v, 2 * v - 1)[:, None]
    x = np.interp(u, fu, lex)[None, :] - xc * np.interp(u, fu, ch)[None, :]
    z = np.broadcast_to(np.interp(u, fu, lez)[None, :], x.shape)
    s = F.L / 2 - x
    arr = color_at(s, z)
    Image.fromarray(arr).resize((size, size), Image.LANCZOS).save(path, quality=88)
    return path


# ---------------------------------------------------------------------------------------------
# Southwest Airlines: "Heart" scheme (2014-): Bold Blue fuselage and belly, white title on the forward
# fuselage, a heart by the forward door and a large one on the belly, and silver, red and yellow
# stripes sweeping from the lower rear fuselage up onto the fin.
# ---------------------------------------------------------------------------------------------
SWA_BLUE = rgb('304CB2')
SWA_RED = rgb('E31837')
SWA_YELLOW = rgb('FFBF27')
SWA_SILVER = rgb('CCCCCC')
SWA_HEART = dict(outline=SWA_SILVER, a=SWA_BLUE, b=SWA_RED, c=SWA_YELLOW)


def swa_stripe_line(sp, F):
    """The forward edge of the tail stripes: a straight line in (s, z) from the belly ahead of the fin
    up to the fin trailing edge at mid height."""
    fn = sp['fin']
    sA, zA = fn['s_le'] - 0.15 * fn['cr'], -F.Rh
    eta = 0.55
    z0 = F.ztop(fn['s_le'] + fn['cr'] * 0.3) - 0.25
    le = fn['s_le'] + fn['h'] * eta * math.tan(math.radians(fn['sw']))
    sB = le + fn['cr'] + (fn['ct'] - fn['cr']) * eta
    zB = z0 + fn['h'] * eta
    k = (sB - sA) / (zB - zA)
    return lambda s, z: s - (sA + k * (z - zA))


def swa_bands(d):
    """Band index for distance d (meters, aft of the stripe line): 0 blue, 1 silver, 2 red, 3 yellow;
    blue again behind the yellow band."""
    return np.select([d < 0, d < 0.14, d < 1.2, d < 2.3], [0, 1, 2, 3], 0)


SWA_COLS = np.array([to_u8(SWA_BLUE), to_u8(SWA_SILVER), to_u8(SWA_RED), to_u8(SWA_YELLOW)])


def swa_fuselage(P, sp, F):
    dist = swa_stripe_line(sp, F)

    def fn(arr, s, z, phi, side):
        band = swa_bands(dist(s, z))
        m = band > 0
        arr[m] = SWA_COLS[band[m]]
        # belly heart, forward of the wing, point toward the tail
        R = (F.Rw + F.Rh) / 2
        sc = sp['wing']['s_le'] - 4.2
        size = min(1.5, F.Rw * 0.7)
        x = (phi - math.pi) * R / size
        y = -(s - sc) / size + 0.15
        for mask, col in heart_layers(x, y, SWA_HEART):
            arr[mask] = to_u8(col)
        swa_title(arr, s, z, side, sp, F)
    with_pixels(P, fn)


def swa_title(arr, s, z, side, sp, F):
    """White title from behind the forward door to just ahead of the wing (windows show through)."""
    pn = sp['paint']
    d1 = pn['doors'][0]
    wz = pn.get('wz', 0.16) * F.Rh
    s0 = d1[0] + d1[1] / 2 + 0.75
    s1 = sp['wing']['s_le'] - 0.6
    mask, mpp = text_mask('Southwest', s1 - s0, F.H * 0.42)
    blend(arr, paste_title(arr, s, z, side, mask, mpp, s0, wz + 0.05), (1, 1, 1))


def swa_fuselage_top(P, sp, F):
    pn = sp['paint']
    d1 = pn['doors'][0]
    wz = pn.get('wz', 0.16) * F.Rh

    def fn(arr, s, z, phi, side):
        # small heart next to the forward door, below the window line
        size = 0.30
        sc = d1[0] - d1[1] / 2 - 0.55
        x = (s - sc) / size * side
        y = (z - (wz - 0.35)) / size
        for mask_, col in heart_layers(x, y, SWA_HEART):
            arr[mask_] = to_u8(col)
    with_pixels(P, fn)


def swa_fin(m, sp, F, path):
    dist = swa_stripe_line(sp, F)
    return fin_pixels(m, F, path, lambda s, z: SWA_COLS[swa_bands(dist(s, z))])


LIVERIES = {
    'SWA': dict(
        name='Southwest Airlines',
        types=['B737', 'B738', 'B38M', 'B37M'],
        palette=dict(base=SWA_BLUE, belly=SWA_BLUE, seam=rgb('2A43A0'), line=rgb('22398C'),
                     frame=rgb('233A8E')),
        mats={'nacelle': SWA_BLUE, 'winglet': SWA_BLUE, 'fairing': SWA_BLUE},
        winglet=SWA_BLUE,
        fuselage=swa_fuselage,
        fuselage_top=swa_fuselage_top,
        fin=swa_fin,
    ),
}
