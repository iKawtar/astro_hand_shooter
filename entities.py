import math
import random
import pygame

import config
from assets_procedural import draw_diamond_star


class Star:
    """Étoile en parallaxe qui défile pour donner la sensation de vitesse."""

    def __init__(self, width, height, random_y=True):
        self.width = width
        self.height = height
        self.x = random.uniform(0, width)
        self.y = random.uniform(0, height) if random_y else -10
        self.speed = random.uniform(35, 165)
        self.size = random.uniform(1.5, 4.5)
        self.diamond = random.random() < 0.25
        self.twinkle_phase = random.uniform(0, math.tau)
        self.color = random.choice([
            config.COLOR_WHITE,
            (255, 224, 245),
            (196, 232, 255),
            (255, 240, 182),
        ])

    def update(self, dt, speed_mult=1.0):
        self.y += self.speed * speed_mult * dt
        self.twinkle_phase += dt * 3.8
        if self.y > self.height + 12:
            self.x = random.uniform(0, self.width)
            self.y = -12

    def draw(self, surface):
        pulse = 0.72 + 0.28 * math.sin(self.twinkle_phase)
        size = max(1, int(self.size * pulse))
        if self.diamond and size >= 2:
            draw_diamond_star(surface, self.x, self.y, size + 2, self.color)
        else:
            pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), size)


class Particle:
    """Particule d'explosion ou d'étincelle."""

    def __init__(self, x, y, color, speed_range=(60, 220), life_range=(0.25, 0.65), size_range=(2, 6)):
        angle = random.uniform(0, math.tau)
        speed = random.uniform(*speed_range)
        self.x = x
        self.y = y
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.color = color
        self.life = random.uniform(*life_range)
        self.max_life = self.life
        self.size = random.uniform(*size_range)

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.96
        self.vy *= 0.96
        self.life -= dt
        return self.life > 0

    def draw(self, surface):
        t = max(0.0, self.life / self.max_life)
        r = max(1, int(self.size * t))
        alpha = int(255 * t)
        dot = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(dot, (*self.color, alpha), (r + 1, r + 1), r)
        surface.blit(dot, (int(self.x - r - 1), int(self.y - r - 1)))


class Shockwave:
    """Onde de choc circulaire (destruction ou impact sur le bouclier)."""

    def __init__(self, x, y, color, max_radius=62, duration=0.35):
        self.x = x
        self.y = y
        self.color = color
        self.max_radius = max_radius
        self.life = duration
        self.duration = duration

    def update(self, dt):
        self.life -= dt
        return self.life > 0

    def draw(self, surface):
        t = 1.0 - max(0.0, self.life / self.duration)
        r = max(4, int(self.max_radius * t))
        alpha = int(220 * (1.0 - t))
        width = max(1, int(6 * (1.0 - t)))
        ring = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(ring, (*self.color, alpha), (r + 2, r + 2), r, width=width)
        surface.blit(ring, (int(self.x - r - 2), int(self.y - r - 2)))


class FloatingText:
    """Score ou notification flottante (+100, BOUCLIER!, RECORD!)."""

    def __init__(self, x, y, text, color, duration=0.85):
        self.x = x
        self.y = y
        self.text = text
        self.color = color
        self.life = duration
        self.duration = duration

    def update(self, dt):
        self.y -= 52 * dt
        self.life -= dt
        return self.life > 0

    def draw(self, surface, font):
        alpha = int(255 * max(0.0, self.life / self.duration))
        rendered = font.render(self.text, True, self.color)
        rendered.set_alpha(alpha)
        surface.blit(rendered, rendered.get_rect(center=(int(self.x), int(self.y))))


class Bullet:
    """Tir laser lumineux du joueur."""

    def __init__(self, x, y, color=config.COLOR_CYAN):
        self.x = x
        self.y = y
        self.color = color
        self.speed = config.BULLET_SPEED
        self.radius = 7
        self.rect = pygame.Rect(int(x - 6), int(y - 16), 12, 32)

    def update(self, dt):
        self.y -= self.speed * dt
        self.rect.center = (int(self.x), int(self.y))
        return self.y > -40

    def draw(self, surface):
        # Halo coloré
        glow = pygame.Surface((26, 46), pygame.SRCALPHA)
        pygame.draw.ellipse(glow, (*self.color, 110), (1, 1, 24, 44))
        surface.blit(glow, (int(self.x - 13), int(self.y - 23)))
        # Noyau brillant
        pygame.draw.rect(surface, self.color, (int(self.x - 4), int(self.y - 16), 8, 30), border_radius=4)
        pygame.draw.rect(surface, config.COLOR_WHITE, (int(self.x - 2), int(self.y - 14), 4, 24), border_radius=2)


class Enemy:
    """Ennemi spatial : 'meteor', 'ufo' ou 'nova' (croiseur résistant)."""

    def __init__(self, kind, x, y, speed, sprite):
        self.kind = kind
        self.x = float(x)
        self.y = float(y)
        self.base_x = float(x)
        self.speed = speed
        self.sprite = sprite
        self.age = 0.0
        self.phase = random.uniform(0, math.tau)
        self.hit_flash = 0.0

        if kind == "meteor":
            self.hp = 1
            self.points = 50
            self.rot_speed = random.uniform(-90, 90)
            self.angle = random.uniform(0, 360)
            self.radius = sprite.get_width() * 0.42
        elif kind == "ufo":
            self.hp = 1
            self.points = 100
            self.sway_amp = random.uniform(35, 78)
            self.sway_freq = random.uniform(1.6, 2.8)
            self.radius = sprite.get_width() * 0.42
        else:  # "nova"
            self.hp = 2
            self.points = 250
            self.sway_amp = random.uniform(60, 115)
            self.sway_freq = random.uniform(2.0, 3.2)
            self.radius = sprite.get_width() * 0.44

        self.rect = self.sprite.get_rect(center=(int(self.x), int(self.y)))

    def update(self, dt, screen_width):
        self.age += dt
        self.y += self.speed * dt
        if self.hit_flash > 0:
            self.hit_flash -= dt

        if self.kind == "meteor":
            self.angle += self.rot_speed * dt
        else:
            offset = math.sin(self.age * self.sway_freq + self.phase) * self.sway_amp
            self.x = max(46, min(screen_width - 46, self.base_x + offset))

        self.rect.center = (int(self.x), int(self.y))

    def hit(self):
        self.hp -= 1
        self.hit_flash = 0.12
        return self.hp <= 0

    def draw(self, surface):
        if self.kind == "ufo" or self.kind == "nova":
            # Petit faisceau tracteur sous la soucoupe
            beam_color = config.COLOR_CYAN if self.kind == "ufo" else config.COLOR_PINK
            beam = pygame.Surface((54, 48), pygame.SRCALPHA)
            pygame.draw.polygon(beam, (*beam_color, 46), [(18, 0), (36, 0), (52, 46), (2, 46)])
            surface.blit(beam, (int(self.x - 27), int(self.y + 8)))

        img = self.sprite
        if self.kind == "meteor":
            img = pygame.transform.rotate(self.sprite, self.angle)

        rect = img.get_rect(center=(int(self.x), int(self.y)))
        surface.blit(img, rect)

        if self.hit_flash > 0:
            flash = img.copy()
            flash.fill((255, 255, 255, 160), special_flags=pygame.BLEND_RGBA_ADD)
            surface.blit(flash, rect)

        # Barre de vie miniature pour les croiseurs Nova entamés
        if self.kind == "nova" and self.hp == 1:
            bw = 42
            bx = int(self.x - bw // 2)
            by = int(self.y - 34)
            pygame.draw.rect(surface, (42, 16, 72), (bx, by, bw, 6), border_radius=3)
            pygame.draw.rect(surface, config.COLOR_GOLD, (bx, by, bw // 2, 6), border_radius=3)


class Player:
    """Fusée contrôlée au clavier ou par la main."""

    def __init__(
        self,
        x,
        y,
        sprite,
        flame_color=config.COLOR_CYAN,
        shoot_cooldown=config.PLAYER_SHOOT_COOLDOWN,
        shield_duration=config.SHIELD_DURATION,
        bullet_color=config.COLOR_CYAN,
    ):
        self.x = float(x)
        self.y = float(y)
        self.prev_x = float(x)
        self.sprite = sprite
        self.flame_color = flame_color
        self.shoot_cooldown = shoot_cooldown
        self.shield_duration = shield_duration
        self.bullet_color = bullet_color
        self.tilt = 0.0
        self.radius = 25

        self.lives = config.PLAYER_LIVES
        self.shoot_timer = 0.0
        self.invuln_timer = 0.0
        self.thruster_phase = 0.0

        # État du bouclier avec temps de recharge
        self.shield_active = False
        self.shield_timer = 0.0
        self.shield_cooldown = 0.0

    def apply_ship_spec(self, sprite, flame_color, shoot_cooldown, shield_duration, bullet_color):
        """Applique l'apparence et les statistiques du vaisseau choisi."""
        self.sprite = sprite
        self.flame_color = flame_color
        self.shoot_cooldown = shoot_cooldown
        self.shield_duration = shield_duration
        self.bullet_color = bullet_color

    def reset(self, x, y):
        self.x = float(x)
        self.y = float(y)
        self.prev_x = float(x)
        self.tilt = 0.0
        self.lives = config.PLAYER_LIVES
        self.shoot_timer = 0.0
        self.invuln_timer = 0.0
        self.shield_active = False
        self.shield_timer = 0.0
        self.shield_cooldown = 0.0

    def update(self, dt):
        self.thruster_phase += dt * 28.0
        if self.shoot_timer > 0:
            self.shoot_timer = max(0.0, self.shoot_timer - dt)
        if self.invuln_timer > 0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)

        if self.shield_active:
            self.shield_timer -= dt
            if self.shield_timer <= 0:
                self.shield_active = False
                self.shield_timer = 0.0
                self.shield_cooldown = config.SHIELD_COOLDOWN
        elif self.shield_cooldown > 0:
            self.shield_cooldown = max(0.0, self.shield_cooldown - dt)

        # Inclinaison visuelle fluide selon la vitesse horizontale
        vx = (self.x - self.prev_x) / max(dt, 1e-4)
        target_tilt = max(-18.0, min(18.0, -vx * 0.032))
        self.tilt += (target_tilt - self.tilt) * min(1.0, dt * 12.0)
        self.prev_x = self.x

    def clamp(self, screen_width, screen_height):
        self.x = max(config.PLAYER_MARGIN_X, min(screen_width - config.PLAYER_MARGIN_X, self.x))
        self.y = max(config.PLAYER_MARGIN_Y + 40, min(screen_height - config.PLAYER_MARGIN_Y, self.y))

    def move_keyboard(self, dx, dy, dt, screen_width, screen_height):
        if dx != 0 and dy != 0:
            inv = 1.0 / math.sqrt(2.0)
            dx *= inv
            dy *= inv
        self.x += dx * config.PLAYER_SPEED * dt
        self.y += dy * config.PLAYER_SPEED * dt
        self.clamp(screen_width, screen_height)

    def set_normalized_position(self, nx, ny, screen_width, screen_height):
        """Place le vaisseau à partir des coordonnées normalisées [0, 1] de la main.

        Respecte config.PLAYER_MOVE_AXIS ('horizontal', 'vertical' ou 'free').
        """
        axis = config.PLAYER_MOVE_AXIS
        if axis == "horizontal":
            self.x = config.PLAYER_MARGIN_X + nx * (screen_width - 2 * config.PLAYER_MARGIN_X)
            self.y = screen_height - config.PLAYER_FIXED_Y_OFFSET
        elif axis == "vertical":
            self.x = screen_width * config.PLAYER_FIXED_X_RATIO
            self.y = (config.PLAYER_MARGIN_Y + 40) + ny * (
                screen_height - 2 * config.PLAYER_MARGIN_Y - 40
            )
        else:
            self.x = config.PLAYER_MARGIN_X + nx * (screen_width - 2 * config.PLAYER_MARGIN_X)
            self.y = (config.PLAYER_MARGIN_Y + 40) + ny * (
                screen_height - 2 * config.PLAYER_MARGIN_Y - 40
            )
        self.clamp(screen_width, screen_height)

    def can_shoot(self):
        return self.shoot_timer <= 0.0

    def trigger_shoot(self):
        self.shoot_timer = self.shoot_cooldown
        return Bullet(self.x, self.y - 34, color=self.bullet_color)

    def try_activate_shield(self):
        """Active le bouclier si disponible. Retourne True si activé à cet instant."""
        if not self.shield_active and self.shield_cooldown <= 0.0:
            self.shield_active = True
            self.shield_timer = self.shield_duration
            return True
        return False

    def take_damage(self):
        """Inflige un dégât si non protégé. Retourne True si une vie a été perdue."""
        if self.shield_active or self.invuln_timer > 0.0:
            return False
        self.lives -= 1
        self.invuln_timer = config.PLAYER_INVULN_DURATION
        return True

    def draw(self, surface):
        # Clignotement pendant l'invulnérabilité post-impact
        if self.invuln_timer > 0 and int(self.invuln_timer * 14) % 2 == 0:
            return

        # Flamme du réacteur animée
        flame_len = 24 + math.sin(self.thruster_phase) * 9
        flame_surf = pygame.Surface((46, 60), pygame.SRCALPHA)
        pygame.draw.polygon(
            flame_surf,
            (*self.flame_color, 175),
            [(9, 0), (37, 0), (23, int(flame_len + 18))],
        )
        pygame.draw.polygon(
            flame_surf,
            (*config.COLOR_WHITE, 235),
            [(16, 0), (30, 0), (23, int(flame_len + 4))],
        )
        rotated_flame = pygame.transform.rotate(flame_surf, self.tilt)
        offset_x = math.sin(math.radians(self.tilt)) * 34
        offset_y = math.cos(math.radians(self.tilt)) * 38
        surface.blit(
            rotated_flame,
            rotated_flame.get_rect(center=(int(self.x + offset_x), int(self.y + offset_y))),
        )

        # Fusée inclinée
        rotated = pygame.transform.rotate(self.sprite, self.tilt)
        surface.blit(rotated, rotated.get_rect(center=(int(self.x), int(self.y))))

        # Bulle de bouclier énergétique
        if self.shield_active:
            pulse = 1.0 + 0.06 * math.sin(self.thruster_phase * 0.45)
            r = int(52 * pulse)
            shield = pygame.Surface((r * 2 + 12, r * 2 + 12), pygame.SRCALPHA)
            c = r + 6
            pygame.draw.circle(shield, (*config.COLOR_CYAN, 48), (c, c), r)
            pygame.draw.circle(shield, (*config.COLOR_CYAN, 210), (c, c), r, width=4)
            pygame.draw.circle(shield, (*config.COLOR_WHITE, 175), (c, c), r - 5, width=2)
            # Reflet en arc
            pygame.draw.arc(
                shield,
                (*config.COLOR_WHITE, 230),
                (c - r + 10, c - r + 10, (r - 10) * 2, (r - 10) * 2),
                math.radians(110),
                math.radians(165),
                4,
            )
            surface.blit(shield, (int(self.x - c), int(self.y - c)))
