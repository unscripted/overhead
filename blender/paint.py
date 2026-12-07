"""Procedural paint textures (window rows, doors, panel lines, control surfaces).

Fuselage UV: u = distance from the nose / length, v = |angle from the crown| / pi (both sides share
the texture, so it is mirrored left/right). Wing UV: u = spanwise fraction, v = 0 upper trailing edge,
0.5 leading edge, 1 lower trailing edge.
"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SS = 2  # supersampling


def srgb(c):
    return tuple(int(round(255 * min(1, max(0, x)))) for x in c)


class Canvas:
    def __init__(self, w, h, base):
        self.W, self.H = w * SS, h * SS
        self.size = (w, h)
        self.img = Image.new('RGB', (self.W, self.H), srgb(base))
        self.d = ImageDraw.Draw(self.img)

    def px(self, u, v):
        return (u * self.W, (1 - v) * self.H)  # Blender UV v=0 is the bottom row

    def poly(self, pts_uv, fill=None, outline=None, width=1):
        P = [self.px(u, v) for u, v in pts_uv]
        if fill is not None:
            self.d.polygon(P, fill=srgb(fill))
        if outline is not None:
            self.d.line(P + [P[0]], fill=srgb(outline), width=max(1, int(width * SS)), joint='curve')

    def line(self, pts_uv, color, width=1):
        self.d.line([self.px(u, v) for u, v in pts_uv], fill=srgb(color), width=max(1, int(width * SS)))

    def rect(self, u0, v0, u1, v1, fill=None, outline=None, width=1):
        self.poly([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], fill, outline, width)

    def save(self, path, blur=0):
        im = self.img.resize(self.size, Image.LANCZOS)
        if blur:
            im = im.filter(ImageFilter.GaussianBlur(blur))
        im.save(path, quality=88)
        return path


def rounded(cx, cy, hw, hh, r, n=6):
    """Rounded rectangle outline points in physical (s, z) coordinates."""
    pts = []
    for (sx, sy, a0) in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        ox, oy = cx + sx * (hw - r), cy + sy * (hh - r)
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    return pts


class MirrorCanvas:
    """Full-wrap fuselage texture (v = angle from the crown / 2pi, left side first): every half-texture
    drawing call is drawn on both sides, so airline liveries can put non-mirrored art (titles) per side."""

    def __init__(self, w, h, base):
        self.c = Canvas(w, h * 2, base)

    def _both(self, pts):
        return [(u, v / 2) for u, v in pts], [(u, 1 - v / 2) for u, v in pts]

    def poly(self, pts_uv, fill=None, outline=None, width=1):
        for side in self._both(pts_uv):
            self.c.poly(side, fill, outline, width)

    def line(self, pts_uv, color, width=1):
        for side in self._both(pts_uv):
            self.c.line(side, color, width)

    def __getattr__(self, k):
        return getattr(self.c, k)


class FuselagePaint:
    """Paints onto the fuselage texture using physical coordinates (s = meters from nose, z = meters).
    full=True: the texture wraps all the way around (see MirrorCanvas)."""

    def __init__(self, fus, w=4096, h=1024, base=(0.93, 0.935, 0.94), full=False):
        self.f = fus
        self.full = full
        self.c = MirrorCanvas(w, h, base) if full else Canvas(w, h, base)

    def grid(self):
        """Per-pixel physical coordinates of the full-wrap canvas: s (meters from nose), z (meters),
        phi (radians from the crown, 0..2pi, left side first) and side (+1 left, -1 right)."""
        f, c = self.f, self.c.c
        u = (np.arange(c.W) + 0.5) / c.W
        v = 1 - (np.arange(c.H) + 0.5) / c.H
        s = u * f.L
        zt = np.array([f.ztop(x) for x in s], np.float32)
        zb = np.array([f.zbot(x) for x in s], np.float32)
        zw = np.array([f.zw(x) for x in s], np.float32)
        phi = (2 * np.pi * v).astype(np.float32)
        cs = np.cos(phi)
        cz = (np.sign(cs) * np.abs(cs) ** (2 / f.sq))[:, None]
        z = zw[None, :] + np.where(cz > 0, (zt - zw)[None, :] * cz, (zw - zb)[None, :] * cz)
        side = np.where(phi < np.pi, 1, -1)[:, None]
        return np.broadcast_to(s[None, :], z.shape), z, phi[:, None], side

    def uv_sz(self, s, z):
        f = self.f
        zt, zb, zw = f.ztop(s), f.zbot(s), f.zw(s)
        if z >= zw:
            c = (z - zw) / max(zt - zw, 1e-6)
        else:
            c = -(zw - z) / max(zw - zb, 1e-6)
        c = max(-1.0, min(1.0, c))
        e = f.sq
        # invert superellipse: cos component = sign(c)|cos|^(2/e)
        cphi = math.copysign(abs(c) ** (e / 2), c)
        phi = math.acos(max(-1, min(1, cphi)))
        return (s / f.L, phi / math.pi)

    def uv_sp(self, s, phi_deg):
        return (s / self.f.L, phi_deg / 180.0)

    def poly_sz(self, pts, fill=None, outline=None, width=1):
        self.c.poly([self.uv_sz(s, z) for s, z in pts], fill, outline, width)

    def uv_any(self, s, z):
        """z: height as a fraction of the half-height, or 'c' for the crown line (5 degrees off center)."""
        if z == 'c':
            return self.uv_sp(s, 5)
        return self.uv_sz(s, z * self.f.Rh)

    def poly_mixed(self, pts, fill=None, outline=None, width=1):
        self.c.poly([self.uv_any(s, z) for s, z in pts], fill, outline, width)

    def poly_sp(self, pts, fill=None, outline=None, width=1):
        self.c.poly([self.uv_sp(s, p) for s, p in pts], fill, outline, width)

    def band(self, s0, s1, z0, z1, color):
        """Horizontal band between heights, following the surface (e.g. belly)."""
        steps = 60
        top = [self.uv_sz(s0 + (s1 - s0) * k / steps, z1) for k in range(steps + 1)]
        bot = [self.uv_sz(s0 + (s1 - s0) * k / steps, z0) for k in range(steps, -1, -1)]
        self.c.poly(top + bot, fill=color)

    def ring_line(self, s, color, phi0=0, phi1=180, width=1):
        self.c.line([self.uv_sp(s, phi0), self.uv_sp(s, phi1)], color, width)

    def long_line(self, s0, s1, z, color, width=1):
        steps = 40
        self.c.line([self.uv_sz(s0 + (s1 - s0) * k / steps, z) for k in range(steps + 1)], color, width)


class WingPaint:
    def __init__(self, w=1024, h=1024, base=(0.86, 0.87, 0.88)):
        self.c = Canvas(w, h, base)

    def up(self, u, xc):
        return (u, 0.5 * (1 - xc))

    def lo(self, u, xc):
        return (u, 0.5 + 0.5 * xc)

    def panel(self, u0, u1, x0, x1, surf, fill=None, outline=None, width=1):
        f = self.up if surf == 'up' else self.lo
        self.c.poly([f(u0, x0), f(u1, x0), f(u1, x1), f(u0, x1)], fill, outline, width)

    def chord_line(self, u0, u1, xc, color, width=1, both=True):
        self.c.line([self.up(u0, xc), self.up(u1, xc)], color, width)
        if both:
            self.c.line([self.lo(u0, xc), self.lo(u1, xc)], color, width)

    def span_line(self, u, x0, x1, color, width=1, surf='up'):
        f = self.up if surf == 'up' else self.lo
        self.c.line([f(u, x0), f(u, x1)], color, width)
