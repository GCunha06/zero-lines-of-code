#!/usr/bin/env python3
"""
crop_photos.py - crops, turns, straightens and flips photos the way you already do it by hand.

It never changes the original files, never touches the colour, and never writes over a file that exists.

  contact   one page with small copies of the raw photos, to see which is which
  learn     compares your own finished photos with their originals and writes my-settings.json
  crop      makes the cropped copies, plus one sheet to check them
  grid      a photo under a grid, or the same photo at several angles, to choose an angle or a box by eye

Kinds of photo ("views"):
  any       any photo. The crop comes from your examples (learn) or from --box
  front     teeth from the front, biting          open      teeth from the front, mouth open
  right     right side                            left      left side
  upper     upper teeth, taken in a mirror        lower     lower teeth, taken in a mirror
Photos taken in a mirror (upper, lower) are flipped top to bottom. Use --no-flip for one that was not.

Examples:
  python3 crop_photos.py contact --out contact.jpg photos/*.JPG
  python3 crop_photos.py learn --settings my-settings.json raw1.JPG=done1.jpg:front raw2.JPG=done2.jpg:any
  python3 crop_photos.py crop --settings my-settings.json --out cropped --sheet sheet.jpg IMG_1.JPG:front IMG_2.JPG:any=garden
  python3 crop_photos.py grid --out grid.jpg --angles=-2,0,2 IMG_1.JPG:front

--angle FILE=degrees      how much the reference line slopes (positive = goes down to the right)
--box FILE=x0,y0,x1,y1    crop by hand, in % of the photo after it was flipped and straightened
--turn FILE=90|180|270    turn clockwise first, without loss (camera held sideways, JPEG only)
--ignore-tag FILE         ignore the camera's rotation tag when it is wrong
"""
import argparse, io, json, math, os, shutil, struct, subprocess, sys, tempfile
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageOps
try:  # iPhone .heic files (optional: pip install pillow-heif)
    from pillow_heif import register_heif_opener
    register_heif_opener()
except Exception:
    pass

TEETH = ("front", "open", "right", "left", "upper", "lower")
MIRROR = ("upper", "lower")
VIEWS = ("any",) + TEETH

# Starting values only. "learn" replaces them with yours.
DEFAULTS = {
    "ratio": {"front": 2.0, "open": 2.0, "right": 1.6, "left": 1.6, "upper": 1.4, "lower": 1.4},
    # size and centre of the teeth, as a fraction of the finished crop
    "teeth": {"front": {"tw": 0.85, "th": 0.50, "tcx": 0.50, "tcy": 0.50},
              "open": {"tw": 0.85, "th": 0.60, "tcx": 0.50, "tcy": 0.50},
              "right": {"tw": 0.85, "th": 0.55, "tcx": 0.50, "tcy": 0.50},
              "left": {"tw": 0.85, "th": 0.55, "tcx": 0.50, "tcy": 0.50},
              "upper": {"tw": 0.85, "th": 0.85, "tcx": 0.50, "tcy": 0.50},
              "lower": {"tw": 0.85, "th": 0.85, "tcx": 0.50, "tcy": 0.50}},
    "opening": {"front": {"w": 0.90, "cx": 0.0, "cy": 0.45}, "open": {"w": 0.90, "cx": 0.0, "cy": 0.45}},
    "straighten": {"threshold": 0.3, "max": 12.0, "max_mirror": 20.0, "auto": True},
    # filled in by "learn": the usual box (in %) and angle of your finished photos
    "any": None,
}


def load_settings(path):
    s = json.loads(json.dumps(DEFAULTS))
    if path:
        with open(path, encoding="utf-8") as fh:
            mine = json.load(fh)
        for k, v in mine.items():
            if isinstance(v, dict) and isinstance(s.get(k), dict):
                for k2, v2 in v.items():
                    if isinstance(v2, dict) and isinstance(s[k].get(k2), dict):
                        s[k][k2].update(v2)
                    else:
                        s[k][k2] = v2
            else:
                s[k] = v
    return s


# ---------------------------------------------------------------- the working parts of the original program

def disk(r):
    r = max(1, int(round(r)))
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def lab_planes(rgb):
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    return (lab[..., 0], lab[..., 1] - 128, lab[..., 2] - 128)


def hull_mask(mask):
    pts = cv2.findNonZero(mask.astype(np.uint8))
    hm = np.zeros(mask.shape, np.uint8)
    if pts is not None:
        cv2.fillConvexPoly(hm, cv2.convexHull(pts), 1)
    return hm > 0


def main_component(mask, min_frac=0.002):
    h, w = mask.shape
    n, lbl, st, cen = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    best, bs = (None, 0)
    for i in range(1, n):
        area = st[i, 4]
        if area < min_frac * h * w:
            continue
        d = np.hypot((cen[i][0] - w / 2) / w, (cen[i][1] - h / 2) / h)
        score = area * np.exp(-(d / 0.35) ** 2)
        if score > bs:
            best, bs = (i, score)
    return lbl == best if best is not None else None


def robust_bbox(mask, keep=0.99):
    """Box around a mask, ignoring the odd stray pixel."""
    ys, xs = np.nonzero(mask)
    if len(xs) < 30:
        return None
    lo = (1 - keep) / 2 * 100
    x0, x1 = np.percentile(xs, [lo, 100 - lo])
    y0, y1 = np.percentile(ys, [lo, 100 - lo])
    return [float(x0), float(y0), float(x1 + 1), float(y1 + 1)]


def small(img, maxside=1000):
    """Small working copy of a photo, and its scale."""
    w, h = img.size
    s = maxside / float(max(w, h))
    sm = img.resize((max(1, int(round(w * s))), max(1, int(round(h * s)))), Image.BILINEAR)
    return (np.array(sm.convert('RGB')), s)


def teeth_mask(rgb, occlusal=False):
    """Teeth inside the open mouth, plus the opening of the mouth itself."""
    h, w = rgb.shape[:2]
    S = max(h, w)
    L, A, B = lab_planes(rgb)
    red = (A > 18) & (A - B > 4) & (L > 45)
    soft = (A > 12) & (A - B > -8) & (L > 45) & (L < 215)
    cand = (L > 105) & (B - A > -2) & (A < 30) & (np.hypot(A, B) < 60) & ~red
    ctx = soft if occlusal else red
    ctx_o = cv2.morphologyEx(ctx.astype(np.uint8), cv2.MORPH_OPEN, disk(S * 0.006))
    mc = main_component(ctx_o)
    if mc is None:
        return (np.zeros((h, w), bool), None)
    n, lbl, st, _ = cv2.connectedComponentsWithStats(ctx_o, connectivity=8)
    main_area = mc.sum()
    merged = mc.copy()
    cands = [i for i in range(1, n) if st[i, 4] >= 0.08 * main_area and (not mc[lbl == i].any())]
    changed = True
    while changed and cands:
        changed = False
        for i in list(cands):
            ci = lbl == i
            hu = hull_mask(merged | ci)
            gap = hu & ~merged & ~ci
            if gap.sum() and cand[gap].mean() > 0.25:
                merged |= ci
                cands.remove(i)
                changed = True
    hull = hull_mask(merged)
    scale = np.sqrt(hull.sum())
    hull_e = cv2.erode(hull.astype(np.uint8), disk(scale * 0.02)) > 0
    t = (cand & hull_e).astype(np.uint8)
    t = cv2.morphologyEx(t, cv2.MORPH_OPEN, disk(max(2, scale * 0.006)))
    n, lbl, st, _ = cv2.connectedComponentsWithStats(t, connectivity=8)
    minA = (scale * 0.03) ** 2

    def keep(seeds):
        seed_cnt = np.bincount(lbl[seeds], minlength=n)
        acc = np.zeros((h, w), bool)
        for i in range(1, n):
            x, y, cw, ch, area = st[i]
            if area < minA or area / float(cw * ch) < 0.2 or seed_cnt[i] < 0.15 * area:
                continue
            acc |= lbl == i
        return acc
    acc = keep(((L > 135) & (B - A > 7) & (A < 26) | (L > 200) & (B - A > 1) & (A < 12)) & hull_e)
    if not acc.any():
        acc = keep((L > 170) & (B - A > 1) & (A < 16) & hull_e)
    return (acc, hull)


def _otsu(vals):
    v = np.clip(vals, -60, 80)
    hist, edges = np.histogram(v, bins=140, range=(-60, 80))
    c = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(hist)
    w1 = w0[-1] - w0
    m = np.cumsum(hist * c)
    mt = m[-1]
    with np.errstate(divide='ignore', invalid='ignore'):
        sb = (mt * w0 / w0[-1] - m) ** 2 / (w0 * w1)
    sb[~np.isfinite(sb)] = 0
    return float(c[np.argmax(sb)])


def arch_mask(rgb, view, raw=True):
    """Photos taken in a mirror: the U shape of the arch, without skin, gloves or teeth seen directly."""
    h, w = rgb.shape[:2]
    S = max(h, w)
    L, A, B = lab_planes(rgb)
    yy, xx = np.mgrid[0:h, 0:w]
    central = ((xx - w / 2) / (0.42 * w)) ** 2 + ((yy - h / 2) / (0.42 * h)) ** 2 < 1
    Lref = np.percentile(L[central], 97)
    Lmin = max(70.0, 0.55 * Lref)
    s = B - A + 0.25 * (L - Lref + 60)
    valid = (L > Lmin * 0.8) & (np.hypot(A, B) < 65)
    thr = max(_otsu(s[valid & central]), 2.0)
    t = (s > thr) & valid & (L > Lmin) & (B - A > 3)
    t = cv2.morphologyEx(t.astype(np.uint8), cv2.MORPH_OPEN, disk(S * 0.005))
    n, lbl, st, _ = cv2.connectedComponentsWithStats(t, connectivity=8)
    keep = np.zeros(n, bool)
    for i in range(1, n):
        x, y, cw, ch, area = st[i]
        if raw:
            side = x <= 1 or x + cw >= w - 1
            tb = y <= 1 or y + ch >= h - 1
            if side and area > 0.01 * h * w:
                continue
            if tb and cw > 2.0 * ch and (ch < 0.25 * h):
                continue
        keep[i] = True
    t2 = keep[lbl]
    closed = cv2.morphologyEx(t2.astype(np.uint8), cv2.MORPH_CLOSE, disk(S * 0.025))
    n, lbl, st, cen = cv2.connectedComponentsWithStats(closed, connectivity=8)
    best, bs = (None, 0)
    for i in range(1, n):
        x, y, cw, ch, area = st[i]
        if area < 0.005 * h * w:
            continue
        d = np.hypot((cen[i][0] - w / 2) / w, (cen[i][1] - h / 2) / h)
        cs, _ = cv2.findContours((lbl == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        ha = cv2.contourArea(cv2.convexHull(np.vstack(cs))) or 1.0
        sol = area / ha
        band = not raw and (y <= 2 or y + ch >= h - 2) and (ch < 0.22 * h) and (cw > 2.5 * ch)
        sc = area * np.exp(-(d / 0.4) ** 2) * (1.2 - sol) * (0.1 if band else 1.0)
        if sc > bs:
            best, bs = (i, sc)
    if best is None:
        return (np.zeros((h, w), bool), None)
    m = (lbl == best) & t2
    bb = robust_bbox(m)
    if bb is None:
        return (m, None)
    x0, y0, x1, y1 = [int(v) for v in bb]
    cxa, cxb = (int(x0 + 0.35 * (x1 - x0)), int(x0 + 0.65 * (x1 - x0)))
    q = max(1, (y1 - y0) // 4)
    top = m[y0:y0 + q, cxa:cxb].mean()
    bot = m[y1 - q:y1, cxa:cxb].mean()
    return (m, 'top' if top > bot else 'bottom')


def fit_box(cx, cy, w, h, W, H):
    """Keeps the crop inside the photo."""
    flags = []
    s = min(1.0, W / w, H / h)
    if s < 0.999:
        flags.append('crop limited by the size of the photo (%.0f%%)' % (s * 100))
    w, h = (w * s, h * s)
    x0 = cx - w / 2
    y0 = cy - h / 2
    nx0 = min(max(x0, 0), W - w)
    ny0 = min(max(y0, 0), H - h)
    if abs(nx0 - x0) > 0.03 * w or abs(ny0 - y0) > 0.03 * h:
        flags.append('crop touches the edge of the photo')
    return ([nx0, ny0, nx0 + w, ny0 + h], flags)


def crop_from_teeth(bb, view, P, W, H, cx_force=None):
    """Crop box from the position of the teeth and the proportions in the settings."""
    R = P['ratio'][view]
    c = P['teeth'][view]
    tx0, ty0, tx1, ty1 = bb
    tw, th = (tx1 - tx0, ty1 - ty0)
    w_from_w = tw / c['tw']
    w_from_h = th / c['th'] * R
    if view in ('upper', 'lower'):
        cw = max(w_from_w, w_from_h)
    else:
        cw = max(w_from_w, 0.8 * w_from_h)
    ch = cw / R
    cx = (tx0 + tx1) / 2 + (0.5 - c['tcx']) * cw
    cy = (ty0 + ty1) / 2 + (0.5 - c['tcy']) * ch
    if cx_force is not None:
        cx = cx_force
        need = 2 * max(cx - tx0, tx1 - cx) / 0.9
        if need > cw:
            cw = need
            ch = cw / R
    if view == 'upper':
        mL, mR, mT, mB = (0.05, 0.05, 0.05, 0.1)
    elif view == 'lower':
        mL, mR, mT, mB = (0.05, 0.05, 0.1, 0.05)
    else:
        mL = mR = mT = mB = 0.02

    def margins():
        return ((tx0 - (cx - cw / 2)) / cw - mL, (cx + cw / 2 - tx1) / cw - mR, (ty0 - (cy - ch / 2)) / ch - mT, (cy + ch / 2 - ty1) / ch - mB)
    for _ in range(60):
        dl, dr, dt, db = margins()
        if min(dl, dr, dt, db) >= -0.0001:
            break
        if cx_force is not None:
            pass
        elif dl < 0 <= dr:
            cx -= min(-dl, dr) * cw
        elif dr < 0 <= dl:
            cx += min(-dr, dl) * cw
        if dt < 0 <= db:
            cy -= min(-dt, db) * ch
        elif db < 0 <= dt:
            cy += min(-db, dt) * ch
        if min(margins()) < -0.0001:
            cw *= 1.02
            ch = cw / R
    return fit_box(cx, cy, cw, ch, W, H)


def crop_from_opening(hb, bb, view, P, W, H, cx_force=None):
    """Front photos: width from the opening of the mouth, centre from the teeth."""
    R = P['ratio'][view]
    c = P['opening'][view]
    hx0, hy0, hx1, hy1 = hb
    hw, hh = (hx1 - hx0, hy1 - hy0)
    cw = c['w'] * hw
    cx = (hx0 + hx1) / 2 + c['cx'] * cw
    cy = hy0 + c['cy'] * hh
    if bb is not None:
        cy = (bb[1] + bb[3]) / 2.0
        if cx_force is None:
            cx = (bb[0] + bb[2]) / 2.0
    if cx_force is not None:
        cx = cx_force
    cw = max(cw, c['w'] * 2 * max(cx - hx0, hx1 - cx))
    if bb is not None:
        tx0, ty0, tx1, ty1 = bb
        need_w = 2 * max(cx - tx0, tx1 - cx) / 0.96
        need_h = 2 * max(cy - ty0, ty1 - cy) / 0.96
        cw = max(cw, need_w, need_h * R)
    return fit_box(cx, cy, cw, cw / R, W, H)


def rotate_arr(arr, ang, interp=cv2.INTER_LINEAR):
    h, w = arr.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), ang, 1.0)
    return cv2.warpAffine(arr, M, (w, h), flags=interp, borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def rotate_pt(x, y, ang, W, H, inverse=False):
    """A point of the photo, before and after straightening."""
    a = math.radians(-ang if inverse else ang)
    cx, cy = (W / 2.0, H / 2.0)
    dx, dy = (x - cx, y - cy)
    return (cx + math.cos(a) * dx + math.sin(a) * dy, cy - math.sin(a) * dx + math.cos(a) * dy)


def _sym_search(feat, reg, angs, step_px=2):
    """Finds the angle and the axis where the photo is most symmetrical."""
    best = None
    for a in angs:
        fr = rotate_arr(feat, a)
        rr = rotate_arr(reg.astype(np.uint8), a, cv2.INTER_NEAREST) > 0
        ys, xs = np.nonzero(rr)
        if len(xs) < 100:
            continue
        x0, x1, y0, y1 = (xs.min(), xs.max(), ys.min(), ys.max())
        F = fr[y0:y1 + 1]
        R = rr[y0:y1 + 1]
        span = x1 - x0
        for c in range(int(x0 + 0.3 * span), int(x0 + 0.7 * span), step_px):
            k = int(min(c - x0, x1 - c) * 0.95)
            if k < 15:
                continue
            m = R[:, c - k:c] & R[:, c + 1:c + k + 1][:, ::-1]
            if m.sum() < 150:
                continue
            a1 = F[:, c - k:c][m]
            a2 = F[:, c + 1:c + k + 1][:, ::-1][m]
            a1 = a1 - a1.mean()
            a2 = a2 - a2.mean()
            ncc = float((a1 * a2).sum() / (math.sqrt(float((a1 ** 2).sum() * (a2 ** 2).sum())) + 1e-06))
            if best is None or ncc > best[0]:
                best = (ncc, float(a), c / float(feat.shape[1]))
    return best


def _grad(rgb, blur=1.5):
    g = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), blur)
    return np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))


def occlusal_gap_line(rgb, max_ang=None):
    """The dark line between upper and lower teeth. Fails easily with braces."""
    m, _ = teeth_mask(rgb)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, disk(6)) > 0
    L = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)[..., 0].astype(np.float32), (0, 0), 2.0)
    h, w = m.shape
    pts = []
    for x in range(0, w, 3):
        c = np.nonzero(m[:, x])[0]
        if len(c) < 20:
            continue
        t, b = (c.min(), c.max())
        if b - t < 30:
            continue
        a0, a1 = (int(t + 0.25 * (b - t)), int(t + 0.75 * (b - t)))
        prof = L[a0:a1, x]
        if np.median(L[c, x]) - prof.min() > 15:
            pts.append((x, a0 + int(np.argmin(prof))))
    if len(pts) < 15:
        return None
    P = np.array(pts, float)
    X, Y = (P[:, 0], P[:, 1])
    rng = np.random.default_rng(0)
    best = None
    kmax = math.tan(math.radians(max_ang)) if max_ang else None
    for _ in range(3000):
        i, j = rng.integers(0, len(X), 2)
        if abs(X[j] - X[i]) < 40:
            continue
        k = (Y[j] - Y[i]) / (X[j] - X[i])
        c0 = Y[i] - k * X[i]
        if kmax is not None and abs(k) > kmax:
            continue
        inl = np.abs(Y - (k * X + c0)) < 6
        if best is None or inl.sum() > best.sum():
            best = inl
    if best is None or best.sum() < 15:
        return None
    k, c0 = np.polyfit(X[best], Y[best], 1)
    xs = np.nonzero(m.any(0))[0]
    tw = float(xs.max() - xs.min()) if len(xs) else float(w)
    span = float(X[best].max() - X[best].min()) / max(tw, 1.0)
    return (float(math.degrees(math.atan(k))), int(best.sum()), span, (float(k), float(c0)))


def _sym_angle(feat, reg, amax):
    r = _sym_search(feat, reg, np.arange(-amax, amax + 1e-06, 1.0), 3)
    if not r:
        return None
    r2 = _sym_search(feat, reg, np.arange(r[1] - 1.0, r[1] + 1.0 + 1e-06, 0.25), 3)
    return r2 if r2 and r2[0] >= r[0] else r


def estimate_tilt(im, view, P):
    """Automatic angle. Returns None when the measurements do not agree: then a person or Claude decides."""
    E = P.get('straighten', DEFAULTS['straighten'])
    amax = E['max']
    if view in ('front', 'open'):
        cands = []
        rgb, s = small(im, 1200)
        r = occlusal_gap_line(rgb, amax)
        if r is not None and r[1] >= 20 and (r[2] >= 0.5):
            cands.append(('bite line', r[0]))
        rgb, s = small(im, 800)
        m, hull = teeth_mask(rgb)
        g = _grad(rgb)
        if hull is not None and hull.sum() > 500:
            rr = _sym_angle(g, hull, amax)
            if rr and rr[0] > 0.25:
                cands.append(('symmetry of the opening', rr[1]))
        if m.sum() > 300:
            md = cv2.dilate(m.astype(np.uint8), disk(8)) > 0
            rr = _sym_angle(g, md, amax)
            if rr and rr[0] > 0.3:
                cands.append(('symmetry of the teeth', rr[1]))
        txt = ', '.join(('%s %.1f' % (n, a) for n, a in cands))
        if len(cands) >= 2:
            med = float(np.median([a for _, a in cands]))
            sup = [a for _, a in cands if abs(a - med) <= 1.5]
            if len(sup) >= 2:
                return (float(np.mean(sup)), None, '%d of %d measurements agree: %s' % (len(sup), len(cands), txt))
        return (None, None, 'measurements disagree' + (' (%s)' % txt if txt else ''))
    if view in ('right', 'left'):
        rgb, s = small(im, 1200)
        r = occlusal_gap_line(rgb, amax)
        if r is not None:
            ang, n, span, _ = r
            if n >= 15 and span >= 0.4:
                return (ang, None, 'bite line (%d points, %.0f%% of the width)' % (n, span * 100))
            return (None, None, 'weak bite line (%.1f, %d points, %.0f%%)' % (ang, n, span * 100))
        return (None, None, 'no reliable measurement')
    if view in ('upper', 'lower'):
        rgb, s = small(im, 800)
        m, _ = arch_mask(rgb, view)
        if m.sum() < 300:
            return (None, None, 'arch not found')
        reg = cv2.dilate(m.astype(np.uint8), disk(10)) > 0
        r = _sym_search(_grad(rgb), reg, np.arange(-E['max_mirror'], E['max_mirror'] + 1e-06, 0.5))
        if r and r[0] > 0.6 and (abs(r[1]) < E['max_mirror'] - 0.5):
            return (r[1], r[2], 'symmetry (%.2f)' % r[0])
        return (None, None, 'no reliable measurement')
    return (None, None, 'does not apply')


def fit_rotated(box, ang, W, H):
    """Shrinks the crop if straightening would leave empty corners."""
    x0, y0, x1, y1 = box
    cx, cy = ((x0 + x1) / 2.0, (y0 + y1) / 2.0)
    w, h = (x1 - x0, y1 - y0)
    s = 1.0
    for _ in range(60):
        ok = True
        for px, py in ((cx - w * s / 2, cy - h * s / 2), (cx + w * s / 2, cy - h * s / 2), (cx + w * s / 2, cy + h * s / 2), (cx - w * s / 2, cy + h * s / 2)):
            ox, oy = rotate_pt(px, py, ang, W, H, inverse=True)
            if ox < -0.5 or oy < -0.5 or ox > W + 0.5 or (oy > H + 0.5):
                ok = False
                break
        if ok:
            break
        s *= 0.985
    nb = [cx - w * s / 2, cy - h * s / 2, cx + w * s / 2, cy + h * s / 2]
    return (nb, s)


def render_rotated(im, ang, box):
    """Straightens and crops in one step, from the full-size photo."""
    x0, y0, x1, y1 = box
    ow, oh = (int(round(x1 - x0)), int(round(y1 - y0)))
    W, H = im.size
    M = cv2.getRotationMatrix2D((W / 2.0, H / 2.0), ang, 1.0)
    M[0, 2] -= x0
    M[1, 2] -= y0
    arr = np.asarray(im.convert('RGB'))
    out = cv2.warpAffine(arr, M, (ow, oh), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
    return Image.fromarray(out)


def set_orientation_1(data):
    b = bytearray(data)
    for m, s, e in _segments(data):
        if m == 225 and data[s + 4:s + 10] == b'Exif\x00\x00':
            t = s + 10
            en = '<' if b[t:t + 2] == b'II' else '>'
            ifd = t + struct.unpack(en + 'I', b[t + 4:t + 8])[0]
            n = struct.unpack(en + 'H', b[ifd:ifd + 2])[0]
            for k in range(n):
                q = ifd + 2 + 12 * k
                if struct.unpack(en + 'H', b[q:q + 2])[0] == 274:
                    struct.pack_into(en + 'H', b, q + 8, 1)
                    return bytes(b)
    return bytes(b)


def prepare_source(path, ignore_tag, turn, jt, tmpdir):
    """Working copy, turned by 90, 180 or 270 degrees without loss. The original is not touched."""
    if not ignore_tag and (not turn):
        return path
    data = open(path, 'rb').read()
    if turn:
        if not jt:
            raise SystemExit('--turn needs jpegtran')
        data = _jt(jt, ['-copy', 'all', '-trim', '-rotate', str(turn)], data)
    data = set_orientation_1(data)
    out = os.path.join(tmpdir, os.path.basename(path))
    open(out, 'wb').write(data)
    return out


def _segments(data):
    if data[:2] != b'\xff\xd8':
        raise ValueError('not a JPEG')
    i, segs = (2, [])
    while i < len(data) - 3:
        if data[i] != 255:
            raise ValueError('damaged JPEG')
        m = data[i + 1]
        if m == 255:
            i += 1
            continue
        if m in (216, 1) or 208 <= m <= 215:
            i += 2
            continue
        if m == 218:
            break
        L = struct.unpack('>H', data[i + 2:i + 4])[0]
        segs.append((m, i, i + 2 + L))
        i += 2 + L
    return segs


def _parse_mpf(data):
    for m, s, e in _segments(data):
        if m == 226 and data[s + 4:s + 8] == b'MPF\x00':
            base = s + 8
            en = '<' if data[base:base + 2] == b'II' else '>'
            p = base + struct.unpack(en + 'I', data[base + 4:base + 8])[0]
            n = struct.unpack(en + 'H', data[p:p + 2])[0]
            ent = None
            for k in range(n):
                q = p + 2 + 12 * k
                tag, typ, cnt, val = struct.unpack(en + 'HHII', data[q:q + 12])
                if tag == 45058:
                    ent = (cnt, val)
            if not ent:
                return None
            imgs = []
            for k in range(ent[0] // 16):
                r = base + ent[1] + 16 * k
                attr, size, off, _, _ = struct.unpack(en + 'IIIHH', data[r:r + 16])
                imgs.append({'attr': attr, 'size': size, 'off': off, 'pos': r})
            return {'seg': (s, e), 'base': base, 'en': en, 'imgs': imgs}
    return None


def _strip_mpf(data):
    mp = _parse_mpf(data)
    if not mp:
        return data
    s, e = mp['seg']
    return data[:s] + data[e:]


def _fix_exif(data, w, h):
    for m, s, e in _segments(data):
        if m == 225 and data[s + 4:s + 10] == b'Exif\x00\x00':
            try:
                ex = Image.Exif()
                ex.load(data[s + 4:e])
                sub = ex.get_ifd(34665)
                if 40962 in sub or 40963 in sub:
                    sub[40962] = int(w)
                    sub[40963] = int(h)
                nb = ex.tobytes()
                if not nb.startswith(b'Exif\x00\x00'):
                    nb = b'Exif\x00\x00' + nb
                if len(nb) + 2 > 65535:
                    return data
                return data[:s] + b'\xff\xe1' + struct.pack('>H', len(nb) + 2) + nb + data[e:]
            except Exception:
                return data
    return data


def _align(box, W, H, ax, ay):
    x0, y0, x1, y1 = box
    w = int(round((x1 - x0) / ax)) * ax
    h = int(round((y1 - y0) / ay)) * ay
    w = max(ax, min(w, W // ax * ax))
    h = max(ay, min(h, H // ay * ay))
    nx0 = int(round(((x0 + x1) / 2 - w / 2) / ax)) * ax
    ny0 = int(round(((y0 + y1) / 2 - h / 2) / ay)) * ay
    nx0 = min(max(nx0, 0), (W - w) // ax * ax)
    ny0 = min(max(ny0, 0), (H - h) // ay * ay)
    return [nx0, ny0, nx0 + w, ny0 + h]


def _disp_to_raw(b, o, Wr, Hr):
    x0, y0, x1, y1 = b
    return {1: [x0, y0, x1, y1], 3: [Wr - x1, Hr - y1, Wr - x0, Hr - y0], 6: [y0, Hr - x1, y1, Hr - x0], 8: [Wr - y1, x0, Wr - y0, x1]}[o]


def _raw_to_disp(b, o, Wr, Hr):
    x0, y0, x1, y1 = b
    return {1: [x0, y0, x1, y1], 3: [Wr - x1, Hr - y1, Wr - x0, Hr - y0], 6: [Hr - y1, x0, Hr - y0, x1], 8: [y0, Wr - x1, y1, Wr - x0]}[o]


def _jt(jt, args, data):
    p = subprocess.run([jt] + args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0 or not p.stdout:
        raise RuntimeError('jpegtran: ' + p.stderr.decode(errors='ignore').strip())
    return p.stdout


def save_reencoded(im, path, exif, icc, png=False):
    """Plan B when a lossless crop is not possible: top quality, colour untouched."""
    if png:
        kw = {}
        if icc:
            kw['icc_profile'] = icc
        im.save(path, 'PNG', **kw)
        return
    kw = {'quality': 100, 'subsampling': 0}
    if icc:
        kw['icc_profile'] = icc
    if exif:
        try:
            ex = Image.Exif()
            ex.load(exif)
            ex[274] = 1
            kw['exif'] = ex.tobytes()
        except Exception:
            pass
    im.save(path, 'JPEG', **kw)


def verify_same(path, ref):
    """Compares the saved file with the original, pixel by pixel."""
    out = np.asarray(ImageOps.exif_transpose(Image.open(path)).convert('RGB'), dtype=np.int16)
    r = np.asarray(ref, dtype=np.int16)
    if out.shape != r.shape:
        return None
    d = np.abs(out - r)[16:-16, 16:-16]
    return int(d.max()) if d.size else 0


# ---------------------------------------------------------------- lossless crop

def find_jpegtran():
    return shutil.which("jpegtran")


def lossless_crop(path, box, flip, height, jt):
    """Crops a JPEG without decompressing it, so the pixels stay identical. Moves the edges by up to 15 pixels."""
    with open(path, "rb") as fh:
        data = fh.read()
    im = Image.open(io.BytesIO(data))
    o = im.getexif().get(0x0112, 1) or 1
    if o not in (1, 3, 6, 8) or (flip and o != 1):
        raise RuntimeError("rotation tag %s cannot be cropped without loss" % o)
    W, H = im.size
    b = list(box)
    if flip:
        b = [b[0], height - b[3], b[2], height - b[1]]
    raw = _align(_disp_to_raw(b, o, W, H), W, H, 16, 16)
    x0, y0, x1, y1 = raw
    out = _jt(jt, ["-copy", "all", "-crop", "%dx%d+%d+%d" % (x1 - x0, y1 - y0, x0, y0)], data)
    if flip:
        out = _jt(jt, ["-copy", "all", "-flip", "vertical", "-perfect"], out)
    out = _strip_mpf(_fix_exif(out, x1 - x0, y1 - y0))
    shown = _raw_to_disp(raw, o, W, H)
    if flip:
        shown = [shown[0], height - shown[3], shown[2], height - shown[1]]
    return out, shown


# ---------------------------------------------------------------- one photo

def working_copy(f, ignore_tag, turn, jt, tmp):
    try:
        return prepare_source(f, ignore_tag, turn, jt, tmp)
    except (RuntimeError, ValueError) as ex:
        raise SystemExit("--turn and --ignore-tag work only on JPEG files. %s: %s" % (os.path.basename(f), ex))


def open_photo(path, view, flip=True):
    im = Image.open(path)
    exif, icc = im.info.get("exif"), im.info.get("icc_profile")
    im = ImageOps.exif_transpose(im)
    if view in MIRROR and flip:
        im = im.transpose(Image.FLIP_TOP_BOTTOM)
    return im.convert("RGB"), exif, icc


def find_axis(im, view):
    """Middle line of the teeth, in pixels, once the photo is straight."""
    rgb, _ = small(im, 800)
    if view in ("front", "open"):
        _, reg = teeth_mask(rgb)
    else:
        m, _ = arch_mask(rgb, view)
        reg = cv2.dilate(m.astype(np.uint8), disk(10)) > 0 if m.sum() > 300 else None
    if reg is not None and reg.sum() > 300:
        r = _sym_search(_grad(rgb), reg, [0.0])
        if r:
            return r[2] * im.size[0]
    return None


def find_teeth_box(im, view, S, axis):
    """Automatic crop for the photos of teeth. Returns (box or None, warnings)."""
    W, H = im.size
    rgb, s = small(im, 1000)
    flags, hull = [], None
    if view in MIRROR:
        m, incisors = arch_mask(rgb, view)
        want = "top" if view == "upper" else "bottom"
        if incisors and incisors != want:
            flags.append("front teeth are at the %s, expected at the %s: check the photo" % (incisors, want))
    else:
        m, hull = teeth_mask(rgb)
    bb = robust_bbox(m, keep=0.998 if view in MIRROR else 0.99)
    if bb is None:
        return None, flags + ["teeth not found: choose the box with 'grid' and pass it with --box"]
    bb = [v / s for v in bb]
    if (bb[2] - bb[0]) * (bb[3] - bb[1]) < 0.02 * W * H:
        flags.append("very small area of teeth: check")
    if view in ("front", "open"):
        hb = robust_bbox(hull, keep=1.0) if hull is not None else None
        if hb is not None:
            hb = [v / s for v in hb]
            if bb[2] - bb[0] < hb[2] - hb[0] < 0.92 * W:
                box, fl = crop_from_opening(hb, bb, view, S, W, H, cx_force=axis)
                return box, flags + fl
        flags.append("edge of the mouth not found, cropped by the teeth: check the width")
    box, fl = crop_from_teeth(bb, view, S, W, H, cx_force=axis if view not in ("right", "left") else None)
    return box, flags + fl


def plan(im, view, S, angle=None, box=None):
    """Decides angle and crop. Returns (angle, straightened photo, box, warnings)."""
    W, H = im.size
    E, flags, ang = S["straighten"], [], 0.0
    mine = S.get("any") if view == "any" else None
    if angle is not None:
        ang = angle
    elif view in TEETH and E.get("auto", True) and box is None:
        found, _, how = estimate_tilt(im, view, S)
        if found is None:
            flags.append("angle not decided (%s): use 'grid' and --angle" % how)
        else:
            ang = found
            if abs(ang) >= E.get("threshold", 0.3):
                flags.append("automatic angle %.1f: check it on the sheet" % ang)
    elif mine and mine.get("angle") is not None:
        ang = mine["angle"]
    ang = float(ang)
    if abs(ang) < E.get("threshold", 0.3):
        ang = 0.0
    straight = im if ang == 0 else Image.fromarray(rotate_arr(np.asarray(im), ang, cv2.INTER_CUBIC))
    if box is None and view == "any":
        if mine:
            box = mine["box"]
        else:
            return ang, straight, None, flags + ["no box: run 'learn' with your examples, or pass --box"]
    if box is not None:
        px = [box[0] * W / 100, box[1] * H / 100, box[2] * W / 100, box[3] * H / 100]
        if not (0 <= px[0] < px[2] <= W + 1 and 0 <= px[1] < px[3] <= H + 1):
            raise SystemExit("this box is not inside the photo: %s" % box)
    else:
        axis = find_axis(straight, view) if view not in ("right", "left") else None
        px, fl = find_teeth_box(straight, view, S, axis)
        flags += fl
    if px is not None and ang != 0:
        px, k = fit_rotated(px, ang, W, H)
        if k < 0.995:
            flags.append("crop reduced to %.0f%% to avoid empty corners" % (k * 100))
    return ang, straight, px, flags


# ---------------------------------------------------------------- commands

def parse_items(items):
    out = []
    for it in items:
        if ":" not in it:
            raise SystemExit("write FILE:VIEW, for example IMG_1.JPG:any (got %s)" % it)
        f, v = it.rsplit(":", 1)
        name = None
        if "=" in v:
            v, name = v.split("=", 1)
        if v not in VIEWS:
            raise SystemExit("unknown view '%s'. Use one of: %s" % (v, ", ".join(VIEWS)))
        if not os.path.exists(f):
            raise SystemExit("file not found: %s" % f)
        name = name or os.path.splitext(os.path.basename(f))[0]
        if os.path.basename(name) != name or name in (".", ".."):
            raise SystemExit("the new name cannot contain a folder: %s" % name)
        out.append((f, v, name))
    return out


def must_be_new(*paths):
    for p in paths:
        if p and os.path.exists(p):
            raise SystemExit("%s already exists, nothing was written. Choose another name." % p)


def per_file(items, convert):
    """--option FILE=value, once per file. The key is the file name without its folder."""
    out = {}
    for c in items or []:
        f, v = c.split("=", 1)
        out[os.path.basename(f)] = convert(v)
    return out


def four(v):
    n = [float(x) for x in v.split(",")]
    if len(n) != 4:
        raise SystemExit("a box needs four numbers: x0,y0,x1,y1")
    return n


def make_sheet(rows, path):
    """Each original with the crop in green, next to the result."""
    th = 360
    page = Image.new("RGB", (1300, max(1, len(rows)) * (th + 34)), "white")
    d = ImageDraw.Draw(page)
    for k, r in enumerate(rows):
        y = k * (th + 34)
        a = r["before"].copy()
        a.thumbnail((640, th))
        page.paste(a, (0, y + 34))
        if r["after"] is not None:
            b = r["after"].copy()
            b.thumbnail((640, th))
            g = ImageDraw.Draw(b)
            w, h = b.size
            for i in range(1, 10):
                c = (255, 0, 0) if i == 5 else (0, 255, 255)
                g.line([(0, h * i / 10), (w, h * i / 10)], fill=c)
                g.line([(w * i / 10, 0), (w * i / 10, h)], fill=c)
            page.paste(b, (660, y + 34))
        txt = "%s  <- %s (%s)" % (r["name"], r["file"], r["view"])
        if r["angle"]:
            txt += "  straightened %.1f" % r["angle"]
        if r["flags"]:
            txt += "   CHECK: " + "; ".join(r["flags"])
        d.text((6, y + 8), txt, fill=(200, 0, 0) if r["flags"] else (0, 0, 0))
    page.save(path, quality=88)


def cmd_crop(a):
    must_be_new(a.sheet, a.report)
    S = load_settings(a.settings)
    jt = find_jpegtran()
    items = parse_items(a.photos)
    names = [n.lower() for _, _, n in items]
    if len(set(names)) != len(names):
        raise SystemExit("two photos would get the same name. Give each one its own: FILE:VIEW=NAME")
    os.makedirs(a.out, exist_ok=True)
    taken = [n for _, _, n in items if any(os.path.exists(os.path.join(a.out, n + e)) for e in (".jpg", ".png"))]
    if taken:
        raise SystemExit("already in %s, nothing was written: %s" % (a.out, ", ".join(taken)))
    boxes, angles = per_file(a.box, four), per_file(a.angle, float)
    turns = per_file(a.turn, int)
    if any(t not in (90, 180, 270) for t in turns.values()):
        raise SystemExit("--turn takes 90, 180 or 270")
    ignore = set(os.path.basename(f) for f in a.ignore_tag or [])
    noflip = set(os.path.basename(f) for f in a.no_flip or [])
    known = set(os.path.basename(f) for f, _, _ in items)
    strangers = (set(boxes) | set(angles) | set(turns) | ignore | noflip) - known
    if strangers:
        raise SystemExit("an option names a file that is not in the list: %s" % ", ".join(sorted(strangers)))
    if not jt:
        print("note: jpegtran not found, so photos are saved again at quality 100 instead of cropped without loss",
              file=sys.stderr)
    tmp = tempfile.mkdtemp(prefix="crop-")
    rows, report = [], []
    try:
        for f, view, name in items:
            base = os.path.basename(f)
            src = working_copy(f, base in ignore, turns.get(base), jt, tmp)
            flip = view in MIRROR and base not in noflip
            im, exif, icc = open_photo(src, view, flip)
            W, H = im.size
            ang, _, box, flags = plan(im, view, S, angles.get(base), boxes.get(base))
            out = how = saved = None
            if box is not None:
                fmt = Image.open(src).format
                saved = name + (".png" if fmt == "PNG" else ".jpg")
                dst = os.path.join(a.out, saved)
                if ang == 0 and fmt in ("JPEG", "MPO") and jt:
                    try:
                        data, box2 = lossless_crop(src, box, flip, H, jt)
                        with open(dst, "wb") as fh:
                            fh.write(data)
                        box, out = box2, im.crop(box2)
                        diff = verify_same(dst, out)
                        how = "lossless, checked" if diff == 0 else "lossless, difference %s" % diff
                        if diff is None or diff > 2:
                            flags.append("the saved file is not identical to the original")
                    except Exception as ex:
                        out = None
                        flags.append("lossless crop failed (%s)" % ex)
                if out is None:
                    if ang == 0:
                        box = [int(round(v)) for v in box]
                        out = im.crop(box)
                    else:
                        out = render_rotated(im, ang, box)
                    save_reencoded(out, dst, exif, icc, png=(fmt == "PNG"))
                    how = "saved as PNG" if fmt == "PNG" else "saved again at quality 100"
            before = im.copy()
            before.thumbnail((1000, 1000))
            if box is not None:
                k = before.size[0] / float(W)
                pts = [rotate_pt(x, y, ang, W, H, inverse=True) for x, y in
                       ((box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3]))]
                pts = [(x * k, y * k) for x, y in pts]
                ImageDraw.Draw(before).line(pts + [pts[0]], fill=(0, 255, 0), width=4)
            rows.append({"file": base, "view": view, "name": name, "before": before, "after": out,
                         "angle": ang, "flags": flags})
            report.append({"file": f, "view": view, "saved": saved, "how": how, "angle": round(ang, 2),
                           "box": None if box is None else [round(box[0] * 100 / W, 2), round(box[1] * 100 / H, 2),
                                                            round(box[2] * 100 / W, 2), round(box[3] * 100 / H, 2)],
                           "check": flags})
            print("%-24s %-6s %-28s %s" % (base, view, how or "NOT CROPPED", "; ".join(flags) or "ok"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if a.sheet:
        make_sheet(rows, a.sheet)
    if a.report:
        with open(a.report, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=1, ensure_ascii=False)


def match_example(raw, done):
    """Finds a finished photo inside its original. Returns (flipped, angle, box in %, points) or None."""
    gray_done, sd = small(done, 1000)
    gray_done = cv2.cvtColor(gray_done, cv2.COLOR_RGB2GRAY)
    sift = cv2.SIFT_create(4000)
    kd, dd = sift.detectAndCompute(gray_done, None)
    best = None
    for flipped in (False, True):
        im = raw.transpose(Image.FLIP_TOP_BOTTOM) if flipped else raw
        g, sr = small(im, 1600)
        kr, dr = sift.detectAndCompute(cv2.cvtColor(g, cv2.COLOR_RGB2GRAY), None)
        if dd is None or dr is None or len(kd) < 8 or len(kr) < 8:
            continue
        pairs = [m[0] for m in cv2.BFMatcher().knnMatch(dd, dr, k=2) if len(m) == 2 and m[0].distance < 0.75 * m[1].distance]
        if len(pairs) < 8:
            continue
        A = np.float32([kd[m.queryIdx].pt for m in pairs]) / sd
        B = np.float32([kr[m.trainIdx].pt for m in pairs]) / sr
        M, ok = cv2.estimateAffinePartial2D(A, B, method=cv2.RANSAC, ransacReprojThreshold=6.0)
        n = int(ok.sum()) if ok is not None else 0
        if M is not None and (best is None or n > best[0]):
            best = (n, flipped, M, im.size)
    if best is None or best[0] < 12:
        return None
    n, flipped, M, (W, H) = best
    ang = math.degrees(math.atan2(M[1, 0], M[0, 0]))
    scale = math.hypot(M[0, 0], M[1, 0])
    w, h = done.size
    cx, cy = M @ np.array([w / 2.0, h / 2.0, 1.0])
    cx, cy = rotate_pt(cx, cy, ang, W, H)
    box = [(cx - w * scale / 2) * 100 / W, (cy - h * scale / 2) * 100 / H,
           (cx + w * scale / 2) * 100 / W, (cy + h * scale / 2) * 100 / H]
    return flipped, round(float(ang), 2) + 0.0, [float(v) for v in box], n


def cmd_learn(a):
    must_be_new(a.settings)
    found, rows = {}, []
    for it in a.examples:
        if "=" not in it or ":" not in it:
            raise SystemExit("write ORIGINAL=FINISHED:VIEW (got %s)" % it)
        pair, view = it.rsplit(":", 1)
        rawf, donef = pair.split("=", 1)
        if view not in VIEWS:
            raise SystemExit("unknown view '%s'. Use one of: %s" % (view, ", ".join(VIEWS)))
        raw = ImageOps.exif_transpose(Image.open(rawf)).convert("RGB")
        done = ImageOps.exif_transpose(Image.open(donef)).convert("RGB")
        r = match_example(raw, done)
        if r is None:
            print("%-24s could not find this finished photo inside its original: left out" % os.path.basename(donef))
            continue
        flipped, ang, box, n = r
        rec = {"ratio": done.size[0] / float(done.size[1]), "angle": ang, "box": box, "flipped": flipped}
        if view in TEETH:
            rgb, s = small(done, 1000)
            m = arch_mask(rgb, view, raw=False)[0] if view in MIRROR else teeth_mask(rgb)[0]
            bb = robust_bbox(m) if m.any() else None
            if bb is not None:
                h, w = rgb.shape[:2]
                rec["teeth"] = {"tw": (bb[2] - bb[0]) / w, "th": (bb[3] - bb[1]) / h,
                                "tcx": (bb[0] + bb[2]) / 2 / w, "tcy": (bb[1] + bb[3]) / 2 / h}
        found.setdefault(view, []).append(rec)
        rows.append({"original": os.path.basename(rawf), "finished": os.path.basename(donef), "view": view,
                     "angle": round(ang, 1), "flipped": flipped, "box": [round(v, 1) for v in box]})
        print("%-24s %-6s angle %5.1f  flipped %-3s  box %s  (%d points)" % (
            os.path.basename(donef), view, ang, "yes" if flipped else "no", [round(v, 1) for v in box], n))
    if not found:
        raise SystemExit("no example could be measured, so no settings were written")
    med = lambda xs: float(np.median(xs))
    S = {"examples": rows, "ratio": {}, "teeth": {}}
    for view, recs in found.items():
        if view == "any":
            if len(set(r["flipped"] for r in recs)) > 1 or recs[0]["flipped"]:
                print("note: some 'any' examples are flipped. 'any' does not flip: use upper/lower, or ask Claude to add it")
            box = [med([r["box"][i] for r in recs]) for i in range(4)]
            box = [min(max(v, 0.0), 100.0) for v in box]
            S["any"] = {"box": [round(v, 2) for v in box], "angle": None}
            spread = max(max(r["box"][i] for r in recs) - min(r["box"][i] for r in recs) for i in range(4))
            if spread > 8:
                print("note: your 'any' crops move by up to %.0f%% of the photo. One fixed box will not be enough: "
                      "look at each photo and pass --box" % spread)
            tilt = max(abs(r["angle"]) for r in recs)
            if tilt > 0.5:
                print("note: you straightened some of these by up to %.1f degrees. Decide the angle photo by photo" % tilt)
            continue
        S["ratio"][view] = round(med([r["ratio"] for r in recs]), 3)
        t = [r["teeth"] for r in recs if "teeth" in r]
        if t:
            S["teeth"][view] = {k: round(med([x[k] for x in t]), 3) for k in ("tw", "th", "tcx", "tcy")}
    with open(a.settings, "w", encoding="utf-8") as fh:
        json.dump(S, fh, indent=1, ensure_ascii=False)
    print("written: %s" % a.settings)


def cmd_grid(a):
    must_be_new(a.out)
    jt = find_jpegtran()
    turns = per_file(a.turn, int)
    ignore = set(os.path.basename(f) for f in a.ignore_tag or [])
    tmp = tempfile.mkdtemp(prefix="grid-")
    tiles = []
    try:
        for f, view, _ in parse_items(a.photos):
            base = os.path.basename(f)
            im, _, _ = open_photo(working_copy(f, base in ignore, turns.get(base), jt, tmp), view)
            arr = np.asarray(im)
            for ang in ([float(x) for x in a.angles.split(",")] if a.angles else [0.0]):
                t = Image.fromarray(rotate_arr(arr, ang)) if ang else im.copy()
                t.thumbnail((a.size, a.size))
                d, (w, h) = ImageDraw.Draw(t), t.size
                for k in range(5, 100, 5):
                    c = (255, 0, 0) if k == 50 else ((255, 255, 0) if k % 10 == 0 else (0, 200, 255))
                    d.line([(w * k / 100, 0), (w * k / 100, h)], fill=c)
                    d.line([(0, h * k / 100), (w, h * k / 100)], fill=c)
                    if k % 10 == 0:
                        d.text((w * k / 100 + 2, 2), str(k), fill=(255, 255, 0))
                        d.text((2, h * k / 100 + 2), str(k), fill=(255, 255, 0))
                page = Image.new("RGB", (w, h + 22), "white")
                page.paste(t, (0, 22))
                ImageDraw.Draw(page).text((4, 4), "%s  %s  angle %+.1f" % (base, view, ang), fill=(0, 0, 0))
                tiles.append(page)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    page = Image.new("RGB", (max(t.size[0] for t in tiles), sum(t.size[1] for t in tiles)), "white")
    y = 0
    for t in tiles:
        page.paste(t, (0, y))
        y += t.size[1]
    page.save(a.out, quality=88)
    print(a.out)


def cmd_contact(a):
    must_be_new(a.out)
    tiles = []
    for f in a.photos:
        try:
            im = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
        except Exception as ex:
            print("could not open %s: %s" % (f, ex), file=sys.stderr)
            continue
        im.thumbnail((380, 380))
        t = Image.new("RGB", (400, 420), "white")
        t.paste(im, ((400 - im.size[0]) // 2, 4))
        ImageDraw.Draw(t).text((6, 400), os.path.basename(f), fill=(0, 0, 0))
        tiles.append(t)
    if not tiles:
        raise SystemExit("no photo could be opened")
    page = Image.new("RGB", (5 * 400, (len(tiles) + 4) // 5 * 420), "white")
    for k, t in enumerate(tiles):
        page.paste(t, (k % 5 * 400, k // 5 * 420))
    page.save(a.out, quality=88)
    print(a.out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("contact")
    p.add_argument("--out", required=True)
    p.add_argument("photos", nargs="+")
    p = sp.add_parser("learn")
    p.add_argument("--settings", required=True)
    p.add_argument("examples", nargs="+", metavar="ORIGINAL=FINISHED:VIEW")
    p = sp.add_parser("crop")
    p.add_argument("--out", required=True)
    p.add_argument("--settings")
    p.add_argument("--sheet")
    p.add_argument("--report")
    p.add_argument("--box", action="append")
    p.add_argument("--angle", action="append")
    p.add_argument("--turn", action="append")
    p.add_argument("--ignore-tag", action="append")
    p.add_argument("--no-flip", action="append")
    p.add_argument("photos", nargs="+", metavar="FILE:VIEW[=NAME]")
    p = sp.add_parser("grid")
    p.add_argument("--out", required=True)
    p.add_argument("--angles", help="for example --angles=-2,0,2")
    p.add_argument("--turn", action="append")
    p.add_argument("--ignore-tag", action="append")
    p.add_argument("--size", type=int, default=1400)
    p.add_argument("photos", nargs="+", metavar="FILE:VIEW")
    a = ap.parse_args()
    {"contact": cmd_contact, "learn": cmd_learn, "crop": cmd_crop, "grid": cmd_grid}[a.cmd](a)


if __name__ == "__main__":
    main()
