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


class RiverPoint:
    """河道点 - 用于定义河道中心线"""
    
    def __init__(self, x: float, y: float, width: float):
        self.x = x
        self.y = y
        self.width = width
        self.left_y = y - width / 2
        self.right_y = y + width / 2
    
    def __repr__(self):
        return f"RiverPoint(x={self.x:.0f}, y={self.y:.0f}, width={self.width:.0f})"


class RiverSegment:
    """河道段类"""
    
    def __init__(self, start_point: RiverPoint, end_point: RiverPoint, 
                 terrain_type: str = 'straight'):
        self.start_point = start_point
        self.end_point = end_point
        self.terrain_type = terrain_type
        self.points: List[RiverPoint] = []
        self._generate_points()
    
    def _generate_points(self):
        """生成河道段内的详细点"""
        length = distance(self.start_point.x, self.start_point.y, 
                         self.end_point.x, self.end_point.y)
        steps = max(10, int(length / 5))
        
        for i in range(steps):
            t = i / max(1, steps - 1)
            x = lerp(self.start_point.x, self.end_point.x, t)
            y = lerp(self.start_point.y, self.end_point.y, t)
            width = lerp(self.start_point.width, self.end_point.width, t)
            self.points.append(RiverPoint(x, y, width))


class Obstacle:
    """障碍物基类"""
    
    def __init__(self, x: float, y: float, obstacle_type: str):
        self.x = x
        self.y = y
        self.obstacle_type = obstacle_type
        self.active = True
        self.collision_cooldown = 0.0
        self.radius = 25
    
    def update(self, dt: float):
        """更新障碍物状态"""
        if self.collision_cooldown > 0:
            self.collision_cooldown -= dt
    
    def check_collision(self, boat) -> bool:
        """检测与船体的碰撞"""
        if self.collision_cooldown > 0:
            return False
        
        dist = distance(self.x, self.y, boat.position.x, boat.position.y)
        return dist < self.radius + boat.width / 2
    
    def on_collision(self, boat):
        """碰撞处理"""
        self.collision_cooldown = 1.0
        return self.get_collision_effect()
    
    def get_collision_effect(self) -> Dict:
        """获取碰撞效果"""
        return {
            'damage': 15,
            'slowdown': 0.4,
            'stun': 0.5,
            'type': self.obstacle_type
        }
    
    def draw(self, surface: pygame.Surface, camera_offset: Tuple[float, float]):
        """绘制障碍物"""
        sx = self.x - camera_offset[0]
        sy = self.y - camera_offset[1]
        
        if self.obstacle_type == 'log':
            pygame.draw.ellipse(surface, COLORS['wood'], 
                               (sx - 30, sy - 10, 60, 20))
            pygame.draw.ellipse(surface, (100, 60, 30), 
                               (sx - 30, sy - 10, 60, 20), 2)
        elif self.obstacle_type == 'rock':
            pygame.draw.circle(surface, COLORS['rock'], (int(sx), int(sy)), self.radius)
            pygame.draw.circle(surface, (70, 60, 50), (int(sx), int(sy)), self.radius, 3)
        elif self.obstacle_type == 'seaweed':
            for i in range(5):
                offset = math.sin(pygame.time.get_ticks() / 500 + i) * 8
                pygame.draw.line(surface, COLORS['grass'],
                                (sx - 20 + i * 10, sy + 25),
                                (sx - 20 + i * 10 + offset, sy - 15), 4)
        elif self.obstacle_type == 'floating':
            pygame.draw.circle(surface, (180, 180, 180), (int(sx), int(sy)), 18)
            pygame.draw.circle(surface, (220, 220, 220), (int(sx) - 4, int(sy) - 4), 6)


class BuffZone:
    """增益区域"""
    
    def __init__(self, x: float, y: float, buff_type: str, radius: float = 45):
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
        self.pulse_phase += dt * 4
        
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
        
        pulse = 0.85 + 0.15 * math.sin(self.pulse_phase)
        current_radius = int(self.radius * pulse)
        
        temp_surface = pygame.Surface((current_radius * 2 + 20, current_radius * 2 + 20), pygame.SRCALPHA)
        
        pygame.draw.circle(temp_surface, (*color, 120), 
                          (current_radius + 10, current_radius + 10), current_radius)
        pygame.draw.circle(temp_surface, (*color, 230), 
                          (current_radius + 10, current_radius + 10), current_radius, 4)
        
        cx = current_radius + 10
        cy = current_radius + 10
        
        if self.buff_type == 'speed_current':
            for i in range(3):
                offset = (self.pulse_phase * 10 + i * 8) % 20 - 10
                pygame.draw.polygon(temp_surface, (*color, 220), [
                    (cx - 20 + offset, cy - 8),
                    (cx + offset, cy),
                    (cx - 20 + offset, cy + 8)
                ])
        elif self.buff_type == 'shield':
            pygame.draw.circle(temp_surface, (255, 255, 255, 220), (cx, cy), 18, 4)
        elif self.buff_type == 'boost':
            pygame.draw.polygon(temp_surface, (255, 255, 255, 220), [
                (cx, cy - 20),
                (cx + 12, cy + 10),
                (cx - 12, cy + 10)
            ])
        elif self.buff_type == 'correct':
            pygame.draw.line(temp_surface, (255, 255, 255, 220),
                            (cx - 15, cy), (cx + 15, cy), 4)
            pygame.draw.line(temp_surface, (255, 255, 255, 220),
                            (cx, cy - 15), (cx, cy + 15), 4)
        
        surface.blit(temp_surface, (sx - current_radius - 10, sy - current_radius - 10))


class River:
    """河道类 - 管理整个河道地形"""
    
    def __init__(self, length: float = 15000, difficulty: str = 'normal'):
        self.length = length
        self.total_length = length
        self.difficulty = difficulty
        self.segments: List[RiverSegment] = []
        self.center_points: List[RiverPoint] = []
        self.obstacles: List[Obstacle] = []
        self.buff_zones: List[BuffZone] = []
        
        self.start_position = Vector2(0, 0)
        self.end_position = Vector2(0, 0)
        
        self._seed = random.randint(0, 100000)
        self.generate_river()
    
    def generate_river(self):
        """生成完整河道"""
        random.seed(self._seed)
        
        center_y = SCREEN_HEIGHT // 2
        current_x = 0
        current_y = center_y
        base_width = 350
        
        segment_length = 400
        total_segments = int(self.length / segment_length) + 1
        
        terrain_sequence = self._generate_terrain_sequence(total_segments)
        
        prev_point = RiverPoint(current_x, current_y, base_width)
        self.center_points.append(prev_point)
        
        for i in range(total_segments):
            terrain_type = terrain_sequence[i]
            end_x = current_x + segment_length
            
            if terrain_type == 'straight':
                end_y = current_y + random.uniform(-30, 30)
                end_width = base_width + random.uniform(-30, 30)
            
            elif terrain_type == 'curve_left':
                curve_depth = random.uniform(80, 150)
                end_y = current_y - curve_depth
                end_width = base_width
            
            elif terrain_type == 'curve_right':
                curve_depth = random.uniform(80, 150)
                end_y = current_y + curve_depth
                end_width = base_width
            
            elif terrain_type == 'sharp_left':
                curve_depth = random.uniform(150, 220)
                end_y = current_y - curve_depth
                end_width = base_width * 0.9
            
            elif terrain_type == 'sharp_right':
                curve_depth = random.uniform(150, 220)
                end_y = current_y + curve_depth
                end_width = base_width * 0.9
            
            elif terrain_type == 's_curve':
                end_y = current_y + random.uniform(-50, 50)
                end_width = base_width
            
            elif terrain_type == 'narrow':
                end_y = current_y
                end_width = base_width * 0.65
            
            elif terrain_type == 'wide':
                end_y = current_y
                end_width = base_width * 1.3
            
            else:
                end_y = current_y
                end_width = base_width
            
            end_y = clamp(end_y, 150, SCREEN_HEIGHT - 150)
            end_point = RiverPoint(end_x, end_y, end_width)
            
            segment = RiverSegment(prev_point, end_point, terrain_type)
            self.segments.append(segment)
            
            for p in segment.points[1:]:
                self.center_points.append(p)
            
            self._generate_segment_obstacles(prev_point, end_point, terrain_type)
            self._generate_segment_buffs(prev_point, end_point)
            
            current_x = end_x
            current_y = end_y
            prev_point = end_point
        
        self._smooth_river()
        
        self.start_position = Vector2(self.center_points[0].x, self.center_points[0].y)
        self.end_position = Vector2(self.center_points[-1].x, self.center_points[-1].y)
    
    def _generate_terrain_sequence(self, count: int) -> List[str]:
        """生成地形序列"""
        terrains = []
        weights = [
            ('straight', 0.35),
            ('curve_left', 0.12),
            ('curve_right', 0.12),
            ('sharp_left', 0.08),
            ('sharp_right', 0.08),
            ('s_curve', 0.10),
            ('narrow', 0.08),
            ('wide', 0.07),
        ]
        
        for _ in range(count):
            terrains.append(weighted_choice(weights))
        
        return terrains
    
    def _smooth_river(self):
        """平滑河道中心线"""
        if len(self.center_points) < 5:
            return
        
        smoothed = []
        for i in range(len(self.center_points)):
            if i < 2 or i >= len(self.center_points) - 2:
                smoothed.append(self.center_points[i])
            else:
                prev2 = self.center_points[i - 2]
                prev1 = self.center_points[i - 1]
                curr = self.center_points[i]
                next1 = self.center_points[i + 1]
                next2 = self.center_points[i + 2]
                
                new_y = (prev2.y + prev1.y * 2 + curr.y * 4 + next1.y * 2 + next2.y) / 10
                new_width = (prev2.width + prev1.width * 2 + curr.width * 4 + 
                            next1.width * 2 + next2.width) / 10
                
                smoothed.append(RiverPoint(curr.x, new_y, new_width))
        
        self.center_points = smoothed
    
    def _generate_segment_obstacles(self, start: RiverPoint, end: RiverPoint, terrain_type: str):
        """为河道段生成障碍物"""
        obstacle_density = RIVER['obstacle_density'][self.difficulty]
        
        if terrain_type in ['narrow', 'sharp_left', 'sharp_right']:
            obstacle_density *= 1.5
        
        num_obstacles = int(obstacle_density * 4)
        
        for _ in range(num_obstacles):
            t = random.random()
            x = lerp(start.x, end.x, t)
            base_y = lerp(start.y, end.y, t)
            width = lerp(start.width, end.width, t)
            
            side = random.choice(['left', 'right', 'center'])
            if side == 'left':
                y_offset = random.uniform(-width * 0.45, -width * 0.25)
            elif side == 'right':
                y_offset = random.uniform(width * 0.25, width * 0.45)
            else:
                y_offset = random.uniform(-width * 0.15, width * 0.15)
            
            obstacle_type = random.choice(OBSTACLE_TYPES)
            obstacle = Obstacle(x, base_y + y_offset, obstacle_type)
            self.obstacles.append(obstacle)
    
    def _generate_segment_buffs(self, start: RiverPoint, end: RiverPoint):
        """为河道段生成增益区域"""
        if random.random() < 0.25:
            t = random.random()
            x = lerp(start.x, end.x, t)
            y = lerp(start.y, end.y, t)
            
            buff_type = random.choice(list(BUFF_TYPES.keys()))
            buff_zone = BuffZone(x, y, buff_type, radius=45)
            self.buff_zones.append(buff_zone)
    
    def get_point_at(self, x: float) -> Optional[RiverPoint]:
        """获取指定x位置的河道中心点"""
        if not self.center_points:
            return None
        
        if x <= self.center_points[0].x:
            return self.center_points[0]
        
        if x >= self.center_points[-1].x:
            return self.center_points[-1]
        
        for i in range(len(self.center_points) - 1):
            p1 = self.center_points[i]
            p2 = self.center_points[i + 1]
            
            if p1.x <= x <= p2.x:
                t = (x - p1.x) / max(0.1, p2.x - p1.x)
                y = lerp(p1.y, p2.y, t)
                width = lerp(p1.width, p2.width, t)
                return RiverPoint(x, y, width)
        
        return self.center_points[-1]
    
    def get_river_bounds(self, x: float) -> Tuple[float, float]:
        """获取指定x位置的河道上下边界(y坐标)"""
        point = self.get_point_at(x)
        if not point:
            return (SCREEN_HEIGHT // 2 - 200, SCREEN_HEIGHT // 2 + 200)
        
        half_width = point.width / 2
        return (point.y - half_width, point.y + half_width)
    
    def check_boundary_collision(self, boat) -> Tuple[bool, str, float]:
        """检测岸边碰撞
        
        Returns:
            (是否碰撞, 碰撞方向('left'/'right'), 推入力)
        """
        min_y, max_y = self.get_river_bounds(boat.position.x)
        half_height = boat.height / 2 + 5
        
        boat_top = boat.position.y - half_height
        boat_bottom = boat.position.y + half_height
        
        if boat_top < min_y:
            push_force = (min_y - boat_top) * 0.3
            return (True, 'left', push_force)
        
        if boat_bottom > max_y:
            push_force = (boat_bottom - max_y) * 0.3
            return (True, 'right', push_force)
        
        return (False, '', 0.0)
    
    def constrain_to_river(self, boat):
        """将船体约束在河道内并处理碰撞惩罚"""
        collided, side, push_force = self.check_boundary_collision(boat)
        
        if collided:
            min_y, max_y = self.get_river_bounds(boat.position.x)
            half_height = boat.height / 2 + 5
            
            if side == 'left':
                boat.position.y = min_y + half_height
                boat.velocity.y = max(0.5, boat.velocity.y)
            else:
                boat.position.y = max_y - half_height
                boat.velocity.y = min(-0.5, boat.velocity.y)
            
            if boat.collision_cooldown <= 0:
                boat.velocity.x *= 0.6
                boat.take_damage(8, 'boundary')
                boat.collision_cooldown = 0.8
    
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
            view_range = (camera_offset[0] - 300, camera_offset[0] + SCREEN_WIDTH + 300)
        
        self._draw_river_banks(surface, camera_offset, view_range)
        self._draw_river_water(surface, camera_offset, view_range)
        
        for buff_zone in self.buff_zones:
            if view_range[0] <= buff_zone.x <= view_range[1]:
                buff_zone.draw(surface, camera_offset)
        
        for obstacle in self.obstacles:
            if obstacle.active and view_range[0] <= obstacle.x <= view_range[1]:
                obstacle.draw(surface, camera_offset)
        
        self._draw_finish_line(surface, camera_offset)
    
    def _draw_river_banks(self, surface: pygame.Surface, camera_offset: Tuple[float, float], 
                         view_range: Tuple[float, float]):
        """绘制河岸"""
        visible_points = []
        for p in self.center_points:
            if view_range[0] - 100 <= p.x <= view_range[1] + 100:
                visible_points.append(p)
        
        if len(visible_points) < 2:
            return
        
        left_bank = []
        right_bank = []
        
        for p in visible_points:
            sx = p.x - camera_offset[0]
            half_width = p.width / 2
            left_bank.append((sx, p.y - camera_offset[1] - half_width - 30))
            right_bank.append((sx, p.y - camera_offset[1] + half_width + 30))
        
        if len(left_bank) >= 2:
            bank_surface = pygame.Surface((SCREEN_WIDTH + 200, SCREEN_HEIGHT), pygame.SRCALPHA)
            
            left_poly = [(0, 0)]
            for i, (x, y) in enumerate(left_bank):
                offset_x = x - visible_points[0].x + camera_offset[0] + 50
                left_poly.append((offset_x, y))
            left_poly.append((SCREEN_WIDTH + 200, 0))
            
            if len(left_poly) >= 3:
                pygame.draw.polygon(bank_surface, (*COLORS['grass'][:3], 255), left_poly)
            
            right_poly = [(0, SCREEN_HEIGHT)]
            for i, (x, y) in enumerate(right_bank):
                offset_x = x - visible_points[0].x + camera_offset[0] + 50
                right_poly.append((offset_x, y))
            right_poly.append((SCREEN_WIDTH + 200, SCREEN_HEIGHT))
            
            if len(right_poly) >= 3:
                pygame.draw.polygon(bank_surface, (*COLORS['grass'][:3], 255), right_poly)
            
            surface.blit(bank_surface, (visible_points[0].x - camera_offset[0] - 50, 0))
    
    def _draw_river_water(self, surface: pygame.Surface, camera_offset: Tuple[float, float], 
                         view_range: Tuple[float, float]):
        """绘制河水"""
        visible_points = []
        for p in self.center_points:
            if view_range[0] - 50 <= p.x <= view_range[1] + 50:
                visible_points.append(p)
        
        if len(visible_points) < 2:
            return
        
        water_surface = pygame.Surface((SCREEN_WIDTH + 200, SCREEN_HEIGHT), pygame.SRCALPHA)
        offset_x = visible_points[0].x - camera_offset[0] - 50
        
        upper_edge = []
        lower_edge = []
        
        for p in visible_points:
            x = p.x - visible_points[0].x + 50
            half_width = p.width / 2
            upper_edge.append((x, p.y - camera_offset[1] - half_width))
            lower_edge.append((x, p.y - camera_offset[1] + half_width))
        
        water_poly = upper_edge + list(reversed(lower_edge))
        
        if len(water_poly) >= 4:
            pygame.draw.polygon(water_surface, COLORS['water_deep'], water_poly)
        
        time = pygame.time.get_ticks() / 1000
        for i, p in enumerate(visible_points[::3]):
            x = p.x - visible_points[0].x + 50
            y = p.y - camera_offset[1]
            
            wave_offset = math.sin(time * 1.5 + p.x * 0.008) * 4
            pygame.draw.line(water_surface, (*COLORS['water_light'][:3], 180),
                            (x - 25, y + wave_offset),
                            (x + 25, y + wave_offset), 3)
        
        for i, p in enumerate(visible_points[::5]):
            x = p.x - visible_points[0].x + 50
            half_width = p.width / 2
            
            edge_y1 = p.y - camera_offset[1] - half_width
            edge_y2 = p.y - camera_offset[1] + half_width
            
            pygame.draw.line(water_surface, (200, 230, 255, 150),
                            (x - 10, edge_y1), (x + 10, edge_y1), 2)
            pygame.draw.line(water_surface, (200, 230, 255, 150),
                            (x - 10, edge_y2), (x + 10, edge_y2), 2)
        
        surface.blit(water_surface, (offset_x, 0))
    
    def _draw_finish_line(self, surface: pygame.Surface, camera_offset: Tuple[float, float]):
        """绘制终点线"""
        fx = self.end_position.x - camera_offset[0]
        if -50 <= fx <= SCREEN_WIDTH + 100:
            point = self.get_point_at(self.end_position.x)
            if point:
                fy1 = point.y - camera_offset[1] - point.width / 2 - 30
                fy2 = point.y - camera_offset[1] + point.width / 2 + 30
                
                stripe_height = 30
                for i in range(int((fy2 - fy1) / stripe_height) + 2):
                    color = (255, 255, 255) if i % 2 == 0 else (30, 30, 30)
                    pygame.draw.rect(surface, color, 
                                    (fx - 8, fy1 + i * stripe_height, 16, stripe_height))
                
                banner_surface = pygame.Surface((150, 60), pygame.SRCALPHA)
                pygame.draw.rect(banner_surface, (255, 50, 50, 230), (0, 0, 150, 60), border_radius=10)
                pygame.draw.rect(banner_surface, (255, 200, 0, 255), (0, 0, 150, 60), 3, border_radius=10)
                
                from utils.font_manager import render_text
                text = render_text("终点", 32, (255, 255, 255))
                text_rect = text.get_rect(center=(75, 30))
                banner_surface.blit(text, text_rect)
                
                surface.blit(banner_surface, (fx - 75, fy1 - 70))
