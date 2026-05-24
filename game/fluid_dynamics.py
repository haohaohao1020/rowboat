"""
流体力学模块
实现水流、漩涡、阻力、侧流偏转等多层流体物理效果
"""

import math
import random
import pygame
from typing import List, Tuple, Dict, Optional
from config.constants import *
from utils.helpers import Vector2, lerp, smooth_noise, distance, clamp


class Vortex:
    """漩涡类"""
    
    def __init__(self, x: float, y: float, radius: float = 80, strength: float = 2.0):
        self.x = x
        self.y = y
        self.radius = radius
        self.strength = strength
        self.rotation_speed = 0.0
        self.angle = 0.0
        self.active = True
        self.pulse_phase = random.random() * math.pi * 2
    
    def update(self, dt: float):
        """更新漩涡状态"""
        self.angle += dt * self.strength
        self.pulse_phase += dt * 2
    
    def get_force(self, boat_x: float, boat_y: float) -> Optional[Vector2]:
        """获取漩涡对船体的作用力"""
        dist = distance(self.x, self.y, boat_x, boat_y)
        
        if dist > self.radius:
            return None
        
        falloff = 1.0 - (dist / self.radius)
        falloff = falloff * falloff
        
        angle = math.atan2(boat_y - self.y, boat_x - self.x)
        tangent_angle = angle + math.pi / 2
        
        force_magnitude = self.strength * falloff * 0.5
        inward_force = self.strength * falloff * 0.3
        
        tangent_force = Vector2(
            math.cos(tangent_angle) * force_magnitude,
            math.sin(tangent_angle) * force_magnitude
        )
        
        inward_vec = Vector2(
            self.x - boat_x,
            self.y - boat_y
        ).normalized() * inward_force
        
        return tangent_force + inward_vec
    
    def draw(self, surface: pygame.Surface, camera_offset: Tuple[float, float]):
        """绘制漩涡"""
        sx = self.x - camera_offset[0]
        sy = self.y - camera_offset[1]
        
        if not (0 <= sx <= SCREEN_WIDTH and 0 <= sy <= SCREEN_HEIGHT):
            return
        
        pulse = 0.9 + 0.1 * math.sin(self.pulse_phase)
        current_radius = int(self.radius * pulse)
        
        temp_surface = pygame.Surface((current_radius * 2, current_radius * 2), pygame.SRCALPHA)
        
        for i in range(3):
            layer_radius = current_radius * (0.4 + i * 0.2)
            alpha = int(100 - i * 25)
            
            for j in range(8):
                segment_angle = self.angle + j * math.pi / 4 + i * 0.5
                start_x = current_radius + math.cos(segment_angle) * layer_radius * 0.7
                start_y = current_radius + math.sin(segment_angle) * layer_radius * 0.7
                end_x = current_radius + math.cos(segment_angle + 0.5) * layer_radius
                end_y = current_radius + math.sin(segment_angle + 0.5) * layer_radius
                
                pygame.draw.line(temp_surface, (50, 100, 150, alpha),
                                (start_x, start_y), (end_x, end_y), 3 - i)
        
        surface.blit(temp_surface, (sx - current_radius, sy - current_radius))


class CurrentZone:
    """水流区域"""
    
    def __init__(self, x: float, y: float, width: float, height: float,
                 direction: float, strength: float, zone_type: str = 'normal'):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.direction = direction
        self.strength = strength
        self.zone_type = zone_type
        self.active = True
    
    def contains(self, px: float, py: float) -> bool:
        """检测点是否在水流区域内"""
        return (self.x <= px <= self.x + self.width and
                self.y <= py <= self.y + self.height)
    
    def get_force(self) -> Vector2:
        """获取水流作用力"""
        return Vector2(
            math.cos(self.direction) * self.strength,
            math.sin(self.direction) * self.strength
        )
    
    def draw(self, surface: pygame.Surface, camera_offset: Tuple[float, float]):
        """绘制水流区域"""
        sx = self.x - camera_offset[0]
        sy = self.y - camera_offset[1]
        
        if sx + self.width < 0 or sx > SCREEN_WIDTH:
            return
        
        time = pygame.time.get_ticks() / 1000
        
        temp_surface = pygame.Surface((int(self.width) + 10, int(self.height) + 10), pygame.SRCALPHA)
        
        color = COLORS['water_light']
        if self.zone_type == 'rapid':
            color = (100, 200, 255)
        elif self.zone_type == 'slow':
            color = (50, 80, 120)
        
        for i in range(0, int(self.height), 20):
            offset = (time * 100 + i * 5) % 50
            for j in range(int(self.width // 50)):
                arrow_x = j * 50 + offset
                arrow_y = i + 10
                
                dir_x = math.cos(self.direction)
                dir_y = math.sin(self.direction)
                
                pygame.draw.line(temp_surface, (*color, 100),
                                (arrow_x, arrow_y),
                                (arrow_x + dir_x * 20, arrow_y + dir_y * 20), 2)
                
                tip_x = arrow_x + dir_x * 20
                tip_y = arrow_y + dir_y * 20
                left_x = tip_x - dir_x * 5 - dir_y * 5
                left_y = tip_y - dir_y * 5 + dir_x * 5
                right_x = tip_x - dir_x * 5 + dir_y * 5
                right_y = tip_y - dir_y * 5 - dir_x * 5
                
                pygame.draw.line(temp_surface, (*color, 100),
                                (tip_x, tip_y), (left_x, left_y), 2)
                pygame.draw.line(temp_surface, (*color, 100),
                                (tip_x, tip_y), (right_x, right_y), 2)
        
        surface.blit(temp_surface, (sx, sy))


class FluidSystem:
    """流体系统 - 管理所有流体物理效果"""
    
    def __init__(self, river_length: float = 10000, difficulty: str = 'normal'):
        self.river_length = river_length
        self.difficulty = difficulty
        
        self.vortexes: List[Vortex] = []
        self.current_zones: List[CurrentZone] = []
        
        self.base_current_strength = RIVER['current_strength'][difficulty]
        
        self._seed = random.randint(0, 100000)
        self._noise_offset = random.random() * 1000
        
        self._generate_fluid_features()
    
    def _generate_fluid_features(self):
        """生成流体特征"""
        random.seed(self._seed)
        
        segment_length = 500
        num_segments = int(self.river_length / segment_length)
        
        for i in range(num_segments):
            segment_x = i * segment_length
            
            if random.random() < 0.15:
                vx = segment_x + random.uniform(100, 400)
                vy = SCREEN_HEIGHT // 2 + random.uniform(-150, 150)
                radius = random.uniform(60, 120)
                strength = random.uniform(1.0, 3.0) * self.base_current_strength
                
                vortex = Vortex(vx, vy, radius, strength)
                self.vortexes.append(vortex)
            
            if random.random() < 0.3:
                zx = segment_x + random.uniform(0, 200)
                zy = SCREEN_HEIGHT // 2 + random.uniform(-200, 100)
                zw = random.uniform(200, 500)
                zh = random.uniform(80, 200)
                direction = random.uniform(-0.3, 0.3)
                strength = random.uniform(0.5, 2.0) * self.base_current_strength
                
                zone_type = 'normal'
                if random.random() < 0.3:
                    zone_type = 'rapid'
                    strength *= 1.5
                elif random.random() < 0.2:
                    zone_type = 'slow'
                    strength *= 0.3
                
                current_zone = CurrentZone(zx, zy, zw, zh, direction, strength, zone_type)
                self.current_zones.append(current_zone)
    
    def get_water_resistance(self, x: float, y: float, speed: float) -> float:
        """获取水阻力系数"""
        base_resistance = PHYSICS['water_resistance_base']
        
        noise_val = smooth_noise(x + self._noise_offset, y, scale=50.0, seed=self._seed)
        resistance_variation = 0.8 + noise_val * 0.4
        
        for zone in self.current_zones:
            if zone.contains(x, y):
                if zone.zone_type == 'rapid':
                    resistance_variation *= 0.7
                elif zone.zone_type == 'slow':
                    resistance_variation *= 1.5
        
        speed_factor = 1.0 + speed * 0.05
        
        return base_resistance * resistance_variation * speed_factor
    
    def get_total_force(self, boat_x: float, boat_y: float) -> Vector2:
        """获取所有流体对船体的总作用力"""
        total_force = Vector2(0, 0)
        
        base_current = Vector2(self.base_current_strength * 0.3, 0)
        
        noise_x = smooth_noise(boat_x + self._noise_offset, boat_y, scale=100.0, seed=self._seed)
        noise_y = smooth_noise(boat_x, boat_y + self._noise_offset, scale=100.0, seed=self._seed + 100)
        turbulence = Vector2(noise_x * 0.2, noise_y * 0.2)
        
        total_force += base_current + turbulence
        
        for zone in self.current_zones:
            if zone.contains(boat_x, boat_y):
                total_force += zone.get_force()
        
        for vortex in self.vortexes:
            vortex_force = vortex.get_force(boat_x, boat_y)
            if vortex_force:
                total_force += vortex_force
        
        return total_force
    
    def update(self, dt: float):
        """更新所有流体元素"""
        for vortex in self.vortexes:
            vortex.update(dt)
    
    def draw(self, surface: pygame.Surface, camera_offset: Tuple[float, float]):
        """绘制流体效果"""
        view_range = (camera_offset[0] - 100, camera_offset[0] + SCREEN_WIDTH + 100)
        
        for zone in self.current_zones:
            if view_range[0] <= zone.x + zone.width and zone.x <= view_range[1]:
                zone.draw(surface, camera_offset)
        
        for vortex in self.vortexes:
            if view_range[0] - vortex.radius <= vortex.x <= view_range[1] + vortex.radius:
                vortex.draw(surface, camera_offset)


class WaterParticle:
    """水粒子类（用于特效）"""
    
    def __init__(self, x: float, y: float, vx: float, vy: float, 
                 lifetime: float = 1.0, size: int = 3):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.lifetime = lifetime
        self.max_lifetime = lifetime
        self.size = size
        self.active = True
    
    def update(self, dt: float):
        """更新粒子状态"""
        self.x += self.vx * dt * 60
        self.y += self.vy * dt * 60
        
        self.vy += 0.1 * dt * 60
        
        self.vx *= 0.98
        self.vy *= 0.98
        
        self.lifetime -= dt
        
        if self.lifetime <= 0:
            self.active = False
    
    def draw(self, surface: pygame.Surface, camera_offset: Tuple[float, float]):
        """绘制粒子"""
        if not self.active:
            return
        
        alpha = int((self.lifetime / self.max_lifetime) * 255)
        size = int(self.size * (self.lifetime / self.max_lifetime))
        
        sx = self.x - camera_offset[0]
        sy = self.y - camera_offset[1]
        
        particle_surface = pygame.Surface((size * 2 + 2, size * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(particle_surface, (255, 255, 255, alpha),
                          (size + 1, size + 1), size)
        surface.blit(particle_surface, (sx - size - 1, sy - size - 1))


class WaterEffectSystem:
    """水特效系统"""
    
    def __init__(self):
        self.particles: List[WaterParticle] = []
        self.ripples = []
    
    def create_splash(self, x: float, y: float, count: int = 10):
        """创建水花效果"""
        for _ in range(count):
            angle = random.uniform(0, math.pi * 2)
            speed = random.uniform(1, 4)
            vx = math.cos(angle) * speed
            vy = math.sin(angle) * speed - 2
            lifetime = random.uniform(0.3, 0.8)
            size = random.randint(2, 5)
            
            particle = WaterParticle(x, y, vx, vy, lifetime, size)
            self.particles.append(particle)
    
    def create_wake(self, x: float, y: float, direction: float):
        """创建尾迹效果"""
        if random.random() < 0.3:
            offset = random.uniform(-20, 20)
            px = x + math.cos(direction + math.pi) * 30
            py = y + math.sin(direction + math.pi) * 30 + offset
            vx = math.cos(direction + math.pi) * 0.5
            vy = random.uniform(-0.5, 0.5)
            
            particle = WaterParticle(px, py, vx, vy, 0.5, 2)
            self.particles.append(particle)
    
    def update(self, dt: float):
        """更新所有特效"""
        active_particles = []
        for particle in self.particles:
            particle.update(dt)
            if particle.active:
                active_particles.append(particle)
        self.particles = active_particles
    
    def draw(self, surface: pygame.Surface, camera_offset: Tuple[float, float]):
        """绘制所有特效"""
        for particle in self.particles:
            particle.draw(surface, camera_offset)
