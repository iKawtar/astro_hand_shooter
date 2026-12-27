import math
import random
import pygame

import config


def _lerp_color(c1, c2, t):
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def create_space_background(width, height):
    """Crée un fond spatial en dégradé avec nébuleuses roses et étoiles fines."""
    surface = pygame.Surface((width, height))

    # Dégradé vertical indigo -> violet
    for y in range(height):
        t = y / max(1, height - 1)
        if t < 0.55:
            color = _lerp_color(config.COLOR_BG_TOP, config.COLOR_BG_MID, t / 0.55)
        else:
            color = _lerp_color(
                config.COLOR_BG_MID, config.COLOR_BG_BOTTOM, (t - 0.55) / 0.45
            )
        pygame.draw.line(surface, color, (0, y), (width, y))

    # Halos de nébuleuses lissés (nombreuses couches très douces pour éviter le banding)
    nebula = pygame.Surface((width, height), pygame.SRCALPHA)
    blobs = [
        (width * 0.14, height * 0.24, 240, config.COLOR_NEBULA_PURPLE, 58),
        (width * 0.86, height * 0.28, 250, config.COLOR_NEBULA_MAGENTA, 54),
        (width * 0.50, height * 0.78, 300, config.COLOR_VIOLET, 44),
        (width * 0.06, height * 0.92, 220, config.COLOR_NEBULA_PINK, 64),
        (width * 0.94, height * 0.90, 230, config.COLOR_NEBULA_PINK, 64),
    ]
    steps = 26
    for cx, cy, radius, rgb, max_alpha in blobs:
        layer = pygame.Surface((width, height), pygame.SRCALPHA)
        for i in range(steps, 0, -1):
            t = i / steps
            r = int(radius * t)
            # Alpha faible cumulé pour un dégradé parfaitement doux
            alpha = max(1, int((max_alpha / steps) * (1.8 * (1.0 - t) + 0.5)))
            pygame.draw.circle(layer, (rgb[0], rgb[1], rgb[2], alpha), (int(cx), int(cy)), r)
        nebula.blit(layer, (0, 0))
    surface.blit(nebula, (0, 0))

    # Poussière d'étoiles statique
    rng = random.Random(42)
    for _ in range(95):
        x = rng.randint(0, width)
        y = rng.randint(0, height)
        r = rng.choice([1, 1, 1, 2])
        brightness = rng.randint(170, 255)
        color = (brightness, min(255, brightness - 10), 255)
        pygame.draw.circle(surface, color, (x, y), r)

    return surface.convert()


def create_planet_sprite(radius, base_color, stripe_color, highlight_color, ringed=False):
    """Dessine une planète stylisée avec tourbillons colorés, halo et anneau optionnel."""
    scale = 2
    r = radius * scale
    pad_x = int(r * (1.9 if ringed else 1.35))
    pad_y = int(r * 1.35)
    w, h = pad_x * 2, pad_y * 2
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w // 2, h // 2

    # Halo atmosphérique lissé
    for i in range(12, 0, -1):
        hr = int(r * (1.0 + i * 0.025))
        pygame.draw.circle(surf, (*highlight_color, 8), (cx, cy), hr)

    # Disque principal découpé dans une surface dédiée
    disk = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
    pygame.draw.circle(disk, (*base_color, 255), (r, r), r)

    # Bandes / vagues colorées stylisées
    stripe_layer = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
    offsets = [-0.52, -0.15, 0.28, 0.62]
    heights = [0.22, 0.28, 0.24, 0.18]
    for off, sh in zip(offsets, heights):
        rect = pygame.Rect(-int(r * 0.2), int(r + off * r - sh * r / 2), int(r * 2.4), int(sh * r))
        pygame.draw.ellipse(stripe_layer, (*stripe_color, 185), rect)

    # Ombre croissante à droite/bas
    pygame.draw.circle(stripe_layer, (24, 10, 56, 85), (int(r * 1.32), int(r * 1.28)), int(r * 1.08))
    # Reflet brillant en haut à gauche
    pygame.draw.ellipse(
        stripe_layer,
        (*highlight_color, 150),
        (int(r * 0.28), int(r * 0.24), int(r * 0.56), int(r * 0.34)),
    )

    # Masque circulaire propre
    mask = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255, 255), (r, r), r)
    stripe_layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    disk.blit(stripe_layer, (0, 0))
    pygame.draw.circle(disk, (255, 255, 255, 70), (r, r), r, width=max(2, int(r * 0.045)))

    if ringed:
        ring_back = pygame.Surface((w, h), pygame.SRCALPHA)
        rect_ring = pygame.Rect(cx - int(r * 1.65), cy - int(r * 0.42), int(r * 3.3), int(r * 0.84))
        pygame.draw.ellipse(ring_back, (*config.COLOR_GOLD, 215), rect_ring, width=max(4, int(r * 0.16)))
        pygame.draw.ellipse(ring_back, (*config.COLOR_PINK, 180), rect_ring.inflate(-10, -6), width=max(2, int(r * 0.06)))
        ring_back = pygame.transform.rotate(ring_back, 16)
        rb_rect = ring_back.get_rect(center=(cx, cy))
        # Moitié arrière de l'anneau
        surf.blit(ring_back, rb_rect, area=pygame.Rect(0, 0, rb_rect.w, rb_rect.h // 2))
        surf.blit(disk, (cx - r, cy - r))
        # Moitié avant de l'anneau
        surf.blit(
            ring_back,
            (rb_rect.x, rb_rect.y + rb_rect.h // 2),
            area=pygame.Rect(0, rb_rect.h // 2, rb_rect.w, rb_rect.h // 2),
        )
    else:
        surf.blit(disk, (cx - r, cy - r))

    return pygame.transform.smoothscale(surf, (w // scale, h // scale))


def create_corner_clouds(width, height):
    """Nuages de nébuleuse roses/magenta gonflés dans les coins inférieurs (style cartoon)."""
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    left_puffs = [
        (-10, height + 10, 120, (255, 72, 166, 220)),
        (65, height + 25, 95, (255, 112, 194, 210)),
        (-25, height - 85, 88, (226, 56, 178, 195)),
        (38, height - 42, 68, (255, 146, 214, 185)),
    ]
    right_puffs = [
        (width + 10, height + 10, 120, (255, 72, 166, 220)),
        (width - 65, height + 25, 95, (255, 112, 194, 210)),
        (width + 25, height - 85, 88, (226, 56, 178, 195)),
        (width - 38, height - 42, 68, (255, 146, 214, 185)),
    ]
    for x, y, r, color in left_puffs + right_puffs:
        pygame.draw.circle(surf, color, (x, y), r)
    return surf.convert_alpha()


def create_moon_horizon(width, height):
    """Horizon lunaire violet à cratères en bas de l'écran d'accueil."""
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    moon_radius = int(width * 0.95)
    cx = width // 2
    cy = height + moon_radius - 135

    # Onde de halo derrière la lune
    pygame.draw.circle(surf, (130, 82, 224, 55), (cx, cy), moon_radius + 42)
    pygame.draw.circle(surf, (130, 82, 224, 80), (cx, cy), moon_radius + 20)
    # Surface principale
    pygame.draw.circle(surf, config.COLOR_MOON_DARK, (cx, cy), moon_radius)
    pygame.draw.circle(surf, config.COLOR_MOON_MAIN, (cx, cy + 16), moon_radius - 4)

    # Cratères stylisés
    craters = [
        (width * 0.24, height - 58, 34, 14),
        (width * 0.36, height - 86, 24, 10),
        (width * 0.44, height - 38, 42, 16),
        (width * 0.59, height - 76, 30, 12),
        (width * 0.71, height - 48, 38, 15),
        (width * 0.80, height - 92, 18, 8),
    ]
    for x, y, rx, ry in craters:
        pygame.draw.ellipse(surf, (138, 98, 224, 140), (x - rx - 3, y - ry - 2, rx * 2 + 6, ry * 2 + 4))
        pygame.draw.ellipse(surf, config.COLOR_MOON_CRATER, (x - rx, y - ry, rx * 2, ry * 2))
        pygame.draw.ellipse(surf, (62, 32, 120), (x - rx + 4, y - ry + 5, rx * 2 - 8, ry * 2 - 6))
    return surf.convert_alpha()


def create_rocket_sprite():
    """Fusée cartoon blanche & lavande avec hublot cyan, ailerons violets et anneau doré."""
    w, h = 140, 176  # dessiné en 2x
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx = w // 2

    # Aileron central arrière / tuyère
    pygame.draw.polygon(
        surf,
        (92, 54, 168),
        [(cx - 22, 122), (cx + 22, 122), (cx + 16, 144), (cx - 16, 144)],
    )
    pygame.draw.rect(surf, config.COLOR_GOLD, (cx - 22, 118, 44, 10), border_radius=5)

    # Ailerons latéraux
    left_fin = [(cx - 26, 88), (cx - 56, 132), (cx - 42, 142), (cx - 20, 118)]
    right_fin = [(cx + 26, 88), (cx + 56, 132), (cx + 42, 142), (cx + 20, 118)]
    pygame.draw.polygon(surf, (132, 86, 232), left_fin)
    pygame.draw.polygon(surf, (112, 68, 206), right_fin)
    pygame.draw.polygon(surf, (186, 152, 255), left_fin, width=3)
    pygame.draw.polygon(surf, (166, 126, 245), right_fin, width=3)

    # Corps ovoïde blanc-lavande
    body_rect = pygame.Rect(cx - 32, 14, 64, 112)
    pygame.draw.ellipse(surf, (238, 234, 255), body_rect)
    # Ombre à droite du corps
    shadow_surf = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow_surf, (186, 174, 232, 170), (cx - 10, 18, 46, 104))
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(mask, (255, 255, 255, 255), body_rect)
    shadow_surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(shadow_surf, (0, 0))

    # Pointe violette
    nose_surf = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(nose_surf, (152, 96, 248), (cx - 32, 10, 64, 52))
    nose_surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(nose_surf, (0, 0))
    pygame.draw.ellipse(surf, (226, 214, 255), (cx - 18, 22, 14, 30))  # reflet

    # Contour propre
    pygame.draw.ellipse(surf, (66, 36, 128), body_rect, width=4)

    # Hublot doré + vitre cyan brillante
    pygame.draw.circle(surf, config.COLOR_GOLD, (cx, 66), 19)
    pygame.draw.circle(surf, (186, 118, 24), (cx, 66), 19, width=3)
    pygame.draw.circle(surf, config.COLOR_CYAN_DARK, (cx, 66), 14)
    pygame.draw.circle(surf, config.COLOR_CYAN, (cx - 2, 64), 11)
    pygame.draw.circle(surf, config.COLOR_WHITE, (cx - 5, 60), 4)

    # Petite flamme bleue à la base (animée séparément en jeu)
    pygame.draw.circle(surf, (94, 232, 255, 200), (cx, 146), 10)

    return pygame.transform.smoothscale(surf, (w // 2, h // 2))


def create_interceptor_sprite():
    """Chasseur stellaire ailé cyan & bleu nuit avec verrière dorée."""
    w, h = 152, 172  # 2x
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx = w // 2

    # Grandes ailes inclinées en flèche
    left_wing = [(cx - 18, 54), (cx - 66, 118), (cx - 56, 138), (cx - 22, 124)]
    right_wing = [(cx + 18, 54), (cx + 66, 118), (cx + 56, 138), (cx + 22, 124)]
    pygame.draw.polygon(surf, (38, 134, 218), left_wing)
    pygame.draw.polygon(surf, (28, 108, 188), right_wing)
    pygame.draw.polygon(surf, config.COLOR_CYAN, left_wing, width=4)
    pygame.draw.polygon(surf, (94, 210, 255), right_wing, width=4)

    # Canons latéraux cyan
    pygame.draw.rect(surf, config.COLOR_GOLD, (cx - 58, 98, 10, 34), border_radius=4)
    pygame.draw.rect(surf, config.COLOR_GOLD, (cx + 48, 98, 10, 34), border_radius=4)

    # Fuselage central affûté
    fuselage = [(cx, 10), (cx + 28, 86), (cx + 22, 134), (cx - 22, 134), (cx - 28, 86)]
    pygame.draw.polygon(surf, (226, 248, 255), fuselage)
    right_shade = [(cx, 10), (cx + 28, 86), (cx + 22, 134), (cx, 134)]
    pygame.draw.polygon(surf, (152, 224, 252), right_shade)
    pygame.draw.polygon(surf, (34, 62, 132), fuselage, width=4)

    # Bandes turquoise + réacteur doré
    pygame.draw.rect(surf, config.COLOR_CYAN_DARK, (cx - 20, 126, 40, 14), border_radius=5)
    pygame.draw.rect(surf, config.COLOR_GOLD, (cx - 18, 120, 36, 8), border_radius=4)

    # Cockpit en goutte dorée
    cockpit = pygame.Rect(cx - 14, 48, 28, 44)
    pygame.draw.ellipse(surf, config.COLOR_GOLD, cockpit)
    pygame.draw.ellipse(surf, (255, 246, 178), (cx - 8, 54, 10, 18))
    pygame.draw.ellipse(surf, (116, 68, 22), cockpit, width=3)

    return pygame.transform.smoothscale(surf, (w // 2, h // 2))


def create_phoenix_sprite():
    """Croiseur Phénix rose/magenta & or avec ailes en croissant."""
    w, h = 156, 174  # 2x
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx = w // 2

    # Double tuyère arrière dorée
    pygame.draw.rect(surf, (108, 38, 114), (cx - 32, 118, 22, 26), border_radius=6)
    pygame.draw.rect(surf, (108, 38, 114), (cx + 10, 118, 22, 26), border_radius=6)
    pygame.draw.rect(surf, config.COLOR_GOLD, (cx - 34, 116, 26, 9), border_radius=4)
    pygame.draw.rect(surf, config.COLOR_GOLD, (cx + 8, 116, 26, 9), border_radius=4)

    # Ailes courbées rose nébuleuse
    left_wing = [(cx - 22, 62), (cx - 64, 86), (cx - 68, 134), (cx - 46, 118), (cx - 22, 124)]
    right_wing = [(cx + 22, 62), (cx + 64, 86), (cx + 68, 134), (cx + 46, 118), (cx + 22, 124)]
    pygame.draw.polygon(surf, config.COLOR_PINK, left_wing)
    pygame.draw.polygon(surf, (214, 52, 146), right_wing)
    pygame.draw.polygon(surf, (255, 206, 232), left_wing, width=4)
    pygame.draw.polygon(surf, (255, 166, 212), right_wing, width=4)

    # Corps principal large blanc-rosé
    body_rect = pygame.Rect(cx - 34, 16, 68, 110)
    pygame.draw.ellipse(surf, (255, 236, 248), body_rect)
    # Pointe dorée
    nose = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(nose, config.COLOR_GOLD, (cx - 32, 12, 64, 46))
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(mask, (255, 255, 255, 255), body_rect)
    nose.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(nose, (0, 0))
    pygame.draw.ellipse(surf, (92, 26, 88), body_rect, width=4)

    # Verrière ronde magenta/or
    pygame.draw.circle(surf, config.COLOR_GOLD, (cx, 72), 20)
    pygame.draw.circle(surf, (192, 42, 142), (cx, 72), 14)
    pygame.draw.circle(surf, config.COLOR_WHITE, (cx - 5, 67), 4)

    # Emblème doré sur les flancs
    pygame.draw.circle(surf, config.COLOR_GOLD, (cx - 46, 98), 7)
    pygame.draw.circle(surf, config.COLOR_GOLD, (cx + 46, 98), 7)

    return pygame.transform.smoothscale(surf, (w // 2, h // 2))


def create_ufo_sprite(primary_color=config.COLOR_CYAN_DARK, dome_color=config.COLOR_CYAN, light_color=config.COLOR_GOLD):
    """Soucoupe OVNI lumineuse inspirée d'un style arcade brillant."""
    w, h = 152, 104  # 2x
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx, cy = w // 2, h // 2 + 6

    # Lueur douce sous la soucoupe
    pygame.draw.ellipse(surf, (*dome_color, 72), (cx - 38, cy + 12, 76, 28))

    # Dôme vitré supérieur
    dome_rect = pygame.Rect(cx - 36, cy - 42, 72, 58)
    pygame.draw.ellipse(surf, dome_color, dome_rect)
    pygame.draw.ellipse(surf, (220, 252, 255), (cx - 24, cy - 34, 24, 16))
    pygame.draw.ellipse(surf, (46, 30, 104), dome_rect, width=4)

    # Base de la soucoupe
    base_rect = pygame.Rect(cx - 64, cy - 12, 128, 40)
    pygame.draw.ellipse(surf, primary_color, base_rect)
    pygame.draw.ellipse(surf, (*dome_color, 130), (cx - 56, cy - 10, 112, 22))
    pygame.draw.ellipse(surf, (38, 22, 86), base_rect, width=4)

    # Petits hublots lumineux autour de la coque
    for lx in (-42, -22, 0, 22, 42):
        ly = cy + 9 + int((1 - abs(lx) / 56) * 4)
        pygame.draw.circle(surf, light_color, (cx + lx, ly), 6)
        pygame.draw.circle(surf, config.COLOR_WHITE, (cx + lx - 1, ly - 1), 2)

    return pygame.transform.smoothscale(surf, (w // 2, h // 2))


def create_meteor_sprite(size=56):
    """Météore cosmique violet/rose à cratères."""
    s = size * 2
    surf = pygame.Surface((s, s), pygame.SRCALPHA)
    cx, cy = s // 2, s // 2
    rng = random.Random(size * 7)

    # Forme polygonale cabossée
    points = []
    num_pts = 10
    for i in range(num_pts):
        ang = (2 * math.pi * i) / num_pts
        dist = s * rng.uniform(0.36, 0.44)
        points.append((cx + math.cos(ang) * dist, cy + math.sin(ang) * dist))

    pygame.draw.polygon(surf, (132, 74, 198), points)
    # Zone éclairée en haut à gauche
    inner_pts = [(cx + (px - cx) * 0.78 - 6, cy + (py - cy) * 0.78 - 6) for px, py in points]
    pygame.draw.polygon(surf, (186, 118, 232), inner_pts)
    pygame.draw.polygon(surf, (62, 28, 108), points, width=5)

    # Cratères
    craters = [(-14, -10, 12), (14, 12, 15), (-4, 20, 8), (18, -14, 7)]
    for ox, oy, cr in craters:
        pygame.draw.circle(surf, (88, 42, 146), (cx + ox, cy + oy), cr)
        pygame.draw.circle(surf, (214, 162, 248), (cx + ox - 2, cy + oy - 2), max(2, cr // 3))

    return pygame.transform.smoothscale(surf, (size, size))


def draw_diamond_star(surface, x, y, size, color):
    """Dessine une étoile brillante à 4 branches."""
    pts = [
        (x, y - size),
        (x + size * 0.3, y - size * 0.3),
        (x + size, y),
        (x + size * 0.3, y + size * 0.3),
        (x, y + size),
        (x - size * 0.3, y + size * 0.3),
        (x - size, y),
        (x - size * 0.3, y - size * 0.3),
    ]
    pygame.draw.polygon(surface, color, pts)


def draw_glossy_text(surface, text, font, center_pos, main_color=config.COLOR_GOLD, outline_color=(56, 22, 112), outline=4, shadow_offset=5):
    """Affiche un texte arcade avec contour épais et ombre portée."""
    cx, cy = center_pos
    shadow_surf = font.render(text, True, (24, 8, 52))
    surface.blit(shadow_surf, shadow_surf.get_rect(center=(cx, cy + shadow_offset)))

    outline_surf = font.render(text, True, outline_color)
    for dx in range(-outline, outline + 1, 2):
        for dy in range(-outline, outline + 1, 2):
            if dx != 0 or dy != 0:
                surface.blit(outline_surf, outline_surf.get_rect(center=(cx + dx, cy + dy)))

    main_surf = font.render(text, True, main_color)
    surface.blit(main_surf, main_surf.get_rect(center=(cx, cy)))


def create_logo_assets(font_title, font_sub):
    """Génère le bandeau-titre original 'ASTRO DASH / MISSION CV' avec nuages violets."""
    w, h = 620, 210
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cx = w // 2

    # Nuage violet doux derrière le titre (rappel stylistique cartoon)
    puffs = [
        (165, 115, 62, (124, 72, 206, 220)),
        (240, 92, 68, (148, 92, 232, 230)),
        (315, 86, 74, (162, 108, 242, 235)),
        (395, 96, 68, (148, 92, 232, 230)),
        (460, 118, 58, (124, 72, 206, 220)),
        (315, 128, 70, (112, 62, 192, 220)),
    ]
    for px, py, pr, color in puffs:
        pygame.draw.circle(surf, color, (px, py), pr)

    # Titre principal doré
    draw_glossy_text(
        surf,
        "ASTRO DASH",
        font_title,
        (cx, 88),
        main_color=config.COLOR_GOLD,
        outline_color=(72, 28, 138),
        outline=5,
        shadow_offset=6,
    )

    # Ruban violet sous le titre
    ribbon_rect = pygame.Rect(cx - 155, 128, 310, 44)
    left_tail = [(ribbon_rect.left - 36, ribbon_rect.top + 8), (ribbon_rect.left + 8, ribbon_rect.top + 8), (ribbon_rect.left + 8, ribbon_rect.bottom + 4), (ribbon_rect.left - 36, ribbon_rect.bottom + 4), (ribbon_rect.left - 18, ribbon_rect.centery + 4)]
    right_tail = [(ribbon_rect.right + 36, ribbon_rect.top + 8), (ribbon_rect.right - 8, ribbon_rect.top + 8), (ribbon_rect.right - 8, ribbon_rect.bottom + 4), (ribbon_rect.right + 36, ribbon_rect.bottom + 4), (ribbon_rect.right + 18, ribbon_rect.centery + 4)]
    pygame.draw.polygon(surf, (132, 52, 206), left_tail)
    pygame.draw.polygon(surf, (132, 52, 206), right_tail)
    pygame.draw.rect(surf, (168, 72, 240), ribbon_rect, border_radius=12)
    pygame.draw.rect(surf, (238, 188, 255), ribbon_rect, width=3, border_radius=12)

    sub_surf = font_sub.render("CONTROLE PAR LA MAIN", True, config.COLOR_WHITE)
    surf.blit(sub_surf, sub_surf.get_rect(center=ribbon_rect.center))

    return surf
