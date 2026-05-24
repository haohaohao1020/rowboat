"""
河道地形模块
实现随机生成蜿蜒河道、地形元素、障碍物、碰撞检测
"""

import math
import random
import pygame
from typing import List, Tuple, Dict, Optional
from config.constants import *
from utils.helpers import Vector2, lerp, smooth_noise, distance, clamp, weighted_choice


class RiverSegment:
    """河道段类"""
    
    def __init__(self, start_x: float, start_y: float, end_x: float, end_y: float,
                 width: float, terrain_type: str = 'straight'):
        self.start_x = start_x
        self.start_y = start_y
        self.end_x = end_x
        self.end_y = end_y
        self.width = width
        self.terrain_type = terrain_type
        
        self.left_boundary = []
        self.right_boundary = []
        self.center_line = []
        
        self._generate_boundaries()
    
    def _generate_boundaries(self):
        """生成河道边界"""
        length = distance(self.start_x, self.start_y, self.end_x, self.end_y)
        angle = math.atan2(self.end_y - self.start_y, self.end_x - self.start_x)
        perp_angle = angle + math.pi / 2
        
        steps = int(length / 10) + 1
        for i in range(steps):
            t = i / max(1, steps - 1)
            cx = lerp(self.start_x, self.end_x, t)
            cy = lerp(self.start_y, self.end_y, t)
            
            if self.terrain_type in ['curve_left', 'curve_right']:
                curve_offset = math.sin(t * math.pi) * 50
                if self.terrain_type == 'curve_left':
                    cy -= curve_offset
                else:
                    cy += curve_offset
            elif self.terrain_type == 's_curve':
                curve_offset = math.sin(t * math.pi * 2) * 30
                cy += curve_offset
            
            self.center_line.append((cx, cy))
            
            half_width = self.width / 2
            if self.terrain_type == 'narrow':
                half_width *= lerp(1.0, 0.5, math.sin(t * math.pi))
            elif self.terrain_type == 'shoal':
                half_width *= lerp(1.0, 0.7, math.sin(t * math.pi))
            
            lx = cx + math.cos(perp_angle) * half_width
            ly = cy + math.sin(perp_angle) * half_width
            rx = cx - math.cos(perp_angle) * half_width
            ry = cy - math.sin(perp_angle) * half_width
            
            self.left_boundary.append((lx, ly))
            self.right_boundary.append((rx, ry))
    
    def get_center_at(self, progress: float) -> Tuple[float, float]:
        """获取指定进度的中心点"""
        if not self.center_line:
            return (self.start_x, self.start_y)
        
        idx = int(progress * (len(self.center_line) - 1))
        idx = clamp(idx, 0, len(self.center_line) - 1)
        return self.center_line[idx]
    
    def get_width_at(self, progress: float) -> float:
        """获取指定进度的河道宽度"""
        if not self.left_boundary or not self.right_boundary:
            return self.width
        
        idx = int(progress * (len(self.left_boundary) - 1))
        idx = clamp(idx, 0, len(self.left_boundary) - 1)
        lx, ly = self.left_boundary[idx]
        rx, ry = self.right_boundary[idx]
        return distance(lx, ly, rx, ry)


class Obstacle:
    """障碍物基类"""
    
    def __init__(self, x: float, y: float, obstacle_type: str):
        self.x = x
        self.y = y
        self.obstacle_type = obstacle_type
        self.active = True
        self.collision_cooldown = 0.0
    
    def update(self, dt: float):
        """更新障碍物状态"""
        if self.collision_cooldown > 0:
            self.collision_cooldown -= dt
    
    def get_bounding_box(self) -> Tuple[float, float, float, float]:
        """获取包围盒"""
        return (self.x - 20, self.y - 20, 40, 40)
    
    def check_collision(self, boat) -> bool:
        """检测与船体的碰撞"""
        if self.collision_cooldown > 0:
            return False
        
        bx, by, bw, bh = boat.get_bounding_box()
        ox, oy, ow, oh = self.get_bounding_box()
        
        return (bx < ox + ow and bx + bw > ox and
                by < oy + oh and by + bh > oy)
    
    def on_collision(self, boat):
        """碰撞处理"""
        self.collision_cooldown = 1.0
        return self.get_collision_effect()
    
    def get_collision_effect(self) -> Dict:
        """获取碰撞效果"""
        return {
            'damage': 10,
            'slowdown': 0.5,
            'stun': 0.3,
            'type': self.obstacle_type
        }
    
    def draw(self, surface: pygame.Surface, camera_offset: Tuple[float, float]):
        """绘制障碍物"""
        sx = self.x - camera_offset[0]
        sy = self.y - camera_offset[1]
        
        if self.obstacle_type == 'log':
            pygame.draw.rect(surface, COLORS['wood'], (sx - 25, sy - 8, 50, 16))
            pygame.draw.rect(surface, (100, 60, 30), (sx - 25, sy - 8, 50, 16), 2)
        elif self.obstacle_type == 'rock':
            pygame.draw.circle(surface, COLORS['rock'], (int(sx), int(sy)), 20)
            pygame.draw.circle(surface, (70, 60, 50), (int(sx), int(sy)), 20, 2)
        elif self.obstacle_type == 'seaweed':
            for i in range(5):
                offset = math.sin(pygame.time.get_ticks() / 500 + i) * 5
                pygame.draw.line(surface, COLORS['grass'],
                                (sx - 15 + i * 7, sy + 15),
                                (sx - 15 + i * 7 + offset, sy - 10), 3)
        elif self.obstacle_type == 'floating':
            pygame.draw.circle(surface, (150, 150, 150), (int(sx), int(sy)), 15)
            pygame.draw.circle(surface, (200, 200, 200), (int(sx) - 3, int(sy) - 3), 5)
        elif self.obstacle_type == 'wave':
            for i in range(3):
                offset = math.sin(pygame.time.get_ticks() / 300 + i) * 10
                pygame.draw.arc(surface, COLORS['water_foam'],
                               (sx - 30 + i * 20, sy - 15 + offset, 30, 30),
                               0, math.pi, 3)


class MovingObstacle(Obstacle):
    """移动障碍物"""
    
    def __init__(self, x: float, y: float, obstacle_type: str, 
                 move_range: float = 100, speed: float = 1.0):
        super().__init__(x, y, obstacle_type)
        self.start_x = x
        self.start_y = y
        self.move_range = move_range
        self.speed = speed
        self.move_progress = 0.0
        self.move_direction = 1
    
    def update(self, dt: float):
        super().update(dt)
        self.move_progress += dt * self.speed * self.move_direction
        if abs(self.move_progress) >= 1.0:
            self.move_direction *= -1
        
        self.x = self.start_x + self.move_progress * self.move_range
        self.y = self.start_y + math.sin(self.move_progress * math.pi) * 20


class BuffZone:
    """增益区域"""
    
    def __init__(self, x: float, y: float, buff_type: str, radius: float = 50):
        self.x = x
        self.y = y
        self.buff_type = buff_type
        self.radius = radius
        self.active = True
        self.collected = False
        self.respawn_time = 0
        self.pulse_phase = 0.0
    
    def update(self, dt: float):
        """更新增益区域"""
        self.pulse_phase += dt * 3
        
        if self.collected:
            self.respawn_time -= dt
            if self.respawn_time <= 0:
                self.collected = False
    
    def check_collision(self, boat) -> bool:
        """检测是否触碰增益区域"""
        if self.collected or not self.active:
            return False
        
        dist = distance(self.x, self.y, boat.position.x, boat.position.y)
        return dist < self.radius + boat.width / 2
    
    def collect(self) -> Dict:
        """收集增益"""
        self.collected = True
        self.respawn_time = 30.0
        
        buff_info = BUFF_TYPES.get(self.buff_type, {})
        return {
            'type': self.buff_type,
            'duration': buff_info.get('duration', 5000),
            'effect': buff_info.get('effect', 1.5)
        }
    
    def draw(self, surface: pygame.Surface, camera_offset: Tuple[float, float]):
        """绘制增益区域"""
        if self.collected:
            return
        
        sx = self.x - camera_offset[0]
        sy = self.y - camera_offset[1]
        
        color = BUFF_TYPES.get(self.buff_type, {}).get('color', (255, 255, 255))
        
        pulse = 0.8 + 0.2 * math.sin(self.pulse_phase)
        current_radius = int(self.radius * pulse)
        
        temp_surface = pygame.Surface((current_radius * 2 + 10, current_radius * 2 + 10), pygame.SRCALPHA)
        
        pygame.draw.circle(temp_surface, (*color, 100), 
                          (current_radius + 5, current_radius + 5), current_radius)
        pygame.draw.circle(temp_surface, (*color, 200), 
                          (current_radius + 5, current_radius + 5), current_radius, 3)
        
        if self.buff_type == 'speed_current':
            for i in range(3):
                arrow_x = current_radius + 5 - 15 + i * 15
                pygame.draw.polygon(temp_surface, (*color, 200), [
                    (arrow_x, current_radius + 5 - 10),
                    (arrow_x + 10, current_radius + 5),
                    (arrow_x, current_radius + 5 + 10)
                ])
        elif self.buff_type == 'shield':
            pygame.draw.circle(temp_surface, (255, 255, 255, 200),
                              (current_radius + 5, current_radius + 5), 15, 3)
        elif self.buff_type == 'boost':
            pygame.draw.polygon(temp_surface, (255, 255, 255, 200), [
                (current_radius + 5, current_radius + 5 - 15),
                (current_radius + 5 + 10, current_radius + 5 + 10),
                (current_radius + 5 - 10, current_radius + 5 + 10)
            ])
        elif self.buff_type == 'correct':
            pygame.draw.line(temp_surface, (255, 255, 255, 200),
                            (current_radius + 5 - 10, current_radius + 5),
                            (current_radius + 5 + 10, current_radius + 5), 3)
            pygame.draw.line(temp_surface, (255, 255, 255, 200),
                            (current_radius + 5, current_radius + 5 - 10),
                            (current_radius + 5, current_radius + 5 + 10), 3)
        
        surface.blit(temp_surface, (sx - current_radius - 5, sy - current_radius - 5))


class River:
    """河道类 - 管理整个河道地形"""
    
    def __init__(self, length: float = 10000, difficulty: str = 'normal'):
        self.length = length
        self.difficulty = difficulty
        self.segments: List[RiverSegment] = []
        self.obstacles: List[Obstacle] = []
        self.buff_zones: List[BuffZone] = []
        
        self.start_position = Vector2(0, 0)
        self.end_position = Vector2(0, 0)
        
        self._seed = random.randint(0, 100000)
        
        self.generate_river()
    
    def generate_river(self):
        """生成完整河道"""
        random.seed(self._seed)
        
        current_x = 0
        current_y = SCREEN_HEIGHT // 2
        segment_length = RIVER['segment_length']
        total_segments = int(self.length / segment_length)
        
        terrain_choices = [
            ('straight', 0.3),
            ('curve_left', 0.15),
            ('curve_right', 0.15),
            ('s_curve', 0.1),
            ('narrow', 0.1),
            ('shoal', 0.1),
            ('rapid', 0.1),
        ]
        
        for i in range(total_segments):
            terrain_type = weighted_choice(terrain_choices)
            
            width = random.uniform(RIVER['min_width'], RIVER['max_width'])
            if terrain_type == 'narrow':
                width *= 0.7
            elif terrain_type == 'rapid':
                width *= 1.2
            
            end_x = current_x + segment_length
            
            curve_offset = 0
            if terrain_type == 'curve_left':
                curve_offset = -random.uniform(50, 100)
            elif terrain_type == 'curve_right':
                curve_offset = random.uniform(50, 100)
            elif terrain_type == 's_curve':
                curve_offset = random.uniform(-30, 30)
            
            end_y = current_y + curve_offset
            end_y = clamp(end_y, 200, SCREEN_HEIGHT - 200)
            
            segment = RiverSegment(current_x, current_y, end_x, end_y, width, terrain_type)
            self.segments.append(segment)
            
            self._generate_segment_obstacles(segment, i)
            self._generate_segment_buffs(segment, i)
            
            current_x = end_x
            current_y = end_y
        
        self.start_position = Vector2(self.segments[0].start_x, self.segments[0].start_y)
        self.end_position = Vector2(self.segments[-1].end_x, self.segments[-1].end_y)
    
    def _generate_segment_obstacles(self, segment: RiverSegment, segment_idx: int):
        """为河道段生成障碍物"""
        obstacle_density = RIVER['obstacle_density'][self.difficulty]
        num_obstacles = int(obstacle_density * 5)
        
        for _ in range(num_obstacles):
            t = random.random()
            cx, cy = segment.get_center_at(t)
            width = segment.get_width_at(t)
            
            side_offset = random.uniform(-width * 0.35, width * 0.35)
            angle = math.atan2(segment.end_y - segment.start_y, segment.end_x - segment.start_x)
            perp_angle = angle + math.pi / 2
            
            ox = cx + math.cos(perp_angle) * side_offset
            oy = cy + math.sin(perp_angle) * side_offset
            
            obstacle_type = random.choice(OBSTACLE_TYPES)
            
            if obstacle_type == 'wave' and random.random() < 0.5:
                obstacle = MovingObstacle(ox, oy, obstacle_type, 
                                         move_range=random.uniform(50, 150),
                                         speed=random.uniform(0.5, 2.0))
            else:
                obstacle = Obstacle(ox, oy, obstacle_type)
            
            self.obstacles.append(obstacle)
    
    def _generate_segment_buffs(self, segment: RiverSegment, segment_idx: int):
        """为河道段生成增益区域"""
        if random.random() < 0.3:
            t = random.random()
            cx, cy = segment.get_center_at(t)
            
            buff_type = random.choice(list(BUFF_TYPES.keys()))
            buff_zone = BuffZone(cx, cy, buff_type, radius=40)
            self.buff_zones.append(buff_zone)
    
    def get_segment_at(self, x: float) -> Optional[RiverSegment]:
        """获取指定x位置的河道段"""
        for segment in self.segments:
            if segment.start_x <= x <= segment.end_x:
                return segment
        return None
    
    def get_river_bounds(self, x: float) -> Tuple[Optional[float], Optional[float]]:
        """获取指定x位置的河道上下边界(y坐标)"""
        segment = self.get_segment_at(x)
        if not segment or not segment.left_boundary:
            return (None, None)
        
        t = (x - segment.start_x) / max(1, segment.end_x - segment.start_x)
        idx = int(t * (len(segment.left_boundary) - 1))
        idx = clamp(idx, 0, len(segment.left_boundary) - 1)
        
        ly = segment.left_boundary[idx][1]
        ry = segment.right_boundary[idx][1]
        
        return (min(ly, ry), max(ly, ry))
    
    def is_in_river(self, x: float, y: float) -> bool:
        """检测点是否在河道内"""
        min_y, max_y = self.get_river_bounds(x)
        if min_y is None or max_y is None:
            return False
        return min_y <= y <= max_y
    
    def constrain_to_river(self, boat):
        """将船体约束在河道内"""
        min_y, max_y = self.get_river_bounds(boat.position.x)
        if min_y is None or max_y is None:
            return
        
        half_height = boat.height / 2
        margin = 10
        
        if boat.position.y - half_height < min_y + margin:
            boat.position.y = min_y + margin + half_height
            boat.velocity.y = abs(boat.velocity.y) * 0.5
            boat.sway_angle = 0.1
            if boat.collision_cooldown <= 0:
                boat.take_damage(5, 'boundary')
                boat.collision_cooldown = 0.5
        
        if boat.position.y + half_height > max_y - margin:
            boat.position.y = max_y - margin - half_height
            boat.velocity.y = -abs(boat.velocity.y) * 0.5
            boat.sway_angle = -0.1
            if boat.collision_cooldown <= 0:
                boat.take_damage(5, 'boundary')
                boat.collision_cooldown = 0.5
    
    def update(self, dt: float):
        """更新所有元素"""
        for obstacle in self.obstacles:
            obstacle.update(dt)
        
        for buff_zone in self.buff_zones:
            buff_zone.update(dt)
    
    def check_obstacle_collisions(self, boat) -> Optional[Dict]:
        """检测障碍物碰撞"""
        for obstacle in self.obstacles:
            if obstacle.active and obstacle.check_collision(boat):
                return obstacle.on_collision(boat)
        return None
    
    def check_buff_collisions(self, boat) -> Optional[Dict]:
        """检测增益碰撞"""
        for buff_zone in self.buff_zones:
            if buff_zone.check_collision(boat):
                return buff_zone.collect()
        return None
    
    def get_progress(self, x: float) -> float:
        """获取进度百分比"""
        return clamp(x / self.length, 0.0, 1.0)
    
    def draw(self, surface: pygame.Surface, camera_offset: Tuple[float, float], 
             view_range: Tuple[float, float] = None):
        """绘制河道"""
        if view_range is None:
            view_range = (camera_offset[0] - 200, camera_offset[0] + SCREEN_WIDTH + 200)
        
        self._draw_river_bottom(surface, camera_offset, view_range)
        self._draw_river_water(surface, camera_offset, view_range)
        self._draw_river_banks(surface, camera_offset, view_range)
        
        for buff_zone in self.buff_zones:
            if view_range[0] <= buff_zone.x <= view_range[1]:
                buff_zone.draw(surface, camera_offset)
        
        for obstacle in self.obstacles:
            if obstacle.active and view_range[0] <= obstacle.x <= view_range[1]:
                obstacle.draw(surface, camera_offset)
        
        self._draw_finish_line(surface, camera_offset)
    
    def _draw_river_bottom(self, surface: pygame.Surface, camera_offset: Tuple[float, float], 
                          view_range: Tuple[float, float]):
        """绘制河底"""
        for segment in self.segments:
            if segment.end_x < view_range[0] or segment.start_x > view_range[1]:
                continue
            
            points = []
            for i, (lx, ly) in enumerate(segment.left_boundary):
                sx = lx - camera_offset[0]
                sy = ly - camera_offset[1] + 10
                points.append((sx, sy))
            
            for i in range(len(segment.right_boundary) - 1, -1, -1):
                rx, ry = segment.right_boundary[i]
                sx = rx - camera_offset[0]
                sy = ry - camera_offset[1] - 10
                points.append((sx, sy))
            
            if len(points) >= 3:
                pygame.draw.polygon(surface, COLORS['sand'], points)
    
    def _draw_river_water(self, surface: pygame.Surface, camera_offset: Tuple[float, float], 
                         view_range: Tuple[float, float]):
        """绘制河水"""
        time = pygame.time.get_ticks() / 1000
        
        for segment in self.segments:
            if segment.end_x < view_range[0] or segment.start_x > view_range[1]:
                continue
            
            points = []
            for lx, ly in segment.left_boundary:
                sx = lx - camera_offset[0]
                sy = ly - camera_offset[1]
                points.append((sx, sy))
            
            for i in range(len(segment.right_boundary) - 1, -1, -1):
                rx, ry = segment.right_boundary[i]
                sx = rx - camera_offset[0]
                sy = ry - camera_offset[1]
                points.append((sx, sy))
            
            if len(points) >= 3:
                water_color = list(COLORS['water_deep'])
                if segment.terrain_type == 'rapid':
                    water_color = [min(255, c + 20) for c in water_color]
                elif segment.terrain_type == 'shoal':
                    water_color = [min(255, c + 40) for c in COLORS['water_light']]
                
                pygame.draw.polygon(surface, tuple(water_color), points)
                
                for i in range(0, len(segment.center_line), 3):
                    cx, cy = segment.center_line[i]
                    sx = cx - camera_offset[0]
                    sy = cy - camera_offset[1]
                    
                    wave_offset = math.sin(time * 2 + cx * 0.01) * 3
                    pygame.draw.line(surface, COLORS['water_light'],
                                    (sx - 15, sy + wave_offset),
                                    (sx + 15, sy + wave_offset), 2)
    
    def _draw_river_banks(self, surface: pygame.Surface, camera_offset: Tuple[float, float], 
                         view_range: Tuple[float, float]):
        """绘制河岸"""
        bank_color = COLORS['grass']
        
        for segment in self.segments:
            if segment.end_x < view_range[0] or segment.start_x > view_range[1]:
                continue
            
            left_points = []
            for lx, ly in segment.left_boundary:
                sx = lx - camera_offset[0]
                sy = ly - camera_offset[1]
                left_points.append((sx, sy))
                left_points.append((sx - 100, sy - 50))
            
            if len(left_points) >= 3:
                pygame.draw.polygon(surface, bank_color, left_points)
            
            right_points = []
            for rx, ry in segment.right_boundary:
                sx = rx - camera_offset[0]
                sy = ry - camera_offset[1]
                right_points.append((sx, sy))
                right_points.append((sx + 100, sy + 50))
            
            if len(right_points) >= 3:
                pygame.draw.polygon(surface, bank_color, right_points)
    
    def _draw_finish_line(self, surface: pygame.Surface, camera_offset: Tuple[float, float]):
        """绘制终点线"""
        fx = self.end_position.x - camera_offset[0]
        if 0 <= fx <= SCREEN_WIDTH + 100:
            fy1 = 0
            fy2 = SCREEN_HEIGHT
            
            for i in range(0, SCREEN_HEIGHT, 40):
                color = (255, 255, 255) if (i // 40) % 2 == 0 else (0, 0, 0)
                pygame.draw.rect(surface, color, (fx - 5, i, 10, 20))
            
            font = pygame.font.Font(None, 48)
            text = font.render("FINISH", True, (255, 215, 0))
            surface.blit(text, (fx - text.get_width() // 2, 50))
