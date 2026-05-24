"""
船体物理模块
实现船体质态管理、划桨机制、物理运动计算
新操控逻辑：左划、右划、冲刺（带冷却）+ 河水自动流动
"""

import math
import pygame
from typing import Tuple, List, Optional, Dict
from config.constants import *
from utils.helpers import Vector2, clamp, lerp, distance


class Paddle:
    """船桨类"""
    
    def __init__(self, is_left: bool):
        self.is_left = is_left
        self.is_paddling = False
        self.paddle_progress = 0.0
        self.paddle_duration = BOAT['paddle_cooldown']
        self.is_in_water = False
        self.cooldown = 0.0
    
    def can_paddle(self) -> bool:
        """检查是否可以划桨"""
        return self.cooldown <= 0.0 and not self.is_paddling
    
    def start_paddle(self) -> bool:
        """开始划桨动作"""
        if not self.can_paddle():
            return False
        
        self.is_paddling = True
        self.paddle_progress = 0.0
        self.cooldown = self.paddle_duration
        return True
    
    def update(self, dt: float):
        """更新船桨动画和冷却"""
        if self.cooldown > 0:
            self.cooldown -= dt
        
        if self.is_paddling:
            self.paddle_progress += dt / 0.25
            if self.paddle_progress >= 1.0:
                self.is_paddling = False
                self.paddle_progress = 0.0
                self.is_in_water = False
            else:
                self.is_in_water = 0.2 <= self.paddle_progress <= 0.7
    
    def get_draw_angle(self) -> float:
        """获取绘制角度（弧度）"""
        if not self.is_paddling:
            return 0.0
        
        t = self.paddle_progress
        side = 1 if self.is_left else -1
        
        if t < 0.2:
            angle = lerp(0, side * 80 * math.pi / 180, t / 0.2)
        elif t < 0.7:
            angle = side * 80 * math.pi / 180
        else:
            angle = lerp(side * 80 * math.pi / 180, 0, (t - 0.7) / 0.3)
        
        return angle
    
    def get_cooldown_percent(self) -> float:
        """获取冷却百分比"""
        return max(0.0, self.cooldown / self.paddle_duration)


class Boat:
    """船体类 - 处理所有船体物理和划桨逻辑"""
    
    def __init__(self, x: float, y: float, color: Tuple[int, int, int], 
                 player_id: int = 0, is_ai: bool = False):
        self.position = Vector2(x, y)
        self.velocity = Vector2(0, 0)
        self.acceleration = Vector2(0, 0)
        self.angle = 0.0
        self.angular_velocity = 0.0
        self.color = color
        self.player_id = player_id
        self.is_ai = is_ai
        
        self.width = BOAT['width']
        self.height = BOAT['height']
        self.mass = BOAT['mass']
        
        self.left_paddle = Paddle(is_left=True)
        self.right_paddle = Paddle(is_left=False)
        
        self.boost_cooldown = 0.0
        self.boost_active = False
        self.boost_remaining = 0.0
        
        self.health = BOAT['max_health']
        self.max_health = BOAT['max_health']
        self.stamina = BOAT['max_stamina']
        self.max_stamina = BOAT['max_stamina']
        
        self.sway_angle = 0.0
        self.pitch_angle = 0.0
        self.bump_offset = Vector2(0, 0)
        
        self.mistakes = 0
        self.distance_traveled = 0.0
        self.top_speed = 0.0
        self.average_speed = 0.0
        self.speed_samples = []
        
        self.active_buffs = {}
        self.shield_active = False
        
        self.is_stunned = False
        self.stun_timer = 0.0
        
        self.collision_cooldown = 0.0
        
        self._last_position = Vector2(x, y)
        self._target_angle = 0.0
    
    def paddle_left(self) -> bool:
        """左划桨 - 提供动力并向左转"""
        if self.is_stunned:
            return False
        
        if self.stamina < BOAT['stamina_per_paddle']:
            return False
        
        if not self.left_paddle.start_paddle():
            return False
        
        self.stamina -= BOAT['stamina_per_paddle']
        
        power = PADDLE['left_power']
        force = Vector2(power, 0)
        self.acceleration += force / self.mass
        
        self.angular_velocity += PADDLE['left_turn']
        
        self._update_pitch(power, 'left')
        
        return True
    
    def paddle_right(self) -> bool:
        """右划桨 - 提供动力并向右转"""
        if self.is_stunned:
            return False
        
        if self.stamina < BOAT['stamina_per_paddle']:
            return False
        
        if not self.right_paddle.start_paddle():
            return False
        
        self.stamina -= BOAT['stamina_per_paddle']
        
        power = PADDLE['right_power']
        force = Vector2(power, 0)
        self.acceleration += force / self.mass
        
        self.angular_velocity += PADDLE['right_turn']
        
        self._update_pitch(power, 'right')
        
        return True
    
    def boost(self) -> bool:
        """冲刺 - 强力加速"""
        if self.is_stunned:
            return False
        
        if self.boost_cooldown > 0:
            return False
        
        if self.stamina < BOAT['stamina_per_boost']:
            return False
        
        self.stamina -= BOAT['stamina_per_boost']
        self.boost_cooldown = BOAT['boost_cooldown']
        self.boost_active = True
        self.boost_remaining = BOAT['boost_duration']
        
        return True
    
    def _update_pitch(self, power: float, side: str):
        """更新俯仰和摇摆角度"""
        target_pitch = (power / PADDLE['left_power']) * 0.06
        self.pitch_angle = lerp(self.pitch_angle, target_pitch, 0.3)
        
        sway_side = -0.1 if side == 'left' else 0.1
        self.sway_angle = lerp(self.sway_angle, sway_side, 0.25)
    
    def take_damage(self, amount: float, cause: str = 'collision'):
        """受到伤害"""
        if self.shield_active:
            return
        
        self.health -= amount
        self.health = max(0, self.health)
        
        if cause == 'collision':
            self.is_stunned = True
            self.stun_timer = 0.5
            self.velocity.x *= 0.4
        
        self.bump_offset = Vector2(-5, 0)
    
    def apply_buff(self, buff_type: str, duration: float, effect: float):
        """应用增益效果"""
        self.active_buffs[buff_type] = {
            'end_time': pygame.time.get_ticks() + duration,
            'effect': effect
        }
        
        if buff_type == 'shield':
            self.shield_active = True
    
    def update_buffs(self, current_time: int):
        """更新增益效果状态"""
        expired = []
        for buff_type, buff_data in self.active_buffs.items():
            if current_time > buff_data['end_time']:
                expired.append(buff_type)
        
        for buff_type in expired:
            del self.active_buffs[buff_type]
            if buff_type == 'shield':
                self.shield_active = False
    
    def get_speed_multiplier(self) -> float:
        """获取当前速度倍率（来自buff）"""
        multiplier = 1.0
        
        if self.boost_active:
            multiplier *= BOAT['boost_power_multiplier']
        
        for buff_type, buff_data in self.active_buffs.items():
            if buff_type in ['speed_current', 'boost']:
                multiplier *= buff_data['effect']
        
        return multiplier
    
    def get_correction_factor(self) -> float:
        """获取航向修正因子"""
        if 'correct' in self.active_buffs:
            return self.active_buffs['correct']['effect']
        return 1.0
    
    def get_boost_cooldown_percent(self) -> float:
        """获取冲刺冷却百分比（0-1）"""
        return max(0.0, self.boost_cooldown / BOAT['boost_cooldown'])
    
    def get_boost_cooldown_seconds(self) -> float:
        """获取冲刺冷却剩余秒数"""
        return max(0.0, self.boost_cooldown)
    
    def update(self, dt: float, water_resistance: float = 1.0, 
               current_force: Optional[Vector2] = None):
        """更新船体物理状态
        
        Args:
            dt: 时间步长（秒）
            water_resistance: 水阻力系数
            current_force: 水流作用力
        """
        current_time = pygame.time.get_ticks()
        
        self.update_buffs(current_time)
        
        if self.boost_cooldown > 0:
            self.boost_cooldown -= dt
        
        if self.boost_active:
            self.boost_remaining -= dt
            if self.boost_remaining <= 0:
                self.boost_active = False
        
        if self.is_stunned:
            self.stun_timer -= dt
            if self.stun_timer <= 0:
                self.is_stunned = False
        
        if self.collision_cooldown > 0:
            self.collision_cooldown -= dt
        
        self.left_paddle.update(dt)
        self.right_paddle.update(dt)
        
        self.stamina = min(self.max_stamina, self.stamina + BOAT['stamina_regen'] * dt * 60)
        
        auto_flow = Vector2(PHYSICS['auto_flow_speed'], 0)
        self.acceleration += auto_flow / self.mass
        
        if current_force:
            self.acceleration += current_force / self.mass
        
        speed_mul = self.get_speed_multiplier()
        self.velocity += self.acceleration * dt * 60 * speed_mul
        
        speed = self.velocity.magnitude()
        max_speed = PHYSICS['max_speed'] * speed_mul
        if speed > max_speed:
            self.velocity = self.velocity.normalized() * max_speed
        
        resistance = PHYSICS['water_resistance_base'] * water_resistance
        self.velocity.x *= (1 - resistance * dt * 60)
        self.velocity.y *= (1 - resistance * dt * 60 * 1.5)
        
        self.velocity.x *= (1 - PHYSICS['air_resistance'] * dt * 60)
        
        self.position += self.velocity * dt * 60
        
        dist = distance(self.position.x, self.position.y, 
                       self._last_position.x, self._last_position.y)
        self.distance_traveled += dist
        self._last_position = Vector2(self.position.x, self.position.y)
        
        current_speed = self.velocity.magnitude()
        self.speed_samples.append(current_speed)
        if len(self.speed_samples) > 60:
            self.speed_samples.pop(0)
        self.average_speed = sum(self.speed_samples) / len(self.speed_samples)
        self.top_speed = max(self.top_speed, current_speed)
        
        self.angle += self.angular_velocity * dt * 60
        
        max_angular_vel = 0.12
        if abs(self.angular_velocity) > max_angular_vel:
            self.angular_velocity = max_angular_vel * (1 if self.angular_velocity > 0 else -1)
        
        self.angular_velocity *= 0.88
        
        correction = self.get_correction_factor()
        self.angle = lerp(self.angle, self._target_angle, 0.015 * correction)
        
        self.sway_angle *= 0.88
        self.pitch_angle *= 0.85
        self.bump_offset *= 0.7
        
        self.acceleration = Vector2(0, 0)
    
    def get_corners(self) -> List[Tuple[float, float]]:
        """获取船体四个角的坐标（用于碰撞检测）"""
        cos_a = math.cos(self.angle + self.sway_angle)
        sin_a = math.sin(self.angle + self.sway_angle)
        
        hw = self.width / 2
        hh = self.height / 2
        
        corners = [
            (hw, hh),
            (-hw, hh),
            (-hw, -hh),
            (hw, -hh),
        ]
        
        transformed = []
        for cx, cy in corners:
            rx = cx * cos_a - cy * sin_a + self.position.x + self.bump_offset.x
            ry = cx * sin_a + cy * cos_a + self.position.y + self.bump_offset.y
            transformed.append((rx, ry))
        
        return transformed
    
    def get_bounding_box(self) -> Tuple[float, float, float, float]:
        """获取包围盒"""
        corners = self.get_corners()
        xs = [c[0] for c in corners]
        ys = [c[1] for c in corners]
        return (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
    
    def reset(self, x: float, y: float):
        """重置船体状态"""
        self.position = Vector2(x, y)
        self.velocity = Vector2(0, 0)
        self.acceleration = Vector2(0, 0)
        self.angle = 0.0
        self.angular_velocity = 0.0
        self._target_angle = 0.0
        self.health = self.max_health
        self.stamina = self.max_stamina
        self.boost_cooldown = 0.0
        self.boost_active = False
        self.boost_remaining = 0.0
        self.sway_angle = 0.0
        self.pitch_angle = 0.0
        self.bump_offset = Vector2(0, 0)
        self.mistakes = 0
        self.distance_traveled = 0.0
        self.top_speed = 0.0
        self.average_speed = 0.0
        self.speed_samples = []
        self.active_buffs = {}
        self.shield_active = False
        self.is_stunned = False
        self.stun_timer = 0.0
        self._last_position = Vector2(x, y)
    
    def draw(self, surface: pygame.Surface, camera_offset: Tuple[float, float]):
        """绘制船体"""
        screen_x = self.position.x - camera_offset[0] + self.bump_offset.x
        screen_y = self.position.y - camera_offset[1] + self.bump_offset.y
        
        total_angle = self.angle + self.sway_angle + self.pitch_angle
        
        self._draw_paddles(surface, screen_x, screen_y, total_angle)
        self._draw_boat_body(surface, screen_x, screen_y, total_angle)
        
        if self.boost_active:
            self._draw_boost_effect(surface, screen_x, screen_y)
        
        if self.shield_active:
            self._draw_shield(surface, screen_x, screen_y)
    
    def _draw_boat_body(self, surface: pygame.Surface, cx: float, cy: float, angle: float):
        """绘制船体主体"""
        boat_surface = pygame.Surface((self.width + 40, self.height + 40), pygame.SRCALPHA)
        
        body_rect = pygame.Rect(
            20, 20 + self.height * 0.15,
            self.width, self.height * 0.7
        )
        pygame.draw.ellipse(boat_surface, self.color, body_rect)
        
        border_color = tuple(max(0, c - 60) for c in self.color)
        pygame.draw.ellipse(boat_surface, border_color, body_rect, 3)
        
        highlight_color = tuple(min(255, c + 50) for c in self.color)
        deck_rect = pygame.Rect(
            25, 20 + self.height * 0.05,
            self.width - 10, self.height * 0.35
        )
        pygame.draw.ellipse(boat_surface, highlight_color, deck_rect)
        
        bow_points = [
            (self.width + 20, 20 + self.height * 0.35),
            (self.width + 38, 20 + self.height * 0.5),
            (self.width + 20, 20 + self.height * 0.65),
        ]
        pygame.draw.polygon(boat_surface, self.color, bow_points)
        pygame.draw.polygon(boat_surface, border_color, bow_points, 2)
        
        rotated_boat = pygame.transform.rotate(boat_surface, -math.degrees(angle))
        boat_rect = rotated_boat.get_rect(center=(cx, cy))
        surface.blit(rotated_boat, boat_rect.topleft)
    
    def _draw_paddles(self, surface: pygame.Surface, cx: float, cy: float, boat_angle: float):
        """绘制船桨"""
        self._draw_single_paddle(surface, cx, cy, boat_angle, self.left_paddle, True)
        self._draw_single_paddle(surface, cx, cy, boat_angle, self.right_paddle, False)
    
    def _draw_single_paddle(self, surface: pygame.Surface, cx: float, cy: float, 
                            boat_angle: float, paddle: Paddle, is_left: bool):
        """绘制单只船桨"""
        side_mult = 1 if is_left else -1
        
        base_x = cx + side_mult * (self.width * 0.28)
        base_y = cy + side_mult * 6
        
        paddle_angle = boat_angle + paddle.get_draw_angle()
        
        paddle_length = BOAT['paddle_length']
        end_x = base_x + math.sin(paddle_angle) * paddle_length * side_mult
        end_y = base_y + math.cos(paddle_angle) * paddle_length * 0.75
        
        paddle_color = (139, 90, 43)
        if paddle.is_in_water:
            paddle_color = (80, 170, 210)
        
        pygame.draw.line(surface, paddle_color, 
                        (int(base_x), int(base_y)), 
                        (int(end_x), int(end_y)), 7)
        
        pygame.draw.line(surface, (90, 50, 15), 
                        (int(base_x), int(base_y)), 
                        (int(end_x), int(end_y)), 2)
        
        blade_size = 18
        blade_color = (160, 110, 60)
        if paddle.is_in_water:
            blade_color = (60, 150, 190)
        
        blade_end_x = base_x + math.sin(paddle_angle) * (paddle_length + 12) * side_mult
        blade_end_y = base_y + math.cos(paddle_angle) * (paddle_length + 12) * 0.75
        
        pygame.draw.ellipse(surface, blade_color,
                           (int(blade_end_x) - blade_size // 2, 
                            int(blade_end_y) - blade_size // 3,
                            blade_size, blade_size // 1.5))
        
        if paddle.is_in_water:
            splash_radius = 10 + int(paddle.paddle_progress * 6)
            for i in range(3):
                offset = i * 0.6
                pygame.draw.circle(surface, (200, 240, 255, 180),
                                  (int(end_x + offset), int(end_y - 3)),
                                  splash_radius - i * 3, 1)
        
        cooldown_pct = paddle.get_cooldown_percent()
        if cooldown_pct > 0:
            bar_width = 30
            bar_height = 4
            bar_x = base_x - bar_width // 2
            bar_y = base_y - 25 * side_mult
            
            pygame.draw.rect(surface, (50, 50, 50), (bar_x, bar_y, bar_width, bar_height))
            filled_width = int(bar_width * (1 - cooldown_pct))
            pygame.draw.rect(surface, (100, 200, 100), (bar_x, bar_y, filled_width, bar_height))
    
    def _draw_boost_effect(self, surface: pygame.Surface, cx: float, cy: float):
        """绘制冲刺特效"""
        time = pygame.time.get_ticks() / 50
        pulse = 0.8 + 0.2 * math.sin(time)
        
        for i in range(3):
            offset_x = -20 - i * 15
            alpha = 200 - i * 50
            radius = (15 + i * 5) * pulse
            
            effect_surface = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(effect_surface, (255, 200, 50, alpha),
                              (radius, radius), radius)
            surface.blit(effect_surface, (cx + offset_x - radius, cy - radius))
        
        boost_text = "冲刺!"
        from utils.font_manager import render_text
        text = render_text(boost_text, 20, (255, 220, 50))
        text_rect = text.get_rect(center=(cx, cy - 50))
        surface.blit(text, text_rect)
    
    def _draw_shield(self, surface: pygame.Surface, cx: float, cy: float):
        """绘制护盾效果"""
        time = pygame.time.get_ticks() / 200
        pulse = 0.9 + 0.1 * math.sin(time)
        
        shield_surface = pygame.Surface((self.width + 70, self.height + 70), pygame.SRCALPHA)
        
        for i in range(3):
            alpha = 120 - i * 35
            radius = (self.width // 2 + 25 + i * 6) * pulse
            pygame.draw.circle(shield_surface, (255, 255, 0, alpha),
                              ((self.width + 70) // 2, (self.height + 70) // 2),
                              int(radius), 4)
        
        surface.blit(shield_surface, (cx - (self.width + 70) // 2, cy - (self.height + 70) // 2))
