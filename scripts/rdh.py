"""Read a Redistricting Data Hub 2024 general-election precinct file (zip) as lon/lat features."""
import io, json, re, zipfile
import numpy as np
import shapefile, shapely
from shapely.geometry import shape
import proj


def pick(z):
    n = z.namelist()
    shp = [x for x in n if x.lower().endswith(".shp")]
    gj = [x for x in n if x.lower().endswith(".geojson")]
    best = ([x for x in shp if "_all_" in x or "vtd" in x.lower()]
            or [x for x in shp if not re.search("cong|sld", x)] or shp)
    return best[0] if best else gj[0]


def read(zpath):
    """Yield (properties dict, shapely geometry in lon/lat)."""
    z = zipfile.ZipFile(zpath)
    p = pick(z)
    if p.endswith(".geojson"):
        for f in json.loads(z.read(p))["features"]:
            if f["geometry"]:
                yield f["properties"], shape(f["geometry"])
        return
    b = p[:-4]
    names = z.namelist()
    inv = proj.inverse(z.read(b + ".prj").decode("latin-1")) if b + ".prj" in names else None
    for enc in ("utf-8", "latin-1"):
        try:
            r = shapefile.Reader(shp=io.BytesIO(z.read(p)), dbf=io.BytesIO(z.read(b + ".dbf")),
                                 shx=io.BytesIO(z.read(b + ".shx")), encoding=enc)
            fl = [x[0] for x in r.fields[1:]]
            break
        except Exception:
            if enc == "latin-1":
                raise
    for sr in r.iterShapeRecords():
        if sr.shape.shapeType == 0 or not sr.shape.points:
            continue
        g = shape(sr.shape.__geo_interface__)
        if inv is not None:
            g = shapely.transform(g, inv)
        yield dict(zip(fl, sr.record)), g
