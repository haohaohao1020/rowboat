"""
船体物理模块
实现船体质态管理、划桨机制、物理运动计算
"""

import math
import pygame
from typing import Tuple, List, Optional, Dict
from config.constants import *
from utils.helpers import Vector2, clamp, normalize_angle, lerp, smooth_step, distance


class Paddle:
    """船桨类"""
    
    def __init__(self, is_left: bool):
        self.is_left = is_left
        self.angle = 0.0
        self.target_angle = 0.0
        self.is_paddling = False
        self.paddle_progress = 0.0
        self.water_entry_time = 0.0
        self.water_exit_time = 0.0
        self.is_in_water = False
    
    def start_paddle(self):
        """开始划桨动作"""
        self.is_paddling = True
        self.paddle_progress = 0.0
        self.target_angle = math.pi / 3 if self.is_left else -math.pi / 3
    
    def update(self, dt: float):
        """更新船桨动画"""
        if self.is_paddling:
            self.paddle_progress += dt * 3.0
            if self.paddle_progress >= 1.0:
                self.is_paddling = False
                self.paddle_progress = 0.0
                self.angle = 0.0
                self.is_in_water = False
            else:
                t = self.paddle_progress
                if t < 0.3:
                    self.angle = lerp(0, self.target_angle, t / 0.3)
                    self.is_in_water = t > 0.15
                elif t < 0.7:
                    self.angle = self.target_angle
                    self.is_in_water = True
                else:
                    self.angle = lerp(self.target_angle, 0, (t - 0.7) / 0.3)
                    self.is_in_water = False
    
    def get_effective_power(self) -> float:
        """获取当前划桨的有效功率"""
        if not self.is_in_water:
            return 0.0
        t = self.paddle_progress
        if 0.3 <= t <= 0.7:
            return 1.0
        return 0.5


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
        
        self.health = BOAT['max_health']
        self.max_health = BOAT['max_health']
        self.stamina = BOAT['max_stamina']
        self.max_stamina = BOAT['max_stamina']
        
        self.last_paddle_time = {'left': 0.0, 'right': 0.0}
        self.paddle_rhythm = []
        self.rhythm_score = 1.0
        self.consecutive_perfect = 0
        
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
    
    def paddle(self, side: str, current_time: float) -> Dict:
        """执行划桨动作
        
        Args:
            side: 'left' 或 'right'
            current_time: 当前时间（秒）
        
        Returns:
            包含划桨质量评估的字典
        """
        if self.is_stunned:
            return {'quality': 'stunned', 'power': 0}
        
        if self.stamina < BOAT['stamina_per_paddle']:
            return {'quality': 'exhausted', 'power': 0}
        
        paddle = self.left_paddle if side == 'left' else self.right_paddle
        
        if paddle.is_paddling:
            return {'quality': 'busy', 'power': 0}
        
        last_time = self.last_paddle_time[side]
        time_since_last = current_time - last_time
        self.last_paddle_time[side] = current_time
        
        other_side = 'right' if side == 'left' else 'left'
        time_since_other = current_time - self.last_paddle_time[other_side]
        
        quality = 'perfect'
        power_multiplier = PADDLE['perfect_multiplier']
        
        if time_since_other < BOAT['perfect_timing_window']:
            quality = 'perfect'
            power_multiplier = PADDLE['perfect_multiplier']
            self.consecutive_perfect += 1
        elif time_since_other < BOAT['good_timing_window']:
            quality = 'good'
            power_multiplier = PADDLE['good_multiplier']
            self.consecutive_perfect = max(0, self.consecutive_perfect - 1)
        else:
            quality = 'bad'
            power_multiplier = PADDLE['bad_multiplier']
            self.consecutive_perfect = 0
            self.mistakes += 1
        
        if time_since_last < PADDLE['rhythm_penalty_threshold']:
            self.rhythm_score = max(0.5, self.rhythm_score - 0.1)
            self._apply_rhythm_penalty()
        else:
            self.rhythm_score = min(1.0, self.rhythm_score + 0.05)
        
        self.paddle_rhythm.append((current_time, side, quality))
        if len(self.paddle_rhythm) > 10:
            self.paddle_rhythm.pop(0)
        
        paddle.start_paddle()
        self.stamina -= BOAT['stamina_per_paddle']
        
        base_power = PADDLE['base_power'] * power_multiplier * self.rhythm_score
        
        direction = 1 if side == 'left' else -1
        turn_factor = PHYSICS['rotation_speed'] * direction * 0.5
        self.angular_velocity += turn_factor
        
        health_factor = self.health / self.max_health
        final_power = base_power * health_factor
        
        force_angle = self.angle + (math.pi / 6 if side == 'left' else -math.pi / 6)
        force = Vector2(
            math.cos(force_angle) * final_power,
            math.sin(force_angle) * final_power * 0.3
        )
        self.acceleration += force / self.mass
        
        self._update_pitch(base_power)
        
        return {
            'quality': quality,
            'power': final_power,
            'consecutive_perfect': self.consecutive_perfect
        }
    
    def _apply_rhythm_penalty(self):
        """应用节奏紊乱惩罚"""
        self.sway_angle = (2 * math.pi / 180) * PADDLE['sway_amount'] * (1 if self.rhythm_score < 0.7 else -1)
        self.velocity *= 0.95
    
    def _update_pitch(self, power: float):
        """更新俯仰角度"""
        target_pitch = (power / PADDLE['base_power']) * (5 * math.pi / 180)
        self.pitch_angle = lerp(self.pitch_angle, target_pitch, 0.3)
    
    def steer(self, direction: float, dt: float):
        """手动微调方向
        
        Args:
            direction: -1 (左) 到 1 (右)
            dt: 时间步长
        """
        if self.is_stunned:
            return
        
        steer_power = PHYSICS['rotation_speed'] * direction * dt * 2
        self.angular_velocity += steer_power
    
    def take_damage(self, amount: float, cause: str = 'collision'):
        """受到伤害"""
        if self.shield_active:
            return
        
        self.health -= amount
        self.health = max(0, self.health)
        
        if cause == 'collision':
            self.is_stunned = True
            self.stun_timer = 0.5
            self.velocity *= 0.5
        
        self.bump_offset = Vector2(
            (1 if cause == 'collision' else -1) * 5,
            (1 if cause == 'collision' else -1) * 3
        )
    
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
        for buff_type, buff_data in self.active_buffs.items():
            if buff_type in ['speed_current', 'boost']:
                multiplier *= buff_data['effect']
        return multiplier
    
    def get_correction_factor(self) -> float:
        """获取航向修正因子"""
        if 'correct' in self.active_buffs:
            return self.active_buffs['correct']['effect']
        return 1.0
    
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
        
        if self.is_stunned:
            self.stun_timer -= dt
            if self.stun_timer <= 0:
                self.is_stunned = False
        
        if self.collision_cooldown > 0:
            self.collision_cooldown -= dt
        
        self.left_paddle.update(dt)
        self.right_paddle.update(dt)
        
        self.stamina = min(self.max_stamina, self.stamina + BOAT['stamina_regen'] * dt * 60)
        
        if current_force:
            self.acceleration += current_force / self.mass
        
        speed_mul = self.get_speed_multiplier()
        self.velocity += self.acceleration * dt * 60 * speed_mul
        
        speed = self.velocity.magnitude()
        max_speed = PHYSICS['max_speed'] * speed_mul
        if speed > max_speed:
            self.velocity = self.velocity.normalized() * max_speed
        
        resistance = PHYSICS['water_resistance_base'] * water_resistance
        self.velocity *= (1 - resistance * dt * 60)
        self.velocity *= (1 - PHYSICS['air_resistance'] * dt * 60)
        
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
        self.angular_velocity *= 0.95
        
        correction = self.get_correction_factor()
        self.angle = lerp(self.angle, 0, 0.01 * correction)
        
        self.sway_angle *= 0.95
        self.pitch_angle *= 0.9
        self.bump_offset *= 0.8
        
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
        self.health = self.max_health
        self.stamina = self.max_stamina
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
        self.last_paddle_time = {'left': 0.0, 'right': 0.0}
        self.paddle_rhythm = []
        self.rhythm_score = 1.0
        self.consecutive_perfect = 0
        self._last_position = Vector2(x, y)
    
    def draw(self, surface: pygame.Surface, camera_offset: Tuple[float, float]):
        """绘制船体"""
        screen_x = self.position.x - camera_offset[0] + self.bump_offset.x
        screen_y = self.position.y - camera_offset[1] + self.bump_offset.y
        
        total_angle = self.angle + self.sway_angle + self.pitch_angle
        
        boat_surface = pygame.Surface((self.width + 20, self.height + 20), pygame.SRCALPHA)
        
        body_rect = pygame.Rect(
            10, 10 + self.height * 0.2,
            self.width, self.height * 0.6
        )
        pygame.draw.ellipse(boat_surface, self.color, body_rect)
        
        border_color = tuple(max(0, c - 50) for c in self.color)
        pygame.draw.ellipse(boat_surface, border_color, body_rect, 2)
        
        deck_rect = pygame.Rect(
            15, 10 + self.height * 0.1,
            self.width - 10, self.height * 0.3
        )
        deck_color = tuple(min(255, c + 30) for c in self.color)
        pygame.draw.ellipse(boat_surface, deck_color, deck_rect)
        
        if self.shield_active:
            shield_rect = pygame.Rect(5, 5, self.width + 10, self.height + 10)
            pygame.draw.ellipse(boat_surface, (255, 255, 0, 100), shield_rect, 3)
        
        rotated_boat = pygame.transform.rotate(boat_surface, -math.degrees(total_angle))
        boat_rect = rotated_boat.get_rect(center=(screen_x, screen_y))
        surface.blit(rotated_boat, boat_rect.topleft)
        
        self._draw_paddle(surface, screen_x, screen_y, total_angle, self.left_paddle, True)
        self._draw_paddle(surface, screen_x, screen_y, total_angle, self.right_paddle, False)
    
    def _draw_paddle(self, surface: pygame.Surface, cx: float, cy: float, 
                     boat_angle: float, paddle: Paddle, is_left: bool):
        """绘制船桨"""
        side_offset = 1 if is_left else -1
        paddle_base_x = cx + side_offset * (self.width * 0.3)
        paddle_base_y = cy + self.height * 0.3
        
        total_paddle_angle = boat_angle + paddle.angle * side_offset
        
        paddle_length = BOAT['paddle_length']
        end_x = paddle_base_x + math.sin(total_paddle_angle) * paddle_length * side_offset
        end_y = paddle_base_y + math.cos(total_paddle_angle) * paddle_length
        
        pygame.draw.line(surface, (139, 90, 43), 
                        (paddle_base_x, paddle_base_y), (end_x, end_y), 4)
        
        blade_size = 12
        blade_color = (100, 200, 255, 200) if paddle.is_in_water else (139, 90, 43)
        pygame.draw.circle(surface, blade_color, (int(end_x), int(end_y)), blade_size // 2)
