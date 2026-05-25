"""
CONTROLES
  WASD / Setas do Teclado .. Mover
  ESC ...................... Pausar / Sair da pausa
  1, 2, 3 .................. Escolher melhoria ao subir de nível
  R ........................ Reiniciar após game over
  F ........................ Alternar tela cheia

REQUISITOS
  pip install pygame

EXECUTAR
  python pygame.py
"""
import math
import os
import random
import sys
from dataclasses import dataclass, field
from typing import List, Tuple, Optional, Callable
 
import pygame
 
# ============================================================
#  CONFIG
# ============================================================
WIDTH, HEIGHT = 1280, 720
FPS = 60
RUN_LENGTH_SEC = 30 * 60   # 30 minute run
MAX_ENEMIES = 110           # cap de inimigos normais em tela
SCREEN_RANGE = math.hypot(WIDTH / 2, HEIGHT / 2)  # metade da diagonal da tela (~734px)
MAP_HALF = 3600             # limite do mapa: ~15s de caminhada a partir do centro
 
# Cafeteria palette
COL_FLOOR_A   = (242, 232, 210)
COL_FLOOR_B   = (228, 216, 188)
COL_GROUT     = (180, 165, 140)
COL_BUN       = (230, 180, 110)
COL_SAUSAGE   = (200, 110, 70)
COL_SAUSAGE_D = (160,  78, 50)
COL_MUSTARD   = (244, 196,  48)
COL_KETCHUP   = (210,  50,  50)
COL_MAYO      = (250, 245, 220)
COL_CHEESE    = (245, 210, 100)
COL_GREEN     = (140, 200,  90)
COL_RED       = (200,  60,  60)
COL_BROWN     = (140,  90,  50)
COL_DARK      = ( 40,  30,  50)
COL_WHITE     = (250, 250, 240)
COL_UI_BG     = ( 30,  25,  40)
COL_UI_BORDER = (200, 180, 140)
COL_XP        = (110, 200, 240)
COL_HP        = (220,  60,  70)
COL_PEPPERONI = (180,  50,  50)
COL_SPICY     = (230,  80,  30)
COL_CREAM     = (255, 250, 220)
COL_COLA      = ( 60,  35,  20)
COL_HONEY     = (220, 170,  60)
COL_MOLD      = (110, 140,  70)
 
# ============================================================
#  MATH HELPERS
# ============================================================
def vlen(x, y): return math.hypot(x, y)
 
def vnorm(x, y):
    l = math.hypot(x, y)
    if l == 0: return 0.0, 0.0
    return x / l, y / l
 
def lerp(a, b, t): return a + (b - a) * t
 
def clamp(v, lo, hi): return max(lo, min(hi, v))
 
 
# ============================================================
#  EFFECTS
# ============================================================
class Particle:
    __slots__ = ("x","y","vx","vy","life","max_life","color","size","grow","fade")
    def __init__(self, x, y, vx, vy, life, color, size=3, grow=0.0, fade=True):
        self.x = x; self.y = y; self.vx = vx; self.vy = vy
        self.life = life; self.max_life = life
        self.color = color; self.size = size
        self.grow = grow; self.fade = fade
    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.92
        self.vy *= 0.92
        self.size = max(0.5, self.size + self.grow * dt)
        self.life -= dt
    @property
    def dead(self): return self.life <= 0
    def draw(self, surf, cam):
        r = max(1, int(self.size))
        x = int(self.x - cam[0]); y = int(self.y - cam[1])
        if x < -20 or x > WIDTH+20 or y < -20 or y > HEIGHT+20: return
        if self.fade:
            t = clamp(self.life / self.max_life, 0, 1)
            c = (int(self.color[0]*t + COL_FLOOR_A[0]*(1-t)*0.0),
                 int(self.color[1]*t + COL_FLOOR_A[1]*(1-t)*0.0),
                 int(self.color[2]*t + COL_FLOOR_A[2]*(1-t)*0.0))
        else:
            c = self.color
        pygame.draw.circle(surf, c, (x, y), r)
 
 
class FloatingText:
    def __init__(self, x, y, text, color=(255,255,255), life=0.6, size=16):
        self.x=x; self.y=y; self.text=text; self.color=color
        self.life=life; self.max_life=life; self.size=size
        self.vy = -50
    def update(self, dt):
        self.y += self.vy * dt
        self.vy *= 0.96
        self.life -= dt
    @property
    def dead(self): return self.life <= 0
 
 
# ============================================================
#  XP GEMS / PICKUPS
# ============================================================
class XPGem:
    def __init__(self, x, y, value=1):
        self.x=x; self.y=y; self.value=value
        ang = random.uniform(0, math.tau)
        spd = random.uniform(60, 140)
        self.vx = math.cos(ang)*spd; self.vy = math.sin(ang)*spd
        self.collected = False
        self.bob = random.random() * 6.28
        self.color = COL_XP if value <= 2 else (180,140,240)
    def update(self, dt, player):
        self.bob += dt * 5
        self.vx *= 0.9; self.vy *= 0.9
        self.x += self.vx * dt; self.y += self.vy * dt
        dx, dy = player.x - self.x, player.y - self.y
        d = math.hypot(dx, dy)
        if d < player.pickup_radius:
            nx, ny = vnorm(dx, dy)
            pull = 950
            self.x += nx * pull * dt; self.y += ny * pull * dt
        if d < player.radius + 8:
            self.collected = True
    def draw(self, surf, cam):
        bob = math.sin(self.bob) * 2
        x = int(self.x - cam[0]); y = int(self.y - cam[1] + bob)
        pygame.draw.polygon(surf, self.color, [(x,y-7),(x+6,y),(x,y+7),(x-6,y)])
        pygame.draw.polygon(surf, (240,250,255), [(x,y-7),(x+6,y),(x,y+7),(x-6,y)], 1)
 
 
class HealPickup:
    def __init__(self, x, y, amount=20):
        self.x=x; self.y=y; self.amount=amount; self.collected=False; self.bob=0
    def update(self, dt, player):
        self.bob += dt*4
        d = math.hypot(player.x-self.x, player.y-self.y)
        if d < player.pickup_radius * 1.2:
            nx,ny = vnorm(player.x-self.x, player.y-self.y)
            self.x += nx*700*dt; self.y += ny*700*dt
        if d < player.radius + 10: self.collected = True
    def draw(self, surf, cam):
        x = int(self.x-cam[0]); y = int(self.y-cam[1]+math.sin(self.bob)*2)
        pygame.draw.circle(surf, COL_HP, (x,y), 8)
        pygame.draw.circle(surf, COL_WHITE, (x,y), 8, 2)
        pygame.draw.rect(surf, COL_WHITE, (x-1,y-4,2,8))
        pygame.draw.rect(surf, COL_WHITE, (x-4,y-1,8,2))


class MagnetPickup:
    DURATION = 10.0

    def __init__(self, x, y):
        self.x=x; self.y=y; self.collected=False; self.bob=0.0
    def update(self, dt, player):
        self.bob += dt * 4
        d = math.hypot(player.x-self.x, player.y-self.y)
        if d < player.pickup_radius * 1.2:
            nx, ny = vnorm(player.x-self.x, player.y-self.y)
            self.x += nx*700*dt; self.y += ny*700*dt
        if d < player.radius + 10:
            self.collected = True
    def draw(self, surf, cam):
        x = int(self.x-cam[0]); y = int(self.y-cam[1]+math.sin(self.bob)*2)
        # Horseshoe magnet shape
        pygame.draw.circle(surf, COL_XP, (x, y), 10)
        pygame.draw.circle(surf, (40, 80, 160), (x, y), 10, 2)
        # "U" hint: two small poles
        pygame.draw.rect(surf, COL_WHITE, (x-5, y-3, 3, 7))
        pygame.draw.rect(surf, COL_WHITE, (x+2, y-3, 3, 7))
        pygame.draw.rect(surf, COL_WHITE, (x-5, y-5, 10, 3))
 
 
# ============================================================
#  PROJECTILES
# ============================================================
class Projectile:
    """Generic projectile with custom behavior callback."""
    def __init__(self, x, y, vx, vy, damage, owner_tag="player",
                 life=2.0, radius=8, color=COL_MAYO, pierce=0,
                 on_hit=None, draw_fn=None, slow=0.0, dot=0.0, dot_dur=0.0,
                 update_fn=None):
        self.x=x; self.y=y; self.vx=vx; self.vy=vy
        self.damage=damage; self.life=life; self.radius=radius
        self.color=color; self.pierce=pierce; self.owner_tag=owner_tag
        self.on_hit=on_hit; self.draw_fn=draw_fn; self.update_fn=update_fn
        self.slow=slow; self.dot=dot; self.dot_dur=dot_dur
        self.dead=False
        self.hit_ids = set()
        self.angle = math.atan2(vy, vx)
        self.t = 0.0
        self._ox = x; self._oy = y
 
    def update(self, dt):
        self.t += dt
        if self.update_fn:
            self.update_fn(self, dt)
        else:
            self.x += self.vx * dt
            self.y += self.vy * dt
        self.life -= dt
        if self.life <= 0:
            self.dead = True
        elif not getattr(self, 'is_puddle', False) and \
             not getattr(self, '_is_pepp', False) and \
             not getattr(self, '_landed', False):
            ddx = self.x - self._ox; ddy = self.y - self._oy
            if ddx*ddx + ddy*ddy > SCREEN_RANGE * SCREEN_RANGE:
                self.dead = True
 
    def draw(self, surf, cam):
        if self.draw_fn:
            self.draw_fn(self, surf, cam)
            return
        x=int(self.x-cam[0]); y=int(self.y-cam[1])
        pygame.draw.circle(surf, self.color, (x,y), self.radius)
        pygame.draw.circle(surf, COL_DARK, (x,y), self.radius, 1)
 
 
_CROISSANT_IMG = None

def _load_croissant_img():
    global _CROISSANT_IMG
    if _CROISSANT_IMG is not None:
        return _CROISSANT_IMG
    base = os.path.dirname(os.path.abspath(__file__))
    raw = pygame.image.load(os.path.join(base, "croissant_bumeranguev1.png")).convert_alpha()
    _CROISSANT_IMG = pygame.transform.scale(raw, (80, 80))
    return _CROISSANT_IMG


_PIMENTA_IMG = None

def _load_pimenta_img():
    global _PIMENTA_IMG
    if _PIMENTA_IMG is not None:
        return _PIMENTA_IMG
    base = os.path.dirname(os.path.abspath(__file__))
    raw = pygame.image.load(os.path.join(base, "pimentav1.png")).convert_alpha()
    _PIMENTA_IMG = pygame.transform.scale(raw, (70, 70))
    return _PIMENTA_IMG


# ============================================================
#  WEAPONS
# ============================================================
class Weapon:
    name = "Weapon"
    desc = "..."
    max_level = 5
    def __init__(self):
        self.level = 1
        self.cooldown = 1.0
        self.timer = 0.0
        self.damage_mult = 1.0
        self.cooldown_mult = 1.0
        self.extra_shots = 0
        self.total_upgrades = 0
    def upgrade(self):
        old_level = self.level
        self.level = min(self.max_level, self.level + 1)
        if self.level > old_level:
            self.total_upgrades += 1
            if old_level % 2 == 1:            # impar -> par: velocidade de disparo
                self.cooldown_mult = max(0.35, self.cooldown_mult * 0.80)
            else:                              # par -> impar: dano
                self.damage_mult *= 1.25
            if self.total_upgrades % 3 == 0:  # a cada 3 melhorias: +1 projetil
                self.extra_shots += 1
    def update(self, dt, game):
        self.timer -= dt
        if self.timer <= 0:
            self.fire(game)
            self.timer = self.get_cooldown() * self.cooldown_mult
    def get_cooldown(self): return self.cooldown
    def fire(self, game): pass
 
 
class MayoGun(Weapon):
    name = "Pistola de Maionese"
    desc = "Dispara rajadas cremosas que atingem um alvo por vez."
    def get_cooldown(self):
        return max(0.18, 0.55 - (self.level-1)*0.07)
    def fire(self, game):
        t = game.find_nearest_on_screen(game.player.x, game.player.y)
        if not t: return
        dx, dy = vnorm(t.x - game.player.x, t.y - game.player.y)
        spd = 700
        dmg = (8 + (self.level-1)*4) * self.damage_mult
        shots = 1 + (self.level-1)//3 + self.extra_shots
        for i in range(shots):
            spread = (i - (shots-1)/2) * 0.2
            ca, sa = math.cos(spread), math.sin(spread)
            vx = (dx*ca - dy*sa) * spd
            vy = (dx*sa + dy*ca) * spd
            def draw_mayo(p, surf, cam):
                x=int(p.x-cam[0]); y=int(p.y-cam[1])
                pygame.draw.circle(surf, COL_MAYO, (x,y), p.radius)
                pygame.draw.circle(surf, (220,220,200), (x,y), p.radius, 1)
                pygame.draw.circle(surf, COL_WHITE, (x-2,y-2), max(1,p.radius//3))
            game.projectiles.append(Projectile(
                game.player.x, game.player.y, vx, vy,
                damage=dmg, color=COL_MAYO, radius=7, life=1.1,
                draw_fn=draw_mayo))
        game.play_sfx("mayo")
 
 
class BoomerangCroissant(Weapon):
    name = "Croissant Bumerangue"
    desc = "Uma massa folhada que vai e volta perfurando todos os inimigos."
    def get_cooldown(self):
        return max(1.4, 2.6 - (self.level-1)*0.25)
    def fire(self, game):
        t = game.find_nearest_on_screen(game.player.x, game.player.y)
        if t:
            tx, ty = t.x, t.y
        else:
            tx, ty = game.player.x + random.choice([-1,1])*200, game.player.y
        dx, dy = vnorm(tx - game.player.x, ty - game.player.y)
        dmg = (14 + (self.level-1)*6) * self.damage_mult
        max_dist = 320 + (self.level-1)*40
        spd = 480
        n_boom = 1 + self.extra_shots
        def upd(p, dt):
            # state: out then back
            p.x += p.vx * dt; p.y += p.vy * dt
            p.angle += dt * 14
            # check distance from start
            ddx = p.x - p._sx; ddy = p.y - p._sy
            if not p._returning and math.hypot(ddx, ddy) > max_dist:
                p._returning = True
            if p._returning:
                # home back toward owner
                ox, oy = vnorm(game.player.x - p.x, game.player.y - p.y)
                p.vx = lerp(p.vx, ox*spd, 4*dt)
                p.vy = lerp(p.vy, oy*spd, 4*dt)
                if math.hypot(game.player.x-p.x, game.player.y-p.y) < 30:
                    p.dead = True
            # re-hit enemies after small delay
            if p._returning and not p._cleared:
                p.hit_ids.clear()
                p._cleared = True
        def draw_cr(p, surf, cam):
            x=int(p.x-cam[0]); y=int(p.y-cam[1])
            img = _load_croissant_img()
            rotated = pygame.transform.rotate(img, -math.degrees(p.angle))
            surf.blit(rotated, (x - rotated.get_width()//2, y - rotated.get_height()//2))
        for k in range(n_boom):
            spread = (k - (n_boom-1)/2) * 0.38
            ca, sa = math.cos(spread), math.sin(spread)
            vx = (dx*ca - dy*sa) * spd
            vy = (dx*sa + dy*ca) * spd
            p = Projectile(
                game.player.x, game.player.y, vx, vy,
                damage=dmg, life=4.0, radius=16, pierce=999,
                update_fn=upd, draw_fn=draw_cr)
            p._sx = game.player.x; p._sy = game.player.y
            p._returning = False; p._cleared = False
            game.projectiles.append(p)
 
 
class CreamCheese(Weapon):
    name = "Requeijão"
    desc = "Lança pedaços grudhentos que deixam os inimigos mais lentos."
    def get_cooldown(self):
        return max(1.4, 2.2 - (self.level-1)*0.15)
    def fire(self, game):
        # Lob 2-4 globs in a ring around the player
        n = 2 + self.level // 2 + self.extra_shots
        dmg = (4 + (self.level-1)*2) * self.damage_mult
        for i in range(n):
            a = random.uniform(0, math.tau)
            dist = random.uniform(80, 220)
            tx = game.player.x + math.cos(a)*dist
            ty = game.player.y + math.sin(a)*dist
            self._spawn_glob(game, tx, ty, dmg)
    def _spawn_glob(self, game, tx, ty, dmg):
        # Arc projectile that lands and becomes a slow puddle
        sx, sy = game.player.x, game.player.y
        flight = 0.45
        vx = (tx-sx)/flight; vy = (ty-sy)/flight
        def upd(p, dt):
            p.x += p.vx*dt; p.y += p.vy*dt
            p._t += dt
            if p._t >= flight and not p._landed:
                p._landed = True
                p.vx = p.vy = 0
                p.life = 4.5
                p.radius = 38
        def draw_g(p, surf, cam):
            x=int(p.x-cam[0]); y=int(p.y-cam[1])
            if not p._landed:
                pygame.draw.circle(surf, COL_CREAM, (x,y-int(math.sin(p._t/flight*math.pi)*30)), 10)
                pygame.draw.ellipse(surf, (180,170,150), (x-10, y+4, 20, 6))
            else:
                pygame.draw.circle(surf, COL_CREAM, (x,y), p.radius)
                pygame.draw.circle(surf, (230,225,200), (x,y), p.radius, 2)
                for k in range(6):
                    a = k*1.04 + p._t*0.5
                    pygame.draw.circle(surf, COL_WHITE,
                        (x+int(math.cos(a)*p.radius*0.6), y+int(math.sin(a)*p.radius*0.6)), 3)
        p = Projectile(sx, sy, vx, vy, dmg, life=flight+4.5, radius=10,
                       slow=0.5, draw_fn=draw_g, update_fn=upd, pierce=999)
        p._t = 0.0; p._landed = False
        game.projectiles.append(p)
 
 
class SpicySauce(Weapon):
    name = "Molho Apimentado"
    desc = "Respingo ardente que causa dano contínuo aos inimigos."
    def get_cooldown(self):
        return max(0.6, 1.2 - (self.level-1)*0.12)
    def fire(self, game):
        t = game.find_nearest_on_screen(game.player.x, game.player.y)
        if not t: return
        dx, dy = vnorm(t.x - game.player.x, t.y - game.player.y)
        spd = 560
        dmg = (6 + (self.level-1)*2) * self.damage_mult
        dot = (5 + (self.level-1)*3) * self.damage_mult
        n_shots = 1 + self.extra_shots
        def draw_sp(p, surf, cam):
            x=int(p.x-cam[0]); y=int(p.y-cam[1])
            img = _load_pimenta_img()
            angle = 90 - math.degrees(math.atan2(p.vy, p.vx))
            rotated = pygame.transform.rotate(img, angle)
            surf.blit(rotated, (x - rotated.get_width()//2, y - rotated.get_height()//2))
            game.particles.append(Particle(p.x, p.y,
                random.uniform(-30,30), random.uniform(-30,30),
                0.3, COL_SPICY, size=4, grow=-6))
        for k in range(n_shots):
            spread = (k - (n_shots-1)/2) * 0.22
            ca, sa = math.cos(spread), math.sin(spread)
            vx = (dx*ca - dy*sa) * spd
            vy = (dx*sa + dy*ca) * spd
            game.projectiles.append(Projectile(
                game.player.x, game.player.y, vx, vy,
                damage=dmg, color=COL_SPICY, radius=8, life=1.0,
                dot=dot, dot_dur=3.0, draw_fn=draw_sp, pierce=1))
 
 
class KetchupSplatter(Weapon):
    name = "Poça de Ketchup"
    desc = "Cria uma poça de ketchup danosa sob seus pés."
    def get_cooldown(self):
        return max(1.8, 3.0 - (self.level-1)*0.25)
    def fire(self, game):
        dmg_per_sec = (12 + (self.level-1)*6) * self.damage_mult
        radius = 70 + (self.level-1)*8
        n_puddles = 1 + self.extra_shots
        def upd(p, dt):
            p._tick -= dt
            if p._tick <= 0:
                p._tick = 0.25
                p._ready = True
            else:
                p._ready = False
        def draw_k(p, surf, cam):
            x=int(p.x-cam[0]); y=int(p.y-cam[1])
            for blob in p._blobs:
                bx, by, br = blob
                pygame.draw.circle(surf, COL_KETCHUP, (x+bx, y+by), br)
            pygame.draw.circle(surf, (255,80,80), (x-radius//3, y-radius//4), radius//4)
        for k in range(n_puddles):
            ox = random.randint(-40, 40) if k > 0 else 0
            oy = random.randint(-40, 40) if k > 0 else 0
            p = Projectile(game.player.x + ox, game.player.y + oy, 0, 0,
                           damage=dmg_per_sec*0.25, life=4.0, radius=radius,
                           slow=0.0, draw_fn=draw_k, update_fn=upd, pierce=999)
            p._tick = 0.25; p._ready = True
            p._blobs = [(random.randint(-radius//2,radius//2),
                         random.randint(-radius//2,radius//2),
                         random.randint(radius//3, radius)) for _ in range(5)]
            p.is_puddle = True
            game.projectiles.append(p)
 
 
class PepperoniShield(Weapon):
    name = "Escudo de Calabresa"
    desc = "Fatias giratórias que bloqueiam projéteis e esmagam inimigos, mas se quebram no impacto."

    _RESPAWN = [5.0, 4.0, 3.0, 2.5, 2.0]  # por nível 1-5
    _ORBIT_R = 90

    def __init__(self):
        super().__init__()
        self.cooldown = 999
        self._ang = 0.0          # ângulo global do anel
        self._slots = []         # [{'proj': Projectile|None, 'timer': float}]
        self._last_count = 0

    def _target_count(self):
        return 1 + self.level + self.extra_shots

    def _respawn_time(self):
        return self._RESPAWN[min(self.level - 1, 4)]

    def _spawn_orb(self, game, slot_index, total):
        dmg = (8 + self.level * 4) * self.damage_mult
        ang = self._ang + slot_index * (math.tau / total)

        def draw_pp(p, surf, cam):
            x = int(p.x - cam[0]); y = int(p.y - cam[1])
            pygame.draw.circle(surf, COL_PEPPERONI, (x, y), 14)
            pygame.draw.circle(surf, (130, 30, 30), (x, y), 14, 2)
            for _ in range(3):
                ox = random.randint(-6, 6); oy = random.randint(-6, 6)
                pygame.draw.circle(surf, (130, 30, 30), (x + ox, y + oy), 2)

        p = Projectile(
            game.player.x + math.cos(ang) * self._ORBIT_R,
            game.player.y + math.sin(ang) * self._ORBIT_R,
            0, 0, damage=dmg, life=99999, radius=14, pierce=0,
            draw_fn=draw_pp)
        p._is_pepp = True
        game.projectiles.append(p)
        return p

    def update(self, dt, game):
        self._ang += dt * 2.4

        total = self._target_count()

        # Rebuild slots when count changes (upgrade or extra_shots)
        if total != self._last_count:
            for s in self._slots:
                if s['proj'] is not None:
                    s['proj'].dead = True
            self._slots = [{'proj': None, 'timer': 0.0} for _ in range(total)]
            self._last_count = total

        for i, slot in enumerate(self._slots):
            proj = slot['proj']
            if proj is not None:
                # Reposition equidistantly
                ang = self._ang + i * (math.tau / total)
                proj.x = game.player.x + math.cos(ang) * self._ORBIT_R
                proj.y = game.player.y + math.sin(ang) * self._ORBIT_R

                # Check if the game loop killed it (hit an enemy, pierce=0)
                if proj.dead:
                    slot['proj'] = None
                    slot['timer'] = self._respawn_time()
                    continue

                # Block enemy projectiles
                for ep in game.enemy_projectiles:
                    if ep.dead:
                        continue
                    dx = ep.x - proj.x; dy = ep.y - proj.y
                    if dx * dx + dy * dy <= (ep.radius + proj.radius) ** 2:
                        ep.dead = True
                        proj.dead = True
                        slot['proj'] = None
                        slot['timer'] = self._respawn_time()
                        break
            else:
                slot['timer'] -= dt
                if slot['timer'] <= 0:
                    slot['proj'] = self._spawn_orb(game, i, total)
 
 
class SausageRPG(Weapon):
    name = "RPG de Salsicha"
    desc = "Dispara uma salsicha explosiva que detona com um estouro grandioso."
    def get_cooldown(self):
        return max(1.8, 3.2 - (self.level-1)*0.25)
    def fire(self, game):
        t = game.find_nearest_on_screen(game.player.x, game.player.y)
        if not t: return
        dx, dy = vnorm(t.x - game.player.x, t.y - game.player.y)
        spd = 480
        dmg = (26 + (self.level-1)*10) * self.damage_mult
        blast_r = 90 + (self.level-1)*8
        n_rpg = 1 + self.extra_shots
        def upd(p, dt):
            p.x += p.vx*dt; p.y += p.vy*dt
            p._spin += dt*10
            if p.life <= 0.05 and not p._exploded:
                p._exploded = True
                for e in game.enemies:
                    d = math.hypot(e.x-p.x, e.y-p.y)
                    if d < blast_r:
                        e.take_damage(dmg, game, knock=(e.x-p.x, e.y-p.y, 280))
                for _ in range(24):
                    a = random.uniform(0, math.tau)
                    s = random.uniform(80, 280)
                    game.particles.append(Particle(p.x, p.y,
                        math.cos(a)*s, math.sin(a)*s, 0.6,
                        random.choice([COL_SPICY, COL_KETCHUP, COL_MUSTARD]),
                        size=random.uniform(4,8), grow=-4))
                game.shake(8, 0.25)
                game.play_sfx("boom")
        def explode_on_hit(p, enemy, game):
            p.life = 0.0
        def draw_s(p, surf, cam):
            x=int(p.x-cam[0]); y=int(p.y-cam[1])
            ang = p._spin
            length = 26
            ca, sa = math.cos(ang), math.sin(ang)
            ex = int(x + ca*length/2); ey = int(y + sa*length/2)
            bx = int(x - ca*length/2); by = int(y - sa*length/2)
            perp_x, perp_y = -sa, ca
            pygame.draw.line(surf, (100,40,15), (bx+2,by+2),(ex+2,ey+2), 14)
            pygame.draw.line(surf, COL_SAUSAGE_D, (bx,by),(ex,ey), 14)
            pygame.draw.line(surf, COL_SAUSAGE, (bx,by),(ex,ey), 9)
            pygame.draw.line(surf, (230,145,105),
                (int(bx+perp_x*3),int(by+perp_y*3)),
                (int(ex+perp_x*3),int(ey+perp_y*3)), 3)
            pygame.draw.circle(surf, COL_SAUSAGE_D, (bx,by), 7)
            pygame.draw.circle(surf, COL_SAUSAGE_D, (ex,ey), 7)
            game.particles.append(Particle(p.x, p.y,
                random.uniform(-30,30), random.uniform(-30,30),
                0.5, (160,150,140), size=4, grow=2))
        for k in range(n_rpg):
            spread = (k - (n_rpg-1)/2) * 0.28
            ca, sa = math.cos(spread), math.sin(spread)
            vx = (dx*ca - dy*sa) * spd
            vy = (dx*sa + dy*ca) * spd
            p = Projectile(game.player.x, game.player.y, vx, vy,
                           damage=0, life=1.8, radius=12, pierce=0,
                           update_fn=upd, draw_fn=draw_s, on_hit=explode_on_hit)
            p._spin = math.atan2(vy, vx); p._exploded=False
            game.projectiles.append(p)
 
 
# ============================================================
#  PASSIVES
# ============================================================
class Passive:
    name = "Passive"; desc = ""; max_level = 5
    def __init__(self): self.level = 1
    def upgrade(self): self.level = min(self.max_level, self.level + 1)
    def apply(self, player): pass
 
class ExtraBun(Passive):
    name="Pão Extra"; desc="+20 de HP máximo por nível. Cura ao pegar."
    def apply(self, player):
        bonus = 20 * self.level
        player.max_hp_bonus = bonus
class SteamHeat(Passive):
    name="Calor a Vapor"; desc="+8% de velocidade de movimento por nível."
    def apply(self, player):
        player.speed_mult = 1.0 + 0.08*self.level
class SesameSeeds(Passive):
    name="Sementes de Gergelim"; desc="+1 projétil extra por nível (onde aplicável)."
    def apply(self, player):
        player.proj_bonus = self.level
class PlasticStraw(Passive):
    name="Canudo de Plástico"; desc="+25% de raio de coleta por nível."
    def apply(self, player):
        player.pickup_mult = 1.0 + 0.25*self.level
class SaltAndPepper(Passive):
    name="Sal e Pimenta"; desc="+6% de chance de crítico e +20% de dano crítico por nível."
    def apply(self, player):
        player.crit_chance = 0.06 * self.level
        player.crit_mult = 1.5 + 0.2*self.level
 
 
# ============================================================
#  ENEMIES
# ============================================================
_enemy_id = 0
def new_id():
    global _enemy_id
    _enemy_id += 1
    return _enemy_id
 
class Enemy:
    def __init__(self, x, y, hp, speed, dmg, radius, color, name="Enemy", xp=1, gold_chance=0.0):
        self.id = new_id()
        self.x=x; self.y=y; self.vx=0; self.vy=0
        self.hp=hp; self.max_hp=hp; self.speed=speed
        self.dmg=dmg; self.radius=radius; self.color=color
        self.name=name; self.dead=False; self.touch_cd=0.0
        self.xp=xp; self.gold_chance=gold_chance
        self.slow_t=0.0; self.slow_mult=1.0
        self.dot=0.0; self.dot_t=0.0
        self.kx=0; self.ky=0; self.knock_t=0.0
        self.bob = random.uniform(0, math.tau)
        self.is_elite=False; self.is_boss=False
 
    def take_damage(self, dmg, game, crit=False, knock=None):
        if self.is_boss:
            knock = None
        self.hp -= dmg
        game.floating_text.append(FloatingText(
            self.x + random.randint(-8,8), self.y - self.radius,
            str(int(dmg)),
            color=(255,230,120) if crit else (255,255,255),
            size=20 if crit else 14))
        # blood splat
        for _ in range(3 if not crit else 6):
            a = random.uniform(0, math.tau); s = random.uniform(40,160)
            game.particles.append(Particle(self.x, self.y,
                math.cos(a)*s, math.sin(a)*s, 0.4,
                self.color, size=3, grow=-3))
        if knock:
            kx, ky, kf = knock
            nx, ny = vnorm(kx, ky)
            self.kx = nx * kf; self.ky = ny * kf
            self.knock_t = 0.15
        if self.hp <= 0:
            self.dead = True
 
    def update(self, dt, game):
        # status
        if self.slow_t > 0:
            self.slow_t -= dt
            if self.slow_t <= 0: self.slow_mult = 1.0
        if self.dot_t > 0:
            self.dot_t -= dt
            self.hp -= self.dot * dt
            if random.random() < 0.4:
                game.particles.append(Particle(self.x, self.y-self.radius/2,
                    random.uniform(-10,10), -30, 0.5, COL_SPICY, size=3, grow=-3))
            if self.hp <= 0: self.dead=True
 
        self.bob += dt*6
        self.touch_cd = max(0, self.touch_cd - dt)
 
        if self.knock_t > 0:
            self.knock_t -= dt
            self.x += self.kx * dt; self.y += self.ky * dt
            self.kx *= 0.85; self.ky *= 0.85
            return
 
        # Default behavior: chase player
        self.ai(dt, game)
 
    def ai(self, dt, game):
        dx, dy = vnorm(game.player.x - self.x, game.player.y - self.y)
        sp = self.speed * self.slow_mult
        self.x += dx * sp * dt
        self.y += dy * sp * dt
 
    def draw(self, surf, cam):
        # Default: blob with HP bar if elite/boss
        x=int(self.x-cam[0]); y=int(self.y-cam[1])
        pygame.draw.circle(surf, self.color, (x,y), self.radius)
        pygame.draw.circle(surf, COL_DARK, (x,y), self.radius, 2)
        # face
        eyx1, eyx2 = x-self.radius//3, x+self.radius//3
        eyy = y - self.radius//4
        pygame.draw.circle(surf, COL_WHITE, (eyx1,eyy), 3)
        pygame.draw.circle(surf, COL_WHITE, (eyx2,eyy), 3)
        pygame.draw.circle(surf, COL_DARK, (eyx1,eyy), 1)
        pygame.draw.circle(surf, COL_DARK, (eyx2,eyy), 1)
        if self.is_elite or self.is_boss:
            self._draw_hp(surf, x, y)
 
    def _draw_hp(self, surf, x, y):
        w = self.radius*2; h = 4
        pygame.draw.rect(surf, COL_DARK, (x-w//2, y-self.radius-10, w, h))
        pygame.draw.rect(surf, COL_HP, (x-w//2, y-self.radius-10,
            int(w * clamp(self.hp/self.max_hp,0,1)), h))
 
 
# --- Enemy variants ---
class CheeseBreadBite(Enemy):
    """Pão de Queijo - fast bouncy swarmer."""
    def __init__(self, x, y, scale=1.0):
        super().__init__(x, y, hp=10*scale, speed=140, dmg=8,
                         radius=14, color=COL_CHEESE, name="Pão de Queijo", xp=1)
    def draw(self, surf, cam):
        x=int(self.x-cam[0]); y=int(self.y-cam[1]+math.sin(self.bob)*2)
        pygame.draw.circle(surf, COL_CHEESE, (x,y), self.radius)
        pygame.draw.circle(surf, COL_BROWN, (x,y), self.radius, 2)
        # speckles
        for ox,oy in [(-5,-3),(4,2),(-2,4),(3,-5)]:
            pygame.draw.circle(surf, COL_BROWN, (x+ox,y+oy), 1)
        # eyes
        pygame.draw.circle(surf, COL_WHITE, (x-4,y-3), 3)
        pygame.draw.circle(surf, COL_WHITE, (x+4,y-3), 3)
        pygame.draw.circle(surf, COL_DARK, (x-4,y-3), 1)
        pygame.draw.circle(surf, COL_DARK, (x+4,y-3), 1)
 
 
_COCA_IMG = None

def _load_coca_img():
    global _COCA_IMG
    if _COCA_IMG is not None:
        return _COCA_IMG
    base = os.path.dirname(os.path.abspath(__file__))
    raw = pygame.image.load(os.path.join(base, "coca-transp.png")).convert_alpha()
    _COCA_IMG = pygame.transform.scale(raw, (64, 64))
    return _COCA_IMG


class CocaColaFizzer(Enemy):
    """Soda can that fires cola jets at range."""
    def __init__(self, x, y, scale=1.0):
        super().__init__(x, y, hp=30*scale, speed=80, dmg=10,
                         radius=18, color=COL_RED, name="Borbulhão de Coca-Cola", xp=2)
        self.fire_t = random.uniform(1.0, 2.5)
    def ai(self, dt, game):
        # Keep some distance, fire periodically
        dx = game.player.x - self.x; dy = game.player.y - self.y
        d = math.hypot(dx, dy)
        nx, ny = vnorm(dx, dy)
        if d > 260:
            self.x += nx*self.speed*self.slow_mult*dt
            self.y += ny*self.speed*self.slow_mult*dt
        elif d < 180:
            self.x -= nx*self.speed*0.7*self.slow_mult*dt
            self.y -= ny*self.speed*0.7*self.slow_mult*dt
        self.fire_t -= dt
        if self.fire_t <= 0 and d < 500:
            self.fire_t = random.uniform(2.0, 3.5)
            # shoot a slow cola blob
            spd = 260
            def draw_cb(p, surf, cam):
                x=int(p.x-cam[0]); y=int(p.y-cam[1])
                pygame.draw.circle(surf, COL_COLA, (x,y), 6)
                pygame.draw.circle(surf, (180,140,90), (x,y), 6, 1)
            game.enemy_projectiles.append(Projectile(
                self.x, self.y, nx*spd, ny*spd,
                damage=8, color=COL_COLA, radius=6, life=2.5,
                owner_tag="enemy", draw_fn=draw_cb))
    def draw(self, surf, cam):
        x=int(self.x-cam[0]); y=int(self.y-cam[1]+math.sin(self.bob)*1)
        img = _load_coca_img()
        surf.blit(img, (x - img.get_width()//2, y - img.get_height()//2))
 
 
_REDBULL_IMG = None

def _load_redbull_img():
    global _REDBULL_IMG
    if _REDBULL_IMG is not None:
        return _REDBULL_IMG
    base = os.path.dirname(os.path.abspath(__file__))
    raw = pygame.image.load(os.path.join(base, "Redbull.png")).convert_alpha()
    _REDBULL_IMG = pygame.transform.scale(raw, (64, 64))
    return _REDBULL_IMG


class RedBullCharger(Enemy):
    """Energy drink that sprints at the player and explodes on contact."""
    EXPLODE_RADIUS = 80

    def __init__(self, x, y, scale=1.0):
        super().__init__(x, y, hp=40*scale, speed=170, dmg=25,
                         radius=22, color=(0, 200, 60), name="Red Bull", xp=4)
        self.exploded = False
        self.gas_t = 0.0

    def ai(self, dt, game):
        dx = game.player.x - self.x
        dy = game.player.y - self.y
        d = math.hypot(dx, dy)
        nx, ny = vnorm(dx, dy)
        self.x += nx * self.speed * self.slow_mult * dt
        self.y += ny * self.speed * self.slow_mult * dt

        # Gas particles rising from top
        self.gas_t -= dt
        if self.gas_t <= 0:
            self.gas_t = 0.06
            for _ in range(2):
                game.particles.append(Particle(
                    self.x + random.uniform(-10, 10), self.y - 30,
                    random.uniform(-25, 25), random.uniform(-90, -50),
                    random.uniform(0.35, 0.65),
                    (160, 230, 160), size=random.uniform(3, 7), grow=-7, fade=True))

        if d < self.EXPLODE_RADIUS and not self.exploded:
            self._explode(game)

    def _explode(self, game):
        self.exploded = True
        self.dead = True
        # Damage player if close enough
        dx = game.player.x - self.x
        dy = game.player.y - self.y
        if math.hypot(dx, dy) < self.EXPLODE_RADIUS:
            game.player.take_damage(self.dmg, game)
        # Big explosion burst
        for _ in range(48):
            a = random.uniform(0, math.tau)
            s = random.uniform(100, 320)
            col = random.choice([
                (255, 200, 50), (255, 140, 30), (255, 80, 20), (240, 240, 240)])
            game.particles.append(Particle(
                self.x, self.y,
                math.cos(a)*s, math.sin(a)*s,
                random.uniform(0.4, 1.0),
                col, size=random.uniform(5, 12), grow=-10, fade=True))
        # Shockwave ring
        for i in range(20):
            a = math.tau * i / 20
            game.particles.append(Particle(
                self.x, self.y,
                math.cos(a)*280, math.sin(a)*280,
                0.25, (255, 255, 200), size=9, grow=-25, fade=True))
        game.floating_text.append(FloatingText(
            self.x, self.y - 50, "BOOM!", color=(255, 120, 30), life=1.2, size=26))

    def take_damage(self, dmg, game, crit=False, knock=None):
        super().take_damage(dmg, game, crit, knock)
        if self.dead and not self.exploded:
            self._explode(game)

    def draw(self, surf, cam):
        x = int(self.x - cam[0])
        y = int(self.y - cam[1] + math.sin(self.bob) * 2)
        img = _load_redbull_img()
        surf.blit(img, (x - img.get_width() // 2, y - img.get_height() // 2))


class ChickenCroquette(Enemy):
    """Crispy charger. Splashes oil on death."""
    def __init__(self, x, y, scale=1.0):
        super().__init__(x, y, hp=55*scale, speed=110, dmg=14,
                         radius=18, color=COL_BUN, name="Coxinha", xp=3)
    def take_damage(self, dmg, game, crit=False, knock=None):
        super().take_damage(dmg, game, crit, knock)
        if self.dead:
            # oil splash damages nearby
            for e in game.enemies:
                if e is self: continue
            # spawn lingering oil puddle (visual)
            def draw_op(p, surf, cam):
                x=int(p.x-cam[0]); y=int(p.y-cam[1])
                pygame.draw.circle(surf, (200,160,40), (x,y), 28)
                pygame.draw.circle(surf, (160,110,20), (x,y), 28, 2)
            def upd_op(p, dt): pass
            p = Projectile(self.x, self.y, 0, 0,
                           damage=2, life=1.0, radius=28, pierce=999,
                           draw_fn=draw_op, update_fn=upd_op,
                           owner_tag="hazard")
            game.projectiles.append(p)
    def draw(self, surf, cam):
        x=int(self.x-cam[0]); y=int(self.y-cam[1]+math.sin(self.bob)*1)
        # oval crispy body
        pygame.draw.ellipse(surf, COL_BUN, (x-18, y-14, 36, 28))
        pygame.draw.ellipse(surf, COL_BROWN, (x-18, y-14, 36, 28), 2)
        for ox,oy in [(-8,-2),(-2,4),(6,-4),(8,3),(2,-6)]:
            pygame.draw.circle(surf, COL_BROWN, (x+ox,y+oy), 1)
        pygame.draw.circle(surf, COL_WHITE, (x-6,y-4), 3)
        pygame.draw.circle(surf, COL_WHITE, (x+6,y-4), 3)
        pygame.draw.circle(surf, COL_DARK, (x-6,y-4), 1)
        pygame.draw.circle(surf, COL_DARK, (x+6,y-4), 1)
 
 
class MeatSfihaStomper(Enemy):
    """Elite: lobs meat projectiles, slow but tough."""
    def __init__(self, x, y, scale=1.0):
        super().__init__(x, y, hp=320*scale, speed=55, dmg=18,
                         radius=26, color=COL_BROWN, name="Esfiha de Carne", xp=12)
        self.is_elite=True
        self.fire_t = 1.5
    def ai(self, dt, game):
        super().ai(dt, game)
        self.fire_t -= dt
        if self.fire_t <= 0:
            self.fire_t = 2.0
            for k in range(5):
                ang = math.atan2(game.player.y-self.y, game.player.x-self.x) + (k-2)*0.18
                spd = 240
                def draw_m(p, surf, cam):
                    x=int(p.x-cam[0]); y=int(p.y-cam[1])
                    pygame.draw.circle(surf, COL_BROWN, (x,y), 7)
                    pygame.draw.circle(surf, (80,40,20), (x,y), 7, 1)
                game.enemy_projectiles.append(Projectile(
                    self.x, self.y, math.cos(ang)*spd, math.sin(ang)*spd,
                    damage=10, color=COL_BROWN, radius=7, life=2.5,
                    owner_tag="enemy", draw_fn=draw_m))
    def draw(self, surf, cam):
        x=int(self.x-cam[0]); y=int(self.y-cam[1])
        # open-faced pie
        pygame.draw.circle(surf, COL_BUN, (x,y), self.radius)
        pygame.draw.circle(surf, COL_BROWN, (x,y), self.radius, 3)
        pygame.draw.circle(surf, (110,60,30), (x,y), self.radius-6)
        for ox,oy in [(-8,-4),(6,-2),(2,8),(-6,6),(8,5)]:
            pygame.draw.circle(surf, (160,90,50), (x+ox,y+oy), 3)
        pygame.draw.circle(surf, COL_WHITE, (x-6,y-3), 3)
        pygame.draw.circle(surf, COL_WHITE, (x+6,y-3), 3)
        pygame.draw.circle(surf, COL_DARK, (x-6,y-3), 1)
        pygame.draw.circle(surf, COL_DARK, (x+6,y-3), 1)
        self._draw_hp(surf, x, y)
 
 
class HoneyBreadHoverer(Enemy):
    """Elite: drops slowing honey pools."""
    def __init__(self, x, y, scale=1.0):
        super().__init__(x, y, hp=240*scale, speed=75, dmg=15,
                         radius=22, color=COL_HONEY, name="Pão de Mel", xp=10)
        self.is_elite=True
        self.drop_t = 1.0
    def ai(self, dt, game):
        super().ai(dt, game)
        self.drop_t -= dt
        if self.drop_t <= 0:
            self.drop_t = 1.6
            def draw_h(p, surf, cam):
                x=int(p.x-cam[0]); y=int(p.y-cam[1])
                pygame.draw.circle(surf, COL_HONEY, (x,y), 24)
                pygame.draw.circle(surf, (180,130,40), (x,y), 24, 2)
            p = Projectile(self.x, self.y, 0, 0,
                           damage=3, life=3.0, radius=24, pierce=999,
                           slow=0.6, owner_tag="hazard", draw_fn=draw_h)
            p.is_puddle = True
            game.enemy_puddles.append(p)
    def draw(self, surf, cam):
        x=int(self.x-cam[0]); y=int(self.y-cam[1]+math.sin(self.bob)*3)
        pygame.draw.ellipse(surf, COL_HONEY, (x-22, y-16, 44, 32))
        pygame.draw.ellipse(surf, COL_BROWN, (x-22, y-16, 44, 32), 3)
        # drip
        pygame.draw.circle(surf, COL_HONEY, (x, y+14), 4)
        pygame.draw.circle(surf, COL_WHITE, (x-7,y-4), 3)
        pygame.draw.circle(surf, COL_WHITE, (x+7,y-4), 3)
        pygame.draw.circle(surf, COL_DARK, (x-7,y-4), 1)
        pygame.draw.circle(surf, COL_DARK, (x+7,y-4), 1)
        self._draw_hp(surf, x, y)
 
 
class KingCalabrese(Enemy):
    """Miniboss: spinning pizza shooting slices and detaching pepperoni minions."""
    def __init__(self, x, y, scale=1.0):
        super().__init__(x, y, hp=2200*scale, speed=70, dmg=22,
                         radius=46, color=COL_KETCHUP, name="Rei Calabresa", xp=80)
        self.is_boss=True
        self.spin = 0.0
        self.shot_t = 0.8
        self.minion_t = 5.0
    def ai(self, dt, game):
        super().ai(dt, game)
        self.spin += dt * 3
        self.shot_t -= dt
        if self.shot_t <= 0:
            self.shot_t = 0.75
            # 6 slice projectiles in a pinwheel
            for k in range(6):
                a = self.spin + k * math.pi/3
                spd = 220
                def draw_sl(p, surf, cam):
                    x=int(p.x-cam[0]); y=int(p.y-cam[1])
                    pygame.draw.polygon(surf, COL_BUN,
                        [(x,y),
                         (x+math.cos(p.angle-0.3)*14, y+math.sin(p.angle-0.3)*14),
                         (x+math.cos(p.angle+0.3)*14, y+math.sin(p.angle+0.3)*14)])
                    pygame.draw.circle(surf, COL_PEPPERONI,
                        (x+int(math.cos(p.angle)*8), y+int(math.sin(p.angle)*8)), 3)
                pp = Projectile(self.x, self.y, math.cos(a)*spd, math.sin(a)*spd,
                                damage=12, color=COL_BUN, radius=8, life=3.0,
                                owner_tag="enemy", draw_fn=draw_sl)
                pp.angle = a
                game.enemy_projectiles.append(pp)
        self.minion_t -= dt
        if self.minion_t <= 0:
            self.minion_t = 7.0
            for _ in range(3):
                ang = random.uniform(0, math.tau)
                rx = self.x + math.cos(ang)*40
                ry = self.y + math.sin(ang)*40
                game.enemies.append(PepperoniMinion(rx, ry))
    def draw(self, surf, cam):
        x=int(self.x-cam[0]); y=int(self.y-cam[1])
        # base
        pygame.draw.circle(surf, COL_BUN, (x,y), self.radius+4)
        pygame.draw.circle(surf, COL_BROWN, (x,y), self.radius+4, 3)
        pygame.draw.circle(surf, COL_CHEESE, (x,y), self.radius)
        # pepperoni dots that spin
        for k in range(8):
            a = self.spin + k*math.pi/4
            px = x + math.cos(a)*(self.radius-12)
            py = y + math.sin(a)*(self.radius-12)
            pygame.draw.circle(surf, COL_PEPPERONI, (int(px), int(py)), 6)
            pygame.draw.circle(surf, (130,30,30), (int(px), int(py)), 6, 1)
        # crown
        pygame.draw.polygon(surf, COL_MUSTARD,
            [(x-20, y-self.radius), (x-10, y-self.radius-14),
             (x, y-self.radius-6), (x+10, y-self.radius-14),
             (x+20, y-self.radius)])
        self._draw_hp(surf, x, y)
 
 
class PepperoniMinion(Enemy):
    def __init__(self, x, y):
        super().__init__(x, y, hp=18, speed=180, dmg=8,
                         radius=10, color=COL_PEPPERONI, name="Calabresinha", xp=1)
    def draw(self, surf, cam):
        x=int(self.x-cam[0]); y=int(self.y-cam[1])
        pygame.draw.circle(surf, COL_PEPPERONI, (x,y), 10)
        pygame.draw.circle(surf, (130,30,30), (x,y), 10, 1)
        for _ in range(2):
            pygame.draw.circle(surf, (130,30,30),
                (x+random.randint(-4,4), y+random.randint(-4,4)), 1)
 
 
class ChickenPieMatron(Enemy):
    """Miniboss: golden pie, spawns Croquette minions and breathes steam."""
    def __init__(self, x, y, scale=1.0):
        super().__init__(x, y, hp=2600*scale, speed=55, dmg=24,
                         radius=44, color=COL_BUN, name="Matriarca da Empadinha", xp=90)
        self.is_boss=True
        self.minion_t = 3.5
        self.steam_t = 4.0
    def ai(self, dt, game):
        super().ai(dt, game)
        self.minion_t -= dt
        if self.minion_t <= 0:
            self.minion_t = 6.0
            for _ in range(3):
                ang = random.uniform(0, math.tau)
                rx = self.x + math.cos(ang)*60
                ry = self.y + math.sin(ang)*60
                game.enemies.append(ChickenCroquette(rx, ry, scale=1.0))
        self.steam_t -= dt
        if self.steam_t <= 0:
            self.steam_t = 5.0
            base_ang = math.atan2(game.player.y-self.y, game.player.x-self.x)
            for k in range(12):
                a = base_ang + (k-6)*0.07
                spd = 200
                def draw_st(p, surf, cam):
                    x=int(p.x-cam[0]); y=int(p.y-cam[1])
                    pygame.draw.circle(surf, (220,220,220), (x,y), 8)
                    pygame.draw.circle(surf, (180,180,180), (x,y), 8, 1)
                game.enemy_projectiles.append(Projectile(
                    self.x, self.y, math.cos(a)*spd, math.sin(a)*spd,
                    damage=8, color=(220,220,220), radius=8, life=2.0,
                    owner_tag="enemy", draw_fn=draw_st))
    def draw(self, surf, cam):
        x=int(self.x-cam[0]); y=int(self.y-cam[1])
        pygame.draw.ellipse(surf, COL_BUN, (x-self.radius, y-self.radius+2,
                                            self.radius*2, self.radius*2-4))
        pygame.draw.ellipse(surf, COL_BROWN, (x-self.radius, y-self.radius+2,
                                              self.radius*2, self.radius*2-4), 3)
        # lattice
        for i in range(-3,4):
            pygame.draw.line(surf, COL_BROWN,
                (x-self.radius+8, y+i*8), (x+self.radius-8, y+i*8), 2)
            pygame.draw.line(surf, COL_BROWN,
                (x+i*8, y-self.radius+8), (x+i*8, y+self.radius-8), 2)
        pygame.draw.circle(surf, COL_WHITE, (x-10, y-6), 4)
        pygame.draw.circle(surf, COL_WHITE, (x+10, y-6), 4)
        pygame.draw.circle(surf, COL_DARK, (x-10, y-6), 2)
        pygame.draw.circle(surf, COL_DARK, (x+10, y-6), 2)
        self._draw_hp(surf, x, y)
 
 
_BOSS_FINAL_IMG = None

def _load_boss_final_img():
    global _BOSS_FINAL_IMG
    if _BOSS_FINAL_IMG is not None:
        return _BOSS_FINAL_IMG
    base = os.path.dirname(os.path.abspath(__file__))
    raw = pygame.image.load(os.path.join(base, "Boss_transparente.png")).convert_alpha()
    _BOSS_FINAL_IMG = pygame.transform.scale(raw, (190, 190))
    return _BOSS_FINAL_IMG


class SpoiledHotdog(Enemy):
    """FINAL BOSS - colossal moldy doppelganger of Doguinho."""
    def __init__(self, x, y):
        super().__init__(x, y, hp=12000, speed=50, dmg=30,
                         radius=70, color=COL_MOLD, name="O Cachorro-Quente Estragado", xp=500)
        self.is_boss=True
        self.phase = 1
        self.shot_t = 1.0
        self.split_t = 12.0
        # Special attack state machine
        self.special_t = 7.0
        self.special_state = 'idle'   # 'idle', 'warning', 'burst', 'charge'
        self.pending_attack = None
        self.warn_t = 0.0
        self.attack_t = 0.0
        self.burst_fire_t = 0.0
        self.charge_dx = 0.0
        self.charge_dy = 1.0
        self._charge_hit = False
    def ai(self, dt, game):
        # Phase transitions
        if self.hp < self.max_hp * 0.66 and self.phase == 1:
            self.phase = 2
        if self.hp < self.max_hp * 0.33 and self.phase == 2:
            self.phase = 3

        # --- Special attack state machine ---
        if self.special_state == 'idle':
            self.special_t -= dt
            if self.special_t <= 0:
                self.pending_attack = random.choice(['burst', 'charge'])
                self.special_state = 'warning'
                self.warn_t = 1.0
                label = "RAJADA DE PROJÉTEIS!" if self.pending_attack == 'burst' else "INVESTIDA!"
                game.floating_text.append(FloatingText(
                    self.x, self.y - 110, f"!! {label}",
                    color=(255, 40, 40), life=1.2, size=26))

        elif self.special_state == 'warning':
            self.warn_t -= dt
            if self.warn_t <= 0:
                if self.pending_attack == 'burst':
                    self.special_state = 'burst'
                    self.attack_t = 4.0
                    self.burst_fire_t = 0.0
                else:
                    self.special_state = 'charge'
                    self.attack_t = 1.8
                    self.charge_dx, self.charge_dy = vnorm(
                        game.player.x - self.x, game.player.y - self.y)
                    self._charge_hit = False

        elif self.special_state == 'burst':
            self.attack_t -= dt
            self.burst_fire_t -= dt
            if self.burst_fire_t <= 0:
                self.burst_fire_t = 0.12
                dx, dy = vnorm(game.player.x - self.x, game.player.y - self.y)
                for k in range(3):
                    spread = (k - 1) * 0.22
                    ca, sa = math.cos(spread), math.sin(spread)
                    vx = (dx*ca - dy*sa) * 380
                    vy = (dx*sa + dy*ca) * 380
                    def draw_burst(p, surf, cam):
                        bx = int(p.x - cam[0]); by = int(p.y - cam[1])
                        pygame.draw.circle(surf, (180, 60, 20), (bx, by), 9)
                        pygame.draw.circle(surf, (255, 140, 40), (bx, by), 6)
                        pygame.draw.circle(surf, (255, 220, 80), (bx, by), 3)
                    game.enemy_projectiles.append(Projectile(
                        self.x, self.y, vx, vy,
                        damage=15, radius=9, life=2.5,
                        owner_tag="enemy", draw_fn=draw_burst))
            if self.attack_t <= 0:
                self.special_state = 'idle'
                self.special_t = 7.0

        elif self.special_state == 'charge':
            self.attack_t -= dt
            self.x += self.charge_dx * 650 * dt
            self.y += self.charge_dy * 650 * dt
            for _ in range(3):
                game.particles.append(Particle(
                    self.x + random.uniform(-25, 25),
                    self.y + random.uniform(-25, 25),
                    -self.charge_dx * 80 + random.uniform(-60, 60),
                    -self.charge_dy * 80 + random.uniform(-60, 60),
                    0.5, COL_MOLD, size=12, grow=-15))
            if not self._charge_hit:
                cdx = game.player.x - self.x
                cdy = game.player.y - self.y
                if math.hypot(cdx, cdy) < self.radius + game.player.radius:
                    self._charge_hit = True
                    self.touch_cd = 1.5
                    game.player.take_damage(75, game)
                    game.shake(12, 0.4)
                    game.floating_text.append(FloatingText(
                        self.x, self.y - 90, "INVESTIDA!",
                        color=(255, 50, 50), life=1.0, size=28))
            if self.attack_t <= 0 or self._charge_hit:
                self.special_state = 'idle'
                self.special_t = 7.0
            return  # skip normal movement during charge

        # --- Normal movement (idle / warning / burst) ---
        dx, dy = vnorm(game.player.x - self.x, game.player.y - self.y)
        sp = self.speed * self.slow_mult
        self.x += dx * sp * dt
        self.y += dy * sp * dt

        # Ring shots (paused during burst to avoid overlap)
        if self.special_state != 'burst':
            self.shot_t -= dt
            if self.shot_t <= 0:
                self.shot_t = max(0.5, 1.4 - self.phase*0.25)
                count = 8 + self.phase*4
                for k in range(count):
                    a = k * math.tau / count + self.bob*0.2
                    spd = 200 + self.phase*30
                    def draw_cm(p, surf, cam):
                        x=int(p.x-cam[0]); y=int(p.y-cam[1])
                        pygame.draw.circle(surf, (170,160,30), (x,y), 9)
                        pygame.draw.circle(surf, (100,90,10), (x,y), 9, 1)
                    game.enemy_projectiles.append(Projectile(
                        self.x, self.y, math.cos(a)*spd, math.sin(a)*spd,
                        damage=12, radius=9, life=3.0,
                        owner_tag="enemy", draw_fn=draw_cm))

        if self.phase >= 2:
            self.split_t -= dt
            if self.split_t <= 0:
                self.split_t = 9.0
                for _ in range(4):
                    ang = random.uniform(0, math.tau)
                    rx = self.x + math.cos(ang)*60
                    ry = self.y + math.sin(ang)*60
                    game.enemies.append(MaggotSausage(rx, ry))
    def draw(self, surf, cam):
        x=int(self.x-cam[0]); y=int(self.y-cam[1])
        # Warning flash: 3 pulses in 1 second
        if self.special_state == 'warning':
            flash_period = 1.0 / 6.0
            if self.warn_t > 0 and int(self.warn_t / flash_period) % 2 == 1:
                pygame.draw.circle(surf, (255, 30, 30), (x, y), self.radius + 22, 10)
                pygame.draw.circle(surf, (255, 120, 120), (x, y), self.radius + 34, 4)
        # Charge state: red glow outline
        elif self.special_state == 'charge':
            pygame.draw.circle(surf, (220, 50, 50), (x, y), self.radius + 12, 6)
        img = _load_boss_final_img()
        surf.blit(img, (x - img.get_width()//2, y - img.get_height()//2))
        self._draw_hp(surf, x, y)
 
 
class MaggotSausage(Enemy):
    def __init__(self, x, y):
        super().__init__(x, y, hp=28, speed=160, dmg=10,
                         radius=12, color=COL_MOLD, name="Linguiça Larvada", xp=2)
    def draw(self, surf, cam):
        x=int(self.x-cam[0]); y=int(self.y-cam[1])
        pygame.draw.ellipse(surf, COL_MOLD, (x-12, y-8, 24, 16))
        pygame.draw.ellipse(surf, (70,90,40), (x-12, y-8, 24, 16), 2)
        pygame.draw.circle(surf, COL_WHITE, (x-4, y-2), 2)
        pygame.draw.circle(surf, COL_WHITE, (x+4, y-2), 2)
 
 
# ============================================================
#  PLAYER SPRITES
# ============================================================
_PLAYER_SPRITES = None
_SPRITE_W, _SPRITE_H = 150, 108  # 3x original size (50x36)

def _load_player_sprites():
    global _PLAYER_SPRITES
    if _PLAYER_SPRITES is not None:
        return _PLAYER_SPRITES
    base = os.path.dirname(os.path.abspath(__file__))
    keys = ["doguinho_normal", "doguinho_abaixado", "doguinho_direito", "doguinho_esquerdo"]
    normal = {}
    iframe = {}
    for k in keys:
        raw = pygame.image.load(os.path.join(base, f"{k}.png")).convert_alpha()
        scaled = pygame.transform.scale(raw, (_SPRITE_W, _SPRITE_H))
        normal[k] = scaled
        tinted = scaled.copy()
        overlay = pygame.Surface((_SPRITE_W, _SPRITE_H), pygame.SRCALPHA)
        overlay.fill((255, 255, 255, 110))
        tinted.blit(overlay, (0, 0))
        iframe[k] = tinted
    _PLAYER_SPRITES = {"normal": normal, "iframe": iframe}
    return _PLAYER_SPRITES


# ============================================================
#  PLAYER
# ============================================================
class Player:
    def __init__(self, x, y):
        self.x=x; self.y=y
        self.radius=48
        self.hp=100; self.max_hp_base=100; self.max_hp_bonus=0
        self.speed_base=240; self.speed_mult=1.0
        self.iframe=0.0
        self.pickup_radius_base = 80
        self.pickup_mult = 1.0
        self.proj_bonus = 0
        self.crit_chance = 0.0
        self.crit_mult = 1.5
        self.facing = 1
        self.bob = 0.0
        self.walk_t = 0.0
        self.is_moving = False
        self.anim_t = 0.0
        self.anim_frame = 0
    @property
    def max_hp(self): return self.max_hp_base + self.max_hp_bonus
    @property
    def speed(self): return self.speed_base * self.speed_mult
    @property
    def pickup_radius(self): return self.pickup_radius_base * self.pickup_mult
 
    def take_damage(self, dmg, game):
        if self.iframe > 0: return
        self.hp -= dmg
        self.iframe = 0.6
        game.shake(6, 0.18)
        game.floating_text.append(FloatingText(
            self.x, self.y - self.radius - 6,
            f"-{int(dmg)}", color=(255,90,90), size=18))
        for _ in range(6):
            a = random.uniform(0, math.tau); s = random.uniform(80,180)
            game.particles.append(Particle(self.x, self.y,
                math.cos(a)*s, math.sin(a)*s, 0.5,
                COL_KETCHUP, size=4, grow=-3))
        if self.hp <= 0:
            self.hp = 0
            game.game_over = True
 
    def heal(self, amt, game):
        self.hp = min(self.max_hp, self.hp + amt)
        game.floating_text.append(FloatingText(
            self.x, self.y - self.radius - 6,
            f"+{int(amt)}", color=(120,255,150), size=18))
 
    def update(self, dt, keys, game):
        self.iframe = max(0, self.iframe - dt)
        ax = (1 if keys[pygame.K_d] or keys[pygame.K_RIGHT] else 0) - \
             (1 if keys[pygame.K_a] or keys[pygame.K_LEFT]  else 0)
        ay = (1 if keys[pygame.K_s] or keys[pygame.K_DOWN]  else 0) - \
             (1 if keys[pygame.K_w] or keys[pygame.K_UP]    else 0)
        nx, ny = vnorm(ax, ay)
        if nx != 0: self.facing = 1 if nx > 0 else -1
        self.x += nx * self.speed * dt
        self.y += ny * self.speed * dt
        self.x = clamp(self.x, -MAP_HALF, MAP_HALF)
        self.y = clamp(self.y, -MAP_HALF, MAP_HALF)
        self.is_moving = (nx != 0 or ny != 0)
        if self.is_moving:
            self.walk_t += dt
            self.bob = math.sin(self.walk_t * 14) * 2
            self.anim_t += dt
            self.anim_frame = int(self.anim_t / 0.15) % 2
        else:
            self.bob *= 0.85
            self.anim_t += dt
            self.anim_frame = int(self.anim_t / 0.5) % 2
 
    def draw(self, surf, cam):
        x = int(self.x - cam[0])
        y = int(self.y - cam[1] + self.bob)
        sprites = _load_player_sprites()

        if self.is_moving:
            frame_keys = ["doguinho_direito", "doguinho_esquerdo"]
        else:
            frame_keys = ["doguinho_normal", "doguinho_abaixado"]
        key = frame_keys[self.anim_frame]

        use_iframe = self.iframe > 0 and int(self.iframe * 20) % 2 == 0
        img = sprites["iframe"][key] if use_iframe else sprites["normal"][key]

        if self.facing == -1:
            img = pygame.transform.flip(img, True, False)

        surf.blit(img, (x - _SPRITE_W // 2, y - _SPRITE_H // 2))
 
 
# ============================================================
#  GAME
# ============================================================
class Game:
    def __init__(self, screen):
        self.screen = screen
        self.clock = pygame.time.Clock()
        self.font_small = pygame.font.SysFont("Arial", 14, bold=True)
        self.font_med   = pygame.font.SysFont("Arial", 18, bold=True)
        self.font_big   = pygame.font.SysFont("Arial", 28, bold=True)
        self.font_huge  = pygame.font.SysFont("Arial", 48, bold=True)
        # records persist across resets while game is open
        self.record_time = 0.0
        self.record_kills = 0
        self.session_count = 0
        self.reset()
 
    def reset(self):
        self.player = Player(0, 0)
        self.weapons: List[Weapon] = [MayoGun()]
        self.passives: List[Passive] = []
        self.enemies: List[Enemy] = []
        self.projectiles: List[Projectile] = []
        self.enemy_projectiles: List[Projectile] = []
        self.enemy_puddles: List[Projectile] = []
        self.gems: List[XPGem] = []
        self.heals: List[HealPickup] = []
        self.magnets: List[MagnetPickup] = []
        self.magnet_timer: float = 0.0
        self.particles: List[Particle] = []
        self.floating_text: List[FloatingText] = []
        self.cam = [0, 0]
        self.shake_amt = 0.0; self.shake_t = 0.0
        self.time = 0.0
        self.level = 1
        self.xp = 0
        self.xp_to_next = 4
        self.paused = False
        self.choosing_upgrade = False
        self.upgrade_choices = []
        self.rerolls = 7
        self.game_over = False
        self.victory = False
        self.boss_spawned = {}  # minute -> bool
        self.final_boss_spawned = False
        self.spawn_timer = 0.0
        self.kill_count = 0
        self.records_saved = False
        self.new_time_record = False
        self.new_kills_record = False
        self.boss_fight_start = None
        self.boss_fight_duration = None
 
    # --- helpers ---
    def play_sfx(self, kind):
        # No audio assets bundled; safe no-op (could plug into pygame.mixer)
        pass
 
    def shake(self, amt, dur):
        self.shake_amt = max(self.shake_amt, amt)
        self.shake_t = max(self.shake_t, dur)
 
    def find_nearest_enemy(self, x, y, max_dist=99999):
        best = None; bd = max_dist*max_dist
        for e in self.enemies:
            dx = e.x-x; dy = e.y-y
            d = dx*dx + dy*dy
            if d < bd:
                bd = d; best = e
        return best

    def find_nearest_on_screen(self, x, y):
        hw = WIDTH / 2; hh = HEIGHT / 2
        best = None; bd = float('inf')
        for e in self.enemies:
            if abs(e.x - x) > hw or abs(e.y - y) > hh:
                continue
            d = (e.x - x)**2 + (e.y - y)**2
            if d < bd:
                bd = d; best = e
        return best
 
    # --- spawning ---
    def spawn_wave(self, dt):
        # Difficulty scales with time
        minute = self.time / 60.0
        self.spawn_timer -= dt
        # spawn rate: starts ~1/sec, ramps up
        rate = clamp(1.0 - minute*0.07, 0.15, 1.0)
        if not self.final_boss_spawned:
            if self.spawn_timer <= 0:
                self.spawn_timer = rate
                non_boss = sum(1 for e in self.enemies if not e.is_boss and not e.is_elite)
                n = 1 + int(minute * 0.6)
                for _ in range(min(n, max(0, MAX_ENEMIES - non_boss))):
                    self._spawn_one(minute)
            # Elite spawns
            if int(self.time) > 0 and int(self.time) % 90 == 0 and not self.boss_spawned.get(int(self.time)):
                self.boss_spawned[int(self.time)] = True
                self._spawn_elite(minute)
        # Mini-boss every 2 minutes
        for m in (2, 4, 6, 8):
            key = f"mb_{m}"
            if minute >= m and not self.boss_spawned.get(key):
                self.boss_spawned[key] = True
                self._spawn_miniboss(m, minute)
        # Final boss at 10 min
        if minute >= 10 and not self.final_boss_spawned:
            self.final_boss_spawned = True
            self.boss_fight_start = self.time
            ang = random.uniform(0, math.tau)
            sx = self.player.x + math.cos(ang)*420
            sy = self.player.y + math.sin(ang)*420
            self.enemies.append(SpoiledHotdog(sx, sy))
            self.floating_text.append(FloatingText(
                self.player.x, self.player.y-100,
                "O CACHORRO-QUENTE ESTRAGADO SE APROXIMA!",
                color=COL_MOLD, life=4.0, size=28))
            self.shake(12, 0.6)
 
    def _ring_pos(self):
        ang = random.uniform(0, math.tau)
        d = random.uniform(520, 680)
        return self.player.x + math.cos(ang)*d, self.player.y + math.sin(ang)*d
 
    def _spawn_one(self, minute):
        x, y = self._ring_pos()
        scale = 1.0 + minute*0.18
        dmg_scale = min(3.0, 1.0 + minute*0.10)
        spd_scale = min(1.6, 1.0 + minute*0.025)
        r = random.random()
        # Base trio always available: 60% pão de queijo, 25% coca, 15% redbull
        if r < 0.60:      base = CheeseBreadBite(x, y, scale)
        elif r < 0.85:    base = CocaColaFizzer(x, y, scale)
        else:             base = RedBullCharger(x, y, scale)

        r2 = random.random()
        if minute < 5:
            e = base
        elif minute < 10:
            if r2 < 0.75: e = base
            else:         e = ChickenCroquette(x, y, scale)
        else:
            if r2 < 0.55: e = base
            elif r2 < 0.80: e = ChickenCroquette(x, y, scale)
            else:           e = MaggotSausage(x, y)
        e.dmg = int(e.dmg * dmg_scale)
        e.speed = e.speed * spd_scale
        self.enemies.append(e)
 
    def _spawn_elite(self, minute):
        x, y = self._ring_pos()
        scale = 1.0 + minute*0.2
        dmg_scale = min(3.0, 1.0 + minute*0.10)
        e = MeatSfihaStomper(x, y, scale) if random.random() < 0.5 else HoneyBreadHoverer(x, y, scale)
        e.dmg = int(e.dmg * dmg_scale)
        self.enemies.append(e)
        self.floating_text.append(FloatingText(
            self.player.x, self.player.y-80,
            "ELITE CHEGANDO", color=COL_MUSTARD, life=1.6, size=22))
 
    def _spawn_miniboss(self, m, minute):
        x, y = self._ring_pos()
        scale = 1.0 + minute*0.15
        if m % 10 == 5:
            self.enemies.append(KingCalabrese(x, y, scale))
        else:
            self.enemies.append(ChickenPieMatron(x, y, scale))
        self.floating_text.append(FloatingText(
            self.player.x, self.player.y-80,
            "!! MINI-CHEFE !!", color=COL_KETCHUP, life=2.0, size=24))
        self.shake(6, 0.4)
 
    # --- XP / level up ---
    def gain_xp(self, amt):
        self.xp += amt
        while self.xp >= self.xp_to_next:
            self.xp -= self.xp_to_next
            self.level += 1
            self.xp_to_next = int(self.xp_to_next * 1.18 + 1)
            self.start_level_up()
 
    def start_level_up(self):
        choices = self._roll_choices()
        if not choices:
            # Nothing left to learn — auto-heal as a small reward and skip.
            self.player.heal(25, self)
            self.floating_text.append(FloatingText(
                self.player.x, self.player.y - 40,
                "COMPLETAMENTE EQUIPADO!", color=COL_MUSTARD, life=1.5, size=20))
            return
        self.upgrade_choices = choices
        self.choosing_upgrade = True
 
    def _roll_choices(self):
        # Build pool
        # Weapons available to add:
        weapon_classes = [BoomerangCroissant, CreamCheese, SpicySauce,
                          KetchupSplatter, PepperoniShield, SausageRPG]
        owned_weapon_types = {type(w) for w in self.weapons}
        passive_classes = [ExtraBun, SteamHeat, SesameSeeds, PlasticStraw, SaltAndPepper]
        owned_passive_types = {type(p) for p in self.passives}
 
        pool = []
        # Upgrade existing weapons
        for w in self.weapons:
            if w.level < w.max_level:
                pool.append(("upgrade_w", w))
        # Add new weapons (limit to 4 total)
        if len(self.weapons) < 4:
            for cls in weapon_classes:
                if cls not in owned_weapon_types:
                    pool.append(("new_w", cls))
        # Passives
        for p in self.passives:
            if p.level < p.max_level:
                pool.append(("upgrade_p", p))
        if len(self.passives) < 4:
            for cls in passive_classes:
                if cls not in owned_passive_types:
                    pool.append(("new_p", cls))
        random.shuffle(pool)
        return pool[:3] if pool else []
 
    def apply_choice(self, idx):
        if idx < 0 or idx >= len(self.upgrade_choices): return
        kind, obj = self.upgrade_choices[idx]
        if kind == "upgrade_w":
            obj.upgrade()
        elif kind == "new_w":
            self.weapons.append(obj())
        elif kind == "upgrade_p":
            obj.upgrade(); obj.apply(self.player)
        elif kind == "new_p":
            p = obj(); self.passives.append(p); p.apply(self.player)
        # heal a tiny bit on level up
        self.player.heal(15, self)
        self.choosing_upgrade = False
        self.upgrade_choices = []

    def reroll_choices(self):
        if self.rerolls <= 0:
            return
        choices = self._roll_choices()
        if choices:
            self.upgrade_choices = choices
            self.rerolls -= 1

    # --- main loop ---
    def run(self):
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 1/30.0)  # safety
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    running = False
                elif ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_ESCAPE:
                        if self.choosing_upgrade: continue
                        self.paused = not self.paused
                    elif ev.key == pygame.K_r and (self.game_over or self.victory):
                        self.reset()
                    elif ev.key == pygame.K_f:
                        pygame.display.toggle_fullscreen()
                    elif self.choosing_upgrade:
                        if ev.key in (pygame.K_1, pygame.K_KP1): self.apply_choice(0)
                        elif ev.key in (pygame.K_2, pygame.K_KP2): self.apply_choice(1)
                        elif ev.key in (pygame.K_3, pygame.K_KP3): self.apply_choice(2)
                        elif ev.key == pygame.K_r: self.reroll_choices()
 
            if not (self.paused or self.choosing_upgrade or self.game_over or self.victory):
                self.update(dt)
            self.draw()
            pygame.display.flip()
        pygame.quit()
        sys.exit(0)
 
    def update(self, dt):
        self.time += dt
        keys = pygame.key.get_pressed()
        self.player.update(dt, keys, self)
 
        # camera
        target_cx = self.player.x - WIDTH/2
        target_cy = self.player.y - HEIGHT/2
        self.cam[0] = lerp(self.cam[0], target_cx, 6*dt)
        self.cam[1] = lerp(self.cam[1], target_cy, 6*dt)
        self.cam[0] = clamp(self.cam[0], -MAP_HALF, MAP_HALF - WIDTH)
        self.cam[1] = clamp(self.cam[1], -MAP_HALF, MAP_HALF - HEIGHT)
 
        # weapons
        for w in self.weapons:
            w.update(dt, self)
 
        # spawn enemies
        self.spawn_wave(dt)
 
        # enemies update
        for e in self.enemies:
            e.update(dt, self)
        # remove dead
        kept_enemies = []
        for e in self.enemies:
            if e.dead:
                self.kill_count += 1
                # drop xp
                if e.is_boss:
                    # bigger drop
                    for _ in range(8):
                        self.gems.append(XPGem(
                            e.x+random.randint(-30,30), e.y+random.randint(-30,30),
                            value=8))
                else:
                    self.gems.append(XPGem(e.x, e.y, value=e.xp))
                if random.random() < (0.12 if not e.is_boss else 1.0):
                    self.heals.append(HealPickup(e.x, e.y, amount=12 if not e.is_boss else 35))
                if e.is_elite:
                    self.magnets.append(MagnetPickup(e.x, e.y))
                # particles
                for _ in range(8):
                    a = random.uniform(0, math.tau); s = random.uniform(80, 200)
                    self.particles.append(Particle(e.x, e.y,
                        math.cos(a)*s, math.sin(a)*s, 0.6,
                        e.color, size=4, grow=-3))
                if isinstance(e, SpoiledHotdog):
                    self.victory = True
                    self.boss_fight_duration = self.time - (self.boss_fight_start or self.time)
                    self.shake(20, 1.0)
            else:
                kept_enemies.append(e)
        self.enemies = kept_enemies
 
        # projectiles
        for p in self.projectiles:
            p.update(dt)
        # collisions player projectiles vs enemies
        for p in self.projectiles:
            if p.dead: continue
            for e in self.enemies:
                if e.dead: continue
                if e.id in p.hit_ids: continue
                dx = e.x-p.x; dy = e.y-p.y
                if dx*dx + dy*dy <= (e.radius + p.radius)**2:
                    crit = random.random() < self.player.crit_chance
                    dmg = p.damage * (self.player.crit_mult if crit else 1.0)
                    # puddles tick instead of single hit
                    if getattr(p, "is_puddle", False):
                        # ketchup: damage every 0.25s
                        if p._ready:
                            e.take_damage(dmg, self, crit=crit)
                            p._ready = False
                            # apply slow
                            if p.slow > 0:
                                e.slow_t = max(e.slow_t, 0.5)
                                e.slow_mult = min(e.slow_mult, 1.0 - p.slow)
                    else:
                        e.take_damage(dmg, self, crit=crit,
                                      knock=(dx, dy, 200) if p.pierce < 999 else None)
                        # apply slow & dot from special projectiles
                        if p.slow > 0:
                            e.slow_t = max(e.slow_t, 1.2)
                            e.slow_mult = min(e.slow_mult, 1.0 - p.slow)
                        if p.dot > 0:
                            e.dot = max(e.dot, p.dot)
                            e.dot_t = max(e.dot_t, p.dot_dur)
                        p.hit_ids.add(e.id)
                        if p.on_hit: p.on_hit(p, e, self)
                        if p.pierce <= 0:
                            p.dead = True
                            break
                        else:
                            p.pierce -= 1
        self.projectiles = [p for p in self.projectiles if not p.dead]
 
        # enemy projectiles
        for p in self.enemy_projectiles:
            p.update(dt)
            dx = self.player.x-p.x; dy = self.player.y-p.y
            if dx*dx + dy*dy <= (self.player.radius + p.radius)**2:
                self.player.take_damage(p.damage, self)
                p.dead = True
        self.enemy_projectiles = [p for p in self.enemy_projectiles if not p.dead]
        for p in self.enemy_puddles:
            p.update(dt)
        self.enemy_puddles = [p for p in self.enemy_puddles if not p.dead]
 
        # enemy puddles touch player (honey pools)
        for p in self.enemy_puddles:
            dx = self.player.x-p.x; dy = self.player.y-p.y
            if dx*dx + dy*dy <= (self.player.radius + p.radius)**2:
                # slow & tiny dmg
                self.player.speed_mult = min(self.player.speed_mult, 0.6)
                if int(self.time*4) % 2 == 0:
                    # We won't constantly damage; just slow heavily
                    pass
        # Reset speed mult each frame based on passives
        # Recompute passive-derived stats
        # Reset to base then re-apply
        self.player.speed_mult = 1.0
        self.player.max_hp_bonus = 0
        self.player.pickup_mult = 1.0
        self.player.proj_bonus = 0
        self.player.crit_chance = 0.0
        self.player.crit_mult = 1.5
        for p in self.passives: p.apply(self.player)
        # then re-apply puddle slows
        for pud in self.enemy_puddles:
            dx = self.player.x-pud.x; dy = self.player.y-pud.y
            if dx*dx + dy*dy <= (self.player.radius + pud.radius)**2:
                self.player.speed_mult *= 0.55
 
        # enemy touch
        for e in self.enemies:
            dx = self.player.x-e.x; dy = self.player.y-e.y
            d2 = dx*dx + dy*dy
            if d2 <= (self.player.radius + e.radius)**2:
                if e.touch_cd <= 0:
                    self.player.take_damage(e.dmg, self)
                    e.touch_cd = 0.6
                # gentle push apart
                d = math.sqrt(max(d2, 1))
                push = (self.player.radius + e.radius - d)
                if push > 0:
                    nx, ny = dx/d, dy/d
                    self.player.x += nx * push * 0.2
                    self.player.y += ny * push * 0.2
 
        # magnets
        self.magnet_timer = max(0.0, self.magnet_timer - dt)
        for m in self.magnets:
            m.update(dt, self.player)
            if m.collected:
                self.magnet_timer = MagnetPickup.DURATION
                for g in self.gems:
                    g._magnet_spd = 200.0
                self.floating_text.append(FloatingText(
                    self.player.x, self.player.y - 50,
                    "IMA ATIVADO!", color=COL_XP, life=1.5, size=20))
        self.magnets = [m for m in self.magnets if not m.collected]

        # gems
        for g in self.gems:
            if self.magnet_timer > 0:
                spd = getattr(g, '_magnet_spd', 200.0)
                spd += 500.0 * dt
                g._magnet_spd = spd
                dx, dy = self.player.x - g.x, self.player.y - g.y
                d = math.hypot(dx, dy)
                if d > 1:
                    nx, ny = dx / d, dy / d
                    g.x += nx * spd * dt
                    g.y += ny * spd * dt
                g.bob += dt * 5
                if d < self.player.radius + 8:
                    g.collected = True
            else:
                g._magnet_spd = 0.0
                g.update(dt, self.player)
            if g.collected:
                self.gain_xp(g.value)
        self.gems = [g for g in self.gems if not g.collected]
 
        # heals
        for h in self.heals:
            h.update(dt, self.player)
            if h.collected:
                self.player.heal(h.amount, self)
        self.heals = [h for h in self.heals if not h.collected]
 
        # particles & text
        for pa in self.particles: pa.update(dt)
        self.particles = [pa for pa in self.particles if not pa.dead]
        for ft in self.floating_text: ft.update(dt)
        self.floating_text = [ft for ft in self.floating_text if not ft.dead]
 
        # shake decay
        if self.shake_t > 0:
            self.shake_t -= dt
            if self.shake_t <= 0: self.shake_amt = 0
 
    # --- drawing ---
    def draw(self):
        # update records once on the first frame after session ends
        if (self.game_over or self.victory) and not self.records_saved:
            self.records_saved = True
            self.new_time_record = self.time > self.record_time and self.session_count > 0
            self.new_kills_record = self.kill_count > self.record_kills and self.session_count > 0
            self.record_time = max(self.record_time, self.time)
            self.record_kills = max(self.record_kills, self.kill_count)
            self.session_count += 1

        # camera with shake
        sx = sy = 0
        if self.shake_amt > 0:
            sx = random.uniform(-self.shake_amt, self.shake_amt)
            sy = random.uniform(-self.shake_amt, self.shake_amt)
        cam = (self.cam[0]+sx, self.cam[1]+sy)
 
        self.draw_floor(cam)
 
        # gems
        for g in self.gems: g.draw(self.screen, cam)
        for h in self.heals: h.draw(self.screen, cam)
        for m in self.magnets: m.draw(self.screen, cam)
 
        # puddles (drawn before enemies)
        for p in self.projectiles:
            if getattr(p, "is_puddle", False) or getattr(p, "_landed", False):
                p.draw(self.screen, cam)
        for p in self.enemy_puddles: p.draw(self.screen, cam)
 
        # enemies
        # sort by y for slight depth feel
        self.enemies.sort(key=lambda e: e.y)
        for e in self.enemies: e.draw(self.screen, cam)
 
        # player
        self.player.draw(self.screen, cam)
 
        # projectiles (non-puddle)
        for p in self.projectiles:
            if not getattr(p, "is_puddle", False) and not getattr(p, "_landed", False):
                p.draw(self.screen, cam)
        for p in self.enemy_projectiles: p.draw(self.screen, cam)
 
        # particles
        for pa in self.particles: pa.draw(self.screen, cam)
 
        # floating text
        for ft in self.floating_text:
            font = self.font_med if ft.size <= 18 else self.font_big
            s = font.render(ft.text, True, ft.color)
            t = clamp(ft.life / ft.max_life, 0, 1)
            s.set_alpha(int(255*t))
            self.screen.blit(s, (ft.x - cam[0] - s.get_width()/2, ft.y - cam[1]))
 
        self.draw_hud()
 
        if self.paused: self.draw_overlay("PAUSADO", "ESC para continuar")
        if self.choosing_upgrade: self.draw_upgrade_panel()
        if self.game_over: self.draw_end_overlay("DOGUINHO CAIU", COL_KETCHUP)
        if self.victory: self.draw_victory_overlay()
 
    def draw_floor(self, cam):
        self.screen.fill(COL_FLOOR_A)
        tile = 80
        # tile grid
        for gx in range(-1, WIDTH//tile + 2):
            for gy in range(-1, HEIGHT//tile + 2):
                wx = gx*tile + (int(cam[0])//tile)*tile
                wy = gy*tile + (int(cam[1])//tile)*tile
                rx = wx - cam[0]; ry = wy - cam[1]
                if ((wx//tile + wy//tile) % 2) == 0:
                    pygame.draw.rect(self.screen, COL_FLOOR_B,
                        (rx, ry, tile, tile))
        # grout lines
        for gx in range(0, WIDTH+tile, tile):
            x = gx - (cam[0] % tile)
            pygame.draw.line(self.screen, COL_GROUT, (x, 0), (x, HEIGHT), 1)
        for gy in range(0, HEIGHT+tile, tile):
            y = gy - (cam[1] % tile)
            pygame.draw.line(self.screen, COL_GROUT, (0, y), (WIDTH, y), 1)
        # borda do mapa
        bx = -MAP_HALF - cam[0]; by = -MAP_HALF - cam[1]
        bw = MAP_HALF * 2;       bh = MAP_HALF * 2
        pygame.draw.rect(self.screen, (120, 60, 30), (bx, by, bw, bh), 8)
 
    def draw_hud(self):
        # Top bar
        pygame.draw.rect(self.screen, COL_UI_BG, (0, 0, WIDTH, 56))
        pygame.draw.line(self.screen, COL_UI_BORDER, (0, 56), (WIDTH, 56), 2)
 
        # HP bar
        x, y = 16, 12
        bw = 240; bh = 14
        pygame.draw.rect(self.screen, (60,40,40), (x, y, bw, bh))
        ratio = clamp(self.player.hp / self.player.max_hp, 0, 1)
        pygame.draw.rect(self.screen, COL_HP, (x, y, int(bw*ratio), bh))
        pygame.draw.rect(self.screen, COL_UI_BORDER, (x, y, bw, bh), 2)
        s = self.font_small.render(
            f"Vida {int(self.player.hp)}/{int(self.player.max_hp)}", True, COL_WHITE)
        self.screen.blit(s, (x+6, y-2))
 
        # XP bar
        y2 = y + 18
        pygame.draw.rect(self.screen, (30,40,60), (x, y2, bw, 10))
        rxp = clamp(self.xp / self.xp_to_next, 0, 1)
        pygame.draw.rect(self.screen, COL_XP, (x, y2, int(bw*rxp), 10))
        pygame.draw.rect(self.screen, COL_UI_BORDER, (x, y2, bw, 10), 1)
        s = self.font_small.render(f"NVL {self.level}", True, COL_WHITE)
        self.screen.blit(s, (x+bw+8, y2-4))
 
        # Timer
        mm = int(self.time)//60; ss = int(self.time)%60
        s = self.font_big.render(f"{mm:02d}:{ss:02d}", True, COL_WHITE)
        self.screen.blit(s, (WIDTH//2 - s.get_width()//2, 10))
 
        # Kill count
        s = self.font_small.render(f"Lanches Esmagados: {self.kill_count}", True, COL_WHITE)
        self.screen.blit(s, (WIDTH//2 - s.get_width()//2, 38))

        # Magnet timer
        if self.magnet_timer > 0:
            mx = 270
            pygame.draw.circle(self.screen, COL_XP, (mx, 28), 10)
            pygame.draw.circle(self.screen, (40, 80, 160), (mx, 28), 10, 2)
            pygame.draw.rect(self.screen, COL_WHITE, (mx-4, 24, 2, 6))
            pygame.draw.rect(self.screen, COL_WHITE, (mx+2, 24, 2, 6))
            pygame.draw.rect(self.screen, COL_WHITE, (mx-4, 22, 8, 3))
            ms = self.font_small.render(f"IMA {self.magnet_timer:.1f}s", True, COL_XP)
            self.screen.blit(ms, (mx + 14, 20))
 
        # Weapons icons (right)
        wx = WIDTH - 16
        for w in reversed(self.weapons):
            wx -= 44
            pygame.draw.rect(self.screen, (50,40,60), (wx, 8, 40, 40), border_radius=6)
            pygame.draw.rect(self.screen, COL_UI_BORDER, (wx, 8, 40, 40), 2, border_radius=6)
            self._draw_weapon_icon(w, wx+20, 28)
            ls = self.font_small.render(f"L{w.level}", True, COL_WHITE)
            self.screen.blit(ls, (wx+26, 32))
        # passives
        if self.passives:
            px = WIDTH - 16
            for p in reversed(self.passives):
                px -= 30
                pygame.draw.circle(self.screen, (60,55,75), (px, 70), 12)
                pygame.draw.circle(self.screen, COL_UI_BORDER, (px, 70), 12, 2)
                txt = p.name[0]
                ts = self.font_small.render(txt, True, COL_WHITE)
                self.screen.blit(ts, (px-ts.get_width()//2, 64))
                ls = self.font_small.render(f"{p.level}", True, COL_MUSTARD)
                self.screen.blit(ls, (px-4, 80))
 
    def _draw_weapon_icon(self, w, cx, cy):
        if isinstance(w, MayoGun):
            pygame.draw.circle(self.screen, COL_MAYO, (cx, cy), 9)
            pygame.draw.circle(self.screen, COL_DARK, (cx, cy), 9, 1)
        elif isinstance(w, BoomerangCroissant):
            pts = [(cx+math.cos(a)*9, cy+math.sin(a)*5) for a in [0,1,2,3,4,5]]
            pygame.draw.polygon(self.screen, COL_BUN, pts)
            pygame.draw.polygon(self.screen, COL_BROWN, pts, 1)
        elif isinstance(w, CreamCheese):
            pygame.draw.circle(self.screen, COL_CREAM, (cx, cy), 9)
            pygame.draw.circle(self.screen, COL_DARK, (cx, cy), 9, 1)
        elif isinstance(w, SpicySauce):
            pygame.draw.polygon(self.screen, COL_SPICY,
                [(cx,cy-9),(cx+8,cy+4),(cx-8,cy+4)])
        elif isinstance(w, KetchupSplatter):
            pygame.draw.circle(self.screen, COL_KETCHUP, (cx, cy+2), 8)
            pygame.draw.circle(self.screen, COL_KETCHUP, (cx-6, cy-3), 3)
            pygame.draw.circle(self.screen, COL_KETCHUP, (cx+6, cy-2), 4)
        elif isinstance(w, PepperoniShield):
            pygame.draw.circle(self.screen, COL_PEPPERONI, (cx, cy), 9)
            for ox,oy in [(-3,-2),(3,-1),(0,3)]:
                pygame.draw.circle(self.screen, (130,30,30), (cx+ox, cy+oy), 1)
        elif isinstance(w, SausageRPG):
            pygame.draw.ellipse(self.screen, COL_SAUSAGE, (cx-10, cy-4, 20, 8))
            pygame.draw.ellipse(self.screen, COL_SAUSAGE_D, (cx-10, cy-4, 20, 8), 1)
 
    def draw_overlay(self, title, sub):
        s = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        s.fill((0,0,0,160))
        self.screen.blit(s, (0,0))
        t = self.font_huge.render(title, True, COL_MUSTARD)
        self.screen.blit(t, (WIDTH//2-t.get_width()//2, HEIGHT//2-60))
        u = self.font_big.render(sub, True, COL_WHITE)
        self.screen.blit(u, (WIDTH//2-u.get_width()//2, HEIGHT//2+10))

    def draw_end_overlay(self, title, title_color):
        s = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        s.fill((0, 0, 0, 175))
        self.screen.blit(s, (0, 0))

        cy = HEIGHT // 2 - 140

        # title
        t = self.font_huge.render(title, True, title_color)
        self.screen.blit(t, (WIDTH//2 - t.get_width()//2, cy))
        cy += 80

        # divider line
        pygame.draw.line(self.screen, COL_UI_BORDER,
                         (WIDTH//2 - 260, cy), (WIDTH//2 + 260, cy), 1)
        cy += 16

        # current session stats
        sess_label = self.font_med.render("ESTA PARTIDA", True, COL_XP)
        self.screen.blit(sess_label, (WIDTH//2 - sess_label.get_width()//2, cy))
        cy += 28

        mm = int(self.time) // 60; ss = int(self.time) % 60
        time_s = self.font_big.render(f"Tempo:  {mm:02d}:{ss:02d}", True, COL_WHITE)
        kill_s = self.font_big.render(f"Eliminacoes:  {self.kill_count}", True, COL_WHITE)
        self.screen.blit(time_s, (WIDTH//2 - time_s.get_width()//2, cy))
        cy += 36
        self.screen.blit(kill_s, (WIDTH//2 - kill_s.get_width()//2, cy))
        cy += 48

        # divider
        pygame.draw.line(self.screen, COL_UI_BORDER,
                         (WIDTH//2 - 260, cy), (WIDTH//2 + 260, cy), 1)
        cy += 16

        # all-time record
        rec_label = self.font_med.render("RECORDE", True, COL_MUSTARD)
        self.screen.blit(rec_label, (WIDTH//2 - rec_label.get_width()//2, cy))
        cy += 28

        rm = int(self.record_time) // 60; rs = int(self.record_time) % 60
        t_col = COL_MUSTARD if self.new_time_record else COL_WHITE
        k_col = COL_MUSTARD if self.new_kills_record else COL_WHITE
        rec_time_s = self.font_big.render(f"Tempo:  {rm:02d}:{rs:02d}", True, t_col)
        rec_kill_s = self.font_big.render(f"Eliminacoes:  {self.record_kills}", True, k_col)
        self.screen.blit(rec_time_s, (WIDTH//2 - rec_time_s.get_width()//2, cy))
        cy += 36
        self.screen.blit(rec_kill_s, (WIDTH//2 - rec_kill_s.get_width()//2, cy))
        cy += 44

        # new record badge (flashes)
        if self.new_time_record or self.new_kills_record:
            badge = self.font_big.render("* NOVO RECORDE! *", True, COL_MUSTARD)
            badge.set_alpha(int(180 + 75 * abs(math.sin(pygame.time.get_ticks() * 0.004))))
            self.screen.blit(badge, (WIDTH//2 - badge.get_width()//2, cy))
            cy += 40

        # restart prompt (pulses)
        prompt = self.font_med.render("R  para reiniciar", True, COL_WHITE)
        prompt.set_alpha(int(140 + 115 * abs(math.sin(pygame.time.get_ticks() * 0.003))))
        self.screen.blit(prompt, (WIDTH//2 - prompt.get_width()//2, cy))

    def draw_victory_overlay(self):
        s = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        s.fill((0, 0, 0, 185))
        self.screen.blit(s, (0, 0))

        cy = HEIGHT // 2 - 170

        # golden title
        title = self.font_huge.render("FINAL BOSS DERROTADO!", True, COL_MUSTARD)
        self.screen.blit(title, (WIDTH//2 - title.get_width()//2, cy))
        cy += 60

        sub = self.font_big.render("O Cachorro-Quente Estragado foi eliminado!", True, COL_WHITE)
        self.screen.blit(sub, (WIDTH//2 - sub.get_width()//2, cy))
        cy += 50

        pygame.draw.line(self.screen, COL_MUSTARD,
                         (WIDTH//2 - 280, cy), (WIDTH//2 + 280, cy), 2)
        cy += 18

        label = self.font_med.render("ESTATÍSTICAS DA PARTIDA", True, COL_XP)
        self.screen.blit(label, (WIDTH//2 - label.get_width()//2, cy))
        cy += 30

        # total time
        mm = int(self.time) // 60; ss = int(self.time) % 60
        time_s = self.font_big.render(f"Tempo total:  {mm:02d}:{ss:02d}", True, COL_WHITE)
        self.screen.blit(time_s, (WIDTH//2 - time_s.get_width()//2, cy))
        cy += 36

        # boss fight duration
        if self.boss_fight_duration is not None:
            bm = int(self.boss_fight_duration) // 60; bs = int(self.boss_fight_duration) % 60
            boss_s = self.font_big.render(f"Tempo p/ derrotar o boss:  {bm:02d}:{bs:02d}", True, COL_MUSTARD)
            self.screen.blit(boss_s, (WIDTH//2 - boss_s.get_width()//2, cy))
            cy += 36

        # kills
        kill_s = self.font_big.render(f"Inimigos eliminados:  {self.kill_count}", True, COL_WHITE)
        self.screen.blit(kill_s, (WIDTH//2 - kill_s.get_width()//2, cy))
        cy += 48

        pygame.draw.line(self.screen, COL_UI_BORDER,
                         (WIDTH//2 - 280, cy), (WIDTH//2 + 280, cy), 1)
        cy += 14

        # records
        rec_label = self.font_med.render("RECORDE", True, COL_MUSTARD)
        self.screen.blit(rec_label, (WIDTH//2 - rec_label.get_width()//2, cy))
        cy += 26

        rm = int(self.record_time) // 60; rs = int(self.record_time) % 60
        t_col = COL_MUSTARD if self.new_time_record else COL_WHITE
        k_col = COL_MUSTARD if self.new_kills_record else COL_WHITE
        self.screen.blit(self.font_big.render(f"Tempo:  {rm:02d}:{rs:02d}", True, t_col),
                         (WIDTH//2 - self.font_big.size(f"Tempo:  {rm:02d}:{rs:02d}")[0]//2, cy))
        cy += 32
        self.screen.blit(self.font_big.render(f"Eliminacoes:  {self.record_kills}", True, k_col),
                         (WIDTH//2 - self.font_big.size(f"Eliminacoes:  {self.record_kills}")[0]//2, cy))
        cy += 40

        if self.new_time_record or self.new_kills_record:
            badge = self.font_big.render("* NOVO RECORDE! *", True, COL_MUSTARD)
            badge.set_alpha(int(180 + 75 * abs(math.sin(pygame.time.get_ticks() * 0.004))))
            self.screen.blit(badge, (WIDTH//2 - badge.get_width()//2, cy))
            cy += 36

        prompt = self.font_med.render("R  para jogar novamente", True, COL_WHITE)
        prompt.set_alpha(int(140 + 115 * abs(math.sin(pygame.time.get_ticks() * 0.003))))
        self.screen.blit(prompt, (WIDTH//2 - prompt.get_width()//2, cy))

    def draw_upgrade_panel(self):
        s = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        s.fill((0,0,0,180))
        self.screen.blit(s, (0,0))
        title = self.font_huge.render("SUBIU DE NÍVEL!", True, COL_MUSTARD)
        self.screen.blit(title, (WIDTH//2-title.get_width()//2, 80))
        sub = self.font_med.render("Escolha uma melhoria (pressione 1, 2 ou 3)", True, COL_WHITE)
        self.screen.blit(sub, (WIDTH//2-sub.get_width()//2, 140))

        # Reroll button
        btn_w, btn_h = 260, 42
        btn_x = WIDTH//2 - btn_w//2
        btn_y = HEIGHT - 90
        if self.rerolls > 0:
            btn_color = (60, 50, 80)
            border_color = COL_UI_BORDER
            label_color = COL_WHITE
        else:
            btn_color = (35, 30, 45)
            border_color = (80, 70, 90)
            label_color = (90, 80, 100)
        pygame.draw.rect(self.screen, btn_color, (btn_x, btn_y, btn_w, btn_h), border_radius=8)
        pygame.draw.rect(self.screen, border_color, (btn_x, btn_y, btn_w, btn_h), 2, border_radius=8)
        reroll_txt = f"R - Rerolar  ({self.rerolls} restante)" if self.rerolls == 1 else \
                     f"R - Rerolar  ({self.rerolls} restantes)" if self.rerolls > 1 else \
                     "R - Rerolar  (esgotado)"
        rs = self.font_med.render(reroll_txt, True, label_color)
        self.screen.blit(rs, (btn_x + btn_w//2 - rs.get_width()//2, btn_y + btn_h//2 - rs.get_height()//2))
 
        if not self.upgrade_choices:
            done = self.font_big.render("Nada mais para aprender. Pressione qualquer número.", True, COL_WHITE)
            self.screen.blit(done, (WIDTH//2-done.get_width()//2, HEIGHT//2))
            return
 
        card_w = 280; card_h = 320
        gap = 30
        total = card_w * len(self.upgrade_choices) + gap * (len(self.upgrade_choices)-1)
        x0 = WIDTH//2 - total//2
        y0 = HEIGHT//2 - card_h//2 + 20
        for i, (kind, obj) in enumerate(self.upgrade_choices):
            cx = x0 + i*(card_w+gap)
            pygame.draw.rect(self.screen, COL_UI_BG, (cx, y0, card_w, card_h), border_radius=10)
            pygame.draw.rect(self.screen, COL_UI_BORDER, (cx, y0, card_w, card_h), 3, border_radius=10)
            # number
            num = self.font_huge.render(str(i+1), True, COL_MUSTARD)
            self.screen.blit(num, (cx+16, y0+8))
            # name + type
            if kind == "new_w":
                name = obj.name; desc = obj.desc; typ = "NOVA ARMA"
                # icon
                w_inst = obj()
                self._draw_weapon_icon(w_inst, cx+card_w//2, y0+100)
            elif kind == "upgrade_w":
                name = obj.name; desc = obj.desc; typ = f"ARMA NVL {obj.level} -> {obj.level+1}"
                self._draw_weapon_icon(obj, cx+card_w//2, y0+100)
            elif kind == "new_p":
                name = obj.name; desc = obj.desc; typ = "NOVO PASSIVO"
            elif kind == "upgrade_p":
                name = obj.name; desc = obj.desc; typ = f"PASSIVO NVL {obj.level} -> {obj.level+1}"
 
            ts = self.font_small.render(typ, True, COL_XP if "ARMA" in typ else COL_MUSTARD)
            self.screen.blit(ts, (cx+card_w//2-ts.get_width()//2, y0+50))
            ns = self.font_big.render(name, True, COL_WHITE)
            self.screen.blit(ns, (cx+card_w//2-ns.get_width()//2, y0+140))
            # description wrap
            self._wrap_text(desc, self.font_small, cx+16, y0+200, card_w-32, COL_WHITE)
 
    def _wrap_text(self, text, font, x, y, max_w, color):
        words = text.split()
        line = ""
        ly = y
        for w in words:
            test = (line + " " + w).strip()
            if font.size(test)[0] > max_w:
                surf = font.render(line, True, color)
                self.screen.blit(surf, (x, ly))
                ly += font.get_linesize()
                line = w
            else:
                line = test
        if line:
            surf = font.render(line, True, color)
            self.screen.blit(surf, (x, ly))
 
 
# ============================================================
#  TITLE / MAIN
# ============================================================
def _draw_tutorial(screen, fonts, t_ms):
    font_big, font_med, font_sm = fonts
    screen.fill(COL_UI_BG)

    # Fundo decorativo com grade
    tile = 60
    for gx in range(0, WIDTH + tile, tile):
        for gy in range(0, HEIGHT + tile, tile):
            if (gx // tile + gy // tile) % 2 == 0:
                pygame.draw.rect(screen, (38, 32, 52), (gx, gy, tile, tile))

    # Painel central
    panel_w, panel_h = 860, 480
    px = WIDTH // 2 - panel_w // 2
    py = HEIGHT // 2 - panel_h // 2
    pygame.draw.rect(screen, (28, 22, 42), (px, py, panel_w, panel_h), border_radius=14)
    pygame.draw.rect(screen, COL_UI_BORDER, (px, py, panel_w, panel_h), 3, border_radius=14)

    # Título do tutorial
    title = font_big.render("COMO JOGAR", True, COL_MUSTARD)
    screen.blit(title, (WIDTH // 2 - title.get_width() // 2, py + 18))
    pygame.draw.line(screen, COL_UI_BORDER,
                     (px + 40, py + 72), (px + panel_w - 40, py + 72), 1)

    # Itens do tutorial
    entries = [
        (COL_XP,       "MOVIMENTO",      "Use WASD ou as setas do teclado para mover o Doguinho."),
        (COL_MUSTARD,  "ARMAS",          "As armas disparam automaticamente nos inimigos mais próximos."),
        (COL_KETCHUP,  "INIMIGOS",       "Evite o contato com os lanches malucos — eles drenam sua vida!"),
        (COL_XP,       "XP E NÍVEL",     "Colete as gemas azuis deixadas pelos inimigos para subir de nível."),
        (COL_MUSTARD,  "MELHORIAS",      "Ao subir de nível, pressione 1, 2 ou 3 para escolher uma melhoria."),
        (COL_HP,       "CURA",           "Passe sobre os itens de coração no chão para recuperar vida."),
        (COL_WHITE,    "PAUSA",          "Pressione ESC para pausar o jogo. Pressione F para tela cheia."),
    ]

    col_left  = px + 50
    col_right = px + 200
    row_h     = 48
    y0        = py + 90

    for i, (color, label, desc) in enumerate(entries):
        ry = y0 + i * row_h
        # bolinha colorida
        pygame.draw.circle(screen, color, (col_left + 8, ry + 10), 7)
        # rótulo em destaque
        ls = font_med.render(label, True, color)
        screen.blit(ls, (col_right - ls.get_width(), ry))
        # descrição
        ds = font_sm.render(desc, True, COL_WHITE)
        screen.blit(ds, (col_right + 12, ry + 4))

    # Prompt pulsante
    alpha = int(140 + 115 * abs(math.sin(t_ms * 0.003)))
    prompt = font_med.render("Pressione ENTER para iniciar!", True, COL_MUSTARD)
    prompt.set_alpha(alpha)
    screen.blit(prompt, (WIDTH // 2 - prompt.get_width() // 2, py + panel_h + 22))


def main():
    pygame.init()
    pygame.display.set_caption("Doguinho Survivors")
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    game = Game(screen)

    font_big = pygame.font.SysFont("Arial", 56, bold=True)
    font_med = pygame.font.SysFont("Arial", 22, bold=True)
    font_sm  = pygame.font.SysFont("Arial", 16)
    fonts = (font_med, font_med, font_sm)
    clock = pygame.time.Clock()

    # state: "title" -> "tutorial" -> game
    state = "title"

    while state != "game":
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit(0)
            elif ev.type == pygame.KEYDOWN:
                if state == "title":
                    state = "tutorial"
                elif state == "tutorial" and ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    state = "game"

        t_ms = pygame.time.get_ticks()

        if state == "title":
            screen.fill(COL_FLOOR_A)
            # decorative hotdog
            pygame.draw.ellipse(screen, COL_BUN, (WIDTH//2-90, 280, 180, 80))
            pygame.draw.ellipse(screen, COL_BROWN, (WIDTH//2-90, 280, 180, 80), 4)
            pygame.draw.ellipse(screen, COL_SAUSAGE, (WIDTH//2-78, 300, 156, 50))
            pygame.draw.ellipse(screen, COL_SAUSAGE_D, (WIDTH//2-78, 300, 156, 50), 3)
            pts = []
            for i in range(-66, 67, 6):
                pts.append((WIDTH//2 + i, 296 + math.sin(i*0.4 + t_ms*0.003)*6))
            pygame.draw.lines(screen, COL_MUSTARD, False, pts, 5)
            t = font_big.render("DOGUINHO SURVIVORS", True, COL_KETCHUP)
            screen.blit(t, (WIDTH//2-t.get_width()//2, 120))
            sub = font_med.render("Um cachorro-quente vs. o apocalipse dos lanches.", True, COL_DARK)
            screen.blit(sub, (WIDTH//2-sub.get_width()//2, 200))
            prompt = font_med.render("Pressione qualquer tecla para começar", True, COL_DARK)
            prompt.set_alpha(int(120 + 135*abs(math.sin(t_ms*0.003))))
            screen.blit(prompt, (WIDTH//2-prompt.get_width()//2, 500))

        elif state == "tutorial":
            _draw_tutorial(screen, fonts, t_ms)

        pygame.display.flip()
        clock.tick(60)

    game.run()
 
 
if __name__ == "__main__":
    main()