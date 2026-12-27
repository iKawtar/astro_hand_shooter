import json
import math
import random
import pygame

import config
from assets_procedural import (
    create_corner_clouds,
    create_interceptor_sprite,
    create_logo_assets,
    create_meteor_sprite,
    create_moon_horizon,
    create_phoenix_sprite,
    create_planet_sprite,
    create_rocket_sprite,
    create_space_background,
    create_ufo_sprite,
    draw_glossy_text,
)
from entities import Enemy, FloatingText, Particle, Player, Shockwave, Star


STATE_MENU = "MENU"
STATE_SHIP_SELECT = "SHIP_SELECT"
STATE_PLAYING = "PLAYING"
STATE_PAUSED = "PAUSED"
STATE_GAME_OVER = "GAME_OVER"


def load_highscore():
    """Charge le meilleur score depuis highscore.json."""
    try:
        if config.HIGHSCORE_FILE.exists():
            data = json.loads(config.HIGHSCORE_FILE.read_text(encoding="utf-8"))
            return int(data.get("highscore", 0))
    except (OSError, ValueError, TypeError):
        pass
    return 0


def save_highscore(score):
    """Enregistre le meilleur score dans highscore.json."""
    try:
        config.HIGHSCORE_FILE.write_text(
            json.dumps({"highscore": int(score)}, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass


def _pick_font(size, bold=True):
    """Sélectionne une police lisible multiplateforme avec repli automatique."""
    candidates = ["Segoe UI", "Trebuchet MS", "Verdana", "DejaVu Sans", "Arial"]
    return pygame.font.SysFont(candidates, size, bold=bold)


class AstroDashGame:
    """Jeu arcade spatial contrôlable au clavier et/ou par la main (MediaPipe)."""

    def __init__(self, hand_tracker=None, show_camera_window=True):
        pygame.init()
        pygame.display.set_caption(config.GAME_TITLE)

        self.screen = pygame.display.set_mode((config.SCREEN_WIDTH, config.SCREEN_HEIGHT))
        self.clock = pygame.time.Clock()
        self.hand_tracker = hand_tracker
        self.show_camera_window = show_camera_window and hand_tracker is not None

        # Polices
        self.font_title = _pick_font(62, bold=True)
        self.font_h1 = _pick_font(44, bold=True)
        self.font_sub = _pick_font(20, bold=True)
        self.font_ui = _pick_font(20, bold=True)
        self.font_small = _pick_font(16, bold=False)
        self.font_small_bold = _pick_font(16, bold=True)
        self.font_float = _pick_font(20, bold=True)

        # Graphismes procéduraux précalculés pour garder 60 FPS constants
        self.background = create_space_background(config.SCREEN_WIDTH, config.SCREEN_HEIGHT)
        self.corner_clouds = create_corner_clouds(config.SCREEN_WIDTH, config.SCREEN_HEIGHT)
        self.moon_horizon = create_moon_horizon(config.SCREEN_WIDTH, config.SCREEN_HEIGHT)
        self.logo = create_logo_assets(self.font_title, self.font_sub)

        self.planet_left = create_planet_sprite(
            74, (148, 62, 198), (255, 198, 128), (255, 170, 232), ringed=False
        )
        self.planet_right = create_planet_sprite(
            68, (186, 78, 232), (104, 62, 196), (255, 192, 248), ringed=False
        )
        self.planet_ringed_small = create_planet_sprite(
            26, (255, 138, 92), (255, 196, 132), (255, 224, 180), ringed=True
        )
        self.planet_ringed_pink = create_planet_sprite(
            22, (238, 72, 162), (255, 146, 198), (255, 200, 228), ringed=True
        )

        self.rocket_sprite = create_rocket_sprite()
        self.interceptor_sprite = create_interceptor_sprite()
        self.phoenix_sprite = create_phoenix_sprite()
        self.ufo_sprite = create_ufo_sprite(
            config.COLOR_CYAN_DARK, config.COLOR_CYAN, config.COLOR_GOLD
        )
        self.nova_sprite = create_ufo_sprite(
            (176, 46, 154), config.COLOR_PINK, config.COLOR_GOLD
        )
        self.meteor_sprites = [create_meteor_sprite(s) for s in (44, 56, 66)]

        # Catalogue de 3 vaisseaux sélectionnables avant de jouer (carrousel glissant)
        self.ships = [
            {
                "name": "NOVA",
                "trait": "Équilibré",
                "fire_rating": 0.72,
                "shield_rating": 0.72,
                "sprite": self.rocket_sprite,
                "flame_color": config.COLOR_CYAN,
                "bullet_color": config.COLOR_CYAN,
                "shoot_cooldown": config.PLAYER_SHOOT_COOLDOWN,
                "shield_duration": config.SHIELD_DURATION,
            },
            {
                "name": "ÉCLAIR",
                "trait": "Tir rapide",
                "fire_rating": 1.0,
                "shield_rating": 0.56,
                "sprite": self.interceptor_sprite,
                "flame_color": config.COLOR_GOLD,
                "bullet_color": config.COLOR_GOLD,
                "shoot_cooldown": 0.16,
                "shield_duration": 2.1,
            },
            {
                "name": "PHÉNIX",
                "trait": "Bouclier +",
                "fire_rating": 0.62,
                "shield_rating": 1.0,
                "sprite": self.phoenix_sprite,
                "flame_color": config.COLOR_PINK,
                "bullet_color": config.COLOR_PINK,
                "shoot_cooldown": 0.24,
                "shield_duration": 3.4,
            },
        ]
        self.selected_ship_idx = 0
        self.carousel_pos = 0.0
        self.select_hold_time = 0.0
        self.select_fist_armed = False
        self.ship_card_rects = [pygame.Rect(0, 0, 210, 250) for _ in self.ships]
        self.next_btn_rect = pygame.Rect(
            config.SCREEN_WIDTH // 2 - 140, config.SCREEN_HEIGHT - 122, 280, 56
        )
        self.play_btn_rect = pygame.Rect(
            config.SCREEN_WIDTH // 2 - 140, config.SCREEN_HEIGHT - 112, 280, 54
        )
        self.back_btn_rect = pygame.Rect(28, 24, 138, 42)
        self.switch_ship_btn_rect = pygame.Rect(
            config.SCREEN_WIDTH // 2 - 155, config.SCREEN_HEIGHT - 170, 310, 42
        )

        # Étoiles en parallaxe
        self.stars = [Star(config.SCREEN_WIDTH, config.SCREEN_HEIGHT) for _ in range(52)]

        # État du jeu
        self.state = STATE_MENU
        self.player = Player(
            config.SCREEN_WIDTH // 2,
            config.SCREEN_HEIGHT - config.PLAYER_FIXED_Y_OFFSET,
            self.rocket_sprite,
        )
        self._apply_selected_ship()
        self.bullets = []
        self.enemies = []
        self.particles = []
        self.shockwaves = []
        self.floating_texts = []

        self.score = 0
        self.highscore = load_highscore()
        self.new_record_announced = False
        self.spawn_timer = 0.0
        self.menu_time = 0.0
        self.screen_shake = 0.0
        self.start_btn_rect = pygame.Rect(
            config.SCREEN_WIDTH // 2 - 135, config.SCREEN_HEIGHT - 104, 270, 52
        )

        # Dernier état connu de la main (lu sans bloquer depuis le thread vision)
        self.hand_state = None
        self.camera_window_created = False

    def open_ship_select(self):
        """Ouvre l'écran de sélection de vaisseau (glisser la main + poing fermé)."""
        self.carousel_pos = float(self.selected_ship_idx)
        self.select_hold_time = 0.0
        # Attend que la main soit ouverte une fois avant d'armer la validation par poing
        self.select_fist_armed = not bool(self.hand_state and self.hand_state.is_fist)
        self.state = STATE_SHIP_SELECT

    def _apply_selected_ship(self):
        spec = self.ships[self.selected_ship_idx]
        self.player.apply_ship_spec(
            sprite=spec["sprite"],
            flame_color=spec["flame_color"],
            shoot_cooldown=spec["shoot_cooldown"],
            shield_duration=spec["shield_duration"],
            bullet_color=spec["bullet_color"],
        )

    def start_new_game(self):
        """Réinitialise toutes les entités pour lancer une nouvelle partie."""
        self._apply_selected_ship()
        if config.PLAYER_MOVE_AXIS == "vertical":
            start_x = int(config.SCREEN_WIDTH * config.PLAYER_FIXED_X_RATIO)
            start_y = config.SCREEN_HEIGHT // 2
        else:
            start_x = config.SCREEN_WIDTH // 2
            start_y = config.SCREEN_HEIGHT - config.PLAYER_FIXED_Y_OFFSET
        self.player.reset(start_x, start_y)
        self.bullets.clear()
        self.enemies.clear()
        self.particles.clear()
        self.shockwaves.clear()
        self.floating_texts.clear()
        self.score = 0
        self.new_record_announced = False
        self.spawn_timer = 0.35
        self.screen_shake = 0.0
        self.state = STATE_PLAYING

    def toggle_pause(self):
        if self.state == STATE_PLAYING:
            self.state = STATE_PAUSED
        elif self.state == STATE_PAUSED:
            self.state = STATE_PLAYING

    def _difficulty_level(self):
        return self.score // config.DIFFICULTY_SCORE_STEP

    def _spawn_enemy(self):
        level = self._difficulty_level()
        speed = config.ENEMY_BASE_SPEED + level * config.ENEMY_SPEED_STEP
        x = random.randint(58, config.SCREEN_WIDTH - 58)
        roll = random.random()

        if self.score >= 300 and roll < 0.22:
            enemy = Enemy("nova", x, -46, speed * 1.12, self.nova_sprite)
        elif roll < 0.62:
            enemy = Enemy("ufo", x, -42, speed * random.uniform(0.95, 1.15), self.ufo_sprite)
        else:
            sprite = random.choice(self.meteor_sprites)
            enemy = Enemy("meteor", x, -46, speed * random.uniform(1.0, 1.28), sprite)
        self.enemies.append(enemy)

    def _spawn_explosion(self, x, y, colors, count=18, wave_color=None):
        for _ in range(count):
            self.particles.append(Particle(x, y, random.choice(colors)))
        if wave_color:
            self.shockwaves.append(Shockwave(x, y, wave_color))

    def _handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if self.state == STATE_PLAYING:
                        self.state = STATE_PAUSED
                    elif self.state == STATE_PAUSED:
                        self.state = STATE_PLAYING
                    elif self.state == STATE_SHIP_SELECT:
                        self.state = STATE_MENU
                    else:
                        return False

                elif event.key == pygame.K_p:
                    if self.state in (STATE_PLAYING, STATE_PAUSED):
                        self.toggle_pause()

                elif event.key in (pygame.K_LEFT, pygame.K_a) and self.state == STATE_SHIP_SELECT:
                    self.selected_ship_idx = (self.selected_ship_idx - 1) % len(self.ships)

                elif event.key in (pygame.K_RIGHT, pygame.K_d) and self.state == STATE_SHIP_SELECT:
                    self.selected_ship_idx = (self.selected_ship_idx + 1) % len(self.ships)

                elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3) and self.state == STATE_SHIP_SELECT:
                    self.selected_ship_idx = event.key - pygame.K_1

                elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    if self.state == STATE_MENU:
                        self.open_ship_select()
                    elif self.state == STATE_SHIP_SELECT:
                        self.start_new_game()
                    elif self.state == STATE_GAME_OVER and event.key == pygame.K_RETURN:
                        self.start_new_game()

                elif event.key == pygame.K_r and self.state == STATE_GAME_OVER:
                    self.start_new_game()

                elif event.key == pygame.K_v and self.state == STATE_GAME_OVER:
                    self.open_ship_select()

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.state == STATE_MENU:
                    if self.next_btn_rect.collidepoint(event.pos):
                        self.open_ship_select()
                elif self.state == STATE_SHIP_SELECT:
                    if self.back_btn_rect.collidepoint(event.pos):
                        self.state = STATE_MENU
                    elif self.play_btn_rect.collidepoint(event.pos):
                        self.start_new_game()
                    else:
                        for idx, rect in enumerate(self.ship_card_rects):
                            if rect.collidepoint(event.pos):
                                if idx == self.selected_ship_idx:
                                    self.start_new_game()
                                else:
                                    self.selected_ship_idx = idx
                                break
                elif self.state == STATE_GAME_OVER:
                    if self.switch_ship_btn_rect.collidepoint(event.pos):
                        self.open_ship_select()
                    elif self.start_btn_rect.collidepoint(event.pos):
                        self.start_new_game()
        return True

    def _poll_hand_tracker(self):
        """Lit l'état le plus récent depuis le thread vision et rafraîchit la fenêtre caméra."""
        if self.hand_tracker is None:
            return True

        self.hand_state = self.hand_tracker.get_state()

        # Bascule pause / reprise lorsque le signe L a été maintenu 1,2 s
        if self.hand_tracker.consume_pause_toggle():
            if self.state in (STATE_PLAYING, STATE_PAUSED):
                self.toggle_pause()

        # Démarrage / redémarrage avec le pouce levé (poing fermé + pouce vers le haut)
        if self.hand_tracker.consume_restart_trigger():
            if self.state == STATE_MENU:
                self.open_ship_select()
            elif self.state == STATE_GAME_OVER:
                self.start_new_game()

        # Affichage de la petite fenêtre caméra depuis le thread principal (fiable sous Windows)
        if self.show_camera_window:
            frame = self.hand_tracker.get_preview_frame()
            if frame is not None:
                import cv2

                if not self.camera_window_created:
                    cv2.namedWindow(config.PREVIEW_WINDOW_NAME, cv2.WINDOW_NORMAL)
                    cv2.resizeWindow(
                        config.PREVIEW_WINDOW_NAME,
                        config.PREVIEW_WIDTH,
                        config.PREVIEW_HEIGHT,
                    )
                    self.camera_window_created = True
                cv2.imshow(config.PREVIEW_WINDOW_NAME, frame)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    return False
        return True

    def _update_playing(self, dt):
        keys = pygame.key.get_pressed()

        # --- Contrôle au clavier (toujours actif en secours, même verrou d'axe) ---
        dx = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        dy = (keys[pygame.K_DOWN] or keys[pygame.K_s]) - (keys[pygame.K_UP] or keys[pygame.K_w])
        if config.PLAYER_MOVE_AXIS == "horizontal":
            dy = 0
        elif config.PLAYER_MOVE_AXIS == "vertical":
            dx = 0
        keyboard_moving = dx != 0 or dy != 0

        if keyboard_moving:
            self.player.move_keyboard(dx, dy, dt, config.SCREEN_WIDTH, config.SCREEN_HEIGHT)
        elif self.hand_state and self.hand_state.hand_detected:
            # --- Contrôle par la main (position miroir déjà lissée dans hand_tracker) ---
            self.player.set_normalized_position(
                self.hand_state.x,
                self.hand_state.y,
                config.SCREEN_WIDTH,
                config.SCREEN_HEIGHT,
            )

        # Tir : espace (clavier) ou pincement pouce-index (main)
        hand_shooting = bool(self.hand_state and self.hand_state.is_pinching)
        if (keys[pygame.K_SPACE] or hand_shooting) and self.player.can_shoot():
            self.bullets.append(self.player.trigger_shoot())

        # Bouclier : Shift / B (clavier) ou poing fermé (main)
        hand_shield = bool(self.hand_state and self.hand_state.is_fist)
        if keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT] or keys[pygame.K_b] or hand_shield:
            if self.player.try_activate_shield():
                self.shockwaves.append(Shockwave(self.player.x, self.player.y, config.COLOR_CYAN, 74, 0.35))
                self.floating_texts.append(
                    FloatingText(self.player.x, self.player.y - 54, "BOUCLIER !", config.COLOR_CYAN)
                )

        self.player.update(dt)

        # Apparition des ennemis (de plus en plus rapide)
        self.spawn_timer -= dt
        if self.spawn_timer <= 0:
            self._spawn_enemy()
            level = self._difficulty_level()
            interval = max(
                config.ENEMY_SPAWN_INTERVAL_MIN,
                config.ENEMY_SPAWN_INTERVAL_START - level * 0.09,
            )
            self.spawn_timer = interval * random.uniform(0.85, 1.15)

        # Projectiles
        self.bullets = [b for b in self.bullets if b.update(dt)]

        # Ennemis & collisions
        alive_enemies = []
        for enemy in self.enemies:
            enemy.update(dt, config.SCREEN_WIDTH)
            destroyed = False

            # Collision balle <-> ennemi
            for bullet in list(self.bullets):
                if enemy.rect.colliderect(bullet.rect):
                    self.bullets.remove(bullet)
                    if enemy.hit():
                        destroyed = True
                        self.score += enemy.points
                        palette = (
                            [config.COLOR_GOLD, config.COLOR_PINK, config.COLOR_WHITE]
                            if enemy.kind == "nova"
                            else [config.COLOR_CYAN, config.COLOR_GOLD, config.COLOR_WHITE]
                            if enemy.kind == "ufo"
                            else [config.COLOR_VIOLET, config.COLOR_PINK, config.COLOR_GOLD]
                        )
                        self._spawn_explosion(enemy.x, enemy.y, palette, 20, palette[0])
                        self.floating_texts.append(
                            FloatingText(enemy.x, enemy.y - 14, f"+{enemy.points}", config.COLOR_GOLD)
                        )
                        if self.score > self.highscore:
                            self.highscore = self.score
                            save_highscore(self.highscore)
                            if not self.new_record_announced:
                                self.new_record_announced = True
                                self.floating_texts.append(
                                    FloatingText(
                                        config.SCREEN_WIDTH // 2,
                                        110,
                                        "NOUVEAU RECORD !",
                                        config.COLOR_GOLD,
                                        duration=1.3,
                                    )
                                )
                    else:
                        self._spawn_explosion(bullet.x, bullet.y, [config.COLOR_WHITE, config.COLOR_GOLD], 6)
                    break

            if destroyed:
                continue

            # Collision ennemi <-> joueur
            dist = math.hypot(enemy.x - self.player.x, enemy.y - self.player.y)
            if dist < enemy.radius + self.player.radius:
                if self.player.shield_active:
                    self._spawn_explosion(
                        enemy.x, enemy.y, [config.COLOR_CYAN, config.COLOR_WHITE], 16, config.COLOR_CYAN
                    )
                    self.score += enemy.points // 2
                    self.floating_texts.append(
                        FloatingText(enemy.x, enemy.y - 12, f"+{enemy.points // 2}", config.COLOR_CYAN)
                    )
                    continue
                if self.player.take_damage():
                    self.screen_shake = 0.28
                    self._spawn_explosion(
                        self.player.x,
                        self.player.y,
                        [config.COLOR_RED, config.COLOR_ORANGE, config.COLOR_WHITE],
                        24,
                        config.COLOR_RED,
                    )
                    if self.player.lives <= 0:
                        if self.score > self.highscore:
                            self.highscore = self.score
                            save_highscore(self.highscore)
                        self.state = STATE_GAME_OVER
                    continue

            if enemy.y < config.SCREEN_HEIGHT + 80:
                alive_enemies.append(enemy)

        self.enemies = alive_enemies

    def _update(self, dt):
        self.menu_time += dt
        speed_mult = 1.0 if self.state == STATE_PLAYING else 0.35
        if self.state != STATE_PAUSED:
            for star in self.stars:
                star.update(dt, speed_mult=speed_mult)

        if self.screen_shake > 0:
            self.screen_shake = max(0.0, self.screen_shake - dt)

        if self.state == STATE_PLAYING:
            self._update_playing(dt)
        elif self.state == STATE_SHIP_SELECT:
            self._update_ship_select(dt)

        if self.state != STATE_PAUSED:
            self.particles = [p for p in self.particles if p.update(dt)]
            self.shockwaves = [w for w in self.shockwaves if w.update(dt)]
            self.floating_texts = [t for t in self.floating_texts if t.update(dt)]

    def _update_ship_select(self, dt):
        """Carrousel glissant piloté par la main + validation par poing fermé.

        Gèle le carrousel dès que la main commence à se fermer (folded_count >= 3)
        afin que le léger mouvement en fermant le poing ne change jamais de vaisseau.
        """
        max_idx = len(self.ships) - 1
        if self.hand_state and self.hand_state.hand_detected:
            is_curling = self.hand_state.folded_count >= 3
            if not self.hand_state.is_fist:
                if not is_curling:
                    self.select_fist_armed = True
                    target_pos = max(0.0, min(float(max_idx), self.hand_state.x * max_idx))
                    self.carousel_pos += (target_pos - self.carousel_pos) * min(1.0, dt * 5.5)
                    # Hystérésis renforcée autour de 0.5 et 1.5
                    if abs(self.carousel_pos - self.selected_ship_idx) > 0.62:
                        self.selected_ship_idx = max(0, min(max_idx, round(self.carousel_pos)))
                else:
                    # Main en train de se fermer : verrouille la carte choisie
                    self.carousel_pos += (self.selected_ship_idx - self.carousel_pos) * min(1.0, dt * 10.0)
                # Décroissance douce au lieu de remise à zéro brutale si 1 frame clignote
                self.select_hold_time = max(0.0, self.select_hold_time - dt * 1.5)
            elif self.select_fist_armed:
                self.carousel_pos += (self.selected_ship_idx - self.carousel_pos) * min(1.0, dt * 10.0)
                self.select_hold_time += dt
                if self.select_hold_time >= config.SELECT_CONFIRM_SECONDS:
                    self.start_new_game()
        else:
            self.select_hold_time = 0.0
            self.select_fist_armed = True
            self.carousel_pos += (self.selected_ship_idx - self.carousel_pos) * min(1.0, dt * 10.0)

    def _draw_scenery(self, target, show_horizon=False):
        target.blit(self.background, (0, 0))
        for star in self.stars:
            star.draw(target)

        # Planètes flottantes légèrement animées
        bob = math.sin(self.menu_time * 0.9) * 8
        target.blit(self.planet_ringed_small, (125, 365 + int(bob * 0.6)))
        target.blit(self.planet_ringed_pink, (config.SCREEN_WIDTH - 210, 385 - int(bob * 0.6)))

        if show_horizon:
            target.blit(self.planet_left, (-68, 148 + int(bob)))
            target.blit(self.planet_right, (config.SCREEN_WIDTH - 148, 128 - int(bob)))
            target.blit(self.moon_horizon, (0, 0))
            target.blit(self.corner_clouds, (0, 0))
        else:
            # Plus discret en partie pour garder une excellente lisibilité
            clouds = self.corner_clouds.copy()
            clouds.set_alpha(95)
            target.blit(clouds, (0, 0))

    def _draw_button(self, surface, rect, label, accent=config.COLOR_PINK):
        hovered = rect.collidepoint(pygame.mouse.get_pos())
        fill = (min(255, accent[0] + 24), min(255, accent[1] + 24), min(255, accent[2] + 24)) if hovered else accent
        # Ombre
        pygame.draw.rect(surface, (42, 14, 88), rect.move(0, 6), border_radius=28)
        pygame.draw.rect(surface, fill, rect, border_radius=28)
        pygame.draw.rect(surface, config.COLOR_WHITE, rect, width=3, border_radius=28)
        text_surf = self.font_ui.render(label, True, config.COLOR_WHITE)
        surface.blit(text_surf, text_surf.get_rect(center=rect.center))

    def _draw_hud(self, surface):
        # Bandeau supérieur semi-transparent
        bar = pygame.Surface((config.SCREEN_WIDTH - 28, 52), pygame.SRCALPHA)
        pygame.draw.rect(bar, config.COLOR_PANEL_BG, (0, 0, bar.get_width(), 52), border_radius=16)
        pygame.draw.rect(bar, (*config.COLOR_VIOLET, 130), (0, 0, bar.get_width(), 52), width=2, border_radius=16)
        surface.blit(bar, (14, 12))

        # Score & Record (espacés proprement sans chevauchement)
        score_txt = self.font_ui.render(f"SCORE : {self.score}", True, config.COLOR_GOLD)
        high_txt = self.font_small_bold.render(f"RECORD : {self.highscore}", True, config.COLOR_SOFT_WHITE)
        level_txt = self.font_small_bold.render(f"VAGUE {self._difficulty_level() + 1}", True, config.COLOR_CYAN)
        surface.blit(score_txt, (32, 24))
        surface.blit(high_txt, (205, 28))
        surface.blit(level_txt, (365, 28))

        # Jauge de bouclier
        gauge_x, gauge_y, gauge_w, gauge_h = 595, 29, 150, 16
        lbl = self.font_small_bold.render("BOUCLIER", True, config.COLOR_CYAN)
        surface.blit(lbl, (gauge_x - 88, 27))
        pygame.draw.rect(surface, (46, 22, 88), (gauge_x, gauge_y, gauge_w, gauge_h), border_radius=8)

        if self.player.shield_active:
            ratio = self.player.shield_timer / max(0.1, self.player.shield_duration)
            color = config.COLOR_CYAN
        elif self.player.shield_cooldown > 0:
            ratio = 1.0 - (self.player.shield_cooldown / config.SHIELD_COOLDOWN)
            color = config.COLOR_VIOLET
        else:
            ratio = 1.0
            color = config.COLOR_GREEN

        fill_w = max(0, int((gauge_w - 4) * ratio))
        if fill_w > 0:
            pygame.draw.rect(surface, color, (gauge_x + 2, gauge_y + 2, fill_w, gauge_h - 4), border_radius=6)
        pygame.draw.rect(surface, config.COLOR_WHITE, (gauge_x, gauge_y, gauge_w, gauge_h), width=2, border_radius=8)

        # Vies (cœurs / cristaux roses)
        for i in range(config.PLAYER_LIVES):
            cx = config.SCREEN_WIDTH - 44 - i * 32
            cy = 38
            color = config.COLOR_PINK if i < self.player.lives else (78, 48, 118)
            pts = [(cx, cy + 9), (cx - 10, cy - 1), (cx - 5, cy - 9), (cx, cy - 3), (cx + 5, cy - 9), (cx + 10, cy - 1)]
            pygame.draw.polygon(surface, color, pts)
            if i < self.player.lives:
                pygame.draw.polygon(surface, config.COLOR_WHITE, pts, width=1)

        # Badge mode de contrôle + barre de progression du signe L (1,2 s)
        if self.hand_state and self.hand_state.hand_detected:
            badge_text = f"MAIN : {self.hand_state.gesture_label}"
            badge_color = config.COLOR_GREEN
        elif self.hand_tracker is not None:
            badge_text = "MAIN : AUCUNE (clavier actif)"
            badge_color = config.COLOR_ORANGE
        else:
            badge_text = "MODE CLAVIER (--no-camera)"
            badge_color = config.COLOR_SOFT_WHITE

        badge_surf = self.font_small_bold.render(badge_text, True, badge_color)
        surface.blit(badge_surf, (24, config.SCREEN_HEIGHT - 30))

        # Barre de maintien du signe L pour la pause
        if self.hand_state and self.hand_state.pause_progress > 0.01:
            pw, ph = 240, 16
            px = config.SCREEN_WIDTH // 2 - pw // 2
            py = 76
            txt = "MAINTIENS SIGNE L : PAUSE" if self.state == STATE_PLAYING else "MAINTIENS SIGNE L : REPRISE"
            t_surf = self.font_small_bold.render(txt, True, config.COLOR_GOLD)
            surface.blit(t_surf, t_surf.get_rect(center=(config.SCREEN_WIDTH // 2, py - 12)))
            pygame.draw.rect(surface, (36, 16, 72), (px, py, pw, ph), border_radius=8)
            pygame.draw.rect(
                surface,
                config.COLOR_GOLD,
                (px + 2, py + 2, int((pw - 4) * min(1.0, self.hand_state.pause_progress)), ph - 4),
                border_radius=6,
            )
            pygame.draw.rect(surface, config.COLOR_WHITE, (px, py, pw, ph), width=2, border_radius=8)

    def _draw_menu(self, surface):
        """Page 1 : présentation claire du jeu et des contrôles -> bouton SUIVANT."""
        self._draw_scenery(surface, show_horizon=True)

        # Logo original centré
        bob = math.sin(self.menu_time * 2.0) * 6
        surface.blit(self.logo, self.logo.get_rect(center=(config.SCREEN_WIDTH // 2, 134 + int(bob))))

        # Fusée et OVNI décoratifs autour du logo
        r_img = pygame.transform.rotate(self.rocket_sprite, -22)
        surface.blit(r_img, r_img.get_rect(center=(165, 118 + int(bob * 1.3))))
        u_img = pygame.transform.rotate(self.ufo_sprite, 12)
        surface.blit(u_img, u_img.get_rect(center=(config.SCREEN_WIDTH - 160, 128 - int(bob * 1.3))))

        # Panneau d'instructions compact
        panel = pygame.Surface((680, 198), pygame.SRCALPHA)
        pygame.draw.rect(panel, config.COLOR_PANEL_BG, (0, 0, 680, 198), border_radius=24)
        pygame.draw.rect(panel, (*config.COLOR_CYAN, 175), (0, 0, 680, 198), width=2, border_radius=24)
        surface.blit(panel, (config.SCREEN_WIDTH // 2 - 340, 260))

        lines = [
            ("GESTES (main en miroir)", config.COLOR_GOLD, True),
            ("Main gauche / droite  →  Piloter la fusée (glisser pour choisir)", config.COLOR_SOFT_WHITE, False),
            ("Pincer pouce + index  →  Tirer", config.COLOR_CYAN, False),
            ("Poing fermé  →  Bouclier en jeu / Valider le vaisseau", config.COLOR_GREEN, False),
            ("Signe L (1.2s)  →  Pause / Reprise   ·   Pouce haut  →  Suivant / Rejouer", config.COLOR_PINK, False),
            ("CLAVIER : ←/→ · Espace (tir) · Shift/B (bouclier) · P (pause) · Entrée", config.COLOR_SOFT_WHITE, False),
        ]
        y = 286
        for text, color, is_header in lines:
            font = self.font_small_bold if is_header else self.font_small
            rendered = font.render(text, True, color)
            surface.blit(rendered, rendered.get_rect(center=(config.SCREEN_WIDTH // 2, y)))
            y += 28

        # Meilleur score + bouton SUIVANT
        rec = self.font_ui.render(f"MEILLEUR SCORE : {self.highscore}", True, config.COLOR_GOLD)
        surface.blit(rec, rec.get_rect(center=(config.SCREEN_WIDTH // 2, 488)))

        self._draw_button(surface, self.next_btn_rect, "SUIVANT  (ENTRÉE)", config.COLOR_PINK)

        if self.hand_state and self.hand_state.restart_progress > 0.01:
            self._draw_hold_bar(
                surface,
                config.SCREEN_WIDTH // 2,
                config.SCREEN_HEIGHT - 36,
                "MAINTIENS POUCE HAUT : SUIVANT",
                self.hand_state.restart_progress,
                config.COLOR_GREEN,
            )
        else:
            hint = self.font_small.render(
                "Pouce levé, ENTRÉE ou clique sur SUIVANT pour choisir ton vaisseau",
                True,
                config.COLOR_SOFT_WHITE,
            )
            surface.blit(hint, hint.get_rect(center=(config.SCREEN_WIDTH // 2, config.SCREEN_HEIGHT - 34)))

    def _draw_ship_select(self, surface):
        """Page 2 : carrousel glissant contrôlé par la main (poing fermé = valider & jouer)."""
        self._draw_scenery(surface, show_horizon=True)

        # Bouton Retour
        self._draw_button(surface, self.back_btn_rect, "← RETOUR", config.COLOR_VIOLET)

        draw_glossy_text(
            surface,
            "CHOISIS TON VAISSEAU",
            self.font_h1,
            (config.SCREEN_WIDTH // 2, 92),
            main_color=config.COLOR_GOLD,
            outline_color=(68, 24, 128),
            outline=4,
        )

        # Sous-titre dynamique selon le mode de contrôle
        if self.hand_state and self.hand_state.hand_detected:
            sub_txt = "Glisse la main gauche / droite · Ferme le poing pour jouer !"
            sub_col = config.COLOR_CYAN
        else:
            sub_txt = "Glisse la main devant la caméra (ou ← / → / clic) · Poing fermé pour jouer"
            sub_col = config.COLOR_SOFT_WHITE
        sub_s = self.font_small_bold.render(sub_txt, True, sub_col)
        surface.blit(sub_s, sub_s.get_rect(center=(config.SCREEN_WIDTH // 2, 138)))

        # Carrousel horizontal fluide centré sur self.carousel_pos
        center_x = config.SCREEN_WIDTH // 2
        center_y = 304
        spacing = 268
        order = sorted(
            range(len(self.ships)),
            key=lambda i: abs(i - self.carousel_pos),
            reverse=True,
        )

        for idx in order:
            spec = self.ships[idx]
            offset = idx - self.carousel_pos
            dist = abs(offset)
            scale = max(0.76, 1.12 - dist * 0.24)
            selected = idx == self.selected_ship_idx

            card_w = int(208 * scale)
            card_h = int(252 * scale)
            cx = int(center_x + offset * spacing)
            cy = int(center_y + dist * 20)
            rect = pygame.Rect(cx - card_w // 2, cy - card_h // 2, card_w, card_h)
            self.ship_card_rects[idx] = rect

            card = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
            bg_alpha = 242 if selected else 185
            bg = (58, 26, 124, bg_alpha) if selected else (28, 14, 62, bg_alpha)
            pygame.draw.rect(card, bg, (0, 0, card_w, card_h), border_radius=24)
            border_color = config.COLOR_GOLD if selected else (*config.COLOR_VIOLET, 160)
            pygame.draw.rect(card, border_color, (0, 0, card_w, card_h), width=5 if selected else 2, border_radius=24)
            surface.blit(card, rect.topleft)

            # Halo derrière le vaisseau sélectionné
            if selected:
                glow = pygame.Surface((150, 150), pygame.SRCALPHA)
                pygame.draw.circle(glow, (*spec["flame_color"], 45), (75, 75), 68)
                surface.blit(glow, glow.get_rect(center=(cx, rect.y + int(card_h * 0.36))))

            # Vaisseau animé
            bob = int(math.sin(self.menu_time * 3.4 + idx) * 6) if selected else 0
            s_img = spec["sprite"]
            ship_scale = 1.12 * scale
            scaled_ship = pygame.transform.smoothscale(
                s_img, (int(s_img.get_width() * ship_scale), int(s_img.get_height() * ship_scale))
            )
            surface.blit(scaled_ship, scaled_ship.get_rect(center=(cx, rect.y + int(card_h * 0.36) + bob)))

            # Nom et spécialité
            name_s = self.font_ui.render(
                spec["name"], True, config.COLOR_GOLD if selected else config.COLOR_SOFT_WHITE
            )
            trait_s = self.font_small_bold.render(spec["trait"], True, spec["flame_color"])
            surface.blit(name_s, name_s.get_rect(center=(cx, rect.y + int(card_h * 0.67))))
            surface.blit(trait_s, trait_s.get_rect(center=(cx, rect.y + int(card_h * 0.77))))

            # Mini barres de statistiques sur la carte sélectionnée
            if selected:
                for row, (lbl, val, col) in enumerate((
                    ("TIR", spec["fire_rating"], config.COLOR_GOLD),
                    ("BOUCLIER", spec["shield_rating"], config.COLOR_CYAN),
                )):
                    by = rect.y + int(card_h * 0.835) + row * 19
                    bx = rect.x + 102
                    bw = max(48, rect.right - bx - 18)
                    l_s = self.font_small.render(lbl, True, config.COLOR_SOFT_WHITE)
                    surface.blit(l_s, (rect.x + 16, by - 5))
                    pygame.draw.rect(surface, (42, 20, 82), (bx, by, bw, 9), border_radius=4)
                    pygame.draw.rect(
                        surface, col, (bx, by, int(bw * val), 9), border_radius=4
                    )

        # Indicateur de position du carrousel (3 points)
        for i in range(len(self.ships)):
            dx = center_x + (i - 1) * 28
            dy = 468
            r = 8 if i == self.selected_ship_idx else 5
            col = config.COLOR_GOLD if i == self.selected_ship_idx else (130, 96, 188)
            pygame.draw.circle(surface, col, (dx, dy), r)

        # Jauge de validation par poing fermé OU bouton JOUER
        confirm_progress = min(1.0, self.select_hold_time / config.SELECT_CONFIRM_SECONDS)
        if confirm_progress > 0.01:
            self._draw_hold_bar(
                surface,
                center_x,
                498,
                f"POING FERMÉ : LANCEMENT DE {self.ships[self.selected_ship_idx]['name']} !",
                confirm_progress,
                config.COLOR_GREEN,
            )

        self._draw_button(
            surface,
            self.play_btn_rect,
            f"JOUER : {self.ships[self.selected_ship_idx]['name']}",
            config.COLOR_PINK,
        )

        # Rappel discret de la position de la main sur le carrousel
        if self.hand_state and self.hand_state.hand_detected:
            rail_w = 240
            rx = center_x - rail_w // 2
            ry = config.SCREEN_HEIGHT - 30
            pygame.draw.rect(surface, (44, 22, 88), (rx, ry, rail_w, 8), border_radius=4)
            knob_x = int(rx + self.hand_state.x * rail_w)
            pygame.draw.circle(surface, config.COLOR_CYAN, (knob_x, ry + 4), 8)
            pygame.draw.circle(surface, config.COLOR_WHITE, (knob_x, ry + 4), 8, width=2)
        else:
            tip = self.font_small.render(
                "Ferme le poing 0,7 s pour valider · ENTRÉE ou clic pour jouer",
                True,
                config.COLOR_SOFT_WHITE,
            )
            surface.blit(tip, tip.get_rect(center=(center_x, config.SCREEN_HEIGHT - 28)))

    def _draw_hold_bar(self, surface, cx, cy, label, progress, color):
        pw, ph = 260, 14
        t_surf = self.font_small_bold.render(label, True, color)
        surface.blit(t_surf, t_surf.get_rect(center=(cx, cy - 12)))
        px = cx - pw // 2
        pygame.draw.rect(surface, (36, 16, 72), (px, cy, pw, ph), border_radius=7)
        pygame.draw.rect(
            surface, color, (px + 2, cy + 2, int((pw - 4) * min(1.0, progress)), ph - 4), border_radius=5
        )
        pygame.draw.rect(surface, config.COLOR_WHITE, (px, cy, pw, ph), width=2, border_radius=7)

    def _draw_overlay_pause(self, surface):
        overlay = pygame.Surface((config.SCREEN_WIDTH, config.SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((14, 6, 36, 175))
        surface.blit(overlay, (0, 0))
        draw_glossy_text(
            surface,
            "PAUSE",
            self.font_title,
            (config.SCREEN_WIDTH // 2, config.SCREEN_HEIGHT // 2 - 48),
            main_color=config.COLOR_GOLD,
        )
        msg = "Appuie sur P / ÉCHAP ou fais le signe L (1,2 s) pour reprendre"
        rendered = self.font_ui.render(msg, True, config.COLOR_SOFT_WHITE)
        surface.blit(rendered, rendered.get_rect(center=(config.SCREEN_WIDTH // 2, config.SCREEN_HEIGHT // 2 + 26)))

        if self.hand_state and self.hand_state.pause_progress > 0.01:
            pw, ph = 260, 18
            px = config.SCREEN_WIDTH // 2 - pw // 2
            py = config.SCREEN_HEIGHT // 2 + 72
            pygame.draw.rect(surface, (36, 16, 72), (px, py, pw, ph), border_radius=9)
            pygame.draw.rect(
                surface,
                config.COLOR_GOLD,
                (px + 2, py + 2, int((pw - 4) * min(1.0, self.hand_state.pause_progress)), ph - 4),
                border_radius=7,
            )
            pygame.draw.rect(surface, config.COLOR_WHITE, (px, py, pw, ph), width=2, border_radius=9)

    def _draw_game_over(self, surface):
        overlay = pygame.Surface((config.SCREEN_WIDTH, config.SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((14, 6, 36, 190))
        surface.blit(overlay, (0, 0))

        draw_glossy_text(
            surface,
            "GAME OVER",
            self.font_title,
            (config.SCREEN_WIDTH // 2, 185),
            main_color=config.COLOR_RED,
            outline_color=(62, 16, 48),
        )

        panel = pygame.Surface((420, 175), pygame.SRCALPHA)
        pygame.draw.rect(panel, config.COLOR_PANEL_BG, (0, 0, 420, 175), border_radius=24)
        pygame.draw.rect(panel, (*config.COLOR_GOLD, 190), (0, 0, 420, 175), width=2, border_radius=24)
        surface.blit(panel, (config.SCREEN_WIDTH // 2 - 210, 260))

        s_surf = self.font_h1.render(f"{self.score} PTS", True, config.COLOR_GOLD)
        surface.blit(s_surf, s_surf.get_rect(center=(config.SCREEN_WIDTH // 2, 316)))

        label = "NOUVEAU RECORD !" if self.new_record_announced else f"MEILLEUR SCORE : {self.highscore}"
        h_surf = self.font_ui.render(label, True, config.COLOR_CYAN if self.new_record_announced else config.COLOR_SOFT_WHITE)
        surface.blit(h_surf, h_surf.get_rect(center=(config.SCREEN_WIDTH // 2, 382)))

        self._draw_button(surface, self.switch_ship_btn_rect, "CHANGER DE VAISSEAU (V)", config.COLOR_CYAN_DARK)
        self._draw_button(surface, self.start_btn_rect, "REJOUER  (R)", config.COLOR_VIOLET)

        if self.hand_state and self.hand_state.restart_progress > 0.01:
            self._draw_hold_bar(
                surface,
                config.SCREEN_WIDTH // 2,
                config.SCREEN_HEIGHT - 36,
                "MAINTIENS POUCE HAUT : REJOUER",
                self.hand_state.restart_progress,
                config.COLOR_GREEN,
            )
        else:
            tip = self.font_small.render(
                "Pouce levé / R : rejouer · V : vaisseau · Échap : quitter",
                True,
                config.COLOR_SOFT_WHITE,
            )
            surface.blit(tip, tip.get_rect(center=(config.SCREEN_WIDTH // 2, config.SCREEN_HEIGHT - 28)))

    def _render(self):
        frame = self.screen if self.screen_shake <= 0 else pygame.Surface(self.screen.get_size())

        if self.state == STATE_MENU:
            self._draw_menu(frame)
        elif self.state == STATE_SHIP_SELECT:
            self._draw_ship_select(frame)
        else:
            self._draw_scenery(frame, show_horizon=False)
            for bullet in self.bullets:
                bullet.draw(frame)
            for enemy in self.enemies:
                enemy.draw(frame)
            if self.state != STATE_GAME_OVER:
                self.player.draw(frame)
            for wave in self.shockwaves:
                wave.draw(frame)
            for particle in self.particles:
                particle.draw(frame)
            for text in self.floating_texts:
                text.draw(frame, self.font_float)
            self._draw_hud(frame)

            if self.state == STATE_PAUSED:
                self._draw_overlay_pause(frame)
            elif self.state == STATE_GAME_OVER:
                self._draw_game_over(frame)

        if frame is not self.screen:
            ox = random.randint(-6, 6)
            oy = random.randint(-6, 6)
            self.screen.fill(config.COLOR_BG_TOP)
            self.screen.blit(frame, (ox, oy))

        pygame.display.flip()

    def run(self):
        """Boucle principale du jeu (60 FPS constants, indépendante de la caméra)."""
        running = True
        try:
            while running:
                dt = min(0.05, self.clock.tick(config.TARGET_FPS) / 1000.0)
                running = self._handle_events()
                if not running:
                    break
                if not self._poll_hand_tracker():
                    break
                self._update(dt)
                self._render()
        finally:
            if self.hand_tracker is not None:
                self.hand_tracker.stop()
            if self.camera_window_created:
                try:
                    import cv2

                    cv2.destroyAllWindows()
                except Exception:
                    pass
            pygame.quit()
