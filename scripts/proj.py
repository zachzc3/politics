"""Inverse map projections (projected x/y -> lon/lat degrees) read from an ESRI .prj, numpy only.

Covers what the Redistricting Data Hub 2024 precinct files use: geographic, Web Mercator
(Mercator_Auxiliary_Sphere), Transverse Mercator (incl. UTM), Lambert Conformal Conic and Hotine
Oblique Mercator (Michigan GeoRef). NAD83 and WGS84 are treated as the same (< 2 m apart).
"""
import re
import numpy as np


def _params(wkt):
    p = {k.lower(): float(v) for k, v in re.findall(r'PARAMETER\["([^"]+)",\s*([-\d.eE+]+)\]', wkt)}
    sph = re.search(r'SPHEROID\["[^"]*",\s*([\d.]+),\s*([\d.]+)', wkt)
    a, invf = float(sph.group(1)), float(sph.group(2))
    tail = wkt[wkt.rfind("PARAMETER"):]
    u = re.search(r'UNIT\["[^"]*",\s*([\d.eE+-]+)\]', tail)
    unit = float(u.group(1)) if u else 1.0
    proj = re.search(r'PROJECTION\["([^"]+)"\]', wkt)
    return (proj.group(1) if proj else None), p, a, (1 / invf if invf else 0.0), unit


def _phi_from_t(t, e):
    phi = np.pi / 2 - 2 * np.arctan(t)
    for _ in range(8):
        es = e * np.sin(phi)
        phi = np.pi / 2 - 2 * np.arctan(t * ((1 - es) / (1 + es)) ** (e / 2))
    return phi


def inverse(prj_text):
    """Return f(xy Nx2 array) -> Nx2 lon/lat array, or None when the file is already geographic."""
    name, p, a, f, unit = _params(prj_text)
    if name is None:
        return None
    e2 = 2 * f - f * f
    e = np.sqrt(e2)
    rad = np.radians
    fe, fn = p.get("false_easting", 0) * unit, p.get("false_northing", 0) * unit

    if name == "Mercator_Auxiliary_Sphere":
        R = a
        lon0 = rad(p.get("central_meridian", 0))

        def fwd(xy):
            x, y = xy[:, 0] * unit - fe, xy[:, 1] * unit - fn
            return np.column_stack([np.degrees(lon0 + x / R), np.degrees(2 * np.arctan(np.exp(y / R)) - np.pi / 2)])
        return fwd

    if name == "Transverse_Mercator":
        k0 = p.get("scale_factor", 1)
        lon0, lat0 = rad(p["central_meridian"]), rad(p.get("latitude_of_origin", 0))
        ep2 = e2 / (1 - e2)
        c0 = 1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256
        def M(phi):
            return a * (c0 * phi - (3 * e2 / 8 + 3 * e2**2 / 32 + 45 * e2**3 / 1024) * np.sin(2 * phi)
                        + (15 * e2**2 / 256 + 45 * e2**3 / 1024) * np.sin(4 * phi)
                        - (35 * e2**3 / 3072) * np.sin(6 * phi))
        M0 = M(lat0)
        e1 = (1 - np.sqrt(1 - e2)) / (1 + np.sqrt(1 - e2))

        def fwd(xy):
            x, y = xy[:, 0] * unit - fe, xy[:, 1] * unit - fn
            mu = (M0 + y / k0) / (a * c0)
            p1 = (mu + (3 * e1 / 2 - 27 * e1**3 / 32) * np.sin(2 * mu)
                  + (21 * e1**2 / 16 - 55 * e1**4 / 32) * np.sin(4 * mu)
                  + (151 * e1**3 / 96) * np.sin(6 * mu) + (1097 * e1**4 / 512) * np.sin(8 * mu))
            s, c, t = np.sin(p1), np.cos(p1), np.tan(p1)
            C1, T1 = ep2 * c * c, t * t
            N1 = a / np.sqrt(1 - e2 * s * s)
            R1 = a * (1 - e2) / (1 - e2 * s * s) ** 1.5
            D = x / (N1 * k0)
            lat = p1 - (N1 * t / R1) * (D**2 / 2 - (5 + 3 * T1 + 10 * C1 - 4 * C1**2 - 9 * ep2) * D**4 / 24
                                        + (61 + 90 * T1 + 298 * C1 + 45 * T1**2 - 252 * ep2 - 3 * C1**2) * D**6 / 720)
            lon = lon0 + (D - (1 + 2 * T1 + C1) * D**3 / 6
                          + (5 - 2 * C1 + 28 * T1 - 3 * C1**2 + 8 * ep2 + 24 * T1**2) * D**5 / 120) / c
            return np.column_stack([np.degrees(lon), np.degrees(lat)])
        return fwd

    if name == "Lambert_Conformal_Conic":
        lon0, lat0 = rad(p["central_meridian"]), rad(p["latitude_of_origin"])
        sp1 = rad(p.get("standard_parallel_1", p["latitude_of_origin"]))
        sp2 = rad(p.get("standard_parallel_2", np.degrees(sp1)))
        k0 = p.get("scale_factor", 1)
        m = lambda q: np.cos(q) / np.sqrt(1 - e2 * np.sin(q) ** 2)
        t = lambda q: np.tan(np.pi / 4 - q / 2) / ((1 - e * np.sin(q)) / (1 + e * np.sin(q))) ** (e / 2)
        n = np.sin(sp1) if abs(sp1 - sp2) < 1e-10 else (np.log(m(sp1)) - np.log(m(sp2))) / (np.log(t(sp1)) - np.log(t(sp2)))
        F = m(sp1) / (n * t(sp1) ** n)
        aF = a * F * k0
        rho0 = aF * t(lat0) ** n

        def fwd(xy):
            x, y = xy[:, 0] * unit - fe, rho0 - (xy[:, 1] * unit - fn)
            sg = np.sign(n)
            rho = sg * np.sqrt(x * x + y * y)
            th = np.arctan2(sg * x, sg * y)
            return np.column_stack([np.degrees(th / n + lon0), np.degrees(_phi_from_t((rho / aF) ** (1 / n), e))])
        return fwd

    if name.startswith("Hotine_Oblique_Mercator"):  # EPSG 9812 (variant A); rectified angle = azimuth
        kc = p.get("scale_factor", 1)
        alpha = rad(p["azimuth"])
        lonc, latc = rad(p["longitude_of_center"]), rad(p["latitude_of_center"])
        B = np.sqrt(1 + e2 * np.cos(latc) ** 4 / (1 - e2))
        A = a * B * kc * np.sqrt(1 - e2) / (1 - e2 * np.sin(latc) ** 2)
        t0 = np.tan(np.pi / 4 - latc / 2) / ((1 - e * np.sin(latc)) / (1 + e * np.sin(latc))) ** (e / 2)
        D = max(1.0, B * np.sqrt(1 - e2) / (np.cos(latc) * np.sqrt(1 - e2 * np.sin(latc) ** 2)))
        F = D + np.sqrt(D * D - 1) * np.sign(latc)
        H = F * t0**B
        G = (F - 1 / F) / 2
        g0 = np.arcsin(np.sin(alpha) / D)
        lon0 = lonc - np.arcsin(G * np.tan(g0)) / B

        def fwd(xy):
            x, y = xy[:, 0] * unit - fe, xy[:, 1] * unit - fn
            v = x * np.cos(alpha) - y * np.sin(alpha)
            u = y * np.cos(alpha) + x * np.sin(alpha)
            Q = np.exp(-B * v / A)
            S, T, V = (Q - 1 / Q) / 2, (Q + 1 / Q) / 2, np.sin(B * u / A)
            U = (V * np.cos(g0) + S * np.sin(g0)) / T
            tt = (H / np.sqrt((1 + U) / (1 - U))) ** (1 / B)
            lat = _phi_from_t(tt, e)
            lon = lon0 - np.arctan2(S * np.cos(g0) - V * np.sin(g0), np.cos(B * u / A)) / B
            return np.column_stack([np.degrees(lon), np.degrees(lat)])
        return fwd

    raise ValueError("unsupported projection " + name)
