"""Geometry helpers for the Overhead aircraft builder.

Authoring frame: X forward (nose = +X), Y left, Z up, meters, origin at the fuselage center.
Geometry is collected per node and per material, then turned into one Blender mesh per node
(one draw call per material), which keeps the exported glTF light for Cesium.
"""
import math
import numpy as np


def ease_out(t, p=2.0):
    """Superellipse quarter: 0 at t=0 with a vertical tangent, 1 at t=1 with a flat tangent."""
    t = np.clip(t, 0.0, 1.0)
    return (1.0 - (1.0 - t) ** p) ** (1.0 / p)


def ease_poly(t, k=2.0):
    """1 - (1-t)^k: finite slope at t=0, flat at t=1 (cone-like tails)."""
    t = np.clip(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) ** k


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(n == 0, 1, n)


def rot(axis, ang):
    """Rotation matrix about an axis (radians)."""
    a = unit(axis)
    x, y, z = a
    c, s = math.cos(ang), math.sin(ang)
    C = 1 - c
    return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s],
                     [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
                     [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])


class Part:
    """Geometry for one glTF node, split by material."""

    def __init__(self, name, origin=(0, 0, 0)):
        self.name = name
        self.origin = np.array(origin, float)
        self.verts = []     # list of (n,3) arrays
        self.faces = []     # list of (face index lists, material)
        self.uvs = []       # per face list of corner uvs
        self.nv = 0
        self.spin = None    # (axis, rev/s) for propellers and rotors

    def add(self, verts, faces, mat, uvs=None):
        verts = np.asarray(verts, float)
        base = self.nv
        self.verts.append(verts)
        self.nv += len(verts)
        for i, f in enumerate(faces):
            self.faces.append(([base + k for k in f], mat))
            self.uvs.append(uvs[i] if uvs is not None else [(0.0, 0.0)] * len(f))

    def tris(self):
        return sum(len(f) - 2 for f, _ in self.faces)


class Model:
    def __init__(self):
        self.parts = {}
        self.info = {}

    def part(self, name, origin=(0, 0, 0)):
        if name not in self.parts:
            self.parts[name] = Part(name, origin)
        return self.parts[name]

    def tris(self):
        return sum(p.tris() for p in self.parts.values())


# ---------------------------------------------------------------------------------------------
# Lofting: a list of rings (each (M,3)) joined into a quad surface.
# ---------------------------------------------------------------------------------------------
def loft(part, rings, mat, closed=True, uv=None, cap0=None, cap1=None, flip=False):
    """rings: (N, M, 3). closed: ring wraps around. uv(i, j) -> (u, v) for ring i, point j (j may be M).
    cap0/cap1: None, 'fan' (to ring centroid) or a 3-vector pole point."""
    R = np.asarray(rings, float)
    N, M, _ = R.shape
    verts = R.reshape(-1, 3)
    faces, uvs = [], []
    jm = M if closed else M - 1
    for i in range(N - 1):
        for j in range(jm):
            j1 = (j + 1) % M
            a, b, c, d = i * M + j, i * M + j1, (i + 1) * M + j1, (i + 1) * M + j
            f = [a, b, c, d]
            fu = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            if flip:
                f, fu = f[::-1], fu[::-1]
            faces.append(f)
            uvs.append([uv(*k) if uv else (0.0, 0.0) for k in fu])
    extra = []
    for end, cap in ((0, cap0), (N - 1, cap1)):
        if cap is None:
            continue
        ring = R[end]
        pole = ring.mean(axis=0) if isinstance(cap, str) else np.asarray(cap, float)
        pi = len(verts) + len(extra)
        extra.append(pole)
        for j in range(jm):
            j1 = (j + 1) % M
            f = [end * M + j, end * M + j1, pi]
            fu = [(end, j), (end, j + 1), (end, j + 0.5)]
            if (end == 0) != flip:
                f, fu = f[::-1], fu[::-1]
            faces.append(f)
            uvs.append([uv(*k) if uv else (0.0, 0.0) for k in fu])
    if extra:
        verts = np.vstack([verts, np.array(extra)])
    part.add(verts, faces, mat, uvs)


def lathe(part, profile, mat, center, axis=(1, 0, 0), up=(0, 0, 1), seg=48, squash=None, xmod=None,
          cap0=None, cap1=None, flip=False, uv=None):
    """Revolve profile [(x, r), ...] around an axis through center.
    squash(phi, x) -> (ky, kz) scale factors for the lateral/vertical radius (e.g. flat-bottom nacelles).
    xmod(phi, i) -> axial offset for profile point i at angle phi (e.g. nozzle chevrons)."""
    ax = unit(axis)
    upv = unit(np.array(up, float) - np.dot(up, ax) * ax)
    side = np.cross(upv, ax)
    c = np.asarray(center, float)
    prof = np.asarray(profile, float)
    rings = []
    for i, (x, r) in enumerate(prof):
        ring = []
        for k in range(seg):
            phi = 2 * math.pi * k / seg
            ky = kz = 1.0
            if squash:
                ky, kz = squash(phi, x)
            dx = xmod(phi, i) if xmod else 0.0
            p = c + ax * (x + dx) + side * (r * math.sin(phi) * ky) + upv * (r * math.cos(phi) * kz)
            ring.append(p)
        rings.append(ring)
    loft(part, rings, mat, closed=True, cap0=cap0, cap1=cap1, flip=not flip, uv=uv)


def box(part, center, size, mat, R=None):
    c = np.asarray(center, float)
    s = np.asarray(size, float) / 2
    pts = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float) * s
    if R is not None:
        pts = pts @ np.asarray(R).T
    pts += c
    faces = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]
    part.add(pts, faces, mat)


def cylinder(part, p0, p1, r, mat, seg=12, r1=None, caps=True):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = p1 - p0
    L = np.linalg.norm(d)
    ax = d / L
    up = np.array([0, 0, 1.0]) if abs(ax[2]) < .9 else np.array([1.0, 0, 0])
    lathe(part, [(0, r), (L, r if r1 is None else r1)], mat, p0, axis=ax, up=up, seg=seg,
          cap0='fan' if caps else None, cap1='fan' if caps else None)


def ellipsoid(part, center, radii, mat, seg=16, rings=10):
    c = np.asarray(center, float)
    rx, ry, rz = radii
    prof = []
    for i in range(1, rings):
        t = math.pi * i / rings
        prof.append((-math.cos(t) * rx, math.sin(t)))
    rs = []
    for x, s in prof:
        ring = []
        for k in range(seg):
            phi = 2 * math.pi * k / seg
            ring.append(c + np.array([x, ry * s * math.sin(phi), rz * s * math.cos(phi)]))
        rs.append(ring)
    loft(part, rs, mat, closed=True, cap0=c + np.array([-rx, 0, 0]), cap1=c + np.array([rx, 0, 0]))


# ---------------------------------------------------------------------------------------------
# Airfoils and lifting surfaces
# ---------------------------------------------------------------------------------------------
def airfoil(n=28, camber=0.02, cpos=0.4, te=0.003):
    """Closed airfoil loop from upper trailing edge to the leading edge to lower trailing edge.
    Returns (x[0..1], yu_t, yl_t) arrays per point as (xc, y_over_tc, y_camber) so thickness can vary."""
    beta = np.linspace(0, math.pi, n)
    x = (1 - np.cos(beta)) / 2  # cosine spacing, 0 = LE
    yt = 5 * (0.2969 * np.sqrt(x) - 0.1260 * x - 0.3516 * x ** 2 + 0.2843 * x ** 3 - 0.1015 * x ** 4)
    yt = yt + te * x  # small blunt trailing edge
    if camber:
        yc = np.where(x < cpos, camber / cpos ** 2 * (2 * cpos * x - x ** 2),
                      camber / (1 - cpos) ** 2 * ((1 - 2 * cpos) + 2 * cpos * x - x ** 2))
    else:
        yc = np.zeros_like(x)
    # loop: upper TE -> LE -> lower TE
    xs = np.concatenate([x[::-1], x[1:]])
    side = np.concatenate([np.ones(n), -np.ones(n - 1)])
    t = np.concatenate([yt[::-1], yt[1:]])
    c = np.concatenate([yc[::-1], yc[1:]])
    return xs, side * t, c


def surface(part, stations, mat, foil=None, uvmap=None, cap_tip=True, cap_root=False, mirror=False, tc_scale=1.0):
    """Loft airfoil sections along stations. Each station: dict(le=(x,y,z), chord, tc, twist (deg, +nose up),
    cant (deg, rotation of the thickness axis about the chord line: 0 = flat wing, 90 = vertical fin)).
    The chord runs toward -X. mirror: also build the copy at -Y."""
    xs, ts, cs = foil if foil is not None else airfoil()
    M = len(xs)
    rings, spans = [], []
    for st in stations:
        le = np.asarray(st['le'], float)
        chord = st['chord']
        cant = math.radians(st.get('cant', 0.0))
        twist = math.radians(st.get('twist', 0.0))
        cdir = np.array([-1.0, 0, 0])
        ndir = np.array([0, -math.sin(cant), math.cos(cant)])
        span_ax = np.cross(ndir, cdir)  # left-pointing span direction for cant 0
        if twist:
            Rt = rot(span_ax, twist)
            cdir, ndir = Rt @ cdir, Rt @ ndir
        tc = st['tc'] * tc_scale
        ring = le + np.outer(xs * chord, cdir) + np.outer((ts * tc + cs * st.get('camber', 1.0)) * chord, ndir)
        rings.append(ring)
    rings = np.array(rings)
    d = np.linalg.norm(np.diff(rings[:, M // 2 - 1], axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(d)])
    s = s / max(s[-1], 1e-9)
    vloop = np.where(np.arange(M) < M // 2 + 0.5, 0.5 * (1 - xs), 0.5 + 0.5 * xs)
    vloop[: M // 2] = 0.5 * (1 - xs[: M // 2])

    def uv(i, j):
        i = int(round(i)) if abs(i - round(i)) < 1e-6 else i
        u = s[int(i)] if isinstance(i, int) else s[int(i)]
        jj = min(int(round(j)), M - 1)
        return (float(u), float(vloop[jj])) if uvmap is None else uvmap(float(u), float(vloop[jj]))

    for sgn in ((1, -1) if mirror else (1,)):
        R = rings.copy()
        if sgn < 0:
            R[..., 1] *= -1
        loft(part, R, mat, closed=False, uv=uv,
             cap0='fan' if cap_root else None, cap1='fan' if cap_tip else None, flip=(sgn < 0))
        # close the blunt trailing edge
        te = []
        for i in range(len(R) - 1):
            te.append([R[i, 0], R[i + 1, 0], R[i + 1, M - 1], R[i, M - 1]])
        if te:
            P = np.array(te).reshape(-1, 3)
            faces = []
            for k in range(len(te)):
                f = [4 * k, 4 * k + 1, 4 * k + 2, 4 * k + 3]
                a, b, c = P[f[0]], P[f[1]], P[f[2]]
                nrm = np.cross(b - a, c - a)
                # trailing edge faces point away from the leading edge
                aft = P[f[0]] - R[k, M // 2]
                if np.dot(nrm, aft) < 0:
                    f = f[::-1]
                faces.append(f)
            part.add(P, faces, mat, [[uv(0, 0)] * 4 for _ in faces])
    return rings, s


def densify(keys, n_per):
    """Linear interpolation between key stations (dicts with numeric / tuple values)."""
    out = []
    for a, b, n in zip(keys[:-1], keys[1:], n_per):
        for k in range(n):
            t = k / n
            st = {}
            for key in a:
                va, vb = a[key], b.get(key, a[key])
                if isinstance(va, (tuple, list, np.ndarray)):
                    st[key] = tuple(np.asarray(va, float) * (1 - t) + np.asarray(vb, float) * t)
                else:
                    st[key] = va * (1 - t) + vb * t
            out.append(st)
    out.append(dict(keys[-1]))
    return out
