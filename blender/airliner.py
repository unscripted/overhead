"""Jet airliner builder: lofted fuselage, airfoil wings with winglets, high-bypass engines with fans,
pylons, flap-track fairings, belly fairing, tail, retractable gear and painted skin textures."""
import math
import numpy as np
from geom import (Model, loft, lathe, surface, densify, cylinder, ellipsoid, airfoil, ease_out, ease_poly,
                  smooth, unit, rot)
from paint import FuselagePaint, WingPaint, rounded

D2R = math.pi / 180


class Fuselage:
    def __init__(self, sp):
        f = sp['fus']
        self.L, self.W, self.H = sp['L'], f['W'], f['H']
        self.Rw, self.Rh = self.W / 2, self.H / 2
        self.n = f['nose']
        self.t = f['tail']
        self.sq = f.get('sq', 2.0)
        self.hump = f.get('hump')

    def _nose(self, s, key, p):
        return ease_out(s / self.n[key], self.n[p])

    def _tail(self, s, key, k):
        t = (self.L - s) / self.t[key]
        b = self.t.get('boom')
        if b is not None:  # helicopter tail boom: thin for most of its length, then a quick rise to the cabin
            t = np.clip(t, 0.0, 1.0)
            return 0.12 * t + 0.88 * smooth((t - b) / (1 - b)) ** self.t[k]
        return ease_poly(t, self.t[k])

    def ztop(self, s):
        Rh, n, t = self.Rh, self.n, self.t
        a = n['tip'] * Rh + (Rh - n['tip'] * Rh) * self._nose(s, 'Lt', 'pt')
        tip = t['tz'] * Rh + t['tr']
        b = tip + (Rh - tip) * self._tail(s, 'Lct', 'kt')
        return float(min(a, b, Rh))

    def zbot(self, s):
        Rh, n, t = self.Rh, self.n, self.t
        a = n['tip'] * Rh - (n['tip'] * Rh + Rh) * self._nose(s, 'Lb', 'pb')
        tip = t['tz'] * Rh - t['tr']
        b = tip - (tip + Rh) * self._tail(s, 'Lcb', 'kb')
        return float(max(a, b, -Rh))

    def w(self, s):
        a = self.Rw * self._nose(s, 'Lw', 'pw')
        trw = self.t.get('trw', self.t['tr'])
        b = trw + (self.Rw - trw) * self._tail(s, 'Lcw', 'kw')
        return float(max(min(a, b, self.Rw), 1e-4))

    def zw(self, s):
        Rh = self.Rh
        a = self.n['tip'] * Rh * (1 - self._nose(s, 'Lw', 'pw')) * self.n.get('zwk', 1.0)
        b = self.t['tz'] * Rh * (1 - self._tail(s, 'Lcw', 'kw'))
        z = a + b
        zt, zb = self.ztop(s), self.zbot(s)
        return float(min(max(z, zb + 0.15 * (zt - zb)), zt - 0.15 * (zt - zb)))

    def x(self, s):
        return self.L / 2 - s

    def ring(self, s, M, scale=1.0):
        zt, zb, w, zw = self.ztop(s), self.zbot(s), self.w(s) * scale, self.zw(s)
        e = self.sq
        phi = 2 * np.pi * np.arange(M) / M
        sn, cs = np.sin(phi), np.cos(phi)
        y = w * np.sign(sn) * np.abs(sn) ** (2 / e)
        cz = np.sign(cs) * np.abs(cs) ** (2 / e)
        z = zw + np.where(cz > 0, (zt - zw) * cz, (zw - zb) * cz)
        x = np.full(M, self.x(s))
        return np.stack([x, y, z], axis=1)

    def stations(self):
        L, n, t = self.L, self.n, self.t
        ln = max(n['Lt'], n['Lb'], n['Lw']) * 1.02
        lt = max(t['Lct'], t['Lcb'], t['Lcw']) * 1.02
        a = ln * (1 - np.cos(np.linspace(0.02, 1, 46) * np.pi / 2)) ** 1.0
        a[0] = 0.012
        mid = np.linspace(ln, L - lt, max(3, int((L - lt - ln) / 0.7)))[1:-1]
        b = L - lt + lt * np.sin(np.linspace(0, 1, 44) * np.pi / 2)
        return np.unique(np.round(np.concatenate([a, mid, b]), 5))


def build_fuselage(m, F, mat='fuselage', M=72, full_uv=False):
    body = m.part('body')
    S = F.stations()
    rings = [F.ring(s, M) for s in S]
    def uv(i, j):
        if full_uv:  # airline liveries: the texture wraps all the way around (left side first)
            return (float(S[int(i)] / F.L), j / M)
        phi = 2 * math.pi * j / M
        if phi > math.pi:
            phi -= 2 * math.pi
        return (float(S[int(i)] / F.L), abs(phi) / math.pi)
    tip = np.array([F.L / 2, 0, F.n['tip'] * F.Rh])
    tail_x = F.x(F.L)
    loft(body, rings, mat, closed=True, uv=uv, cap0=tip, cap1=None)
    # APU exhaust: a short dark recessed tube at the tail cone tip
    zt = F.t['tz'] * F.Rh
    r = F.t['tr']
    lathe(body, [(0, r * 0.98), (0.25, r * 0.85)], 'dark', (tail_x, 0, zt), axis=(1, 0, 0), seg=16, cap1='fan',
          flip=True)
    if F.hump:
        build_hump(m, F)
    return S


def build_hump(m, F):
    """747 upper deck: a second lofted body that grows out of the crown and blends back into it."""
    h = F.hump
    body = m.part('body')
    L0, L1, zt, wk = h['s0'], h['s1'], h['top'], h['w']
    rise, fall = h.get('rise', 0.45), h.get('fall', 0.40)
    S = np.concatenate([L0 + (L1 - L0) * rise * (1 - np.cos(np.linspace(0, 1, 30) * np.pi / 2)),
                        np.linspace(L0 + (L1 - L0) * rise, L1, 34)[1:]])
    rings = []
    M = 48
    phis = np.linspace(-np.pi / 2, np.pi / 2, M)
    for s in S:
        t = (s - L0) / (L1 - L0)
        k = min(ease_out(t / rise, 2.0) if t < rise else 1.0,
                smooth((1 - t) / fall) if t > 1 - fall else 1.0)
        zw, ztm, wm = F.zw(s), F.ztop(s), F.w(s)
        top = (ztm - 0.03) * (1 - k) + max(zt, ztm) * k
        w = wm * (0.995 * (1 - k) + wk * k)
        e = 2.0 * (1 - k) + 2.6 * k  # boxier upper deck
        cz = np.abs(np.cos(phis)) ** (2 / e)
        sy = np.sign(np.sin(phis)) * np.abs(np.sin(phis)) ** (2 / e)
        base = zw - 0.02 + 0.6 * k
        y = w * sy
        z = base + (top - base) * cz
        rings.append(np.stack([np.full(M, F.x(s)), y, z], axis=1))
    loft(body, rings, 'hump', closed=False, flip=True,
         uv=lambda i, j: (float(S[int(i)] / F.L), float(abs(phis[min(int(round(j)), M - 1)]) / (np.pi / 2))))


# ---------------------------------------------------------------------------------------------
# Wings
# ---------------------------------------------------------------------------------------------
def wing_keys(sp, F):
    w = sp['wing']
    s0 = w['s_le']
    z0 = w['z'] * F.Rh
    tand = math.tan(w['dih'] * D2R)
    yk, yt = w['yk'], w['semi']
    xk = F.x(s0) - yk * math.tan(w['sw_in'] * D2R)
    xt = xk - (yt - yk) * math.tan(w['sw'] * D2R)
    tc = w.get('tc', (0.15, 0.12, 0.10))
    tw = w.get('twist', (2.5, 0.5, -1.5))
    keys = [dict(le=(F.x(s0), 0.0, z0), chord=w['cr'], tc=tc[0], twist=tw[0], cant=w['dih']),
            dict(le=(xk, yk, z0 + yk * tand), chord=w['ck'], tc=tc[1], twist=tw[1], cant=w['dih']),
            dict(le=(xt, yt, z0 + yt * tand), chord=w['ct'], tc=tc[2], twist=tw[2], cant=w['dih'])]
    n = [10, 22]
    tip = w.get('tip', 'none')
    T = keys[-1]
    ext = []
    if tip in ('blended', 'sharklet', 'split', 'curved', 'canted'):
        h, r, sw, cw = w['wl_h'], w['wl_r'], w['wl_sw'], w['wl_ct']
        ang = {'blended': 82, 'sharklet': 80, 'split': 75, 'curved': 70, 'canted': 60}[tip]
        steps = 9 if tip != 'curved' else 14
        le = np.array(T['le'])
        path = 0.0
        for k in range(1, steps + 1):
            a = ang * k / steps * D2R
            dy = r * math.sin(a)
            dz = r * (1 - math.cos(a))
            arc = r * a
            t = arc / (arc + h)
            c = T['chord'] + (cw - T['chord']) * smooth(t * 1.2) if tip != 'canted' else T['chord'] * (1 - 0.2 * t)
            ext.append(dict(le=(le[0] - arc * math.tan(sw * D2R) * 0.8 - (T['chord'] - c) * 0.25, le[1] + dy, le[2] + dz),
                            chord=c, tc=T['tc'] * (1 - 0.15 * t), twist=T['twist'], cant=w['dih'] - ang * k / steps))
        a = ang * D2R
        P = np.array(ext[-1]['le'])
        segs = 5
        for k in range(1, segs + 1):
            t = k / segs
            d = h * t
            c = ext[-1]['chord'] + (cw - ext[-1]['chord']) * t
            ext.append(dict(le=(P[0] - d * math.tan(sw * D2R) - 0.0, P[1] + d * math.cos(a), P[2] + d * math.sin(a)),
                            chord=c, tc=T['tc'] * 0.85, twist=T['twist'], cant=w['dih'] - ang))
        # round the tip by shrinking the last section
        last = dict(ext[-1])
        last['le'] = (last['le'][0] - 0.25 * last['chord'], last['le'][1] + 0.03 * math.cos(a),
                      last['le'][2] + 0.03 * math.sin(a))
        last['chord'] *= 0.55
        last['tc'] *= 0.5
        ext.append(last)
    elif tip == 'raked':
        rl, rc = w['rake_len'], w['rake_ct']
        steps = 8
        for k in range(1, steps + 1):
            t = k / steps
            g = t ** 1.6
            ext.append(dict(le=(T['le'][0] - rl * math.tan(w['sw'] * D2R) * t - (T['chord'] - rc) * 0.95 * g,
                                T['le'][1] + rl * t, T['le'][2] + rl * t * tand * 1.3),
                            chord=T['chord'] + (rc - T['chord']) * g, tc=T['tc'] * (1 - 0.3 * t), twist=T['twist'],
                            cant=w['dih']))
    else:
        last = dict(T)
        last['le'] = (T['le'][0] - 0.12 * T['chord'], T['le'][1] + 0.12, T['le'][2] + 0.01)
        last['chord'] = T['chord'] * 0.8
        last['tc'] = T['tc'] * 0.4
        ext.append(last)
    st = densify(keys, n) + ext
    flex = w.get('flex', 0.0)
    if flex:
        for q in st:
            y = q['le'][1]
            q['le'] = (q['le'][0], y, q['le'][2] + flex * (max(0.0, y - yk) / (yt - yk)) ** 2)
            q['cant'] = q.get('cant', 0) + math.degrees(math.atan(2 * flex * max(0.0, y - yk) / (yt - yk) ** 2)) * (1 if abs(q['cant'] - w['dih']) < 1 else 0)
    return st, keys


def winglet_lower(sp, F, stations, nmain):
    """Lower (ventral) blade of the 737 MAX split-tip winglet."""
    w = sp['wing']
    T = stations[nmain - 1]
    le = np.array(T['le'])
    h = w['wl_low']
    out = []
    steps = 6
    for k in range(steps + 1):
        t = k / steps
        a = (-30 - 25 * t) * D2R
        c = T['chord'] * (0.85 - 0.55 * t)
        out.append(dict(le=(le[0] - 0.15 * T['chord'] - h * t * 0.9, le[1] + h * t * math.cos(a) * 0.6,
                            le[2] - 0.02 + h * t * math.sin(-a) * -1),
                        chord=c, tc=0.09 * (1 - 0.5 * t), twist=0, cant=90 + 30, camber=0))
    return out


def build_wings(m, sp, F):
    st, keys = wing_keys(sp, F)
    p = m.part('body')
    rings, s = surface(p, st, 'wing', foil=airfoil(30, 0.022, 0.42, 0.004), mirror=True, cap_tip=True)
    m.info['wing'] = dict(stations=st, keys=keys, u=s, rings=rings)
    if sp['wing'].get('tip') == 'split':
        lw = winglet_lower(sp, F, st, len(densify(keys, [10, 22])))
        surface(p, lw, sp.get('winglet_mat', 'livery'), foil=airfoil(16, 0, 0.4, 0.004), mirror=True)
    if sp['wing'].get('tip') == 'fence':
        T = st[len(st) - 2]
        le = np.array(T['le'])
        fence = [dict(le=(le[0] + 0.25, le[1] + 0.05, le[2] - 0.45), chord=1.1, tc=0.08, cant=90, camber=0),
                 dict(le=(le[0] - 0.35, le[1] + 0.05, le[2] + 0.85), chord=0.45, tc=0.06, cant=90, camber=0)]
        surface(p, densify(fence, [4]), 'livery', foil=airfoil(14, 0, 0.4, 0.004), mirror=True)
    return st


def wing_at(m, y):
    """Interpolated leading edge x, z and chord of the main wing at span y (left side)."""
    st = m.info['wing']['stations']
    ys = np.array([s['le'][1] for s in st])
    i = int(np.clip(np.searchsorted(ys, y) - 1, 0, len(st) - 2))
    a, b = st[i], st[i + 1]
    t = (y - ys[i]) / max(ys[i + 1] - ys[i], 1e-6)
    t = float(np.clip(t, 0, 1))
    le = np.array(a['le']) * (1 - t) + np.array(b['le']) * t
    c = a['chord'] * (1 - t) + b['chord'] * t
    tc = a['tc'] * (1 - t) + b['tc'] * t
    return le, c, tc


def wing_u(m, y):
    st = m.info['wing']['stations']
    ys = np.array([s['le'][1] for s in st])
    return float(np.interp(y, ys, m.info['wing']['u']))


def build_flap_tracks(m, sp, F):
    p = m.part('body')
    for y in sp['wing'].get('ftf', []):
        le, c, tc = wing_at(m, y)
        x0, x1 = le[0] - 0.45 * c, le[0] - 1.22 * c
        hgt = max(0.28, 0.11 * c)
        wid = max(0.16, 0.045 * c)
        zt = le[2] - tc * c * 0.25
        S = np.linspace(0, 1, 18)
        for sgn in (1, -1):
            rings = []
            for t in S:
                x = x0 + (x1 - x0) * t
                k = math.sin(math.pi * min(1, t * 1.15)) ** 0.6 if t < 0.87 else max(0.02, (1 - t) / 0.13 * 0.62)
                hh = hgt * k
                M = 12
                phi = np.linspace(0, np.pi, M)
                yy = sgn * y + wid * k * np.cos(phi) * sgn
                zz = zt - hh * np.sin(phi) + 0.05 * t
                rings.append(np.stack([np.full(M, x), yy, zz], axis=1))
            loft(p, rings, 'wing_lo', closed=False, cap0='fan', cap1='fan', flip=(sgn < 0))


def build_belly_fairing(m, sp, F):
    bf = sp.get('belly')
    if not bf:
        return
    p = m.part('body')
    w = sp['wing']
    s0 = w['s_le'] - bf['fwd']
    s1 = w['s_le'] + w['cr'] + bf['aft']
    S = np.linspace(s0, s1, 40)
    rings = []
    M = 28
    ztop = w['z'] * F.Rh + bf.get('top', 0.35)
    for s in S:
        t = (s - s0) / (s1 - s0)
        k = (math.sin(math.pi * min(t / 0.6, 1) / 2) ** 0.7 if t < 0.6 else math.cos(math.pi * (t - 0.6) / 0.8) ** 0.8)
        k = max(k, 0.0)
        wf = F.w(s) * (1 + bf['wid'] * k)
        zb = F.zbot(s) - bf['drop'] * k
        zw = min(ztop, F.zw(s) + 0.3)
        phi = np.linspace(-np.pi / 2, np.pi / 2, M)
        y = wf * np.sin(phi) * 1.0
        e = 2.4
        cz = np.abs(np.cos(phi)) ** (2 / e)
        sy = np.sign(np.sin(phi)) * np.abs(np.sin(phi)) ** (2 / e)
        y = wf * sy
        z = zw - (zw - zb) * cz
        rings.append(np.stack([np.full(M, F.x(s)), y, z], axis=1))
    loft(p, rings, 'fairing', closed=False, flip=True)


# ---------------------------------------------------------------------------------------------
# Engines
# ---------------------------------------------------------------------------------------------
def nacelle_profile(e):
    L, R = e['len'], e['r']
    k = e.get('lip', 0.84)
    pts = [(0.20, k - 0.03), (0.12, k - 0.045), (0.05, k - 0.035), (0.015, k - 0.005), (0.0, k + 0.05),
           (0.006, k + 0.095), (0.03, k + 0.13), (0.09, 0.985), (0.22, 1.0), (0.45, 0.995), (0.65, 0.96),
           (0.82, 0.89), (0.95, 0.82), (1.0, 0.79), (0.995, 0.76), (0.9, 0.77), (0.75, 0.80)]
    sh = e.get('shape', 'long')
    if sh == 'short':  # CFM56 / CF34-style short fan cowl, core exposed
        pts = [(0.25, k - 0.03), (0.14, k - 0.045), (0.05, k - 0.035), (0.015, k - 0.005), (0.0, k + 0.05),
               (0.008, k + 0.095), (0.04, k + 0.13), (0.12, 0.985), (0.3, 1.0), (0.55, 0.985), (0.72, 0.94),
               (0.85, 0.88), (0.92, 0.85), (0.915, 0.82), (0.82, 0.82), (0.7, 0.83)]
    return [(x * L, r * R) for x, r in pts]


def core_profile(e):
    L, R = e['len'], e['r']
    sh = e.get('shape', 'long')
    if sh == 'short':
        pts = [(0.7, 0.66), (0.85, 0.66), (1.0, 0.62), (1.15, 0.53), (1.25, 0.46), (1.245, 0.42), (1.18, 0.42)]
        plug = [(1.16, 0.40), (1.25, 0.36), (1.38, 0.24), (1.48, 0.08), (1.5, 0.0)]
    else:
        pts = [(0.75, 0.70), (0.9, 0.68), (1.0, 0.64), (1.1, 0.56), (1.2, 0.47), (1.195, 0.43), (1.12, 0.43)]
        plug = [(1.1, 0.42), (1.2, 0.38), (1.32, 0.26), (1.42, 0.1), (1.45, 0.0)]
    return [(x * L, r * R) for x, r in pts], [(x * L, r * R) for x, r in plug]


def build_engine(m, e, c, mirror):
    """Engine at center c (front of the inlet), axis +X backward is the flow direction (-X)."""
    p = m.part('body')
    L, R = e['len'], e['r']
    seg = 56
    for sgn in ((1, -1) if mirror else (1,)):
        cc = np.array([c[0], c[1] * sgn, c[2]])
        ax = (-1, 0, 0)
        flat = e.get('flat', 0)

        def squash(phi, x, flat=flat):
            if flat and math.cos(phi) < 0:
                t = max(0.0, 1 - x / (0.7 * L))
                kz = 1 - flat * t * abs(math.cos(phi)) ** 0.5
                return 1.0 + 0.03 * flat * t, kz
            return 1.0, 1.0
        chev = e.get('chev', 0)
        prof = nacelle_profile(e)
        iTE = len(prof) - 4 if e.get('shape', 'long') == 'long' else len(prof) - 4

        def xmod(phi, i, chev=chev, iTE=iTE):
            if chev and i in (iTE, iTE + 1):
                tri = abs(((phi * chev / (2 * math.pi)) % 1) - 0.5) * 2
                return -0.09 * R * tri
            return 0.0
        lathe(p, prof, 'nacelle', cc, axis=ax, seg=seg, squash=squash, xmod=xmod)
        core, plug = core_profile(e)
        lathe(p, core, 'core', cc, axis=ax, seg=40)
        lathe(p, plug, 'metal_dark', cc, axis=ax, seg=28, cap1='fan')
        # fan: spinner, blades and a dark face behind them
        xf = 0.20 * L if e.get('shape', 'long') == 'long' else 0.25 * L
        rs = 0.28 * R
        spin = [(xf - 0.62 * rs * 2.2, 0.0), (xf - 1.2 * rs, 0.32 * rs), (xf - 0.7 * rs, 0.65 * rs),
                (xf - 0.25 * rs, 0.9 * rs), (xf + 0.1 * rs, rs)]
        lathe(p, spin, 'spinner', cc, axis=ax, seg=28, cap0=None)
        lathe(p, [(xf + 0.12 * R, (e.get('lip', 0.84) - 0.02) * R), (xf + 0.12 * R, 0.01)], 'fanface', cc, axis=ax,
              seg=40)
        nb = e.get('blades', 22)
        rt = (e.get('lip', 0.84) - 0.05) * R
        for b in range(nb):
            a0 = 2 * math.pi * b / nb
            verts = []
            nr = 4
            for k in range(nr + 1):
                r = rs * 0.95 + (rt - rs * 0.95) * k / nr
                ch = 0.13 * R * (1 + 0.5 * k / nr)
                tw = (55 - 30 * k / nr) * D2R  # blade stagger
                sweep = 0.04 * R * (k / nr) ** 2
                for side in (-0.5, 0.5):
                    ang = a0 + side * ch * math.cos(tw) / r
                    xx = xf + side * ch * math.sin(tw) + sweep
                    verts.append(cc + np.array([-xx, sgn * r * math.sin(ang), r * math.cos(ang)]))
            faces = []
            for k in range(nr):
                faces.append([2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2])
                faces.append([2 * k + 2, 2 * k + 3, 2 * k + 1, 2 * k])
            p.add(np.array(verts), faces, 'fan')


def build_pylon(m, e, c, wing_le, wing_c, mirror):
    p = m.part('body')
    L, R = e['len'], e['r']
    top_z = wing_le[2] + 0.05
    bot_z = c[2] + R * 0.82
    xa_front = c[0] - 0.30 * L
    xa_back = c[0] - 1.05 * L
    xt_front = wing_le[0] + 0.1
    xt_back = wing_le[0] - wing_c * 0.55
    keys = [dict(le=(xa_front, c[1], bot_z), chord=xa_front - xa_back, tc=0.13, cant=90, camber=0),
            dict(le=(xt_front, c[1], top_z), chord=xt_front - xt_back, tc=0.10, cant=90, camber=0)]
    for sgn in ((1, -1) if mirror else (1,)):
        st = densify(keys, [3])
        for s in st:
            s['le'] = (s['le'][0], s['le'][1] * sgn, s['le'][2])
        surface(p, st, 'pylon', foil=airfoil(14, 0, 0.4, 0.01), cap_tip=False, cap_root=True, tc_scale=1.0)
    # aft pylon fairing under the wing trailing edge
    for sgn in ((1, -1) if mirror else (1,)):
        x0, x1 = xa_back + 0.4, wing_le[0] - wing_c * 1.05
        S = np.linspace(0, 1, 12)
        rings = []
        for t in S:
            k = math.sin(math.pi * min(t * 1.1, 1)) ** 0.5 if t < 0.9 else max(0.03, (1 - t) * 3)
            M = 10
            phi = np.linspace(0, np.pi, M)
            rings.append(np.stack([np.full(M, x0 + (x1 - x0) * t), sgn * c[1] + 0.22 * k * np.cos(phi) * sgn,
                                   wing_le[2] - 0.08 - 0.32 * k * np.sin(phi)], axis=1))
        loft(p, rings, 'pylon', closed=False, cap0='fan', cap1='fan', flip=(sgn > 0))


def build_prop(m, name, center, e, sgn=1):
    """Propeller in its own node, spun by a glTF animation: spinner, blades and a faint blur disc."""
    from geom import Part
    p = m.part(name, origin=center)
    R, n = e['prop'], e.get('blades', 4)
    rs = e.get('spinner', 0.11 * R)
    c = np.array(center, float)
    ls = e.get('spinner_len', 1.6 * rs)
    lathe(p, [(ls, 0.0), (0.75 * ls, 0.5 * rs), (0.4 * ls, 0.85 * rs), (0.0, rs), (-0.08 * ls, rs * 0.98)],
          e.get('spinner_mat', 'spinner_paint'), c, axis=(1, 0, 0), seg=24)
    tmp = Part('tmp')
    keys = []
    for k, rr in enumerate(np.linspace(0.92 * rs, R, 9)):
        t = rr / R
        chord = R * e.get('blade_c', 0.11) * (0.75 + 1.2 * t * (1 - t) * 1.6) * (1 - 0.55 * max(0, t - 0.85) / 0.15)
        pitch = 70 - 52 * t
        keys.append(dict(le=(-0.04 * R + chord * 0.35 * math.cos(math.radians(pitch)), 0.0, rr), chord=chord,
                         tc=0.12 - 0.07 * t, cant=90, twist=-(90 - pitch) * sgn, camber=0.02))
    surface(tmp, keys, 'blade', foil=airfoil(12, 0.03, 0.4, 0.01), cap_tip=True)
    V = np.vstack(tmp.verts)
    tipmat = e.get('tips', True)
    for b in range(n):
        th = 2 * math.pi * b / n
        Rm = rot((1, 0, 0), th)
        Vb = V @ Rm.T + c
        base = p.nv
        p.verts.append(Vb)
        p.nv += len(Vb)
        for (f, mt), uvs in zip(tmp.faces, tmp.uvs):
            vz = np.mean(V[f][:, 2])
            p.faces.append(([base + i for i in f], 'bladetip' if tipmat and vz > 0.9 * R else mt))
            p.uvs.append(uvs)
    lathe(p, [(-0.02 * R, 0.98 * R), (-0.02 * R, rs)], 'disc', c, axis=(1, 0, 0), seg=40)
    p.spin = ((1, 0, 0), e.get('rpm', 3.2) * sgn)


def prop_nacelle(e):
    L, r = e['len'], e['r']
    return [(0.0, 0.0), (0.0, 0.78 * r), (0.04 * L, 0.93 * r), (0.15 * L, r), (0.45 * L, r * 0.98),
            (0.75 * L, 0.72 * r), (0.95 * L, 0.3 * r), (L, 0.05 * r)]


def build_engines(m, sp, F):
    for i, e in enumerate(sp['engines']):
        if e.get('type') == 'prop':
            if e.get('mount') == 'nose':
                s0 = e.get('s', 0.0)
                cz = F.n['tip'] * F.Rh + e.get('dz', 0.0)
                build_prop(m, 'prop', (F.x(s0) + 0.02, 0, cz), e, 1)
                continue
            le, c, tc = wing_at(m, e['y'])
            cx = le[0] + e['fwd']
            cz = le[2] - e['drop']
            p = m.part('body')
            for sgn in (1, -1):
                lathe(p, prop_nacelle(e), 'nacelle', (cx, sgn * e['y'], cz), axis=(-1, 0, 0), seg=32)
                build_prop(m, f'prop{i * 2 + (sgn < 0)}', (cx + 0.03, sgn * e['y'], cz), e, 1)
            continue
        if e.get('mount', 'wing') == 'wing':
            le, c, tc = wing_at(m, e['y'])
            cx = le[0] + e['fwd']
            cz = le[2] - e['drop']
            center = (cx, e['y'], cz)
            build_engine(m, e, center, True)
            build_pylon(m, e, center, le, c, True)
        else:  # aft fuselage mount (regional and business jets)
            s = e['s']
            center = (F.x(s), e['y'], e['z'])
            build_engine(m, e, center, True)
            p = m.part('body')
            for sgn in (1, -1):
                keys = [dict(le=(center[0] - 0.35 * e['len'], 0.0, e['z']), chord=0.55 * e['len'], tc=0.16, cant=0,
                             camber=0),
                        dict(le=(center[0] - 0.3 * e['len'], e['y'] - e['r'] * 0.6, e['z']), chord=0.5 * e['len'],
                             tc=0.14, cant=0, camber=0)]
                st = densify(keys, [3])
                for q in st:
                    q['le'] = (q['le'][0], q['le'][1] * sgn, q['le'][2])
                surface(p, st, 'pylon', foil=airfoil(14, 0, 0.4, 0.01), cap_tip=False)


# ---------------------------------------------------------------------------------------------
# Tail
# ---------------------------------------------------------------------------------------------
def build_tail(m, sp, F):
    p = m.part('body')
    fn = sp['fin']
    s0 = fn['s_le']
    x0 = F.x(s0)
    z0 = F.ztop(s0 + fn['cr'] * 0.3) - 0.25
    h = fn['h']
    tan = math.tan(fn['sw'] * D2R)
    keys = []
    if fn.get('dorsal'):
        d = fn['dorsal']
        keys.append(dict(le=(x0 + d, 0, F.ztop(s0 - d) - 0.25), chord=fn['cr'] + d, tc=0.05, cant=90, camber=0))
        keys.append(dict(le=(x0 - 0.10 * h * tan, 0, z0 + 0.10 * h), chord=fn['cr'] - 0.10 * h * tan * 0.6, tc=0.11,
                         cant=90, camber=0))
    else:
        keys.append(dict(le=(x0, 0, z0), chord=fn['cr'], tc=0.11, cant=90, camber=0))
    keys.append(dict(le=(x0 - h * tan, 0, z0 + h), chord=fn['ct'], tc=0.10, cant=90, camber=0))
    tipk = dict(keys[-1])
    tipk['le'] = (tipk['le'][0] - 0.1, 0, tipk['le'][2] + 0.08)
    tipk['chord'] *= 0.9
    tipk['tc'] *= 0.5
    n = [6, 14][-len(keys) + 1:] if len(keys) == 3 else [16]
    st = densify(keys, n if len(keys) == 3 else [16]) + [tipk]
    _, fu = surface(p, st, 'livery', foil=airfoil(22, 0, 0.4, 0.004))
    m.info['fin_st'] = (st, fu)
    m.info['fin'] = dict(top=(x0 - h * tan, z0 + h), ct=fn['ct'], root=(x0, z0), cr=fn['cr'])
    hs = sp['hs']
    if hs.get('t_tail'):
        top = m.info['fin']['top']
        hx, hz = top[0] + hs.get('fwd', 0.2), top[1] - 0.18
    else:
        hx, hz = F.x(hs['s_le']), hs['z'] * F.Rh
    tan = math.tan(hs['sw'] * D2R)
    tdh = math.tan(hs['dih'] * D2R)
    keys = [dict(le=(hx, 0, hz), chord=hs['cr'], tc=0.11, cant=hs['dih'], camber=0),
            dict(le=(hx - hs['semi'] * tan, hs['semi'], hz + hs['semi'] * tdh), chord=hs['ct'], tc=0.09,
                 cant=hs['dih'], camber=0)]
    tipk = dict(keys[-1])
    tipk['le'] = (tipk['le'][0] - 0.08, hs['semi'] + 0.08, tipk['le'][2])
    tipk['chord'] *= 0.85
    tipk['tc'] *= 0.4
    st = densify(keys, [14]) + [tipk]
    surface(p, st, 'hstab', foil=airfoil(20, 0, 0.4, 0.004), mirror=True)
    m.info['hs'] = st


# ---------------------------------------------------------------------------------------------
# Landing gear (own node so the app can hide it in flight)
# ---------------------------------------------------------------------------------------------
def wheel(p, c, r, w, seg=20):
    """Tire + hub around the Y axis at c."""
    prof = []
    for k in range(9):
        a = math.pi * k / 8
        prof.append((-w / 2 + w * (0.5 - 0.5 * math.cos(a)), r - 0.18 * r * (1 - math.sin(a)) ** 1.5))
    prof = [(-w / 2, 0.62 * r)] + prof + [(w / 2, 0.62 * r)]
    lathe(p, prof, 'tire', c, axis=(0, 1, 0), up=(0, 0, 1), seg=seg)
    lathe(p, [(-w / 2 + 0.02, 0.62 * r), (-w / 2 + 0.05, 0.3 * r), (-w / 2 + 0.06, 0.0)], 'hub', c, axis=(0, 1, 0),
          up=(0, 0, 1), seg=seg)
    lathe(p, [(w / 2 - 0.06, 0.0), (w / 2 - 0.05, 0.3 * r), (w / 2 - 0.02, 0.62 * r)], 'hub', c, axis=(0, 1, 0),
          up=(0, 0, 1), seg=seg)


def build_struts(m, sp, F):
    st = sp.get('strut')
    if not st:
        return
    p = m.part('body')
    le, c, tc = wing_at(m, st['y'])
    s = st['s']
    x0 = F.x(s)
    for sgn in (1, -1):
        keys = [dict(le=(x0, sgn * F.w(s) * 0.92, F.zbot(s) + 0.25), chord=st.get('c', 0.16), tc=0.3, cant=0, camber=0),
                dict(le=(le[0] - c * 0.12, sgn * st['y'], le[2] - 0.02), chord=st.get('c', 0.16), tc=0.3, cant=0, camber=0)]
        q = densify(keys, [3])
        surface(p, q, 'paint', foil=airfoil(10, 0, 0.4, 0.01), cap_tip=False)


def build_fixed_gear(m, sp, F):
    """Spring-steel legs, wheels and wheel fairings on light aircraft (always visible)."""
    g = sp['gear']
    p = m.part('body')
    G = g['G']
    xn = F.x(g['s_nose'])
    rn, rm = g['rn'], g['rm']
    zn = -G + rn
    cylinder(p, (xn + 0.05, 0, F.zbot(g['s_nose']) + 0.1), (xn, 0, zn), 0.035, 'gearmetal', seg=8)
    wheel(p, (xn, 0, zn), rn, rn * 0.55, seg=16)
    xm = F.x(g['s_main'])
    zm = -G + rm
    for sgn in (1, -1):
        y = sgn * g['track'] / 2
        keys = [dict(le=(xm + 0.05, sgn * F.w(g['s_main']) * 0.8, F.zbot(g['s_main']) + 0.08), chord=0.12, tc=0.25,
                     cant=0, camber=0),
                dict(le=(xm + 0.05, y, zm + 0.05), chord=0.12, tc=0.25, cant=0, camber=0)]
        surface(p, densify(keys, [3]), 'gearmetal', foil=airfoil(8, 0, 0.4, 0.02), cap_tip=False)
        wheel(p, (xm, y, zm), rm, rm * 0.6, seg=16)
        if g.get('pants'):
            ellipsoid(p, (xm - 0.05, y, zm + 0.02), (rm * 2.1, rm * 0.55, rm * 1.05), 'paint', seg=16, rings=8)
    if g.get('pants'):
        ellipsoid(p, (xn - 0.05, 0, zn + 0.02), (rn * 2.1, rn * 0.55, rn * 1.05), 'paint', seg=16, rings=8)
    m.info['gearLift'] = G


def build_gear(m, sp, F):
    g = sp['gear']
    if g.get('fixed'):
        return build_fixed_gear(m, sp, F)
    p = m.part('gear')
    G = g['G']
    # nose gear
    xn = F.x(g['s_nose'])
    rn, wn = g['rn'], g['rn'] * 0.62
    zax = -G + rn
    ztop = F.zbot(g['s_nose']) + 0.2
    cylinder(p, (xn + 0.1, 0, ztop), (xn, 0, zax + 0.25 * rn), 0.09 * g.get('k', 1), 'gearmetal', seg=10)
    cylinder(p, (xn, 0, zax + 0.6 * rn), (xn - 0.35, 0, zax), 0.06 * g.get('k', 1), 'gearmetal', seg=8)
    cylinder(p, (xn - 0.35, -0.3, zax), (xn - 0.35, 0.3, zax), 0.05, 'gearmetal', seg=8)
    for sy in (1, -1):
        wheel(p, (xn - 0.35, sy * (wn / 2 + 0.06), zax), rn, wn)
    # main gear
    xm = F.x(g['s_main'])
    rm, wm = g['rm'], g['rm'] * 0.72
    zax = -G + rm
    axles = g.get('axles', 1)
    per = g.get('per', 2)
    leg_top = sp['wing']['z'] * F.Rh + g['track'] / 2 * math.tan(sp['wing']['dih'] * D2R)
    gaps = [(k - (axles - 1) / 2) * (2 * rm + 0.12) for k in range(axles)]
    sets = [(g['track'] / 2, 1), (-g['track'] / 2, 1)]
    for yb in g.get('body', []):
        sets += [(yb, 1), (-yb, 1)]
    for y, _ in sets:
        top = leg_top if abs(y) > F.Rw * 0.8 else F.zbot(g['s_main']) + 0.2
        if axles == 1:
            cylinder(p, (xm, y, top), (xm, y, zax), 0.13 * g.get('k', 1), 'gearmetal', seg=12)
            cylinder(p, (xm, y, top - 0.3), (xm + 1.0, y * 0.7, top + 0.1), 0.07, 'gearmetal', seg=8)
            cylinder(p, (xm, y - 0.5, zax), (xm, y + 0.5, zax), 0.08, 'gearmetal', seg=8)
            for sy in (1, -1):
                wheel(p, (xm, y + sy * (wm / 2 + 0.08), zax), rm, wm)
        else:
            cylinder(p, (xm, y, top), (xm, y, zax + 0.45), 0.2 * g.get('k', 1), 'gearmetal', seg=14)
            cylinder(p, (xm, y, top - 0.4), (xm + 1.6, y * 0.75, top + 0.1), 0.09, 'gearmetal', seg=8)
            cylinder(p, (xm + gaps[0] - 0.2, y, zax + 0.05), (xm + gaps[-1] + 0.2, y, zax + 0.05), 0.13, 'gearmetal',
                     seg=10)
            for gx in gaps:
                cylinder(p, (xm + gx, y - 0.7, zax), (xm + gx, y + 0.7, zax), 0.08, 'gearmetal', seg=8)
                for sy in (1, -1):
                    wheel(p, (xm + gx, y + sy * (wm / 2 + 0.1), zax), rm, wm)
    m.info['gearLift'] = G


# ---------------------------------------------------------------------------------------------
# Lights and small details
# ---------------------------------------------------------------------------------------------
def build_lights(m, sp, F):
    p = m.part('body')
    st = m.info['wing']['stations']
    ws = [s for s in st if s['cant'] == st[0]['cant']]
    tip = max(ws, key=lambda s: s['le'][1])
    le = np.array(tip['le'])
    for sgn, mat in ((1, 'navR'), (-1, 'navG')):
        ellipsoid(p, (le[0] - 0.15, sgn * (le[1] + 0.02), le[2]), (0.12, 0.05, 0.05), mat, seg=10, rings=6)
        ellipsoid(p, (le[0] - tip['chord'] * 0.85, sgn * (le[1] + 0.02), le[2]), (0.08, 0.04, 0.04), 'navW', seg=8,
                  rings=5)
    s_mid = sp['wing']['s_le'] + sp['wing']['cr'] * 0.5
    ellipsoid(p, (F.x(s_mid), 0, F.ztop(s_mid) + 0.02), (0.14, 0.08, 0.06), 'beacon', seg=10, rings=6)
    ellipsoid(p, (F.x(s_mid + 3), 0, F.zbot(s_mid + 3) - 0.02), (0.14, 0.08, 0.06), 'beacon', seg=10, rings=6)
    xt = F.x(F.L) + 0.05
    ellipsoid(p, (xt, 0, F.t['tz'] * F.Rh + F.t['tr'] + 0.04), (0.06, 0.05, 0.04), 'navW', seg=8, rings=5)
    # antennas on the crown and belly
    for s in sp.get('antennas', []):
        z = F.ztop(s) if s > 0 else F.zbot(-s)
        ss = abs(s)
        up = 1 if s > 0 else -1
        keys = [dict(le=(F.x(ss), 0, z - 0.05 * up), chord=0.4, tc=0.12, cant=90, camber=0),
                dict(le=(F.x(ss) - 0.18, 0, z + 0.3 * up), chord=0.16, tc=0.12, cant=90, camber=0)]
        surface(p, densify(keys, [2]), 'antenna', foil=airfoil(10, 0, 0.4, 0.01))


# ---------------------------------------------------------------------------------------------
# Paint
# ---------------------------------------------------------------------------------------------
def paint_fuselage(sp, F, path, liv=None):
    """liv: an airline livery (blender/liveries.py) painted under the windows and doors."""
    big = F.L > 24
    pal = liv['palette'] if liv else {}
    P = FuselagePaint(F, w=4096 if big else 2048, h=1024 if big else 512,
                      base=pal.get('base', (0.93, 0.935, 0.94)), full=bool(liv))
    c = P.c
    L = F.L
    pn = sp['paint']
    seam = pal.get('seam', (0.80, 0.81, 0.83))
    line = pal.get('line', (0.62, 0.63, 0.66))
    frame = pal.get('frame', (0.72, 0.74, 0.77))
    # belly: slightly darker unpainted-looking band
    P.band(0.0, L, -F.Rh * 1.2, -F.Rh * 0.55, pal.get('belly', pn.get('belly', (0.86, 0.87, 0.88))))
    if liv:
        liv['fuselage'](P, sp, F)
    # skin panel seams
    for s in np.arange(2.5, L - 2, 0.5 * 4):
        P.ring_line(s, seam, 0, 180, 1)
    for z in (F.Rh * 0.72, -F.Rh * 0.35):
        P.long_line(2.5, L - 4, z, seam, 1)
    # passenger windows
    wz = pn.get('wz', 0.16) * F.Rh
    ww, wh = pn.get('ww', 0.24), pn.get('wh', 0.34)
    skip = [(d[0] - d[1] / 2 - 0.25, d[0] + d[1] / 2 + 0.25) for d in pn['doors'] + pn.get('exits', [])]
    s = pn.get('w0', 0)
    while 'pitch' in pn and s < pn['w1']:
        if not any(a < s < b for a, b in skip) and not any(a < s < b for a, b in pn.get('wgaps', [])):
            pts = rounded(s, wz, ww / 2, wh / 2, ww * 0.45)
            P.poly_sz(pts, fill=frame)
            pts = rounded(s, wz, ww / 2 - 0.025, wh / 2 - 0.025, ww * 0.4)
            P.poly_sz(pts, fill=(0.05, 0.065, 0.085))
        s += pn['pitch']
    # doors
    for (sd, w, h) in pn['doors']:
        zc = wz - 0.12
        P.poly_sz(rounded(sd, zc, w / 2, h / 2, 0.18), outline=line, width=2)
        P.poly_sz(rounded(sd, zc + h * 0.22, 0.09, 0.12, 0.06), fill=(0.06, 0.07, 0.09))
        P.poly_sz([(sd + w / 2 - 0.05, zc - 0.1), (sd + w / 2 - 0.05, zc + 0.1)], outline=line, width=2)
    for (sd, w, h) in pn.get('exits', []):
        P.poly_sz(rounded(sd, wz - 0.05, w / 2, h / 2, 0.1), outline=line, width=2)
        P.poly_sz(rounded(sd, wz, ww / 2 - 0.025, wh / 2 - 0.025, ww * 0.4), fill=(0.05, 0.065, 0.085))
    for (sd, w, h) in pn.get('cargo', []):
        zc = -F.Rh * 0.42
        P.poly_sz(rounded(sd, zc, w / 2, h / 2, 0.1), outline=line, width=2)
    # gear doors on the belly (seen from below)
    for (s0, s1, phi0, phi1) in pn.get('geardoors', []):
        P.poly_sp([(s0, phi0), (s1, phi0), (s1, phi1), (s0, phi1)], outline=line, width=2)
    # cockpit
    ck = pn['cockpit']
    if ck.get('mask'):
        P.poly_mixed(ck['mask'], fill=(0.06, 0.06, 0.07))
    for poly in pn.get('windows', []):
        P.poly_mixed(poly, fill=(0.05, 0.065, 0.085), outline=(0.55, 0.56, 0.58), width=1)
    for poly in ck['panes']:
        P.poly_mixed(poly, fill=(0.04, 0.05, 0.07), outline=(0.55, 0.56, 0.58), width=2)
    # radome seam
    P.ring_line(pn.get('radome', 1.6), line, 0, 180, 2)
    if liv and liv.get('fuselage_top'):
        liv['fuselage_top'](P, sp, F)
    return c.save(path, blur=0)


def paint_hump(sp, F, path):
    from paint import Canvas
    c = Canvas(2048, 512, (0.93, 0.935, 0.94))
    L = F.L
    up = sp['paint']['upper']
    uv = lambda s, phi: (s / L, phi / 90.0)
    s = up['w0']
    while s < up['w1']:
        u0, u1 = (s - 0.12) / L, (s + 0.12) / L
        c.poly([uv(s - 0.12, up['phi'] - 7), uv(s + 0.12, up['phi'] - 7), uv(s + 0.12, up['phi'] + 7),
                uv(s - 0.12, up['phi'] + 7)], fill=(0.05, 0.065, 0.085))
        s += up['pitch']
    a = sp['paint']['hump_cockpit']
    for poly in ([(a, 4), (a + 0.15, 40), (a + 0.95, 36), (a + 1.0, 3)],
                 [(a + 0.3, 46), (a + 0.6, 78), (a + 1.45, 74), (a + 1.2, 42)],
                 [(a + 1.62, 50), (a + 1.7, 76), (a + 2.15, 74), (a + 2.1, 52)]):
        c.poly([uv(*p) for p in poly], fill=(0.04, 0.05, 0.07), outline=(0.55, 0.56, 0.58), width=2)
    for s in np.arange(up['w0'] - 1, up['w1'] + 2, 2.0):
        c.line([uv(s, 0), uv(s, 90)], (0.80, 0.81, 0.83), 1)
    return c.save(path)


def paint_wing(m, sp, path, liv=None):
    W = WingPaint(*((1024, 1024) if sp['L'] > 24 else (512, 512)))
    c = W.c
    st = m.info['wing']['stations']
    ys = [s['le'][1] for s in st]
    u = lambda y: wing_u(m, y)
    w = sp['wing']
    line = (0.6, 0.61, 0.63)
    semi = w['semi']
    yr = sp['fus']['W'] / 2
    yk = w['yk']
    # leading edge metal band (both surfaces)
    W.panel(0, 1, 0, 0.04, 'up', fill=(0.70, 0.72, 0.75))
    W.panel(0, 1, 0, 0.03, 'lo', fill=(0.70, 0.72, 0.75))
    # slats
    W.chord_line(u(yr), u(semi), 0.13, line, 2, both=False)
    for y in np.linspace(yk, semi, 6):
        W.span_line(u(y), 0.0, 0.13, line, 1)
    # trailing edge devices: inboard flaps, outboard flaps, aileron
    ya = semi * 0.72
    W.chord_line(u(yr), u(ya), 0.72, line, 2)
    W.chord_line(u(ya), u(semi * 0.96), 0.76, line, 2)
    for y in (yr, yk, ya, semi * 0.96):
        W.span_line(u(y), 0.72, 1.0, line, 2)
        W.span_line(u(y), 0.72, 1.0, line, 2, surf='lo')
    # spoilers
    W.chord_line(u(yr + 0.3), u(ya), 0.60, line, 1, both=False)
    for y in np.linspace(yr + 0.3, ya, 7):
        W.span_line(u(y), 0.60, 0.72, line, 1)
    # wing tip / winglet: livery-like darker accent is left to the app color, keep paint neutral
    if liv and liv.get('winglet'):
        u0 = u(semi * 1.002)
        W.panel(u0, 1, 0, 1, 'up', fill=liv['winglet'])
        W.panel(u0, 1, 0, 1, 'lo', fill=liv['winglet'])
    return c.save(path)


# ---------------------------------------------------------------------------------------------
def build(sp):
    m = Model()
    F = Fuselage(sp)
    m.info['F'] = F
    build_fuselage(m, F, full_uv=sp.get('full_uv', False))
    build_wings(m, sp, F)
    build_flap_tracks(m, sp, F)
    build_belly_fairing(m, sp, F)
    build_engines(m, sp, F)
    build_tail(m, sp, F)
    build_struts(m, sp, F)
    build_gear(m, sp, F)
    build_lights(m, sp, F)
    return m
