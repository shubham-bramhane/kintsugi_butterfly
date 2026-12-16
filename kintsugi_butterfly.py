"""Kintsugi — Shattered Obsidian Glass Morphing Into a 3D Butterfly in Python.

56 obsidian glass shards crack open with glowing 24K molten Kintsugi gold
seams (2.55-7.20s), then lift and reassemble in 3D space at the 7.20s drop
into a sapphire-and-gold crystal Butterfly flapping across a trail of sparks.

Run live interactive window:
    python kintsugi_butterfly.py [--size WxH]

Export verification snapshots:
    python kintsugi_butterfly.py --snapshot ./check_frames

Controls:
    Space   Pause / Resume
    R       Restart timeline from 0.0s
    C       Cycle Kintsugi crystal palettes
    Esc/Q   Quit
"""

from __future__ import annotations

import argparse
import math
import os
import random
import time
from pathlib import Path

import numpy as np
import pygame
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 540, 960
FPS = 60
DURATION = 14.00

HOOK_END = 0.55
IDE_START = 0.55
IDE_END = 2.55
CRACK_START = 2.55
DROP_T = 7.20
MORPHER_END = 8.45
QUOTE_START = 7.75
TITLE_START = 8.20

FONT_CONSOLA = r"C:\Windows\Fonts\consola.ttf"
FONT_CONSOLAB = r"C:\Windows\Fonts\consolab.ttf"
FONT_GEORGIAI = r"C:\Windows\Fonts\georgiai.ttf"
FONT_GEORGIAB = r"C:\Windows\Fonts\georgiab.ttf"

THEMES = [
    {
        "name": "Sapphire & 24K Kintsugi Gold",
        "bg": (5, 6, 12),
        "shard_dark": (14, 18, 32),
        "wing_a": (38, 128, 218),
        "wing_b": (68, 218, 255),
        "gold": (255, 206, 86),
        "title_fg": (255, 232, 162),
        "title_glow": (48, 186, 255),
        "quote_glow": (245, 178, 62),
    },
    {
        "name": "Crimson Rose & Gold",
        "bg": (8, 4, 11),
        "shard_dark": (24, 12, 22),
        "wing_a": (176, 32, 74),
        "wing_b": (255, 116, 152),
        "gold": (255, 214, 108),
        "title_fg": (255, 224, 194),
        "title_glow": (242, 62, 112),
        "quote_glow": (248, 172, 68),
    },
    {
        "name": "Emerald Jade Kintsugi",
        "bg": (4, 8, 11),
        "shard_dark": (10, 22, 26),
        "wing_a": (24, 148, 132),
        "wing_b": (76, 245, 198),
        "gold": (255, 216, 102),
        "title_fg": (222, 255, 236),
        "title_glow": (62, 236, 188),
        "quote_glow": (245, 188, 66),
    },
]

CODE_LINES = [
    ("# kintsugi_butterfly.py — Broken to Gold", (122, 136, 162)),
    ("from kintsugi import GlassPane, Wing3D", (196, 148, 255)),
    ("", (200, 200, 200)),
    ("mirror = GlassPane(shards=56, obsidian=True)", (128, 224, 248)),
    ("mirror.fracture_with(molten_gold=24k)", (162, 232, 172)),
    ("butterfly = Wing3D.reassemble(mirror)", (255, 198, 112)),
    ("butterfly.fly(at=7.2, flap_hz=2.1)", (255, 134, 172)),
]


def clamp01(val: float) -> float:
    return 0.0 if val < 0.0 else (1.0 if val > 1.0 else val)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    u = clamp01((x - edge0) / max(1e-6, edge1 - edge0))
    return u * u * (3.0 - 2.0 * u)


def ease_out_cubic(u: float) -> float:
    u = clamp01(u)
    return 1.0 - (1.0 - u) ** 3


def ease_in_out_cubic(u: float) -> float:
    u = clamp01(u)
    return 4.0 * u ** 3 if u < 0.5 else 1.0 - ((-2.0 * u + 2.0) ** 3) / 2.0


def lerp_rgb(c0: tuple[int, int, int], c1: tuple[int, int, int], u: float) -> tuple[int, int, int]:
    u = clamp01(u)
    return (
        int(round(c0[0] + (c1[0] - c0[0]) * u)),
        int(round(c0[1] + (c1[1] - c0[1]) * u)),
        int(round(c0[2] + (c1[2] - c0[2]) * u)),
    )


def load_pil_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    sz = max(10, int(round(size)))
    if Path(path).exists():
        return ImageFont.truetype(path, sz)
    return ImageFont.load_default()


def pil_to_rgb_surface(img: Image.Image) -> pygame.Surface:
    rgb = img.convert("RGB")
    return pygame.image.frombytes(rgb.tobytes(), rgb.size, "RGB")


def render_glow_text_surface(
    text: str,
    font_path: str,
    size: int,
    fg_rgb: tuple[int, int, int],
    glow_rgb: tuple[int, int, int],
    blur_radius: float = 8.5,
) -> pygame.Surface:
    font = load_pil_font(font_path, size)
    pad = max(14, int(round(blur_radius * 2.5)))
    dummy = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    bbox = ImageDraw.Draw(dummy).textbbox((0, 0), text, font=font)
    tw, th = max(1, bbox[2] - bbox[0]), max(1, bbox[3] - bbox[1])
    cw, ch = tw + pad * 2, th + pad * 2
    tx, ty = pad - bbox[0], pad - bbox[1]

    glow_l = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(glow_l).text((tx, ty), text, font=font, fill=(*glow_rgb, 240))
    glow_l = glow_l.filter(ImageFilter.GaussianBlur(blur_radius))

    fg_l = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(fg_l).text((tx, ty), text, font=font, fill=(*fg_rgb, 255))

    base = Image.new("RGBA", (cw, ch), (0, 0, 0, 255))
    comp = Image.alpha_composite(base, glow_l)
    comp = Image.alpha_composite(comp, fg_l)
    return pil_to_rgb_surface(comp)


def build_ide_card_surface(scale: float) -> pygame.Surface:
    cw = int(round(472 * scale))
    ch = int(round(360 * scale))
    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 255))
    draw = ImageDraw.Draw(canvas)

    draw.rounded_rectangle(
        (2, 2, cw - 3, ch - 3),
        radius=max(10, int(round(18 * scale))),
        fill=(13, 14, 24, 255),
        outline=(86, 138, 198, 255),
        width=max(2, int(round(1.6 * scale))),
    )
    hdr_h = int(round(44 * scale))
    draw.rounded_rectangle(
        (4, 4, cw - 5, hdr_h + int(round(10 * scale))),
        radius=max(8, int(round(16 * scale))),
        fill=(19, 22, 36, 255),
    )
    draw.rectangle((4, hdr_h - 4, cw - 5, hdr_h + int(round(10 * scale))), fill=(19, 22, 36, 255))
    draw.line((6, hdr_h + 4, cw - 7, hdr_h + 4), fill=(48, 56, 78, 255), width=max(1, int(round(scale))))

    dot_r = max(3, int(round(5.5 * scale)))
    dot_y = hdr_h // 2 + 1
    for i, col in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        dx = int(round((22 + i * 19) * scale))
        draw.ellipse((dx - dot_r, dot_y - dot_r, dx + dot_r, dot_y + dot_r), fill=col)

    f_tab = load_pil_font(FONT_CONSOLA, max(10, int(round(12 * scale))))
    draw.text((int(round(88 * scale)), int(round(15 * scale))), "kintsugi_butterfly.py", font=f_tab, fill=(198, 212, 234))

    bw = int(round(92 * scale))
    bh = int(round(26 * scale))
    bx = cw - bw - int(round(16 * scale))
    by = (hdr_h - bh) // 2 + 2
    draw.rounded_rectangle(
        (bx, by, bx + bw, by + bh),
        radius=bh // 2,
        fill=(32, 26, 16, 255),
        outline=(255, 206, 86, 255),
        width=max(1, int(round(1.5 * scale))),
    )
    f_btn = load_pil_font(FONT_CONSOLAB, max(10, int(round(11.5 * scale))))
    bbox = draw.textbbox((0, 0), "▶Mend", font=f_btn)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((bx + (bw - tw) * 0.5 - bbox[0], by + (bh - th) * 0.5 - bbox[1]), "▶Mend", font=f_btn, fill=(255, 232, 166))

    f_stat = load_pil_font(FONT_CONSOLA, max(9, int(round(10.5 * scale))))
    draw.text(
        (int(round(20 * scale)), ch - int(round(32 * scale))),
        "> Ready  ·  56 obsidian shards · 24K Kintsugi wings",
        font=f_stat,
        fill=(148, 164, 192),
    )
    return pil_to_rgb_surface(canvas)


def _butterfly_wing_curve(ang: float, scale_px: float) -> tuple[float, float]:
    """Smooth parametric anatomical butterfly right-wing contour (x > 0)."""
    # Classic polar rose-butterfly wing envelope rotated upright
    r = (math.exp(math.sin(ang)) - 2.0 * math.cos(4.0 * ang) + math.sin((2.0 * ang - math.pi) / 24.0) ** 5)
    # Transform polar (r, ang) to crisp upright wing XY with body centered at x=0
    x = r * math.cos(ang) * scale_px
    y = -r * math.sin(ang) * scale_px
    return x, y


class KintsugiButterflyEngine:
    """56 interlocking obsidian glass shards -> Kintsugi 3D Butterfly."""

    def __init__(self, width: int = W, height: int = H, theme_idx: int = 0) -> None:
        self.w = int(width)
        self.h = int(height)
        self.scale = self.w / 540.0
        self.cx = self.w * 0.5
        self.cy = self.h * 0.44
        self.theme_idx = theme_idx % len(THEMES)

        pygame.font.init()
        self.mono_font = pygame.font.Font(
            FONT_CONSOLAB if Path(FONT_CONSOLAB).exists() else None,
            max(12, int(round(14 * self.scale))),
        )

        self._build_facets()
        self._init_theme_assets()
        self.ide_card = build_ide_card_surface(self.scale)
        self.ide_pos = ((self.w - self.ide_card.get_width()) // 2, int(round(self.h * 0.255)))

    def _build_facets(self) -> None:
        """Build 56 triangular glass facets pairing obsidian mirror & 3D crystal butterfly."""
        rng = random.Random(2409)

        # 1. Right wing radial stained-glass mesh (14 angular sectors x 2 radial tiers = 28 triangles, x2 sides = 56!)
        # Trace right-half angles cleanly (upper forewing + lower hindwing)
        wing_pts_outer = []
        wing_pts_mid = []
        s_px = 52.0 * self.scale
        n_sec = 14
        # Upper wing sweeps from ang=1.32 rad down to -1.18 rad
        angs_r = np.linspace(1.36, -1.25, n_sec + 1)
        for a in angs_r:
            ox, oy = _butterfly_wing_curve(float(a), s_px)
            # Keep right-wing vertices cleanly right of body center x >= 6*scale
            ox = max(7.0 * self.scale, ox)
            wing_pts_outer.append((ox, oy))
            wing_pts_mid.append((ox * 0.56, oy * 0.58 - 4.0 * self.scale))

        # Mirror pane diamond mosaic grid covering [-142..142, -165..165] symmetrically (28 triangles per side = 56)
        # 2 columns per half (inner col x=0..72, outer col x=72..144) across 7 vertical bands -> 2x7x2 = 28 tris!
        self.facets = []  # (mirror_tri, wing_tri, side_sign, explode_dir, crack_delay, shade_u)
        rows = 7
        ys_grid = np.linspace(-158.0, 158.0, rows + 1) * self.scale

        def jitter_pt(bx: float, by: float) -> tuple[float, float]:
            if abs(bx) < 1e-3 or abs(abs(bx) - 140.0 * self.scale) < 2.0 or abs(abs(by) - 158.0 * self.scale) < 2.0:
                return bx, by
            return bx + rng.uniform(-11.0, 11.0) * self.scale, by + rng.uniform(-11.0, 11.0) * self.scale

        # Precompute right-half mirror grid nodes (cols=3 -> x=[0, 72, 140])
        m_nodes = []
        for r in range(rows + 1):
            row_pts = []
            for c, bx in enumerate((0.0, 72.0 * self.scale, 140.0 * self.scale)):
                # Diamond taper on outer edge
                y_val = float(ys_grid[r])
                if c == 2:
                    y_val *= 0.72
                row_pts.append(jitter_pt(bx, y_val))
            m_nodes.append(row_pts)

        # Build 28 right-half mirror triangles from 7 rows x 2 quads x 2 tris
        right_mirror_tris = []
        for r in range(rows):
            for c in range(2):
                p00 = m_nodes[r][c]
                p10 = m_nodes[r][c + 1]
                p01 = m_nodes[r + 1][c]
                p11 = m_nodes[r + 1][c + 1]
                right_mirror_tris.append([p00, p10, p11])
                right_mirror_tris.append([p00, p11, p01])

        # Build matching 28 right-wing butterfly triangles (14 inner + 14 outer)
        right_wing_tris = []
        for k in range(n_sec):
            c_body = (4.0 * self.scale, (0.5 - k / float(n_sec)) * -42.0 * self.scale)
            # Inner cell (body -> mid)
            right_wing_tris.append([c_body, wing_pts_mid[k], wing_pts_mid[k + 1]])
            # Outer cell (mid -> outer)
            right_wing_tris.append([wing_pts_mid[k], wing_pts_outer[k], wing_pts_outer[k + 1]])

        for k in range(28):
            m_tri = right_mirror_tris[k]
            w_tri = right_wing_tris[k]
            # Centroid direction for dramatic obsidian crack lift
            mcx = sum(p[0] for p in m_tri) / 3.0
            mcy = sum(p[1] for p in m_tri) / 3.0
            ang = math.atan2(mcy, max(4.0, mcx))
            exp_v = (math.cos(ang) * rng.uniform(16.0, 38.0) * self.scale, math.sin(ang) * rng.uniform(14.0, 32.0) * self.scale, rng.uniform(-14.0, 26.0) * self.scale)
            delay = clamp01(math.hypot(mcx, mcy) / (190.0 * self.scale)) * 0.55 + rng.uniform(0.0, 0.15)
            shade = rng.uniform(0.25, 1.0)

            # Right wing facet (+1) & exact symmetric Left wing facet (-1)
            self.facets.append((m_tri, w_tri, 1.0, exp_v, delay, shade))
            m_tri_l = [(-p[0], p[1]) for p in m_tri]
            w_tri_l = [(-p[0], p[1]) for p in w_tri]
            self.facets.append((m_tri_l, w_tri_l, -1.0, (-exp_v[0], exp_v[1], exp_v[2]), delay, shade))

        # 120 golden & sapphire shimmer particles shed during wing beats
        self.motes = []
        for _ in range(120):
            ang = rng.uniform(0.0, math.tau)
            r0 = rng.uniform(18.0, 170.0) * self.scale
            x0 = self.cx + math.cos(ang) * r0
            y0 = self.cy + math.sin(ang) * r0 * 0.85
            vx = rng.uniform(-22.0, 22.0) * self.scale
            vy = rng.uniform(-28.0, 14.0) * self.scale
            sz = rng.uniform(1.2, 2.8) * self.scale
            ph = rng.uniform(0.0, math.tau)
            is_gold = rng.random() < 0.58
            self.motes.append((x0, y0, vx, vy, sz, ph, is_gold))

    def _init_theme_assets(self) -> None:
        th = THEMES[self.theme_idx]
        h_sz = int(round(420 * self.scale))
        im = Image.new("RGBA", (h_sz, h_sz), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        c = h_sz * 0.5
        d.ellipse((c - h_sz * 0.38, c - h_sz * 0.34, c + h_sz * 0.38, c + h_sz * 0.34), fill=(*th["wing_a"], 38))
        d.ellipse((c - h_sz * 0.22, c - h_sz * 0.20, c + h_sz * 0.22, c + h_sz * 0.20), fill=(*th["gold"], 48))
        im = im.filter(ImageFilter.GaussianBlur(max(12, int(round(36 * self.scale)))))
        base = Image.new("RGBA", (h_sz, h_sz), (0, 0, 0, 255))
        self.aura_surf = pil_to_rgb_surface(Image.alpha_composite(base, im))

        self.badge_surf = render_glow_text_surface(
            "G O L D E N   R E B I R T H",
            FONT_GEORGIAB,
            int(round(16 * self.scale)),
            th["title_fg"],
            th["title_glow"],
            blur_radius=7.5 * self.scale,
        )
        self.quote_l1 = render_glow_text_surface(
            '"Toote hue tukde bhi... jab judte hain,"',
            FONT_GEORGIAI,
            int(round(15.5 * self.scale)),
            (248, 240, 232),
            th["quote_glow"],
            blur_radius=5.0 * self.scale,
        )
        self.quote_l2 = render_glow_text_surface(
            '"...toh udna seekh jaate hain."',
            FONT_GEORGIAI,
            int(round(15.5 * self.scale)),
            (224, 238, 255),
            th["title_glow"],
            blur_radius=5.0 * self.scale,
        )
        self.title_surf = render_glow_text_surface(
            "K I N T S U G I",
            FONT_GEORGIAB,
            int(round(24 * self.scale)),
            th["title_fg"],
            th["title_glow"],
            blur_radius=10.0 * self.scale,
        )

    def set_theme(self, idx: int) -> None:
        self.theme_idx = idx % len(THEMES)
        self._init_theme_assets()

    def _project_3d(self, x: float, y: float, z: float, yaw: float, pitch: float, b_cy: float) -> tuple[float, float, float]:
        cy, sy = math.cos(yaw), math.sin(yaw)
        x1 = x * cy + z * sy
        z1 = -x * sy + z * cy
        cp, sp = math.cos(pitch), math.sin(pitch)
        y2 = y * cp - z1 * sp
        z2 = y * sp + z1 * cp
        fov = 680.0 * self.scale
        p = fov / max(140.0 * self.scale, fov + z2)
        return self.cx + x1 * p, b_cy + y2 * p, z2

    def _draw_kintsugi(self, surf: pygame.Surface, cur_t: float, alpha_u: float) -> None:
        th = THEMES[self.theme_idx]

        # Progress variables
        fracture_u = clamp01((cur_t - CRACK_START) / max(1e-6, DROP_T - CRACK_START)) if cur_t < 100 else 1.0
        morph_u = ease_in_out_cubic(clamp01((cur_t - DROP_T) / max(1e-6, MORPHER_END - DROP_T))) if cur_t >= DROP_T else 0.0

        # Smooth 3D wing flapping after 7.20s drop!
        flap = math.sin((cur_t - DROP_T) * 4.4) * (0.58 * morph_u) if cur_t >= DROP_T else 0.0
        yaw_cam = 0.28 * math.sin((cur_t - DROP_T) * 0.65) * morph_u if cur_t >= DROP_T else 0.0
        pitch_cam = 0.24 * morph_u
        bob_y = -math.sin((cur_t - DROP_T) * 4.4) * 10.0 * self.scale * morph_u if cur_t >= DROP_T else 0.0
        b_cy = self.cy + bob_y

        # Ambient glow behind formation
        ac = self.aura_surf.copy()
        ac.set_alpha(int(round(alpha_u * (0.35 + 0.65 * morph_u) * 235)))
        surf.blit(ac, (int(round(self.cx - ac.get_width() * 0.5)), int(round(b_cy - ac.get_height() * 0.5))), special_flags=pygame.BLEND_RGB_ADD)

        # Render each of 56 facets back-to-front
        poly_draws = []
        for m_tri, w_tri, side_s, exp_v, delay, shade in self.facets:
            # Local crack separation pulse right before 7.20s morph
            crack_pop = clamp01((fracture_u - delay) / 0.35)
            lift = crack_pop * (1.0 - morph_u)

            pts_2d = []
            z_sum = 0.0
            for idx_v in range(3):
                mx, my = m_tri[idx_v]
                wx, wy = w_tri[idx_v]

                # Add 3D explosion drift during shatter build-up
                sx = mx + exp_v[0] * lift * 0.72
                sy = my + exp_v[1] * lift * 0.72
                sz = exp_v[2] * lift * 1.15

                # Apply wing flapping dihedral rotation about body hinge x=0 on target butterfly
                wing_ang = flap * side_s
                rx_w = wx * math.cos(wing_ang)
                rz_w = abs(wx) * math.sin(wing_ang) * side_s * 0.92  # Symmetric Z backward/forward flap!
                # Gentle fold forward along z on wings
                rz_w = abs(wx) * math.sin(flap) * 0.95

                x3 = sx + (rx_w - sx) * morph_u
                y3 = sy + (wy - sy) * morph_u
                z3 = sz + (rz_w - sz) * morph_u

                px, py, pz = self._project_3d(x3, y3, z3, yaw_cam, pitch_cam, b_cy)
                pts_2d.append((px, py))
                z_sum += pz

            wing_fill = lerp_rgb(th["wing_a"], th["wing_b"], shade)
            fill_col = lerp_rgb(th["shard_dark"], wing_fill, morph_u * (0.72 + 0.28 * shade))
            fill_col = tuple(int(c * alpha_u) for c in fill_col)

            # Gold fracture seam glows bright as crack widens -> stays crisp 24K Kintsugi outline on butterfly!
            gold_int = clamp01(0.18 + 0.82 * max(crack_pop, morph_u))
            edge_col = tuple(int(c * gold_int * alpha_u) for c in th["gold"])
            poly_draws.append((z_sum / 3.0, pts_2d, fill_col, edge_col))

        poly_draws.sort(key=lambda item: item[0], reverse=True)
        for _, pts_2d, fill_col, edge_col in poly_draws:
            pygame.draw.polygon(surf, fill_col, pts_2d)
            pygame.draw.lines(surf, edge_col, True, pts_2d, max(1, int(round(1.6 * self.scale))))

        # Crisp glowing golden Butterfly Body + Curved Antennae fading in cleanly with morph_u!
        if morph_u > 0.15:
            b_fade = smoothstep(0.15, 0.75, morph_u) * alpha_u
            b_col = tuple(int(c * b_fade) for c in th["gold"])
            b_pts = []
            for k in range(12):
                yv = (-38.0 + k * 9.5) * self.scale
                px, py, _ = self._project_3d(0.0, yv, -4.0 * self.scale, yaw_cam, pitch_cam, b_cy)
                b_pts.append((px, py))
            pygame.draw.lines(surf, b_col, False, b_pts, max(3, int(round(4.0 * self.scale))))
            for sgn in (-1.0, 1.0):
                ant_pts = []
                for k in range(10):
                    u = k / 9.0
                    ax = sgn * (4.0 + 36.0 * (u ** 1.35)) * self.scale
                    ay = (-38.0 - 54.0 * math.sin(u * math.pi * 0.48)) * self.scale
                    az = (-6.0 - 12.0 * u) * self.scale
                    px, py, _ = self._project_3d(ax, ay, az, yaw_cam, pitch_cam, b_cy)
                    ant_pts.append((px, py))
                pygame.draw.lines(surf, b_col, False, ant_pts, max(1, int(round(1.5 * self.scale))))

        # Golden & Sapphire Kintsugi Shimmer Motes after drop
        if cur_t >= DROP_T:
            dt_m = cur_t - DROP_T
            ma = smoothstep(DROP_T, DROP_T + 0.45, cur_t) * alpha_u
            for x0, y0, vx, vy, sz, ph, is_gold in self.motes:
                mx = (x0 + vx * dt_m + math.sin(cur_t * 2.3 + ph) * 8.0 * self.scale) % self.w
                my = (y0 + vy * dt_m) % (self.h * 0.72) + 0.08 * self.h
                tw = clamp01(0.48 + 0.52 * math.sin(cur_t * 4.0 + ph)) * ma
                col = tuple(int(c * tw) for c in (th["gold"] if is_gold else th["wing_b"]))
                pygame.draw.circle(surf, col, (int(round(mx)), int(round(my))), max(1, int(round(sz))))

    def _render_ide_phase(self, surf: pygame.Surface, cur_t: float) -> None:
        ix, iy = self.ide_pos
        card = self.ide_card.copy()

        type_u = clamp01((cur_t - IDE_START) / 1.45)
        total_chars = sum(max(1, len(line)) for line, _ in CODE_LINES)
        chars_left = int(round(type_u * total_chars))

        y_off = int(round(68 * self.scale))
        x_pad = int(round(22 * self.scale))
        lh = int(round(32 * self.scale))
        code_pf = pygame.font.Font(FONT_CONSOLA if Path(FONT_CONSOLA).exists() else None, max(11, int(round(12.2 * self.scale))))

        for idx, (text, col) in enumerate(CODE_LINES):
            if chars_left <= 0:
                break
            take = min(len(text), chars_left)
            chars_left -= max(1, len(text))
            sub = text[:take]
            if sub:
                card.blit(code_pf.render(sub, True, col), (x_pad, y_off + idx * lh))
            if take < len(text) and int(cur_t * 6) % 2 == 0:
                tw = code_pf.size(sub)[0]
                pygame.draw.rect(card, (255, 206, 86), (x_pad + tw + 2, y_off + idx * lh + 2, max(2, int(round(2 * self.scale))), int(round(15 * self.scale))))
                break

        if cur_t >= 1.75:
            cu = ease_out_cubic(clamp01((cur_t - 1.75) / 0.45))
            cx0, cy0 = 210 * self.scale, 260 * self.scale
            cx1, cy1 = card.get_width() - 60 * self.scale, 24 * self.scale
            mx, my = cx0 + (cx1 - cx0) * cu, cy0 + (cy1 - cy0) * cu
            cs = 0.82 if 2.20 <= cur_t <= 2.34 else 1.0
            pts = [
                (mx, my),
                (mx, my + int(round(16 * self.scale * cs))),
                (mx + int(round(4.5 * self.scale * cs)), my + int(round(12.5 * self.scale * cs))),
                (mx + int(round(11 * self.scale * cs)), my + int(round(11.5 * self.scale * cs))),
            ]
            pygame.draw.polygon(card, (248, 244, 236), pts)
            pygame.draw.polygon(card, (18, 18, 28), pts, max(1, int(round(self.scale))))
            if cur_t >= 2.22:
                pr = int(round((cur_t - 2.22) * 160 * self.scale))
                if 2 < pr < int(round(46 * self.scale)):
                    pygame.draw.circle(card, (255, 206, 86), (int(cx1), int(cy1)), pr, max(1, int(round(1.5 * self.scale))))

        alpha_u = 1.0 - smoothstep(2.28, IDE_END, cur_t)
        if alpha_u > 0.02:
            card.set_alpha(int(round(alpha_u * 255)))
            surf.blit(card, (ix, iy))

    def render_frame(self, surf: pygame.Surface, cur_t: float) -> None:
        t = cur_t % DURATION
        th = THEMES[self.theme_idx]
        surf.fill(th["bg"])

        # 1. Opening 0.55s visual hook flash (flapping crystal Kintsugi butterfly)
        if t < HOOK_END:
            fade = 1.0 - smoothstep(0.32, HOOK_END, t)
            self._draw_kintsugi(surf, 10.2 + t, fade)
            tp = self.title_surf.copy()
            tp.set_alpha(int(round(fade * 240)))
            surf.blit(tp, ((self.w - tp.get_width()) // 2, int(round(self.h * 0.83))), special_flags=pygame.BLEND_RGB_ADD)

        # 2. IDE Card phase
        if IDE_START <= t <= IDE_END:
            self._render_ide_phase(surf, t)

        # 3. Shattered Glass -> Kintsugi 3D Butterfly
        if t >= 2.35:
            ka = smoothstep(2.35, 2.75, t)
            self._draw_kintsugi(surf, t, ka)

            if DROP_T <= t <= DROP_T + 0.90:
                su = (t - DROP_T) / 0.90
                sr = int(round(self.w * (0.05 + 0.58 * ease_out_cubic(su))))
                sa = (1.0 - su) ** 1.3
                scol = tuple(int(c * sa) for c in th["gold"])
                pygame.draw.circle(surf, scol, (int(self.cx), int(self.cy)), sr, max(1, int(round(2.6 * self.scale * sa))))

            hdr_y = int(round(self.h * 0.10))
            if t < DROP_T + 0.15:
                hf = ka * (1.0 - smoothstep(DROP_T - 0.10, DROP_T + 0.15, t))
                if hf > 0.03:
                    lbl = "FRACTURE SEAMS  ·  56 OBSIDIAN SHARDS"
                    ts = self.mono_font.render(lbl, True, tuple(int(c * hf) for c in (255, 224, 152)))
                    surf.blit(ts, ((self.w - ts.get_width()) // 2, hdr_y - ts.get_height() // 2))

            if t >= DROP_T - 0.05:
                ba = smoothstep(DROP_T - 0.05, DROP_T + 0.40, t)
                bs = self.badge_surf.copy()
                bs.set_alpha(int(round(ba * 245)))
                surf.blit(bs, ((self.w - bs.get_width()) // 2, hdr_y - bs.get_height() // 2), special_flags=pygame.BLEND_RGB_ADD)

        # 4. Two-line Hinglish Shayari + Title cleanly below butterfly
        if t >= QUOTE_START:
            q1a = smoothstep(QUOTE_START, QUOTE_START + 0.55, t)
            q1 = self.quote_l1.copy()
            q1.set_alpha(int(round(q1a * 245)))
            surf.blit(q1, ((self.w - q1.get_width()) // 2, int(round(self.h * 0.742))), special_flags=pygame.BLEND_RGB_ADD)

            q2a = smoothstep(QUOTE_START + 0.30, QUOTE_START + 0.85, t)
            q2 = self.quote_l2.copy()
            q2.set_alpha(int(round(q2a * 245)))
            surf.blit(q2, ((self.w - q2.get_width()) // 2, int(round(self.h * 0.788))), special_flags=pygame.BLEND_RGB_ADD)

        if t >= TITLE_START:
            ta = smoothstep(TITLE_START, TITLE_START + 0.65, t)
            tc = self.title_surf.copy()
            tc.set_alpha(int(round(ta * 255)))
            surf.blit(tc, ((self.w - tc.get_width()) // 2, int(round(self.h * 0.848))), special_flags=pygame.BLEND_RGB_ADD)


def parse_size(s: str) -> tuple[int, int]:
    parts = s.lower().split("x")
    return int(parts[0]), int(parts[1])


def run_snapshots(out_dir: Path, width: int, height: int) -> None:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    pygame.init()
    out_dir.mkdir(parents=True, exist_ok=True)
    engine = KintsugiButterflyEngine(width=width, height=height)
    surf = pygame.Surface((width, height))

    times_s = [0.20, 1.80, 3.80, 5.80, 7.00, 7.70, 9.40, 11.50]
    thumbs: list[Image.Image] = []
    ms_list: list[float] = []

    for ts in times_s:
        t0 = time.perf_counter()
        engine.render_frame(surf, ts)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        ms_list.append(dt_ms)

        im = Image.frombytes("RGB", (width, height), pygame.image.tobytes(surf, "RGB"))
        fname = out_dir / f"frame_{ts:.2f}s.png"
        im.save(fname, "PNG")
        thumbs.append(im.resize((270, 480), Image.Resampling.LANCZOS))
        print(f"Snapshot t={ts:5.2f}s -> {fname.name} ({dt_ms:5.2f} ms)")

    sheet = Image.new("RGB", (270 * 4, 480 * 2), (10, 10, 16))
    for i, th_im in enumerate(thumbs):
        sheet.paste(th_im, ((i % 4) * 270, (i // 4) * 480))
    sheet_path = out_dir / "contact_sheet.png"
    sheet.save(sheet_path, "PNG")
    print(f"Saved contact sheet: {sheet_path} | Avg render: {sum(ms_list)/len(ms_list):.2f} ms (max {max(ms_list):.2f} ms)")
    pygame.quit()


def run_live_preview(width: int, height: int) -> None:
    pygame.init()
    screen = pygame.display.set_mode((width, height))
    pygame.display.set_caption("2. Kintsugi — Broken to Butterfly")
    engine = KintsugiButterflyEngine(width=width, height=height)
    clock = pygame.time.Clock()

    cur_t = 0.0
    paused = False
    running = True
    while running:
        dt = min(0.05, clock.tick(FPS) / 1000.0)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif ev.key == pygame.K_SPACE:
                    paused = not paused
                elif ev.key == pygame.K_r:
                    cur_t = 0.0
                elif ev.key == pygame.K_c:
                    engine.set_theme(engine.theme_idx + 1)

        if not paused:
            cur_t = (cur_t + dt) % DURATION
        engine.render_frame(screen, cur_t)
        pygame.display.flip()
    pygame.quit()


def main() -> None:
    parser = argparse.ArgumentParser(description="Kintsugi Shattered Glass -> 3D Butterfly")
    parser.add_argument("--size", default=f"{W}x{H}", help="Window size WxH")
    parser.add_argument("--snapshot", type=Path, help="Output directory for diagnostic snapshots")
    args = parser.parse_args()
    width, height = parse_size(args.size)

    if args.snapshot:
        run_snapshots(args.snapshot, width, height)
    else:
        run_live_preview(width, height)


if __name__ == "__main__":
    main()
