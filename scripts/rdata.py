"""Minimal reader for R .Rdata / .rds files (XDR serialization, versions 2 and 3), numpy-free.

Returns plain Python: data frames as {"__class__": [...], column: list, ...}, vectors as lists (NA -> None),
named lists as dicts. Enough for tabular data sets.
"""
import bz2, gzip, lzma, struct

NA_INT = -2147483648


class R:
    def __init__(self, b):
        self.b, self.i, self.refs = b, 0, []

    def take(self, n):
        v = self.b[self.i:self.i + n]; self.i += n; return v

    def int(self):
        return struct.unpack(">i", self.take(4))[0]

    def string(self, n):
        return self.take(n).decode("utf-8", "replace")

    def item(self):
        flags = self.int()
        t, has_attr, has_tag = flags & 0xFF, flags & (1 << 9), flags & (1 << 10)
        if t == 254: return None                      # NILVALUE
        if t in (242, 251, 252, 253): return None     # empty env, missing arg, base env, global env
        if t == 255:                                   # REFSXP
            k = flags >> 8
            return self.refs[(k if k else self.int()) - 1]
        if t == 1:                                     # SYMSXP
            s = self.item(); self.refs.append(s); return s
        if t == 9:                                     # CHARSXP
            n = self.int()
            return None if n == -1 else self.string(n)
        if t in (2, 6, 238 - 0) and t != 238:          # LISTSXP / LANGSXP: pairlist -> dict
            out = {}
            while True:
                attr = self.item() if has_attr else None
                tag = self.item() if has_tag else None
                out[tag if tag is not None else len(out)] = self.item()
                flags = self.int(); t = flags & 0xFF
                has_attr, has_tag = flags & (1 << 9), flags & (1 << 10)
                if t == 254: return out
                if t not in (2, 6): raise ValueError("pairlist continues with %d" % t)
        if t == 238:                                   # ALTREP
            info = self.item(); state = self.item(); attr = self.item()
            cls = list(info.values())[0] if isinstance(info, dict) else info
            if cls == "compact_intseq":
                n, start, step = state
                v = [int(start + k * step) for k in range(int(n))]
            elif cls == "compact_realseq":
                n, start, step = state
                v = [start + k * step for k in range(int(n))]
            elif cls and cls.startswith("wrap_"):
                v = state[0] if isinstance(state, list) else list(state.values())[0]
            elif cls == "deferred_string":
                base = state[0] if isinstance(state, list) else list(state.values())[0]
                v = [None if x is None else (str(int(x)) if float(x).is_integer() else repr(x)) for x in base]
            else:
                raise ValueError("ALTREP class " + str(cls))
            return self._attrs(v, attr if isinstance(attr, dict) else None)
        if t in (10, 13):                              # LGLSXP, INTSXP
            n = self.int()
            v = [None if x == NA_INT else x for x in struct.unpack(">%di" % n, self.take(4 * n))]
        elif t == 14:                                  # REALSXP
            n = self.int()
            v = list(struct.unpack(">%dd" % n, self.take(8 * n)))
            v = [None if x != x else x for x in v]
        elif t == 16:                                  # STRSXP
            v = [self.item() for _ in range(self.int())]
        elif t in (19, 20):                            # VECSXP, EXPRSXP
            v = [self.item() for _ in range(self.int())]
        elif t == 4:                                   # ENVSXP
            env = {}; self.refs.append(env)
            self.int(); self.item(); self.item(); self.item(); self.item()
            return env
        else:
            raise ValueError("unsupported SEXP type %d at %d" % (t, self.i))
        attr = self.item() if has_attr else None
        return self._attrs(v, attr)

    @staticmethod
    def _attrs(v, attr):
        if not attr:
            return v
        names = attr.get("names")
        cls = attr.get("class")
        if isinstance(cls, str): cls = [cls]
        if attr.get("levels") is not None and isinstance(v, list):   # factor -> strings
            lv = attr["levels"]
            v = [None if x is None else lv[x - 1] for x in v]
            return v
        if names is not None and isinstance(v, list) and len(names) == len(v) and (cls and "data.frame" in cls or not all(isinstance(x, (int, float, str, type(None))) for x in v)):
            d = dict(zip(names, v))
            if cls: d["__class__"] = cls
            return d
        return v


def load(path):
    raw = open(path, "rb").read()
    for f in (gzip.decompress, bz2.decompress, lzma.decompress):
        try:
            raw = f(raw); break
        except Exception:
            pass
    rd = raw[:5] in (b"RDX2\n", b"RDX3\n")
    r = R(raw[5:] if rd else raw)
    if r.take(2) != b"X\n":
        raise ValueError("only XDR format is supported")
    ver = r.int(); r.int(); r.int()
    if ver == 3:
        r.string(r.int())
    return r.item()
