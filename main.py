#!/usr/bin/env python3
"""Cutest Kitten Picture Showdown entry.

Draws one original, endearing kitten scene entirely at runtime with the
Python standard library only: a big-headed cream kitten with oversized
sparkling eyes, a tiny pink nose, an oversized bow and a ball of yarn,
rendered with gradients and soft shading into a hand-rolled PNG.
"""
import math
import os
import struct
import zlib

W = 1024
H = 1024


# ---------------------------------------------------------------- PNG codec
def _chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(path, w, h, pixels):
    """pixels: bytearray of w*h*3 RGB bytes. Filter type 1 (Sub) per row."""
    raw = bytearray()
    stride = w * 3
    prev = bytearray(stride)
    for y in range(h):
        row = pixels[y * stride:(y + 1) * stride]
        raw.append(1)
        line = bytearray(stride)
        for i in range(stride):
            left = row[i - 3] if i >= 3 else 0
            line[i] = (row[i] - left) & 0xFF
        raw += line
        prev = row
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
           + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + _chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# ------------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def blend(self, x, y, color, alpha):
        if 0 <= x < self.w and 0 <= y < self.h and alpha > 0.0:
            i = (y * self.w + x) * 3
            if alpha >= 1.0:
                self.px[i] = color[0]
                self.px[i + 1] = color[1]
                self.px[i + 2] = color[2]
            else:
                ia = 1.0 - alpha
                self.px[i] = int(self.px[i] * ia + color[0] * alpha)
                self.px[i + 1] = int(self.px[i + 1] * ia + color[1] * alpha)
                self.px[i + 2] = int(self.px[i + 2] * ia + color[2] * alpha)

    def get(self, x, y):
        i = (y * self.w + x) * 3
        return self.px[i], self.px[i + 1], self.px[i + 2]


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def shade(color, f):
    return tuple(max(0, min(255, int(c * f))) for c in color)


# ------------------------------------------------------------- shape helpers
def fill_vertical_gradient(cv, top, bottom):
    for y in range(cv.h):
        c = lerp(top, bottom, y / (cv.h - 1))
        row = bytes(c) * cv.w
        cv.px[y * cv.w * 3:(y + 1) * cv.w * 3] = row


def ellipse(cv, cx, cy, rx, ry, color, light=None, light_pos=(-0.35, -0.45),
            edge=1.6, alpha=1.0):
    """Filled ellipse with a soft anti-aliased edge and radial shading."""
    x0 = max(0, int(cx - rx - 2))
    x1 = min(cv.w - 1, int(cx + rx + 2))
    y0 = max(0, int(cy - ry - 2))
    y1 = min(cv.h - 1, int(cy + ry + 2))
    for y in range(y0, y1 + 1):
        dy = (y - cy) / ry
        for x in range(x0, x1 + 1):
            dx = (x - cx) / rx
            d = dx * dx + dy * dy
            if d > 1.15:
                continue
            dist = math.sqrt(d)
            a = alpha * max(0.0, min(1.0, (1.0 - dist) * max(rx, ry) / edge + 0.5))
            if a <= 0.0:
                continue
            col = color
            if light is not None:
                lx = dx - light_pos[0]
                ly = dy - light_pos[1]
                glow = max(0.0, 1.0 - math.sqrt(lx * lx + ly * ly) / 1.15)
                col = lerp(color, light, glow * 0.55)
                col = shade(col, 1.0 - 0.16 * max(0.0, dy))
            cv.blend(x, y, col, a)


def circle(cv, cx, cy, r, color, **kw):
    ellipse(cv, cx, cy, r, r, color, **kw)


def triangle(cv, p1, p2, p3, color, inner=None, shrink=0.0, alpha=1.0):
    """Filled triangle, optionally with a smaller inset triangle on top."""
    def draw(a, b, c, col):
        x0 = max(0, int(min(a[0], b[0], c[0]) - 1))
        x1 = min(cv.w - 1, int(max(a[0], b[0], c[0]) + 1))
        y0 = max(0, int(min(a[1], b[1], c[1]) - 1))
        y1 = min(cv.h - 1, int(max(a[1], b[1], c[1]) + 1))
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if den == 0:
            return
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                w1 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / den
                w2 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / den
                w3 = 1.0 - w1 - w2
                m = min(w1, w2, w3)
                if m > -0.02:
                    cv.blend(x, y, col, alpha * max(0.0, min(1.0, m * 40 + 0.5)))
    draw(p1, p2, p3, color)
    if inner is not None:
        cx = (p1[0] + p2[0] + p3[0]) / 3.0
        cy = (p1[1] + p2[1] + p3[1]) / 3.0
        q = [tuple((p[i] + (c - p[i]) * shrink) if False else
                   (p[0] + (cx - p[0]) * shrink, p[1] + (cy - p[1]) * shrink))
             for p, c in ((p1, cx), (p2, cx), (p3, cx))]
        q = [(p[0] + (cx - p[0]) * shrink, p[1] + (cy - p[1]) * shrink)
             for p in (p1, p2, p3)]
        draw(q[0], q[1], q[2], inner)


def line(cv, x1, y1, x2, y2, color, width=3.0, alpha=1.0):
    steps = int(max(abs(x2 - x1), abs(y2 - y1))) + 1
    r = width / 2.0
    for s in range(steps + 1):
        t = s / steps
        cx = x1 + (x2 - x1) * t
        cy = y1 + (y2 - y1) * t
        for yy in range(int(cy - r - 1), int(cy + r + 2)):
            for xx in range(int(cx - r - 1), int(cx + r + 2)):
                d = math.hypot(xx - cx, yy - cy)
                if d < r + 0.5:
                    cv.blend(xx, yy, color, alpha * max(0.0, min(1.0, r + 0.5 - d)))


def arc(cv, cx, cy, rx, ry, a0, a1, color, width=4.0, alpha=1.0):
    steps = int(abs(a1 - a0) * max(rx, ry)) + 1
    pts = []
    for s in range(steps + 1):
        t = a0 + (a1 - a0) * s / steps
        pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
    for i in range(len(pts) - 1):
        line(cv, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
             color, width, alpha)


def heart(cv, cx, cy, size, color, alpha=0.9):
    s = size
    for y in range(int(cy - s * 1.35), int(cy + s * 1.05)):
        for x in range(int(cx - s * 1.2), int(cx + s * 1.2)):
            dx = (x - cx) / s
            dy = -(y - cy) / s
            v = (dx * dx + dy * dy - 1.0) ** 3 - dx * dx * dy * dy * dy
            if v <= 0.0:
                cv.blend(x, y, color, alpha)


# -------------------------------------------------------------------- scene
CREAM = (255, 243, 224)
CREAM_LIGHT = (255, 252, 244)
CREAM_SHADE = (243, 214, 178)
GINGER = (232, 164, 102)
GINGER_DARK = (199, 122, 66)
PINK = (244, 143, 168)
PINK_DEEP = (226, 96, 128)
PINK_SOFT = (252, 205, 216)
BROWN = (96, 58, 40)
EYE = (43, 92, 84)
EYE_DEEP = (18, 38, 36)


def fur_stripes_head(cv, cx, cy):
    """Short soft tabby stripes across the forehead."""
    for dx, ln, ang in ((-95, 62, -0.18), (-34, 78, -0.05), (30, 78, 0.05),
                        (92, 62, 0.18)):
        x1 = cx + dx
        y1 = cy - 218 + abs(dx) * 0.22
        x2 = x1 + math.sin(ang) * ln
        y2 = y1 + ln * 0.82
        line(cv, x1, y1, x2, y2, GINGER, width=17, alpha=0.55)
        line(cv, x1, y1, x2, y2, GINGER_DARK, width=7, alpha=0.35)


def draw_eye(cv, cx, cy, r):
    """One oversized glossy eye: iris gradient, big pupil, twin highlights."""
    ellipse(cv, cx, cy, r, r * 1.18, EYE_DEEP)
    ellipse(cv, cx, cy + r * 0.1, r * 0.86, r * 1.0, EYE,
            light=(120, 205, 180), light_pos=(0.0, 0.55))
    ellipse(cv, cx, cy, r * 0.52, r * 0.72, (10, 18, 18))
    circle(cv, cx - r * 0.30, cy - r * 0.38, r * 0.30, (255, 255, 255))
    circle(cv, cx + r * 0.26, cy + r * 0.30, r * 0.15, (255, 255, 255),
           alpha=0.95)
    circle(cv, cx + r * 0.05, cy - r * 0.62, r * 0.08, (255, 255, 255),
           alpha=0.9)
    arc(cv, cx, cy - r * 0.12, r * 1.04, r * 1.22, math.pi * 1.12,
        math.pi * 1.88, BROWN, width=5, alpha=0.5)


def draw_bow(cv, cx, cy, s):
    """A too-big pink bow perched beside the right ear."""
    ellipse(cv, cx - s * 0.62, cy - s * 0.08, s * 0.62, s * 0.40, PINK,
            light=PINK_SOFT, light_pos=(-0.3, -0.4))
    ellipse(cv, cx + s * 0.62, cy - s * 0.08, s * 0.62, s * 0.40, PINK,
            light=PINK_SOFT, light_pos=(0.3, -0.4))
    ellipse(cv, cx - s * 1.02, cy + s * 0.42, s * 0.20, s * 0.34, PINK_DEEP,
            alpha=0.9)
    ellipse(cv, cx + s * 1.02, cy + s * 0.42, s * 0.20, s * 0.34, PINK_DEEP,
            alpha=0.9)
    circle(cv, cx, cy, s * 0.30, PINK_DEEP, light=PINK_SOFT)
    circle(cv, cx - s * 0.08, cy - s * 0.08, s * 0.07, (255, 255, 255),
           alpha=0.85)


def draw_yarn(cv, cx, cy, r):
    """A coral ball of yarn with wrapped strands and a loose curl."""
    circle(cv, cx, cy, r, (238, 122, 110), light=(255, 183, 160))
    for k, (off, tilt) in enumerate(((-0.45, 0.5), (-0.12, -0.35),
                                     (0.22, 0.65), (0.55, -0.2))):
        arc(cv, cx, cy + off * r, r * 0.98, r * (0.55 + 0.1 * k),
            math.pi * (0.08 + 0.1 * k), math.pi * (0.92 - 0.06 * k),
            (203, 82, 74) if k % 2 == 0 else (255, 158, 140),
            width=6, alpha=0.8)
        arc(cv, cx + tilt * r * 0.3, cy, r * (0.5 + 0.12 * k), r * 0.97,
            math.pi * (1.15 + 0.12 * k), math.pi * (1.85 - 0.05 * k),
            (203, 82, 74) if k % 2 else (255, 158, 140), width=6, alpha=0.7)
    arc(cv, cx - r * 0.7, cy + r * 0.85, r * 0.85, r * 0.4,
        math.pi * 0.05, math.pi * 0.95, (238, 122, 110), width=7, alpha=0.95)
    arc(cv, cx - r * 1.7, cy + r * 1.05, r * 0.5, r * 0.28,
        math.pi * 1.0, math.pi * 2.15, (238, 122, 110), width=7, alpha=0.95)


def draw_scene():
    cv = Canvas(W, H)
    # Warm backdrop: cream-to-peach gradient, soft glow, faint dots.
    fill_vertical_gradient(cv, (255, 238, 214), (250, 199, 164))
    for y in range(0, H, 4):
        for x in range(0, W, 4):
            d = math.hypot(x - 512, y - 430) / 720.0
            glow = max(0.0, 1.0 - d)
            if glow > 0.02:
                base = cv.get(x, y)
                c = lerp(base, (255, 252, 238), glow * 0.5)
                for yy in range(y, min(y + 4, H)):
                    for xx in range(x, min(x + 4, W)):
                        cv.blend(xx, yy, c, 1.0)
    for gy in range(64, H, 128):
        for gx in range(64 + (32 if (gy // 128) % 2 else 0), W, 128):
            circle(cv, gx, gy, 7, (255, 255, 255), alpha=0.20)
    # Rug the kitten sits on.
    ellipse(cv, 512, 902, 400, 92, (238, 166, 148))
    ellipse(cv, 512, 896, 348, 74, (248, 196, 172))
    ellipse(cv, 512, 890, 282, 56, (252, 216, 190))

    hx, hy = 512, 468          # head centre
    # Tail curling out to the left, with a ginger tip.
    arc(cv, 268, 800, 150, 118, math.pi * 0.55, math.pi * 1.75,
        CREAM_SHADE, width=52)
    arc(cv, 268, 800, 150, 118, math.pi * 0.55, math.pi * 1.75,
        CREAM, width=38)
    arc(cv, 268, 800, 150, 118, math.pi * 1.32, math.pi * 1.75,
        GINGER, width=38, alpha=0.9)
    # Body: a soft loaf under the big head.
    ellipse(cv, 512, 800, 238, 148, CREAM_SHADE)
    ellipse(cv, 512, 786, 228, 142, CREAM, light=CREAM_LIGHT)
    ellipse(cv, 512, 822, 128, 84, (255, 250, 238))          # belly patch
    # Raised waving paw on the left, resting paw on the right.
    ellipse(cv, 268, 664, 52, 96, CREAM, light=CREAM_LIGHT)
    ellipse(cv, 268, 580, 50, 46, CREAM, light=CREAM_LIGHT)
    for dx in (-26, 0, 26):
        circle(cv, 268 + dx, 552, 13, PINK_SOFT)
    circle(cv, 268, 586, 17, PINK, alpha=0.9)
    ellipse(cv, 742, 872, 86, 40, CREAM, light=CREAM_LIGHT)
    for dx in (-38, 0, 38):
        line(cv, 742 + dx, 852, 742 + dx, 872, CREAM_SHADE, width=5,
             alpha=0.8)
    ellipse(cv, 300, 886, 88, 40, CREAM, light=CREAM_LIGHT)
    for dx in (-38, 0, 38):
        line(cv, 300 + dx, 866, 300 + dx, 886, CREAM_SHADE, width=5,
             alpha=0.8)

    # Ears behind the head, pink inside.
    triangle(cv, (268, 356), (330, 128), (468, 252), CREAM_SHADE)
    triangle(cv, (268, 356), (330, 128), (468, 252), CREAM)
    triangle(cv, (300, 322), (338, 176), (424, 256), PINK_SOFT, alpha=0.95)
    triangle(cv, (756, 356), (694, 128), (556, 252), CREAM_SHADE)
    triangle(cv, (756, 356), (694, 128), (556, 252), CREAM)
    triangle(cv, (724, 322), (686, 176), (600, 256), PINK_SOFT, alpha=0.95)
    # The big round head.
    ellipse(cv, hx, hy, 268, 252, CREAM_SHADE)
    ellipse(cv, hx, hy - 6, 260, 246, CREAM, light=CREAM_LIGHT)
    fur_stripes_head(cv, hx, hy)
    # Cheek fluff tufts.
    for sx in (-1, 1):
        triangle(cv, (hx + sx * 238, hy + 96), (hx + sx * 292, hy + 128),
                 (hx + sx * 232, hy + 150), CREAM, alpha=0.95)
    # Muzzle and blush.
    ellipse(cv, hx, hy + 108, 118, 74, (255, 250, 240))
    ellipse(cv, hx - 168, hy + 84, 52, 30, PINK, alpha=0.38)
    ellipse(cv, hx + 168, hy + 84, 52, 30, PINK, alpha=0.38)
    for sx in (-1, 1):
        for k in range(3):
            line(cv, hx + sx * 150, hy + 92 + k * 10,
                 hx + sx * 168, hy + 96 + k * 10, PINK_DEEP, width=4,
                 alpha=0.30)
    # Oversized eyes, head tilted gaze straight at the viewer.
    draw_eye(cv, hx - 108, hy + 6, 56)
    draw_eye(cv, hx + 108, hy + 6, 56)
    # Tiny pink nose and a small open smile.
    triangle(cv, (hx - 21, hy + 88), (hx + 21, hy + 88), (hx, hy + 112),
             PINK_DEEP)
    ellipse(cv, hx - 7, hy + 93, 7, 4, (255, 220, 228), alpha=0.9)
    arc(cv, hx - 1, hy + 112, 22, 16, math.pi * 0.08, math.pi * 0.92,
        BROWN, width=5)
    arc(cv, hx + 1, hy + 112, 22, 16, math.pi * 0.08, math.pi * 0.92,
        BROWN, width=5)
    ellipse(cv, hx, hy + 132, 15, 10, (226, 120, 130), alpha=0.85)
    # Whiskers.
    for sx in (-1, 1):
        for k, (dy, tilt) in enumerate(((-6, -14), (12, 0), (30, 14))):
            line(cv, hx + sx * 128, hy + 96 + dy,
                 hx + sx * 252, hy + 92 + dy + tilt, (190, 150, 120),
                 width=3.5, alpha=0.65)
    # The too-big bow and the yarn ball prop.
    draw_bow(cv, 726, 208, 74)
    draw_yarn(cv, 806, 838, 92)
    # Floating hearts and sparkles for charm.
    heart(cv, 176, 300, 26, PINK, alpha=0.75)
    heart(cv, 852, 420, 19, PINK, alpha=0.65)
    heart(cv, 226, 470, 15, PINK_DEEP, alpha=0.55)
    for (sx, sy, sr) in ((150, 620, 13), (884, 600, 11), (700, 330, 10),
                         (330, 210, 9)):
        line(cv, sx, sy - sr, sx, sy + sr, (255, 214, 120), width=5)
        line(cv, sx - sr, sy, sx + sr, sy, (255, 214, 120), width=5)
    # Gentle vignette to finish.
    for y in range(0, H, 4):
        for x in range(0, W, 4):
            d = math.hypot(x - 512, y - 512) / 760.0
            if d > 0.72:
                f = min(0.20, (d - 0.72) * 0.55)
                base = cv.get(x, y)
                c = shade(base, 1.0 - f)
                for yy in range(y, min(y + 4, H)):
                    for xx in range(x, min(x + 4, W)):
                        cv.blend(xx, yy, c, 1.0)
    return cv


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    cv = draw_scene()
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, W, H, cv.px)
    print(f"wrote {path}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
