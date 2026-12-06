"""Per-type dimensions (meters, degrees) for the Blender-built models.

Measurements come from published manufacturer airport-planning figures, rounded. Positions along the
fuselage (s_*) are meters from the nose tip. Each design has a base spec; variants stretch it.
"""
import copy

D = {}


def design(name, **kw):
    D[name] = kw


def cockpit_boeing(s0, k=1.0):
    """737/757/767-style windshield: front, side and aft side panes. Points are (s, z/half-height) or
    (s, 'c') for the crown line."""
    a = s0
    return dict(panes=[
        [(a - 0.05 * k, 'c'), (a + 0.08 * k, 0.27), (a + 0.70 * k, 0.66), (a + 0.88 * k, 'c')],
        [(a + 0.22 * k, 0.24), (a + 0.84 * k, 0.68), (a + 1.32 * k, 0.66), (a + 1.10 * k, 0.22)],
        [(a + 1.30 * k, 0.22), (a + 1.46 * k, 0.60), (a + 1.88 * k, 0.58), (a + 1.88 * k, 0.22)],
    ])


def cockpit_airbus(s0, k=1.0):
    a = s0
    return dict(panes=[
        [(a - 0.05 * k, 'c'), (a + 0.06 * k, 0.30), (a + 0.62 * k, 0.64), (a + 0.80 * k, 'c')],
        [(a + 0.20 * k, 0.27), (a + 0.76 * k, 0.66), (a + 1.24 * k, 0.64), (a + 1.06 * k, 0.25)],
        [(a + 1.26 * k, 0.26), (a + 1.38 * k, 0.58), (a + 1.80 * k, 0.56), (a + 1.80 * k, 0.26)],
    ])


def cockpit_787(s0, k=1.0, mask=False):
    a = s0
    out = dict(panes=[
        [(a - 0.05 * k, 'c'), (a + 0.12 * k, 0.30), (a + 1.0 * k, 0.70), (a + 1.2 * k, 'c')],
        [(a + 0.32 * k, 0.27), (a + 1.16 * k, 0.72), (a + 1.85 * k, 0.68), (a + 1.55 * k, 0.24)],
    ])
    if mask:  # A350 dark window surround
        out['mask'] = [(a - 0.14 * k, 'c'), (a - 0.0 * k, 0.24), (a + 0.6 * k, 0.21), (a + 1.6 * k, 0.19),
                       (a + 1.98 * k, 0.32), (a + 2.0 * k, 0.70), (a + 1.6 * k, 0.78), (a + 1.32 * k, 'c')]
    return out


# --------------------------------------------------------------------------------------------- 737
design('B738',
       L=39.47,
       fus=dict(W=3.76, H=4.01,
                nose=dict(Lt=5.6, Lb=3.0, Lw=4.4, tip=-0.36, pt=1.9, pb=1.8, pw=1.9),
                tail=dict(Lct=7.0, Lcb=10.5, Lcw=9.5, tz=0.48, tr=0.26, kt=1.9, kb=1.35, kw=1.7)),
       wing=dict(s_le=13.9, z=-0.52, cr=7.6, yk=5.2, ck=4.7, semi=17.0, ct=1.25, sw_in=31, sw=26.5, dih=6,
                 tc=(0.15, 0.12, 0.105), tip='blended', wl_h=2.0, wl_r=0.8, wl_sw=50, wl_ct=0.6,
                 ftf=[3.4, 6.6, 9.4, 12.3]),
       belly=dict(fwd=1.2, aft=2.6, wid=0.045, drop=0.14, top=0.2),
       engines=[dict(y=4.9, fwd=2.55, drop=1.02, len=4.0, r=0.99, lip=0.80, flat=0.18, shape='short', blades=24)],
       fin=dict(s_le=30.6, h=6.6, cr=5.7, ct=1.6, sw=37, dorsal=4.8),
       hs=dict(s_le=34.0, z=0.22, cr=3.6, ct=1.0, semi=7.2, sw=32, dih=7),
       gear=dict(G=3.05, s_nose=4.9, s_main=20.4, track=5.72, rn=0.36, rm=0.57),
       antennas=[9.0, 18.0, -12.0],
       paint=dict(pitch=0.508, w0=5.3, w1=35.6, wz=0.20, ww=0.25, wh=0.36,
                  doors=[(4.0, 0.86, 1.83), (35.9, 0.76, 1.83)],
                  exits=[(17.05, 0.51, 0.97), (17.75, 0.51, 0.97)],
                  cargo=[(8.4, 1.22, 0.89), (28.0, 1.22, 0.84)],
                  geardoors=[(3.3, 5.0, 150, 180), (18.3, 21.5, 120, 180)],
                  cockpit=cockpit_boeing(2.0), radome=1.55, belly=(0.84, 0.85, 0.87)))



def doors_pairs(*ss, w=0.86, h=1.85):
    return [(s, w, h) for s in ss]


# --------------------------------------------------------------------------------------------- A320
design('A320',
       L=37.57,
       fus=dict(W=3.95, H=4.14,
                nose=dict(Lt=5.1, Lb=3.1, Lw=4.6, tip=-0.22, pt=2.15, pb=2.0, pw=2.1),
                tail=dict(Lct=7.6, Lcb=11.0, Lcw=10.0, tz=0.46, tr=0.22, kt=1.9, kb=1.4, kw=1.7)),
       wing=dict(s_le=12.6, z=-0.55, cr=7.4, yk=6.2, ck=4.4, semi=16.9, ct=1.5, sw_in=29, sw=27.5, dih=5.1,
                 tc=(0.15, 0.12, 0.105), tip='fence', ftf=[3.6, 7.2, 10.2, 13.2]),
       belly=dict(fwd=1.4, aft=2.8, wid=0.05, drop=0.16, top=0.2),
       engines=[dict(y=5.75, fwd=2.55, drop=1.45, len=4.3, r=1.06, lip=0.82, shape='short', blades=36)],
       fin=dict(s_le=28.6, h=6.1, cr=5.9, ct=2.0, sw=34, dorsal=2.2),
       hs=dict(s_le=32.6, z=0.26, cr=3.6, ct=1.25, semi=6.2, sw=29, dih=6),
       gear=dict(G=3.45, s_nose=5.0, s_main=17.65, track=7.59, rn=0.39, rm=0.58),
       antennas=[8.0, 17.0, -11.0],
       paint=dict(pitch=0.533, w0=6.2, w1=32.6, wz=0.18, ww=0.25, wh=0.38,
                  doors=[(4.9, 0.81, 1.85), (33.4, 0.81, 1.85)],
                  exits=[(15.75, 0.51, 1.02), (16.65, 0.51, 1.02)],
                  cargo=[(9.2, 1.82, 1.24), (24.6, 1.82, 1.24)],
                  geardoors=[(4.2, 6.0, 150, 180), (15.8, 19.0, 125, 180)],
                  cockpit=cockpit_airbus(2.15), radome=1.7))

# --------------------------------------------------------------------------------------------- A220
design('BCS3',
       L=38.7,
       fus=dict(W=3.73, H=3.73,
                nose=dict(Lt=5.2, Lb=2.9, Lw=4.3, tip=-0.30, pt=1.95, pb=1.9, pw=1.95),
                tail=dict(Lct=6.8, Lcb=10.0, Lcw=9.2, tz=0.45, tr=0.20, kt=1.9, kb=1.4, kw=1.7)),
       wing=dict(s_le=14.6, z=-0.56, cr=6.9, yk=5.1, ck=4.5, semi=16.6, ct=1.35, sw_in=29, sw=27, dih=5,
                 tc=(0.15, 0.12, 0.10), tip='sharklet', wl_h=1.5, wl_r=0.7, wl_sw=50, wl_ct=0.55,
                 ftf=[3.4, 6.8, 9.8, 12.6]),
       belly=dict(fwd=1.2, aft=2.4, wid=0.05, drop=0.14, top=0.2),
       engines=[dict(y=5.3, fwd=2.4, drop=1.5, len=4.5, r=1.08, lip=0.84, shape='long', blades=18)],
       fin=dict(s_le=30.2, h=6.0, cr=5.6, ct=2.0, sw=37, dorsal=2.5),
       hs=dict(s_le=33.7, z=0.25, cr=3.4, ct=1.1, semi=6.0, sw=30, dih=6),
       gear=dict(G=3.3, s_nose=4.6, s_main=20.3, track=6.7, rn=0.38, rm=0.55),
       antennas=[8.0, 18.0, -11.0],
       paint=dict(pitch=0.53, w0=5.9, w1=34.8, wz=0.2, ww=0.30, wh=0.44,
                  doors=[(4.3, 0.81, 1.83), (35.6, 0.76, 1.83)],
                  exits=[(16.6, 0.51, 1.0), (17.5, 0.51, 1.0)],
                  cargo=[(8.6, 1.2, 0.9), (27.0, 1.2, 0.9)],
                  geardoors=[(3.8, 5.6, 150, 180), (18.6, 21.6, 125, 180)],
                  cockpit=cockpit_airbus(2.1, 0.95), radome=1.6))

# --------------------------------------------------------------------------------------------- E-Jets
design('E75L',
       L=31.68,
       fus=dict(W=3.01, H=3.35,
                nose=dict(Lt=4.5, Lb=2.4, Lw=3.6, tip=-0.30, pt=1.95, pb=1.9, pw=1.95),
                tail=dict(Lct=5.6, Lcb=8.6, Lcw=7.6, tz=0.46, tr=0.17, kt=1.9, kb=1.4, kw=1.7)),
       wing=dict(s_le=11.4, z=-0.55, cr=5.8, yk=4.3, ck=3.7, semi=13.4, ct=1.15, sw_in=30, sw=25, dih=5,
                 tc=(0.15, 0.12, 0.10), tip='blended', wl_h=1.4, wl_r=0.55, wl_sw=50, wl_ct=0.45,
                 ftf=[3.0, 5.6, 8.2]),
       belly=dict(fwd=1.0, aft=2.0, wid=0.05, drop=0.12, top=0.2),
       engines=[dict(y=4.25, fwd=2.0, drop=1.15, len=3.4, r=0.74, lip=0.84, shape='long', blades=24)],
       fin=dict(s_le=23.6, h=5.0, cr=4.7, ct=1.8, sw=38, dorsal=2.6),
       hs=dict(s_le=27.6, z=0.3, cr=2.8, ct=1.0, semi=5.0, sw=30, dih=6),
       gear=dict(G=2.65, s_nose=3.6, s_main=17.4, track=5.9, rn=0.33, rm=0.5),
       antennas=[7.0, 14.0, -9.0],
       paint=dict(pitch=0.56, w0=4.6, w1=28.0, wz=0.15, ww=0.29, wh=0.42,
                  doors=[(3.4, 0.86, 1.83), (28.7, 0.73, 1.75)],
                  exits=[(13.6, 0.51, 0.97)],
                  cargo=[(7.4, 1.1, 0.9), (22.8, 1.0, 0.9)],
                  geardoors=[(2.9, 4.4, 150, 180), (16.2, 18.6, 125, 180)],
                  cockpit=cockpit_airbus(1.8, 0.85), radome=1.4))

# --------------------------------------------------------------------------------------------- CRJ
design('CRJ9',
       L=36.2,
       fus=dict(W=2.69, H=2.69,
                nose=dict(Lt=4.6, Lb=2.6, Lw=3.7, tip=-0.30, pt=1.8, pb=1.8, pw=1.8),
                tail=dict(Lct=6.0, Lcb=7.6, Lcw=8.2, tz=0.30, tr=0.14, kt=1.8, kb=1.5, kw=1.6)),
       wing=dict(s_le=15.4, z=-0.64, cr=4.9, yk=3.5, ck=3.2, semi=11.7, ct=1.0, sw_in=31, sw=26.5, dih=4,
                 tc=(0.14, 0.12, 0.10), tip='blended', wl_h=1.2, wl_r=0.45, wl_sw=50, wl_ct=0.42,
                 ftf=[2.7, 5.2, 7.6]),
       belly=dict(fwd=0.9, aft=1.8, wid=0.06, drop=0.10, top=0.15),
       engines=[dict(mount='rear', s=27.6, y=2.45, z=0.55, len=3.3, r=0.66, lip=0.84, shape='long', blades=28)],
       fin=dict(s_le=29.6, h=4.3, cr=4.3, ct=2.9, sw=42, dorsal=2.8),
       hs=dict(t_tail=True, fwd=0.6, cr=2.4, ct=1.15, semi=4.3, sw=33, dih=-3),
       gear=dict(G=2.05, s_nose=2.7, s_main=19.9, track=4.0, rn=0.3, rm=0.46),
       antennas=[6.0, 13.0, -8.0],
       paint=dict(pitch=0.508, w0=4.2, w1=30.8, wz=0.10, ww=0.24, wh=0.33,
                  doors=[(2.9, 0.86, 1.70), (31.3, 0.61, 1.22)],
                  exits=[(17.1, 0.51, 0.92)],
                  cargo=[(25.3, 0.9, 0.9)],
                  geardoors=[(2.2, 3.6, 150, 180), (19.0, 20.8, 125, 180)],
                  cockpit=cockpit_airbus(1.6, 0.75), radome=1.3))

# --------------------------------------------------------------------------------------------- 757
design('B752',
       L=47.32,
       fus=dict(W=3.76, H=4.01,
                nose=dict(Lt=6.4, Lb=3.3, Lw=5.0, tip=-0.32, pt=1.85, pb=1.8, pw=1.85),
                tail=dict(Lct=8.0, Lcb=12.0, Lcw=11.0, tz=0.50, tr=0.25, kt=1.9, kb=1.4, kw=1.7)),
       wing=dict(s_le=17.4, z=-0.55, cr=8.7, yk=6.2, ck=5.3, semi=18.4, ct=1.6, sw_in=28, sw=25, dih=5,
                 tc=(0.15, 0.12, 0.10), tip='blended', wl_h=2.4, wl_r=0.8, wl_sw=50, wl_ct=0.6,
                 ftf=[3.8, 7.2, 10.6, 13.8]),
       belly=dict(fwd=1.3, aft=2.8, wid=0.05, drop=0.15, top=0.2),
       engines=[dict(y=6.7, fwd=3.0, drop=1.45, len=5.4, r=1.18, lip=0.84, shape='long', blades=22)],
       fin=dict(s_le=37.6, h=7.8, cr=6.8, ct=2.0, sw=38, dorsal=3.6),
       hs=dict(s_le=42.0, z=0.22, cr=4.1, ct=1.2, semi=7.5, sw=32, dih=7),
       gear=dict(G=3.75, s_nose=5.0, s_main=23.3, track=7.32, rn=0.4, rm=0.55, axles=2),
       antennas=[9.0, 22.0, -14.0],
       paint=dict(pitch=0.508, w0=5.4, w1=43.6, wz=0.20, ww=0.25, wh=0.36,
                  doors=[(4.4, 0.84, 1.83), (12.4, 0.84, 1.83), (44.2, 0.84, 1.83)],
                  exits=[(21.0, 0.51, 0.97), (21.7, 0.51, 0.97)],
                  cargo=[(9.0, 1.4, 1.1), (33.0, 1.4, 1.1)],
                  geardoors=[(4.3, 6.1, 150, 180), (21.6, 25.0, 120, 180)],
                  cockpit=cockpit_boeing(2.25, 1.05), radome=1.7))

# --------------------------------------------------------------------------------------------- 767
design('B763',
       L=54.94,
       fus=dict(W=5.03, H=5.41,
                nose=dict(Lt=7.0, Lb=3.8, Lw=5.8, tip=-0.26, pt=1.95, pb=1.9, pw=1.95),
                tail=dict(Lct=9.2, Lcb=13.5, Lcw=12.2, tz=0.46, tr=0.28, kt=1.9, kb=1.4, kw=1.7)),
       wing=dict(s_le=20.0, z=-0.55, cr=10.6, yk=7.6, ck=6.4, semi=23.6, ct=1.9, sw_in=33, sw=31.5, dih=6,
                 tc=(0.15, 0.12, 0.10), tip='blended', wl_h=3.0, wl_r=1.0, wl_sw=50, wl_ct=0.7,
                 ftf=[4.8, 9.2, 13.4, 17.6]),
       belly=dict(fwd=1.8, aft=3.4, wid=0.05, drop=0.2, top=0.25),
       engines=[dict(y=7.6, fwd=3.0, drop=1.8, len=5.0, r=1.38, lip=0.82, shape='short', blades=38)],
       fin=dict(s_le=44.2, h=8.6, cr=8.2, ct=2.6, sw=39, dorsal=3.4),
       hs=dict(s_le=48.6, z=0.22, cr=4.9, ct=1.5, semi=9.3, sw=32, dih=7),
       gear=dict(G=4.15, s_nose=5.3, s_main=28.1, track=9.3, rn=0.5, rm=0.58, axles=2),
       antennas=[10.0, 26.0, -16.0],
       paint=dict(pitch=0.51, w0=6.4, w1=51.0, wz=0.16, ww=0.26, wh=0.38,
                  doors=[(5.3, 1.07, 1.88), (13.0, 1.07, 1.88), (51.6, 1.07, 1.88)],
                  exits=[(26.0, 0.51, 1.22)],
                  cargo=[(10.0, 1.75, 1.75), (37.0, 1.75, 1.75)],
                  geardoors=[(4.5, 6.3, 150, 180), (26.4, 30.2, 120, 180)],
                  cockpit=cockpit_boeing(2.6, 1.2), radome=2.0))

# --------------------------------------------------------------------------------------------- 787
design('B789',
       L=62.81,
       fus=dict(W=5.77, H=5.97,
                nose=dict(Lt=8.4, Lb=4.4, Lw=6.6, tip=-0.12, pt=1.7, pb=2.0, pw=1.9),
                tail=dict(Lct=10.5, Lcb=15.0, Lcw=14.0, tz=0.45, tr=0.30, kt=1.9, kb=1.4, kw=1.7)),
       wing=dict(s_le=22.4, z=-0.55, cr=12.4, yk=9.6, ck=7.6, semi=27.6, ct=1.9, sw_in=35, sw=32.5, dih=5,
                 tc=(0.14, 0.11, 0.095), tip='raked', rake_len=2.6, rake_ct=0.6, flex=0.9,
                 ftf=[5.0, 9.8, 14.6, 19.2, 23.0]),
       belly=dict(fwd=2.0, aft=3.8, wid=0.05, drop=0.22, top=0.3),
       engines=[dict(y=9.8, fwd=3.9, drop=1.75, len=6.6, r=1.76, lip=0.86, shape='long', chev=18, blades=18)],
       fin=dict(s_le=50.2, h=9.3, cr=9.2, ct=3.0, sw=41, dorsal=3.6),
       hs=dict(s_le=56.0, z=0.25, cr=5.6, ct=1.7, semi=9.6, sw=36, dih=7),
       gear=dict(G=4.55, s_nose=6.0, s_main=31.9, track=9.8, rn=0.55, rm=0.64, axles=2),
       antennas=[12.0, 30.0, -18.0],
       paint=dict(pitch=0.61, w0=7.6, w1=58.6, wz=0.14, ww=0.29, wh=0.50,
                  doors=[(5.6, 1.07, 1.93), (15.6, 1.07, 1.93), (35.6, 1.07, 1.93), (57.9, 1.07, 1.93)],
                  cargo=[(11.0, 2.7, 1.7), (42.0, 2.7, 1.7)],
                  geardoors=[(5.0, 7.2, 150, 180), (30.0, 34.0, 120, 180)],
                  cockpit=cockpit_787(3.3, 1.35), radome=2.3))

# --------------------------------------------------------------------------------------------- 777
design('B77W',
       L=73.86,
       fus=dict(W=6.19, H=6.19,
                nose=dict(Lt=8.6, Lb=4.6, Lw=7.0, tip=-0.16, pt=1.9, pb=1.95, pw=1.95),
                tail=dict(Lct=11.5, Lcb=17.0, Lcw=16.0, tz=0.46, tr=0.42, trw=0.16, kt=1.9, kb=1.4, kw=1.6)),
       wing=dict(s_le=26.0, z=-0.55, cr=13.6, yk=10.6, ck=8.8, semi=30.0, ct=2.2, sw_in=33, sw=31.6, dih=6,
                 tc=(0.14, 0.115, 0.10), tip='raked', rake_len=2.4, rake_ct=0.8, flex=0.5,
                 ftf=[5.4, 10.4, 15.6, 20.6, 25.0]),
       belly=dict(fwd=2.2, aft=4.2, wid=0.05, drop=0.25, top=0.3),
       engines=[dict(y=9.7, fwd=4.7, drop=2.05, len=7.3, r=2.0, lip=0.86, shape='long', blades=22)],
       fin=dict(s_le=59.4, h=10.0, cr=10.4, ct=3.3, sw=40, dorsal=4.0),
       hs=dict(s_le=66.0, z=0.22, cr=6.4, ct=1.9, semi=10.7, sw=34, dih=7),
       gear=dict(G=5.3, s_nose=6.3, s_main=37.5, track=10.97, rn=0.6, rm=0.68, axles=3),
       antennas=[12.0, 36.0, -20.0],
       paint=dict(pitch=0.533, w0=7.4, w1=69.4, wz=0.14, ww=0.27, wh=0.40,
                  doors=[(6.1, 1.07, 1.88), (16.8, 1.07, 1.88), (34.0, 1.07, 1.88), (52.0, 1.07, 1.88),
                         (67.6, 1.07, 1.88)],
                  cargo=[(11.6, 2.7, 1.7), (48.0, 2.7, 1.7)],
                  geardoors=[(5.3, 7.6, 150, 180), (35.4, 40.0, 120, 180)],
                  cockpit=cockpit_boeing(3.3, 1.45), radome=2.4))

# --------------------------------------------------------------------------------------------- A350
design('A359',
       L=66.8,
       fus=dict(W=5.96, H=6.09,
                nose=dict(Lt=8.8, Lb=4.7, Lw=7.0, tip=-0.10, pt=1.7, pb=2.0, pw=1.9),
                tail=dict(Lct=10.4, Lcb=16.0, Lcw=14.6, tz=0.48, tr=0.32, kt=1.9, kb=1.4, kw=1.7)),
       wing=dict(s_le=23.6, z=-0.55, cr=13.6, yk=10.2, ck=8.4, semi=30.4, ct=2.1, sw_in=35, sw=33, dih=5.5,
                 tc=(0.14, 0.11, 0.095), tip='curved', wl_h=0.9, wl_r=2.4, wl_sw=58, wl_ct=0.5, flex=0.7,
                 ftf=[5.4, 10.6, 15.8, 21.0, 25.4]),
       belly=dict(fwd=2.2, aft=4.2, wid=0.05, drop=0.22, top=0.3),
       engines=[dict(y=9.8, fwd=4.0, drop=1.8, len=6.9, r=1.75, lip=0.86, shape='long', blades=22)],
       fin=dict(s_le=53.8, h=9.5, cr=9.8, ct=3.1, sw=38, dorsal=3.2),
       hs=dict(s_le=59.2, z=0.24, cr=5.7, ct=1.8, semi=9.6, sw=33, dih=6),
       gear=dict(G=4.45, s_nose=6.1, s_main=34.8, track=10.6, rn=0.55, rm=0.67, axles=2),
       antennas=[12.0, 32.0, -19.0],
       paint=dict(pitch=0.58, w0=7.8, w1=62.0, wz=0.14, ww=0.28, wh=0.46,
                  doors=[(6.2, 1.07, 1.93), (17.4, 1.07, 1.93), (41.8, 1.07, 1.93), (60.8, 1.07, 1.93)],
                  cargo=[(11.8, 2.7, 1.7), (46.0, 2.7, 1.7)],
                  geardoors=[(5.2, 7.4, 150, 180), (33.0, 37.0, 120, 180)],
                  cockpit=cockpit_787(3.5, 1.35, mask=True), radome=2.4))

# --------------------------------------------------------------------------------------------- A330
design('A333',
       L=63.66,
       fus=dict(W=5.64, H=5.64,
                nose=dict(Lt=7.6, Lb=4.4, Lw=6.6, tip=-0.20, pt=2.1, pb=2.0, pw=2.1),
                tail=dict(Lct=11.0, Lcb=16.0, Lcw=15.0, tz=0.45, tr=0.33, kt=1.9, kb=1.4, kw=1.7)),
       wing=dict(s_le=22.6, z=-0.55, cr=12.3, yk=9.6, ck=7.6, semi=28.6, ct=1.8, sw_in=31, sw=30, dih=5.6,
                 tc=(0.15, 0.12, 0.10), tip='canted', wl_h=2.4, wl_r=0.5, wl_sw=48, wl_ct=0.9,
                 ftf=[5.0, 9.8, 14.6, 19.2, 23.4]),
       belly=dict(fwd=2.0, aft=4.0, wid=0.05, drop=0.22, top=0.3),
       engines=[dict(y=9.4, fwd=3.6, drop=1.75, len=5.8, r=1.55, lip=0.84, shape='long', blades=26)],
       fin=dict(s_le=50.4, h=9.4, cr=9.2, ct=3.3, sw=38, dorsal=3.0),
       hs=dict(s_le=56.4, z=0.25, cr=5.6, ct=1.8, semi=9.6, sw=31, dih=6),
       gear=dict(G=4.35, s_nose=6.0, s_main=31.6, track=10.7, rn=0.55, rm=0.63, axles=2),
       antennas=[12.0, 30.0, -18.0],
       paint=dict(pitch=0.533, w0=7.4, w1=60.0, wz=0.15, ww=0.25, wh=0.38,
                  doors=[(5.9, 1.07, 1.93), (15.6, 1.07, 1.93), (43.8, 1.07, 1.93), (58.6, 1.07, 1.93)],
                  cargo=[(11.0, 2.7, 1.7), (40.0, 2.7, 1.7)],
                  geardoors=[(5.0, 7.2, 150, 180), (29.8, 33.6, 120, 180)],
                  cockpit=cockpit_airbus(3.1, 1.4), radome=2.3))

# --------------------------------------------------------------------------------------------- 747
design('B744',
       L=70.67,
       fus=dict(W=6.5, H=6.9,
                nose=dict(Lt=6.4, Lb=4.4, Lw=6.4, tip=-0.30, pt=1.9, pb=1.9, pw=1.9),
                tail=dict(Lct=11.0, Lcb=16.0, Lcw=15.0, tz=0.42, tr=0.36, kt=1.9, kb=1.4, kw=1.7),
                hump=dict(s0=0.4, s1=27.0, top=4.7, w=0.80)),
       wing=dict(s_le=24.6, z=-0.55, cr=15.0, yk=12.4, ck=9.2, semi=30.6, ct=3.0, sw_in=40, sw=37.5, dih=7,
                 tc=(0.14, 0.11, 0.09), tip='canted', wl_h=1.8, wl_r=0.4, wl_sw=55, wl_ct=1.1,
                 ftf=[6.0, 10.2, 15.8, 20.6, 25.0]),
       belly=dict(fwd=2.2, aft=4.4, wid=0.04, drop=0.22, top=0.3),
       engines=[dict(y=11.9, fwd=3.4, drop=1.85, len=5.4, r=1.4, lip=0.82, shape='short', blades=38),
                dict(y=21.0, fwd=3.0, drop=1.6, len=5.4, r=1.4, lip=0.82, shape='short', blades=38)],
       fin=dict(s_le=57.8, h=10.4, cr=11.4, ct=3.8, sw=45, dorsal=3.0),
       hs=dict(s_le=63.2, z=0.2, cr=7.4, ct=2.0, semi=11.0, sw=37, dih=7),
       gear=dict(G=5.45, s_nose=6.4, s_main=32.0, track=11.0, rn=0.6, rm=0.62, axles=2, body=[1.9]),
       antennas=[14.0, 34.0, -20.0],
       paint=dict(pitch=0.508, w0=7.6, w1=67.0, wz=0.14, ww=0.25, wh=0.38,
                  doors=[(6.7, 1.07, 1.93), (15.2, 1.07, 1.93), (28.6, 1.07, 1.93), (47.2, 1.07, 1.93),
                         (62.0, 1.07, 1.93)],
                  cargo=[(13.0, 2.6, 1.7), (50.0, 2.6, 1.7)],
                  geardoors=[(5.6, 7.6, 150, 180), (30.4, 36.6, 120, 180)],
                  upper=dict(w0=8.6, w1=22.4, phi=66, pitch=0.508),
                  cockpit=dict(panes=[]), hump_cockpit=3.9, radome=2.2))


# --------------------------------------------------------------------------------------------- light aircraft
def ga_windows(s_ws, s_end, top=0.86, bot=0.12, doors=2, k=1.0):
    """Windshield and side windows of a four-seat cabin, in (s, z/half-height)."""
    a = s_ws
    panes = [[(a - 0.02, 'c'), (a + 0.02, bot + 0.18), (a + 0.62 * k, top - 0.04), (a + 0.66 * k, 'c')]]
    wins = []
    x = a + 0.72 * k
    seg = (s_end - x) / doors
    for d in range(doors):
        x0, x1 = x + 0.06, x + seg - 0.06
        if d == doors - 1:
            wins.append([(x0, bot), (x0, top - 0.06), (x1, top - 0.25), (x1 - 0.12, bot + 0.05)])
        else:
            wins.append([(x0, bot), (x0 + 0.04, top - 0.04), (x1, top - 0.04), (x1, bot)])
        x += seg
    return panes, wins


_p, _w = ga_windows(1.62, 3.85, top=0.9, bot=0.05)
design('C172',
       L=8.28,
       fus=dict(W=1.12, H=1.42, sq=2.7,
                nose=dict(Lt=2.45, Lb=1.0, Lw=1.05, tip=-0.05, pt=1.35, pb=2.0, pw=2.6),
                tail=dict(Lct=4.4, Lcb=4.6, Lcw=4.9, tz=0.30, tr=0.06, kt=1.15, kb=1.25, kw=1.3)),
       wing=dict(s_le=2.15, z=1.02, cr=1.63, yk=2.55, ck=1.63, semi=5.5, ct=1.12, sw_in=0, sw=1.2, dih=1.7,
                 tc=(0.13, 0.13, 0.12), twist=(1.5, 1.5, -1.5), tip='none', ftf=[]),
       strut=dict(s=2.55, y=2.95, c=0.17),
       engines=[dict(type='prop', mount='nose', s=0.0, dz=0.05, prop=0.95, blades=2, spinner=0.16, rpm=3.2,
                     blade_c=0.085, spinner_len=0.3)],
       fin=dict(s_le=6.55, h=1.25, cr=1.15, ct=0.62, sw=35, dorsal=1.3),
       hs=dict(s_le=7.15, z=0.28, cr=0.95, ct=0.72, semi=1.72, sw=4, dih=0),
       gear=dict(fixed=True, pants=True, G=1.1, s_nose=0.75, s_main=2.95, track=2.5, rn=0.19, rm=0.24),
       antennas=[3.9],
       paint=dict(doors=[], windows=_w, belly=(0.9, 0.9, 0.91),
                  cockpit=dict(panes=_p), radome=0.62))

_p, _w = ga_windows(2.0, 3.6, top=0.82, bot=0.1, doors=2)
design('SR22',
       L=7.92,
       fus=dict(W=1.27, H=1.42, sq=2.4,
                nose=dict(Lt=2.7, Lb=1.2, Lw=1.25, tip=-0.08, pt=1.4, pb=2.0, pw=2.3),
                tail=dict(Lct=3.4, Lcb=4.0, Lcw=4.2, tz=0.35, tr=0.07, kt=1.3, kb=1.2, kw=1.3)),
       wing=dict(s_le=2.55, z=-0.62, cr=1.55, yk=0.8, ck=1.55, semi=5.85, ct=0.72, sw_in=0, sw=2.5, dih=4.5,
                 tc=(0.14, 0.13, 0.11), twist=(1.5, 1.0, -1.5), tip='none', ftf=[]),
       engines=[dict(type='prop', mount='nose', s=0.0, dz=0.0, prop=0.98, blades=3, spinner=0.17, rpm=3.2,
                     blade_c=0.08, spinner_len=0.42)],
       fin=dict(s_le=6.35, h=1.2, cr=1.1, ct=0.55, sw=38, dorsal=0.9),
       hs=dict(s_le=6.85, z=0.2, cr=0.85, ct=0.55, semi=1.65, sw=6, dih=0),
       gear=dict(fixed=True, pants=True, G=1.15, s_nose=0.85, s_main=3.35, track=3.2, rn=0.19, rm=0.24),
       antennas=[4.5],
       paint=dict(doors=[], windows=_w, belly=(0.9, 0.9, 0.91), cockpit=dict(panes=_p), radome=0.7))

_p, _w = ga_windows(1.95, 3.7, top=0.78, bot=0.1, doors=2)
design('P28A',
       L=7.25,
       fus=dict(W=1.2, H=1.35, sq=2.8,
                nose=dict(Lt=2.5, Lb=1.0, Lw=1.1, tip=-0.05, pt=1.4, pb=2.0, pw=2.4),
                tail=dict(Lct=3.3, Lcb=3.6, Lcw=3.9, tz=0.30, tr=0.06, kt=1.2, kb=1.2, kw=1.3)),
       wing=dict(s_le=2.15, z=-0.62, cr=1.6, yk=2.4, ck=1.6, semi=5.35, ct=1.15, sw_in=0, sw=2.5, dih=7,
                 tc=(0.15, 0.15, 0.12), twist=(1.5, 1.5, -1.0), tip='none', ftf=[]),
       engines=[dict(type='prop', mount='nose', s=0.0, dz=0.03, prop=0.95, blades=2, spinner=0.15, rpm=3.2,
                     blade_c=0.085, spinner_len=0.3)],
       fin=dict(s_le=5.95, h=1.15, cr=1.0, ct=0.6, sw=38, dorsal=0.6),
       hs=dict(s_le=6.25, z=0.1, cr=0.75, ct=0.75, semi=1.8, sw=0, dih=0),
       gear=dict(fixed=True, pants=True, G=1.05, s_nose=0.75, s_main=2.85, track=3.05, rn=0.18, rm=0.23),
       antennas=[4.3],
       paint=dict(doors=[], windows=_w, belly=(0.9, 0.9, 0.91), cockpit=dict(panes=_p), radome=0.65))

_p, _w = ga_windows(2.05, 4.4, top=0.92, bot=0.05, doors=3, k=1.1)
design('C208',
       L=11.46,
       fus=dict(W=1.62, H=1.75, sq=3.0,
                nose=dict(Lt=2.9, Lb=1.3, Lw=1.35, tip=-0.1, pt=1.35, pb=2.0, pw=2.5),
                tail=dict(Lct=5.2, Lcb=5.6, Lcw=6.0, tz=0.30, tr=0.08, kt=1.15, kb=1.2, kw=1.3)),
       wing=dict(s_le=2.75, z=1.02, cr=1.98, yk=3.0, ck=1.98, semi=7.95, ct=1.2, sw_in=0, sw=1.5, dih=3,
                 tc=(0.15, 0.15, 0.12), twist=(1.5, 1.5, -1.5), tip='none', ftf=[]),
       strut=dict(s=3.3, y=3.9, c=0.22),
       engines=[dict(type='prop', mount='nose', s=0.0, dz=0.12, prop=1.3, blades=3, spinner=0.2, rpm=3.0,
                     blade_c=0.08, spinner_len=0.45)],
       fin=dict(s_le=8.7, h=1.95, cr=1.8, ct=0.9, sw=36, dorsal=1.8),
       hs=dict(s_le=9.95, z=0.25, cr=1.2, ct=0.85, semi=3.1, sw=6, dih=0),
       gear=dict(fixed=True, G=1.4, s_nose=1.0, s_main=4.3, track=3.56, rn=0.26, rm=0.32),
       antennas=[5.2, -6.0],
       paint=dict(doors=[], windows=_w + [[(5.0, 0.1), (5.0, 0.7), (5.6, 0.7), (5.6, 0.1)],
                                          [(5.9, 0.1), (5.9, 0.7), (6.5, 0.7), (6.5, 0.1)]],
                  belly=(0.9, 0.9, 0.91), cockpit=dict(panes=_p), radome=0.9))


def oval_row(s0, s1, n, z=0.25, w=0.30, h=0.36):
    out = []
    for i in range(n):
        s = s0 + (s1 - s0) * i / max(1, n - 1)
        out.append([(s - w / 2, z - h / 2 / 0.8), (s - w / 2, z + h / 2 / 0.8), (s + w / 2, z + h / 2 / 0.8),
                    (s + w / 2, z - h / 2 / 0.8)])
    return out


design('PC12',
       L=14.4,
       fus=dict(W=1.6, H=1.75, sq=2.3,
                nose=dict(Lt=3.6, Lb=1.8, Lw=2.0, tip=-0.05, pt=1.45, pb=2.0, pw=2.1),
                tail=dict(Lct=4.6, Lcb=5.6, Lcw=5.4, tz=0.45, tr=0.08, kt=1.5, kb=1.3, kw=1.5)),
       wing=dict(s_le=5.0, z=-0.6, cr=2.3, yk=1.5, ck=2.2, semi=8.0, ct=1.1, sw_in=0, sw=3, dih=5,
                 tc=(0.15, 0.14, 0.12), tip='blended', wl_h=0.55, wl_r=0.2, wl_sw=40, wl_ct=0.35, ftf=[]),
       engines=[dict(type='prop', mount='nose', s=0.0, dz=0.0, prop=1.33, blades=5, spinner=0.22, rpm=2.8,
                     blade_c=0.075, spinner_len=0.5, spinner_mat='spinner_dark')],
       fin=dict(s_le=10.9, h=2.4, cr=2.3, ct=1.25, sw=40, dorsal=1.8),
       hs=dict(t_tail=True, fwd=0.3, cr=1.3, ct=0.8, semi=2.6, sw=18, dih=0),
       gear=dict(G=1.55, s_nose=1.7, s_main=6.4, track=4.5, rn=0.22, rm=0.32),
       antennas=[6.0, -7.0],
       paint=dict(doors=[], windows=oval_row(4.6, 8.6, 6, z=0.25, w=0.32, h=0.38),
                  belly=(0.9, 0.9, 0.91), cockpit=cockpit_airbus(2.7, 0.55), radome=1.1))

design('B350',
       L=14.22,
       fus=dict(W=1.37, H=1.57, sq=2.2,
                nose=dict(Lt=3.2, Lb=1.8, Lw=2.2, tip=-0.25, pt=1.7, pb=1.9, pw=1.8),
                tail=dict(Lct=4.8, Lcb=5.6, Lcw=5.6, tz=0.45, tr=0.08, kt=1.5, kb=1.3, kw=1.5)),
       wing=dict(s_le=4.9, z=-0.6, cr=2.3, yk=2.6, ck=2.0, semi=8.6, ct=0.9, sw_in=4, sw=3, dih=6,
                 tc=(0.16, 0.14, 0.12), tip='blended', wl_h=0.5, wl_r=0.2, wl_sw=40, wl_ct=0.35, ftf=[]),
       engines=[dict(type='prop', y=2.62, fwd=1.75, drop=0.02, len=4.0, r=0.42, prop=1.34, blades=4,
                     spinner=0.2, rpm=3.0, blade_c=0.075, spinner_len=0.45)],
       fin=dict(s_le=10.9, h=2.7, cr=2.4, ct=1.1, sw=38, dorsal=1.6),
       hs=dict(t_tail=True, fwd=0.2, cr=1.35, ct=0.8, semi=2.8, sw=25, dih=0),
       gear=dict(G=1.45, s_nose=1.5, s_main=6.4, track=5.24, rn=0.22, rm=0.32),
       antennas=[6.0, -7.5],
       paint=dict(doors=[], windows=oval_row(4.4, 9.3, 7, z=0.22, w=0.28, h=0.34),
                  belly=(0.9, 0.9, 0.91), cockpit=cockpit_airbus(2.45, 0.55), radome=1.0))

design('AT76',
       L=27.17,
       fus=dict(W=2.87, H=2.87,
                nose=dict(Lt=3.9, Lb=2.4, Lw=3.2, tip=-0.36, pt=1.9, pb=1.8, pw=1.9),
                tail=dict(Lct=5.2, Lcb=7.6, Lcw=7.0, tz=0.52, tr=0.12, kt=1.6, kb=1.25, kw=1.5)),
       wing=dict(s_le=10.9, z=1.04, cr=2.6, yk=4.1, ck=2.5, semi=13.4, ct=1.3, sw_in=0, sw=3, dih=1.5,
                 tc=(0.17, 0.16, 0.13), twist=(2, 2, -1), tip='none', ftf=[]),
       belly=dict(fwd=-1.0, aft=1.4, wid=0.20, drop=0.05, top=-0.1),
       engines=[dict(type='prop', y=4.1, fwd=2.2, drop=0.7, len=5.6, r=0.56, prop=1.96, blades=6, spinner=0.3,
                     rpm=2.4, blade_c=0.06, spinner_len=0.75)],
       fin=dict(s_le=20.6, h=4.3, cr=4.2, ct=2.2, sw=38, dorsal=3.5),
       hs=dict(t_tail=True, fwd=0.4, cr=1.8, ct=1.05, semi=3.7, sw=10, dih=0),
       gear=dict(G=1.95, s_nose=3.0, s_main=13.1, track=4.1, rn=0.3, rm=0.42),
       antennas=[6.0, 15.0, -9.0],
       paint=dict(pitch=0.762, w0=4.6, w1=21.0, wz=0.12, ww=0.25, wh=0.36,
                  doors=[(3.2, 0.72, 1.5), (22.6, 0.72, 1.75)], cargo=[(3.2 + 0.01, 0.0, 0.0)],
                  geardoors=[(2.4, 3.6, 150, 180)],
                  cockpit=cockpit_airbus(1.75, 0.8), radome=1.3))

design('DH8D',
       L=32.83,
       fus=dict(W=2.69, H=2.69,
                nose=dict(Lt=4.4, Lb=2.6, Lw=3.5, tip=-0.30, pt=1.9, pb=1.8, pw=1.9),
                tail=dict(Lct=5.6, Lcb=8.2, Lcw=7.6, tz=0.52, tr=0.12, kt=1.6, kb=1.25, kw=1.5)),
       wing=dict(s_le=12.3, z=1.04, cr=2.95, yk=4.0, ck=2.8, semi=14.2, ct=1.3, sw_in=0, sw=2.5, dih=2.5,
                 tc=(0.18, 0.16, 0.13), twist=(2, 2, -1), tip='none', ftf=[]),
       engines=[dict(type='prop', y=4.0, fwd=2.6, drop=0.75, len=7.4, r=0.62, prop=2.06, blades=6, spinner=0.32,
                     rpm=2.4, blade_c=0.06, spinner_len=0.8)],
       fin=dict(s_le=25.2, h=5.5, cr=4.6, ct=2.7, sw=32, dorsal=3.8),
       hs=dict(t_tail=True, fwd=0.4, cr=2.1, ct=1.25, semi=4.0, sw=8, dih=0),
       gear=dict(G=2.35, s_nose=2.9, s_main=15.1, track=8.0, rn=0.33, rm=0.47),
       antennas=[6.0, 16.0, -10.0],
       paint=dict(pitch=0.81, w0=4.4, w1=27.0, wz=0.12, ww=0.25, wh=0.38,
                  doors=[(3.3, 0.86, 1.65), (28.6, 0.76, 1.6)],
                  geardoors=[(2.3, 3.6, 150, 180)],
                  cockpit=cockpit_airbus(1.9, 0.82), radome=1.4))

# --------------------------------------------------------------------------------------------- business jets
design('CL35',
       L=20.9,
       fus=dict(W=2.39, H=2.39,
                nose=dict(Lt=3.9, Lb=2.0, Lw=3.0, tip=-0.25, pt=1.8, pb=1.8, pw=1.8),
                tail=dict(Lct=4.8, Lcb=6.0, Lcw=6.4, tz=0.28, tr=0.10, kt=1.6, kb=1.4, kw=1.5)),
       wing=dict(s_le=8.4, z=-0.62, cr=4.2, yk=2.6, ck=3.0, semi=9.2, ct=1.0, sw_in=33, sw=27, dih=3,
                 tc=(0.14, 0.12, 0.10), tip='blended', wl_h=1.1, wl_r=0.4, wl_sw=50, wl_ct=0.4, ftf=[]),
       belly=dict(fwd=0.6, aft=1.4, wid=0.06, drop=0.08, top=0.1),
       engines=[dict(mount='rear', s=14.3, y=2.05, z=0.45, len=3.0, r=0.62, lip=0.84, shape='long', blades=22)],
       fin=dict(s_le=16.4, h=3.4, cr=3.4, ct=2.1, sw=45, dorsal=1.5),
       hs=dict(t_tail=True, fwd=0.5, cr=1.9, ct=1.0, semi=3.6, sw=33, dih=-2),
       gear=dict(G=1.75, s_nose=2.6, s_main=11.5, track=3.3, rn=0.25, rm=0.4),
       antennas=[5.0, 10.0, -7.0],
       paint=dict(doors=[(3.0, 0.86, 1.6)], windows=oval_row(4.4, 11.0, 8, z=0.22, w=0.32, h=0.40),
                  geardoors=[(2.2, 3.2, 150, 180)],
                  cockpit=cockpit_airbus(1.85, 0.75), radome=1.2))

design('GLF6',
       L=30.4,
       fus=dict(W=2.84, H=2.84,
                nose=dict(Lt=5.0, Lb=2.6, Lw=3.9, tip=-0.25, pt=1.8, pb=1.8, pw=1.8),
                tail=dict(Lct=6.4, Lcb=8.0, Lcw=8.6, tz=0.28, tr=0.12, kt=1.6, kb=1.4, kw=1.5)),
       wing=dict(s_le=12.6, z=-0.62, cr=6.4, yk=3.4, ck=4.3, semi=14.2, ct=1.2, sw_in=38, sw=36, dih=3,
                 tc=(0.14, 0.12, 0.10), tip='blended', wl_h=1.5, wl_r=0.5, wl_sw=55, wl_ct=0.45, flex=0.2, ftf=[]),
       belly=dict(fwd=0.8, aft=2.0, wid=0.06, drop=0.1, top=0.1),
       engines=[dict(mount='rear', s=21.6, y=2.55, z=0.6, len=4.2, r=0.8, lip=0.84, shape='long', blades=24)],
       fin=dict(s_le=24.0, h=4.7, cr=4.4, ct=2.6, sw=45, dorsal=2.2),
       hs=dict(t_tail=True, fwd=0.6, cr=2.5, ct=1.2, semi=5.0, sw=36, dih=-2),
       gear=dict(G=2.1, s_nose=3.4, s_main=17.2, track=4.2, rn=0.3, rm=0.48),
       antennas=[6.0, 14.0, -9.0],
       paint=dict(doors=[(3.6, 0.9, 1.7)], windows=oval_row(5.4, 17.6, 14, z=0.15, w=0.48, h=0.42),
                  geardoors=[(2.9, 4.1, 150, 180)],
                  cockpit=cockpit_787(2.1, 0.75), radome=1.5))

design('E55P',
       L=15.64,
       fus=dict(W=1.9, H=1.9,
                nose=dict(Lt=3.2, Lb=1.6, Lw=2.4, tip=-0.22, pt=1.8, pb=1.8, pw=1.8),
                tail=dict(Lct=3.8, Lcb=5.0, Lcw=5.2, tz=0.30, tr=0.08, kt=1.6, kb=1.4, kw=1.5)),
       wing=dict(s_le=6.4, z=-0.62, cr=3.0, yk=2.0, ck=2.2, semi=7.75, ct=0.9, sw_in=30, sw=26, dih=4,
                 tc=(0.14, 0.12, 0.10), tip='blended', wl_h=0.7, wl_r=0.3, wl_sw=45, wl_ct=0.35, ftf=[]),
       belly=dict(fwd=0.5, aft=1.0, wid=0.06, drop=0.07, top=0.1),
       engines=[dict(mount='rear', s=10.6, y=1.62, z=0.42, len=2.4, r=0.48, lip=0.84, shape='long', blades=22)],
       fin=dict(s_le=12.2, h=2.9, cr=2.8, ct=1.6, sw=42, dorsal=1.0),
       hs=dict(t_tail=True, fwd=0.4, cr=1.4, ct=0.8, semi=2.9, sw=30, dih=-2),
       gear=dict(G=1.45, s_nose=2.2, s_main=8.6, track=3.0, rn=0.21, rm=0.33),
       antennas=[4.0, -6.0],
       paint=dict(doors=[(2.6, 0.7, 1.3)], windows=oval_row(3.9, 8.4, 6, z=0.22, w=0.3, h=0.36),
                  geardoors=[(1.9, 2.7, 150, 180)],
                  cockpit=cockpit_airbus(1.55, 0.62), radome=1.0))

# --------------------------------------------------------------------------------------------- helicopters
def heli_canopy(s0, s1, front=118, back=96, top=8, n=12):
    rows = []
    for k in range(n + 1):
        t = k / n
        s = s0 + (s1 - s0) * t
        rows.append((s, top + 6 * t, front + (back - front) * t ** 0.8))
    return rows


def heli_window(s0, s1, a0=48, a1=96, n=4):
    return [(s0 + (s1 - s0) * k / n, a0, a1) for k in range(n + 1)]


def heli(code, L, W, H, nose, tail, **h):
    D[code] = dict(kind='heli', L=L, fus=dict(W=W, H=H, sq=h.pop('sq', 2.2), nose=nose, tail=tail), heli=h)


heli('EC35', 10.2, 1.55, 1.75,
     nose=dict(Lt=1.7, Lb=1.05, Lw=1.35, tip=-0.28, pt=1.6, pb=1.8, pw=1.8),
     tail=dict(Lct=6.6, Lcb=6.9, Lcw=6.9, tz=0.30, tr=0.17, kt=0.8, kb=0.7, kw=0.8, boom=0.62),
     canopy=heli_canopy(0.3, 1.55), side_windows=[heli_window(1.7, 2.75), heli_window(2.85, 3.6, 50, 92)],
     cowl=dict(s0=1.8, s1=4.9, w=0.78, h=0.48), mast_s=2.9, mast=0.32, R=5.1, n=4, chord=0.3, dir=-1,
     fin=dict(back=0.25, h=1.15, cr=0.9, ct=0.65, sw=30, down=0.3),
     fenestron=dict(back=0.75, up=0.12, r=0.36, n=10),
     hs=dict(s=8.4, semi=1.35, c=0.45, z=0.0, plates=True),
     gear=dict(type='skid', G=1.22, track=2.1, s0=0.9, s1=4.7, cross=[1.7, 3.9]))

heli('AS50', 10.9, 1.7, 1.85,
     nose=dict(Lt=1.9, Lb=1.1, Lw=1.45, tip=-0.25, pt=1.6, pb=1.8, pw=1.8),
     tail=dict(Lct=7.0, Lcb=7.2, Lcw=7.2, tz=0.32, tr=0.16, kt=0.8, kb=0.7, kw=0.8, boom=0.64),
     canopy=heli_canopy(0.3, 1.7), side_windows=[heli_window(1.85, 2.95), heli_window(3.05, 3.9, 50, 92)],
     cowl=dict(s0=2.0, s1=5.2, w=0.8, h=0.5), mast_s=3.0, mast=0.35, R=5.35, n=3, chord=0.35, dir=-1,
     fin=dict(back=0.15, h=1.35, cr=0.95, ct=0.5, sw=35, down=0.55),
     tail_rotor=dict(back=0.55, up=0.55, R=0.93, n=2, side=1),
     hs=dict(s=8.7, semi=1.25, c=0.42, z=0.0, plates=True),
     gear=dict(type='skid', G=1.3, track=2.25, s0=1.0, s1=5.0, cross=[1.9, 4.1]))

heli('B407', 10.1, 1.6, 1.8,
     nose=dict(Lt=1.8, Lb=1.0, Lw=1.35, tip=-0.30, pt=1.6, pb=1.8, pw=1.8),
     tail=dict(Lct=6.6, Lcb=6.8, Lcw=6.8, tz=0.25, tr=0.14, kt=0.8, kb=0.7, kw=0.8, boom=0.64),
     canopy=heli_canopy(0.3, 1.6), side_windows=[heli_window(1.75, 2.7), heli_window(2.8, 3.6, 50, 92)],
     cowl=dict(s0=2.0, s1=4.8, w=0.72, h=0.5), mast_s=2.9, mast=0.38, R=5.33, n=4, chord=0.28, dir=1,
     fin=dict(back=0.1, h=1.2, cr=0.85, ct=0.5, sw=38, down=0.45),
     tail_rotor=dict(back=0.4, up=0.5, R=0.82, n=2, side=1),
     hs=dict(s=7.0, semi=1.2, c=0.38, z=0.0, plates=True),
     gear=dict(type='skid', G=1.2, track=2.3, s0=0.9, s1=4.5, cross=[1.8, 3.8]))

heli('R44', 8.9, 1.28, 1.5,
     nose=dict(Lt=1.4, Lb=0.9, Lw=1.1, tip=-0.30, pt=1.6, pb=1.8, pw=1.8),
     tail=dict(Lct=6.2, Lcb=6.3, Lcw=6.3, tz=0.30, tr=0.08, kt=0.8, kb=0.7, kw=0.8, boom=0.72),
     canopy=heli_canopy(0.25, 1.3), side_windows=[heli_window(1.4, 2.4, 45, 95)],
     cowl=dict(s0=1.9, s1=3.4, w=0.6, h=0.35), mast_s=2.4, mast=0.55, R=5.03, n=2, chord=0.25, dir=1,
     fin=dict(back=0.05, h=0.9, cr=0.6, ct=0.4, sw=35, down=0.7),
     tail_rotor=dict(back=0.25, up=0.25, R=0.74, n=2, side=1),
     hs=dict(s=8.3, semi=0.6, c=0.3, z=0.0, plates=False),
     gear=dict(type='skid', G=1.1, track=2.18, s0=0.6, s1=3.5, cross=[1.3, 3.0]))

heli('A139', 13.8, 2.2, 2.15,
     nose=dict(Lt=2.4, Lb=1.4, Lw=2.0, tip=-0.30, pt=1.7, pb=1.8, pw=1.8),
     tail=dict(Lct=8.2, Lcb=8.4, Lcw=8.4, tz=0.35, tr=0.2, kt=0.8, kb=0.7, kw=0.8, boom=0.55),
     canopy=heli_canopy(0.35, 2.1, front=112, back=92),
     side_windows=[heli_window(2.3, 3.4), heli_window(3.6, 4.5), heli_window(4.7, 5.6)],
     cowl=dict(s0=2.3, s1=6.6, w=0.72, h=0.6), mast_s=4.0, mast=0.4, R=6.9, n=5, chord=0.45, dir=-1,
     fin=dict(back=0.2, h=1.9, cr=1.4, ct=0.8, sw=38, down=0.4),
     tail_rotor=dict(back=0.7, up=1.4, R=1.35, n=4, side=1),
     hs=dict(s=11.6, semi=1.6, c=0.55, z=0.5, plates=False),
     gear=dict(type='wheel', G=1.45, s_nose=1.6, s_main=6.6, track=3.0, rn=0.22, rm=0.3))


def variant(code, base, **over):
    sp = copy.deepcopy(D[base])
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(sp.get(k), dict):
            sp[k].update(v)
        else:
            sp[k] = v
    D[code] = sp


def stretch(sp, fwd, aft):
    """Insert (or remove) fuselage plugs: fwd meters ahead of the wing, aft meters behind it."""
    ws = sp['wing']['s_le']
    we = ws + sp['wing']['cr']

    def mv(s):
        return s + (fwd if s >= ws - 0.5 else 0) + (aft if s > we else 0)
    sp['L'] += fwd + aft
    sp['wing']['s_le'] = mv(sp['wing']['s_le'])
    sp['fin']['s_le'] = mv(sp['fin']['s_le'])
    if 's_le' in sp['hs']:
        sp['hs']['s_le'] = mv(sp['hs']['s_le'])
    sp['gear']['s_main'] = mv(sp['gear']['s_main'])
    p = sp['paint']
    for k in ('doors', 'exits', 'cargo'):
        p[k] = [(mv(s) if s > 8 else s, w, h) for s, w, h in p.get(k, [])]
    p['geardoors'] = [(mv(a) if a > 8 else a, mv(b) if a > 8 else b, c, d) for a, b, c, d in p.get('geardoors', [])]
    if 'w1' in p:
        p['w1'] = mv(p['w1'])
    p['windows'] = [[(mv(s) if s > 8 else s, z) for s, z in poly] for poly in p.get('windows', [])]
    sp['antennas'] = [mv(a) if a > 0 else -mv(-a) for a in sp.get('antennas', [])]
    for e in sp['engines']:
        if 's' in e:
            e['s'] = mv(e['s'])
    return sp


def make(code, base, fwd=0.0, aft=0.0, **over):
    sp = copy.deepcopy(D[base])
    if sp.get('kind') == 'heli':
        sp['L'] += fwd + aft
        D[code] = sp
        return
    stretch(sp, fwd, aft)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(sp.get(k), dict):
            for kk, vv in v.items():
                if isinstance(vv, dict) and isinstance(sp[k].get(kk), dict):
                    sp[k][kk].update(vv)
                else:
                    sp[k][kk] = vv
        else:
            sp[k] = v
    D[code] = sp


# Variants: (code, base, forward plug m, aft plug m, overrides)
make('B737', 'B738', -3.05, -2.79, paint=dict(exits=[(14.0, 0.51, 0.97)]))
make('B739', 'B738', 1.57, 1.07)
make('B736', 'B738', -4.3, -3.95, paint=dict(exits=[(12.75, 0.51, 0.97)]))
make('B38M', 'B738', 0.0, 0.05,
     wing=dict(tip='split', wl_h=2.0, wl_r=0.5, wl_sw=52, wl_ct=0.5, wl_low=1.1),
     engines=[dict(y=4.9, fwd=2.85, drop=0.98, len=4.7, r=1.03, lip=0.86, flat=0.1, shape='long', chev=16,
                   blades=18)],
     gear=dict(G=3.2, s_nose=4.9, s_main=20.4, track=5.72, rn=0.36, rm=0.57),
     fus=dict(W=3.76, H=4.01, nose=D['B738']['fus']['nose'],
              tail=dict(Lct=7.6, Lcb=10.8, Lcw=9.8, tz=0.40, tr=0.22, kt=1.8, kb=1.3, kw=1.6)))
make('B37M', 'B38M', -3.05, -2.79, paint=dict(exits=[(14.0, 0.51, 0.97)]))
make('B39M', 'B38M', 1.57, 1.07)
make('B3XM', 'B38M', 2.3, 2.0)
make('A20N', 'A320', 0.0, 0.0,
     wing=dict(tip='sharklet', wl_h=2.3, wl_r=0.9, wl_sw=48, wl_ct=0.55),
     engines=[dict(y=5.75, fwd=2.9, drop=1.55, len=5.0, r=1.2, lip=0.86, shape='long', blades=18)])
make('A321', 'A320', 4.27, 2.67, paint=dict(exits=[], doors=[(4.9, 0.81, 1.85), (14.7, 0.76, 1.52), (24.3, 0.76, 1.52), (40.4, 0.81, 1.85)]))
make('A21N', 'A20N', 4.27, 2.67, paint=dict(exits=[], doors=[(4.9, 0.81, 1.85), (14.7, 0.76, 1.52), (24.3, 0.76, 1.52), (40.4, 0.81, 1.85)]))
make('A319', 'A320', -1.6, -2.13, paint=dict(exits=[(15.75, 0.51, 1.02)]))
make('A19N', 'A20N', -1.6, -2.13, paint=dict(exits=[(15.75, 0.51, 1.02)]))
make('A318', 'A320', -3.2, -3.0, paint=dict(exits=[(14.2, 0.51, 1.02)]))
make('BCS1', 'BCS3', -2.0, -1.7, paint=dict(exits=[(14.6, 0.51, 1.0)]))
make('E170', 'E75L', -0.9, -0.88, wing=dict(tip='blended', semi=12.4))
make('E190', 'E75L', 2.4, 2.1, wing=dict(semi=13.4))
make('E195', 'E75L', 3.6, 3.4, wing=dict(semi=13.4))
make('E75S', 'E75L', 0.0, 0.0, wing=dict(tip='none', semi=12.95))
make('CRJ7', 'CRJ9', -2.0, -1.7, wing=dict(semi=11.0))
make('CRJ2', 'CRJ9', -5.0, -4.4, wing=dict(semi=10.0, tip='none'))
make('CRJX', 'CRJ9', 1.6, 1.3, wing=dict(semi=12.4))
make('B753', 'B752', 3.6, 3.5)
make('B762', 'B763', -3.3, -3.1)
make('B764', 'B763', 3.4, 3.0, wing=dict(tip='raked', rake_len=2.2, rake_ct=0.6))
make('B788', 'B789', -3.2, -2.9)
make('B78X', 'B789', 3.0, 2.5)
make('B772', 'B77W', -5.3, -4.9, wing=dict(tip='none', semi=30.0))
make('B77L', 'B77W', -5.3, -4.9)
make('B773', 'B77W', 0.0, 0.0, wing=dict(tip='none', semi=30.0))
make('A35K', 'A359', 3.8, 3.2, gear=dict(axles=3))
make('A332', 'A333', -2.5, -2.34)
make('A339', 'A333', 0.0, 0.0,
     wing=dict(tip='sharklet', wl_h=3.2, wl_r=1.2, wl_sw=48, wl_ct=0.7, semi=29.6),
     engines=[dict(y=9.4, fwd=3.9, drop=1.85, len=6.3, r=1.72, lip=0.86, shape='long', blades=20)])
make('A338', 'A339', -2.5, -2.34)
make('C182', 'C172', 0.3, 0.2)
make('C152', 'C172', -0.4, -0.5, wing=dict(semi=5.05))
make('SR20', 'SR22', 0.0, 0.0)
make('S22T', 'SR22', 0.0, 0.0)
make('PA28', 'P28A', 0.0, 0.0)
make('P28B', 'P28A', 0.0, 0.0)
make('BE20', 'B350', -0.4, -0.5, wing=dict(semi=8.2))
make('AT72', 'AT76', 0.0, 0.0)
make('AT75', 'AT76', 0.0, 0.0)
make('AT45', 'AT76', -2.2, -2.2, wing=dict(semi=12.2))
make('CL30', 'CL35', 0.0, 0.0)
make('GLF5', 'GLF6', -0.5, -0.5, wing=dict(semi=13.9))
make('GA6C', 'GLF6', 0.0, 0.0)
make('EC45', 'EC35', 0.4, 0.3)
make('EC30', 'AS50', 0.0, 0.0)
make('AS55', 'AS50', 0.0, 0.0)
make('B06', 'B407', -0.6, -0.3)
make('R66', 'R44', 0.0, 0.0)
make('A169', 'A139', -0.8, -0.6)
make('A109', 'A139', -1.0, -0.8)
make('B748', 'B744', 3.4, 2.2,
     wing=dict(tip='raked', rake_len=3.4, rake_ct=0.9, semi=31.0),
     engines=[dict(y=11.9, fwd=3.6, drop=1.75, len=6.0, r=1.62, lip=0.86, shape='long', chev=18, blades=18),
              dict(y=21.0, fwd=3.2, drop=1.5, len=6.0, r=1.62, lip=0.86, shape='long', chev=18, blades=18)],
     fus=dict(W=6.5, H=6.9, nose=D['B744']['fus']['nose'], tail=D['B744']['fus']['tail'],
              hump=dict(s0=0.4, s1=31.0, top=4.7, w=0.80)))


def codes():
    return list(D.keys())


def spec(code):
    return copy.deepcopy(D[code])
