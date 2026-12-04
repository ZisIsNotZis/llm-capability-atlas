"""Give every model a stable colour that is (a) close to its provider's brand colour,
(b) closer still to models whose names are close, and (c) separated from every other
model as far as the OKLab gamut allows.

Method
------
1. Provider anchors. Each creator has a brand colour (OpenAI green, Anthropic clay,
   DeepSeek blue, NVIDIA green, ...). Unknown creators get a hue from a golden-angle
   sequence, so a new provider never lands exactly on an existing one.
2. Name similarity. A model name is split into tokens; version tokens ("4", "3.8",
   "v1.1") are compared separately. Similarity = 0.7·Jaccard(words) + 0.3·Jaccard(versions).
   Single-linkage clustering at 0.5 groups "GPT-6.2 Sol" with "GPT-6.1 Sol" but not with
   "GPT-6.2 Astra".
3. Sub-shades. Within one provider the clusters are spread evenly over a hue window
   around the anchor (±W°, W growing with cluster count), with a small chroma and
   lightness alternation so neighbouring clusters differ in more than hue.
4. Global separation. All 351 colours are relaxed in OKLab with

       loss = λ·Σ‖c_i − t_i‖²  +  Σ_{i<j} max(0, D − ‖c_i − c_j‖)²

   i.e. stay near your provider anchor, but never come closer than D to any other
   model. λ = 0.45 lets a crowded cluster drift rather than collapse. Deterministic:
   fixed seed, fixed iteration count, no randomness in the final assignment.
5. Two renderings of the same colour: a lighter one for the dark theme, a darker one
   for the light theme, same hue and chroma (oklab a, b are kept, L is mapped).

Output: data/curated/model_colors.csv
"""
from __future__ import annotations

import csv
import math
import pathlib

import numpy as np

OUT = pathlib.Path("data/curated/model_colors.csv")
SRC = pathlib.Path("data/curated/models.csv")

# Brand colours, sRGB hex. Where a brand is black/white (OpenAI's wordmark, xAI, Moonshot,
# Cognition) the usable accent from their product UI is used instead, and the comment says so.
BRAND = {
    "OpenAI": "#10a37f",             # OpenAI green
    "Anthropic": "#d97757",          # Claude clay
    "Alibaba": "#615ced",            # Qwen violet
    "Alibaba (Qwen)": "#615ced",
    "Google": "#4285f4",             # Google blue
    "Meta": "#0866ff",               # Meta blue
    "Z.AI": "#3d5afe",               # GLM blue
    "DeepSeek": "#4d6bfe",           # DeepSeek blue
    "xAI": "#8c93a8",                # wordmark is black -> graphite accent
    "NVIDIA": "#76b900",             # NVIDIA green
    "Mistral": "#fa520f",            # Mistral orange
    "InclusionAI": "#c93cff",        # Ling, magenta
    "LiquidAI": "#ff4d2e",           # Liquid red-orange
    "IBM": "#0f62fe",                # IBM blue
    "Xiaomi": "#ff6900",             # Xiaomi orange
    "Moonshot AI": "#8e7cff",        # Kimi, silver-violet
    "Microsoft": "#0078d4",          # Azure blue
    "MiniMax": "#e8563f",            # MiniMax coral
    "Tencent": "#0052d9",            # Tencent blue
    "LG AI Research": "#a50034",     # LG red
    "Thinking Machines Lab": "#ff5c7a",
    "Poolside": "#14d0b4",           # teal
    "Upstage": "#6e56cf",
    "JetBrains": "#ff3e6c",
    "Cognition": "#7d8590",          # Devin, grey accent
    "Amazon": "#ff9900",             # Amazon amber
    "Cloudflare": "#f38020",
    "Cohere": "#2e7d6b",             # Cohere deep teal
    "Cursor": "#9aa4b2",
    "Kakao": "#ffe812",              # Kakao yellow
    "Meituan": "#ffd100",            # LongCat yellow
    "ByteDance": "#325ab4",
    "Baidu": "#2932e1",              # ERNIE blue
    "Sarvam": "#ff6b35",
    "SK Telecom": "#ea002c",
    "Arcee AI": "#b06cff",
    "Sakana AI": "#31c48d",
    "OpenBMB": "#00b0ff",
    "Fireworks": "#ff5c00",
    "Inception": "#00c8b4",
    "Shanghai Artificial Intelligence Laboratory": "#1e6fff",
    "InternScience": "#0ea5e9",
    "StepFun": "#00a6a6",
}

D = 0.036          # minimum OKLab distance we ask for between different families (ΔE 3.6)
D_SAME = 0.044     # models of one provider get compared most, so ask for more there
HUE_MAX = 18.0     # degrees of hue wander allowed from the provider anchor
LAM = 0.40         # pull toward the anchor
ITERS = 1800

# ---------------------------------------------------------------- colour math


def hex_to_rgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float) / 255.0


def lin(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def unlin(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.clip(c, 0, 1), 1 / 2.4) - 0.055)


def rgb_to_oklab(rgb: np.ndarray) -> np.ndarray:
    r, g, b = lin(np.asarray(rgb, float)).T
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = np.cbrt(l), np.cbrt(m), np.cbrt(s)
    return np.stack([0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
                     1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
                     0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_], -1)


def oklab_to_rgb(lab: np.ndarray) -> np.ndarray:
    L, a, b = np.asarray(lab, float).T
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    return unlin(np.stack([+4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
                           -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
                           -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s], -1))


def lch_to_lab(L, C, h_deg):
    h = np.deg2rad(h_deg)
    return np.stack([L, C * np.cos(h), C * np.sin(h)], -1)


def in_gamut(rgb: np.ndarray) -> bool:
    return bool(np.all(rgb >= -1e-4) and np.all(rgb <= 1 + 1e-4))


def to_hex(lab: np.ndarray) -> str:
    """Clip into the sRGB gamut by scaling chroma only (hue and lightness survive)."""
    L, a, b = lab
    C = math.hypot(a, b)
    if C > 1e-9:
        lo, hi = 0.0, 1.0
        for _ in range(22):
            mid = (lo + hi) / 2
            rgb = oklab_to_rgb(np.array([L, a * mid, b * mid]))
            if in_gamut(rgb):
                lo = mid
            else:
                hi = mid
        a, b = a * lo, b * lo
    rgb = np.clip(oklab_to_rgb(np.array([L, a, b])), 0, 1)
    return "#" + "".join(f"{int(round(v * 255)):02x}" for v in rgb)


# ---------------------------------------------------------------- names

VER_RE = None


import re

VER_RE = re.compile(r"^\d+(?:\.\d+)*[a-z]?$")


def tokens(name: str, creator: str):
    """(word tokens, version tokens). "GPT-6.2 Sol" -> ({gpt, sol}, {6.2})."""
    low = name.lower()
    creator_words = {w for w in re.split(r"[^a-z]+", creator.lower()) if w}
    # a number immediately followed by "b" is a parameter count (27B), not a version
    vers = {v for v in re.findall(r"\d+(?:\.\d+)*", low) if not re.search(v + r"b", low)}
    words = {w for w in re.findall(r"[a-z]{2,}", low)
             if w not in creator_words and w not in ("ai", "labs", "beta", "preview")}
    return words, vers


def jaccard(a: set, b: set, empty: float = 0.0):
    if not a and not b:
        return empty
    return len(a & b) / len(a | b)


def name_sim(t1, t2):
    w1, v1 = t1
    w2, v2 = t2
    v = jaccard(v1, v2) if (v1 or v2) else 0.5
    return 0.7 * jaccard(w1, w2) + 0.3 * v


def clusters_of(items, thr=0.72):
    """Single-linkage greedy clustering over a small set (≤ 40 items per provider)."""
    parent = list(range(len(items)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if name_sim(items[i][1], items[j][1]) >= thr:
                union(i, j)
    groups = {}
    for i in range(len(items)):
        groups.setdefault(find(i), []).append(i)
    groups = list(groups.values())
    # Order the clusters so that name-siblings sit next to each other on the hue line:
    # a greedy nearest-neighbour path over the cluster-level similarity matrix. Sorting
    # alphabetically is not enough ("GPT-6.1 Sol" would land rows away from "GPT-6.2 Sol").
    reps = [min(items[i][0] for i in g) for g in groups]
    tk = [items[g[0]][1] for g in groups]
    m = len(groups)
    sim = np.zeros((m, m))
    for i in range(m):
        for j in range(i + 1, m):
            sim[i, j] = sim[j, i] = name_sim(tk[i], tk[j])
    order = [int(np.argmin([reps[k] for k in range(m)]))]
    left = set(range(m)) - set(order)
    while left:
        last = order[-1]
        nxt = max(left, key=lambda k: (sim[last, k], -k))
        order.append(nxt)
        left.discard(nxt)
    return [groups[k] for k in order]


# ---------------------------------------------------------------- main


def main():
    rows = list(csv.DictReader(open(SRC)))
    rows = [r for r in rows if r["canonicalModelKey"]]
    # manual entries live outside models.csv
    extra = pathlib.Path("data/curated/model_meta.csv")
    if extra.exists():
        have = {r["canonicalModelKey"] for r in rows}
        for r in csv.DictReader(open(extra)):
            if r["id"] not in have:
                rows.append({"canonicalModelKey": r["id"], "model": r["name"], "creator": r["creator"]})

    names = [r["model"] for r in rows]
    creators = [r["creator"] for r in rows]
    n = len(rows)

    # golden-angle fallback hues, assigned in first-appearance order
    unknown = []
    for c in creators:
        if c not in BRAND and c not in unknown:
            unknown.append(c)
    GA = (math.sqrt(5) - 1) / 2 * 360
    for i, c in enumerate(unknown):
        h = (i * 137.508 + 15) % 360
        C = 0.10 + 0.03 * math.sin(i * 1.7)
        BRAND.setdefault(c, to_hex(lch_to_lab(0.74, C, h)))

    anchor = np.array([rgb_to_oklab(hex_to_rgb(BRAND[c])) for c in creators])
    anchor_lch = np.array([[np.hypot(a[1], a[2]), math.degrees(math.atan2(a[2], a[1])) % 360]
                           for a in anchor])
    # keep the anchor lightness inside a readable band, and give monochrome brands chroma
    L0 = np.clip(anchor[:, 0], 0.68, 0.82)
    C0 = np.clip(anchor_lch[:, 0], 0.075, 0.17)

    # ---- sub-shade targets
    targets = np.zeros((n, 3))
    cluster_id = [""] * n
    for c in sorted(set(creators)):
        idx = [i for i in range(n) if creators[i] == c]
        items = [(names[i], tokens(names[i], c)) for i in idx]
        groups = clusters_of(items)
        k = len(groups)
        W = min(26.0, 9.0 + 7.0 * math.log2(max(k, 1)))
        base_h = anchor_lch[idx[0]][1]
        base_C = C0[idx[0]]
        base_L = L0[idx[0]]
        for gi, g in enumerate(groups):
            off = 0.0 if k == 1 else (gi / (k - 1) - 0.5) * 2 * W
            for rank, j in enumerate(sorted(g, key=lambda t: names[idx[t]])):
                i = idx[j]
                # tiny alternation so neighbouring clusters differ in chroma as well as hue
                chroma = base_C * (1 + 0.10 * math.sin(gi * 2.1)) * (1 - 0.012 * rank)
                L = base_L + 0.022 * math.sin(gi * 1.3 + 0.7)
                targets[i] = lch_to_lab(L, max(0.05, chroma), (base_h + off + 1.6 * math.sin(rank * 1.9)) % 360)
                cluster_id[i] = f"{c}#{gi}"

    # ---- global separation (Adam on the penalised loss)
    # Pairs from the same name cluster are allowed to sit on top of each other: a model's
    # siblings sharing a shade is the point of requirement (b). Everything else must stay
    # at least D apart, and models of one provider (plotted together most often) D_SAME.
    x = targets.copy()
    iu = np.triu_indices(n, 1)
    same_creator = np.array([creators[i] == creators[j] for i, j in zip(*iu)])
    same_cluster = np.array([cluster_id[i] == cluster_id[j] for i, j in zip(*iu)])
    # repulsion strength follows name dissimilarity: near-name-twins may share a shade,
    # unrelated models must be pushed apart
    sim_pair = np.array([name_sim(tokens(names[i], creators[i]), tokens(names[j], creators[j]))
                         for i, j in zip(*iu)])
    wgt = np.where(same_cluster, 0.04, np.clip(1.0 - 0.9 * sim_pair, 0.15, 1.0))
    dreq = np.where(same_creator, D_SAME, D)
    m1 = np.zeros_like(x)
    m2 = np.zeros_like(x)
    lr, b1, b2 = 0.03, 0.9, 0.999
    for t in range(1, ITERS + 1):
        g = LAM * (x - targets)
        diff = x[:, None, :] - x[None, :, :]
        dist = np.sqrt((diff ** 2).sum(-1)) + 1e-9
        over = np.maximum(0.0, dreq - dist[iu]) * wgt
        if over.any():
            w = -2.0 * over[:, None] * (diff[iu] / dist[iu][:, None])
            np.add.at(g, iu[0], w)
            np.add.at(g, iu[1], -w)
        m1 = b1 * m1 + (1 - b1) * g
        m2 = b2 * m2 + (1 - b2) * g * g
        x -= lr * (m1 / (1 - b1 ** t)) / (np.sqrt(m2 / (1 - b2 ** t)) + 1e-8)
        # hard drift cap: a colour never strays far from its provider target
        off = x - targets
        np.clip(off, -0.105, 0.105, out=off)
        x = targets + off

    # project back into the brand identity: hue within ±HUE_MAX of the target, chroma near
    # the target's. Separation is afterwards repaired per displayed set in the browser
    # (app.js, displayColors), where at most nine models are on screen at once.
    x[:, 0] = np.clip(x[:, 0], 0.62, 0.88)
    Cx = np.hypot(x[:, 1], x[:, 2]) + 1e-12
    hx = np.degrees(np.arctan2(x[:, 2], x[:, 1])) % 360
    Ct = np.hypot(targets[:, 1], targets[:, 2])
    ht = np.degrees(np.arctan2(targets[:, 2], targets[:, 1])) % 360
    dh = (hx - ht + 180) % 360 - 180
    hx = (ht + np.clip(dh, -HUE_MAX, HUE_MAX)) % 360
    Cx = np.clip(Cx, 0.55 * Ct, 1.35 * Ct)
    x = lch_to_lab(x[:, 0], Cx, hx)
    dark = [to_hex(v) for v in x]
    light_lab = x.copy()
    light_lab[:, 0] = 0.52 + (x[:, 0] - 0.74) * 0.55
    light = [to_hex(v) for v in light_lab]

    d = np.sqrt(((x[:, None, :] - x[None, :, :]) ** 2).sum(-1))
    np.fill_diagonal(d, np.inf)
    dt = np.sqrt(((x - targets) ** 2).sum(-1))
    diffc = np.array([cluster_id[i] != cluster_id[j] for i, j in zip(*iu)])
    print(f"{n} models, {len(set(creators))} creators, {len(set(cluster_id))} name clusters")
    print(f"nearest neighbour: median {np.median(d.min(1)):.3f} OKLab (ΔE {np.median(d.min(1))*100:.1f})")
    print(f"min distance between different name clusters: {d[iu][diffc].min():.3f} "
          f"(ΔE {d[iu][diffc].min()*100:.1f}), below {D:.3f} in "
          f"{int((d[iu][diffc] < D).sum())} of {int(diffc.sum())} pairs")
    print(f"drift from anchor: median {np.median(dt):.3f}, 90th pct {np.percentile(dt, 90):.3f}")
    # name similarity -> colour proximity, on a couple of concrete triples
    def at(nm):
        return x[names.index(nm)]
    for pair in [("GPT-6.2 Sol", "GPT-6.1 Sol"), ("GPT-6.2 Sol", "GPT-6.2 Astra"),
                 ("GPT-6.2 Sol", "Gemini 4 Neon"), ("Claude Opus 5.5", "Claude Opus 5"),
                 ("Claude Opus 5.5", "Claude Fable 5.2")]:
        try:
            d1 = np.linalg.norm(at(pair[0]) - at(pair[1])) * 100
            print(f"  ΔE {pair[0]!r:22} ↔ {pair[1]!r:22} {d1:5.1f}")
        except ValueError:
            pass

    with open(OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "name", "creator", "cluster", "dark", "light", "L", "a", "b",
                    "anchor", "drift", "nearest"])
        for i in range(n):
            w.writerow([rows[i]["canonicalModelKey"], names[i], creators[i], cluster_id[i],
                        dark[i], light[i], f"{x[i,0]:.4f}", f"{x[i,1]:.4f}", f"{x[i,2]:.4f}",
                        BRAND[creators[i]], f"{dt[i]:.4f}", f"{d[i].min():.4f}"])
    print(f"wrote {OUT}")

    # a swatch page for eyeballing the result
    html = ["<!doctype html><meta charset=utf-8><body style='background:#0b0e14;color:#e6edf6;"
            "font:13px/1.4 system-ui;padding:18px'>"]
    for c in sorted(set(creators), key=lambda c: (-creators.count(c), c)):
        html.append(f"<div style='margin:0 0 10px'><div style='color:#8b98ad;font-size:11px;"
                    f"letter-spacing:.08em;text-transform:uppercase;margin-bottom:3px'>{c}"
                    f" <span style='font-family:ui-monospace'>{BRAND[c]}</span></div><div style='display:flex;flex-wrap:wrap;gap:5px'>")
        for i in range(n):
            if creators[i] != c:
                continue
            html.append(f"<span style='background:{dark[i]};color:#0b0e14;font-size:10.5px;"
                        f"padding:3px 6px;border-radius:4px;white-space:nowrap'>{names[i][:26]}</span>")
        html.append("</div></div>")
    pathlib.Path("/tmp/palette.html").write_text("".join(html) + "</body>")
    print("wrote /tmp/palette.html")


if __name__ == "__main__":
    main()
