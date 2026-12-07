"""Helicopter builder: lofted cabin and tail boom (operator color = "livery"), glass canopy, engine
cowling, animated main and tail rotors (or a fenestron), skids or wheels, fins and lights."""
import math
import numpy as np
from geom import Model, loft, lathe, surface, densify, cylinder, ellipsoid, airfoil, rot, Part
from airliner import Fuselage, wheel


def canopy(m, F, rows, mat='glass', M=72, grow=1.006):
    """Glass patches following the fuselage skin. rows: list of (s, phi_from_deg, phi_to_deg) on each side."""
    p = m.part('body')
    for sgn in (1, -1):
        rings = []
        for s, a0, a1 in rows:
            zt, zb, w, zw = F.ztop(s), F.zbot(s), F.w(s) * grow, F.zw(s)
            e = F.sq
            phi = np.radians(np.linspace(a0, a1, 18)) * sgn
            sn, cs = np.sin(phi), np.cos(phi)
            y = w * np.sign(sn) * np.abs(sn) ** (2 / e)
            cz = np.sign(cs) * np.abs(cs) ** (2 / e)
            z = zw + np.where(cz > 0, (zt - zw) * cz * grow, (zw - zb) * cz * grow)
            rings.append(np.stack([np.full(len(phi), F.x(s)), y, z], axis=1))
        loft(p, rings, mat, closed=False, flip=(sgn > 0))


def rotor(m, name, hub, axis, R, n, chord, mat='blade', tipmat='bladetip', rate=1.6, droop=0.03, thick=0.12):
    p = m.part(name, origin=hub)
    hub = np.array(hub, float)
    ax = np.array(axis, float) / np.linalg.norm(axis)
    tmp = Part('tmp')
    r0 = 0.08 * R
    keys = [dict(le=(chord * 0.3, 0.0, 0.0), chord=chord * 1.1, tc=thick, cant=0, twist=8, camber=0.0),
            dict(le=(chord * 0.25, r0 * 2.2, 0.0), chord=chord, tc=thick, cant=0, twist=6, camber=0.0),
            dict(le=(chord * 0.25, R * 0.93, -droop * R), chord=chord, tc=thick * 0.8, cant=0, twist=-2, camber=0),
            dict(le=(chord * 0.05, R, -droop * R * 1.1), chord=chord * 0.75, tc=thick * 0.6, cant=0, twist=-2,
                 camber=0)]
    surface(tmp, densify(keys, [2, 8, 2]), mat, foil=airfoil(10, 0.0, 0.4, 0.01))
    V = np.vstack(tmp.verts)
    # blade built along +Y in a frame where the rotor axis is +Z; map it onto the real axis
    z = np.array([0, 0, 1.0])
    if abs(np.dot(z, ax)) > 0.999:
        base = np.eye(3) if ax[2] > 0 else np.diag([1, -1, -1])
    else:
        v = np.cross(z, ax)
        ang = math.acos(np.clip(np.dot(z, ax), -1, 1))
        base = rot(v, ang)
    for b in range(n):
        Rb = base @ rot((0, 0, 1), 2 * math.pi * b / n)
        Vb = V @ Rb.T + hub
        st = p.nv
        p.verts.append(Vb)
        p.nv += len(Vb)
        for (f, mt), uvs in zip(tmp.faces, tmp.uvs):
            yy = np.mean(V[f][:, 1])
            p.faces.append(([st + i for i in f], tipmat if yy > 0.94 * R else mt))
            p.uvs.append(uvs)
    lathe(p, [(-0.12 * R * 0.6, 0.0), (-0.1 * R * 0.6, 0.07 * R), (0.03 * R, 0.07 * R), (0.06 * R, 0.0)],
          'gearmetal', hub, axis=ax, seg=20)
    lathe(p, [(0.0, R * 0.99), (0.0, 0.08 * R)], 'disc', hub, axis=ax, seg=48)
    p.spin = (tuple(ax), rate)
    return p


def build(sp):
    m = Model()
    F = Fuselage(sp)
    m.info['F'] = F
    body = m.part('body')
    S = F.stations()
    M = 72
    rings = [F.ring(s, M) for s in S]
    loft(body, rings, 'livery', closed=True, cap0=np.array([F.L / 2, 0, F.n['tip'] * F.Rh]), cap1='fan')
    h = sp['heli']
    # glass
    canopy(m, F, h['canopy'])
    for win in h.get('side_windows', []):
        canopy(m, F, win)
    # belly / lower cabin trim in a neutral color helps read the shape
    # engine cowling and exhaust on the roof
    cw = h['cowl']
    s0, s1 = cw['s0'], cw['s1']
    SS = np.linspace(s0, s1, 22)
    crings = []
    for s in SS:
        t = (s - s0) / (s1 - s0)
        k = math.sin(math.pi * min(1, t / 0.25) / 2) ** 0.8 if t < 0.25 else (1 - ((t - 0.25) / 0.75) ** 2.2) ** 0.6
        k = max(k, 0.02)
        zt = F.ztop(s)
        w = F.w(s) * cw['w'] * (0.55 + 0.45 * k)
        top = zt + cw['h'] * k
        phi = np.linspace(-np.pi / 2, np.pi / 2, 24)
        y = w * np.sin(phi)
        z = zt - 0.15 + (top - zt + 0.15) * np.cos(phi) ** 0.7
        crings.append(np.stack([np.full(24, F.x(s)), y, z], axis=1))
    loft(body, crings, 'livery', closed=False, flip=True)
    xs = F.x(s1 - 0.25)
    for sgn in (1, -1):
        cylinder(body, (xs + 0.3, sgn * F.w(s1) * cw['w'] * 0.5, F.ztop(s1) + cw['h'] * 0.35),
                 (xs - 0.25, sgn * F.w(s1) * cw['w'] * 0.75, F.ztop(s1) + cw['h'] * 0.3), 0.12, 'metal_dark', seg=12)
    # intake grilles
    for sgn in (1, -1):
        sx = s0 + 0.25 * (s1 - s0)
        ellipsoid(body, (F.x(sx), sgn * F.w(sx) * cw['w'] * 0.92, F.ztop(sx) + cw['h'] * 0.5), (0.22, 0.03, 0.12),
                  'dark', seg=10, rings=6)
    # main rotor
    ms = h['mast_s']
    top = F.ztop(ms) + cw['h'] + h.get('mast', 0.45)
    cylinder(body, (F.x(ms), 0, F.ztop(ms) + cw['h'] * 0.6), (F.x(ms), 0, top), 0.09, 'gearmetal', seg=12)
    ellipsoid(body, (F.x(ms), 0, F.ztop(ms) + cw['h'] * 0.95), (0.35, 0.28, 0.18), 'livery', seg=14, rings=8)
    rotor(m, 'rotor', (F.x(ms), 0, top), (0, 0, 1), h['R'], h['n'], h['chord'], rate=1.6 * h.get('dir', 1),
          droop=0.025)
    # tail: vertical fin, horizontal stabilizer, tail rotor or fenestron
    tf = h['fin']
    st = F.L - tf['back']
    xt = F.x(st)
    zt = F.t['tz'] * F.Rh
    if h.get('fenestron'):
        fr = h['fenestron']
        # shroud: a thick ring in the fin
        c = np.array([F.x(F.L - fr['back']), 0, zt + fr['up']])
        outer = fr['r'] * 1.45
        prof = [(-0.18, fr['r']), (-0.2, fr['r'] * 1.1), (-0.16, outer), (0.16, outer), (0.2, fr['r'] * 1.1),
                (0.18, fr['r'])]
        lathe(body, [(x, r) for x, r in prof], 'livery', c, axis=(0, 1, 0), up=(1, 0, 0), seg=36)
        lathe(body, [(-0.18, fr['r']), (0.18, fr['r'])], 'dark', c, axis=(0, 1, 0), up=(1, 0, 0), seg=36,
              flip=True)
        keys = [dict(le=(c[0] + outer * 0.6, 0, c[2] + outer * 0.6), chord=outer * 1.6, tc=0.12, cant=90, camber=0),
                dict(le=(c[0] - tf['h'] * 0.45, 0, c[2] + tf['h']), chord=tf['ct'], tc=0.1, cant=90, camber=0)]
        surface(body, densify(keys, [6]), 'livery', foil=airfoil(14, 0, 0.4, 0.01))
        fan = rotor(m, 'tailrotor', tuple(c), (0, 1, 0), fr['r'] * 0.95, fr['n'], fr['r'] * 0.22,
                    tipmat='blade', rate=7.0, droop=0.0, thick=0.1)
    else:
        keys = [dict(le=(xt + tf['cr'] * 0.2, 0, zt - tf['down']), chord=tf['cr'], tc=0.12, cant=90, camber=0),
                dict(le=(xt - tf['h'] * math.tan(math.radians(tf['sw'])), 0, zt + tf['h']), chord=tf['ct'], tc=0.10,
                     cant=90, camber=0)]
        surface(body, densify(keys, [8]), 'livery', foil=airfoil(14, 0, 0.4, 0.01))
        tr = h['tail_rotor']
        side = tr.get('side', 1)
        c = (F.x(F.L - tr['back']), side * (F.t['tr'] + 0.18), zt + tr['up'])
        cylinder(body, (c[0], 0, c[2]), c, 0.05, 'gearmetal', seg=8)
        rotor(m, 'tailrotor', c, (0, side, 0), tr['R'], tr['n'], tr['R'] * 0.16, rate=6.0, droop=0.0, thick=0.1)
    hs = h['hs']
    keys = [dict(le=(F.x(hs['s']), 0, zt + hs.get('z', 0)), chord=hs['c'], tc=0.12, cant=0, camber=0),
            dict(le=(F.x(hs['s']) - 0.05, hs['semi'], zt + hs.get('z', 0)), chord=hs['c'] * 0.9, tc=0.1, cant=0,
                 camber=0)]
    surface(body, densify(keys, [4]), 'livery', foil=airfoil(12, 0, 0.4, 0.01), mirror=True)
    if hs.get('plates'):
        for sgn in (1, -1):
            keys = [dict(le=(F.x(hs['s']) + 0.1, sgn * hs['semi'], zt + hs.get('z', 0) - 0.25), chord=hs['c'] * 1.05,
                         tc=0.1, cant=90, camber=0),
                    dict(le=(F.x(hs['s']) - 0.1, sgn * hs['semi'], zt + hs.get('z', 0) + 0.35), chord=hs['c'] * 0.8,
                         tc=0.1, cant=90, camber=0)]
            surface(body, densify(keys, [3]), 'livery', foil=airfoil(10, 0, 0.4, 0.01))
    # landing gear
    g = h['gear']
    G = g['G']
    if g['type'] == 'skid':
        y = g['track'] / 2
        for sgn in (1, -1):
            xs0, xs1 = F.x(g['s0']), F.x(g['s1'])
            pts = [(xs0 + 0.35, sgn * y, -G + 0.32), (xs0 + 0.18, sgn * y, -G + 0.1), (xs0, sgn * y, -G + 0.04),
                   (xs1, sgn * y, -G + 0.04)]
            for a, b in zip(pts[:-1], pts[1:]):
                cylinder(body, a, b, 0.045, 'gearmetal', seg=10, caps=False)
            ellipsoid(body, pts[-1], (0.05, 0.045, 0.045), 'gearmetal', seg=8, rings=4)
            ellipsoid(body, pts[0], (0.05, 0.045, 0.045), 'gearmetal', seg=8, rings=4)
            for sx in g['cross']:
                x = F.x(sx)
                zb = F.zbot(sx)
                cylinder(body, (x, sgn * y, -G + 0.06), (x, sgn * y * 0.85, -G + 0.45), 0.04, 'gearmetal', seg=8)
                cylinder(body, (x, sgn * y * 0.85, -G + 0.45), (x, 0, zb + 0.1), 0.04, 'gearmetal', seg=8)
        m.info['gearLift'] = G
    else:
        pg = m.part('gear')
        xn = F.x(g['s_nose'])
        rn, rm = g['rn'], g['rm']
        cylinder(pg, (xn, 0, F.zbot(g['s_nose']) + 0.1), (xn, 0, -G + rn), 0.05, 'gearmetal', seg=8)
        wheel(pg, (xn, 0, -G + rn), rn, rn * 0.6, seg=16)
        xm = F.x(g['s_main'])
        for sgn in (1, -1):
            y = sgn * g['track'] / 2
            cylinder(pg, (xm, sgn * F.w(g['s_main']) * 0.8, F.zbot(g['s_main']) + 0.2), (xm, y, -G + rm), 0.06,
                     'gearmetal', seg=8)
            wheel(pg, (xm, y, -G + rm), rm, rm * 0.6, seg=16)
        # sponsons housing the main wheels
        for sgn in (1, -1):
            ellipsoid(body, (xm + 0.2, sgn * (F.w(g['s_main']) + 0.15), F.zbot(g['s_main']) + 0.35),
                      (1.1, 0.35, 0.3), 'livery', seg=16, rings=8)
        m.info['gearLift'] = G
    # lights
    sl = F.L - tf['back']
    ellipsoid(body, (F.x(ms + 0.9), 0, F.ztop(ms + 0.9) + cw['h'] * 0.6), (0.08, 0.05, 0.05), 'beacon', seg=8, rings=5)
    for sgn, mt in ((1, 'navR'), (-1, 'navG')):
        ellipsoid(body, (F.x(hs['s']) - 0.1, sgn * (hs['semi'] + 0.03), zt + hs.get('z', 0)), (0.06, 0.04, 0.04), mt,
                  seg=8, rings=5)
    ellipsoid(body, (F.x(F.L) - 0.02, 0, zt), (0.04, 0.04, 0.04), 'navW', seg=8, rings=5)
    return m
