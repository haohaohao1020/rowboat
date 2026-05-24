"""
AI对手模块
实现智能路径规划、避障、竞速策略、抢道卡位等AI逻辑
"""

import math
import random
from typing import List, Tuple, Dict, Optional
from config.constants import *
from utils.helpers import Vector2, distance, angle_between, normalize_angle, lerp, clamp
from game.boat_physics import Boat
from game.river_terrain import River, Obstacle


class AIBoat(Boat):
    """AI控制的船体类"""
    
    def __init__(self, x: float, y: float, color: Tuple[int, int, int], 
                 player_id: int = 2, difficulty: str = 'normal'):
        super().__init__(x, y, color, player_id, is_ai=True)
        self.difficulty = difficulty
        
        self.reaction_time = AI['reaction_time'][difficulty]
        self.skill_level = AI['skill_level'][difficulty]
        self.aggression = AI['aggression'][difficulty]
        
        self.decision_timer = 0.0
        self.next_paddle_time = 0.0
        self.current_paddle_side = 'left'
        
        self.target_path_point: Optional[Tuple[float, float]] = None
        self.path_lookahead = 250
        
        self.obstacle_avoidance_target: Optional[Tuple[float, float]] = None
        self.avoidance_timer = 0.0
        
        self.current_time = 0.0
        self.paddle_interval = 0.18
        
        self.target_y_offset = 0.0
    
    def update_ai(self, dt: float, river: River, all_boats: List[Boat], 
                  fluid_system=None):
        """更新AI决策
        
        Args:
            dt: 时间步长
            river: 河道对象
            all_boats: 所有船只列表
            fluid_system: 流体系统（可选）
        """
        self.current_time += dt
        self.decision_timer += dt
        
        if self.decision_timer >= self.reaction_time * 0.5:
            self.decision_timer = 0.0
            self._make_decisions(river, all_boats)
        
        self._execute_paddling(dt)
        self._execute_steering(dt, river)
    
    def _make_decisions(self, river: River, all_boats: List[Boat]):
        """进行决策"""
        self._update_path_target(river)
        self._check_obstacles(river)
    
    def _update_path_target(self, river: River):
        """更新路径目标点"""
        lookahead_x = self.position.x + self.path_lookahead
        
        point = river.get_point_at(lookahead_x)
        if point:
            target_x = lookahead_x
            target_y = point.y + self.target_y_offset
            
            y_variation = (1 - self.skill_level) * 40
            target_y += random.uniform(-y_variation, y_variation)
            
            self.target_path_point = (target_x, target_y)
        else:
            self.target_path_point = (lookahead_x, self.position.y)
    
    def _check_obstacles(self, river: River):
        """检测并规避障碍物"""
        self.avoidance_timer -= 0.05
        
        if self.avoidance_timer > 0 and self.obstacle_avoidance_target:
            return
        
        lookahead_dist = 120
        danger_obstacles = []
        
        for obstacle in river.obstacles:
            if not obstacle.active:
                continue
            
            dx = obstacle.x - self.position.x
            if 0 < dx < lookahead_dist:
                dy = obstacle.y - self.position.y
                if abs(dy) < 70:
                    danger_obstacles.append(obstacle)
        
        if danger_obstacles:
            nearest_obstacle = min(danger_obstacles, key=lambda o: distance(
                self.position.x, self.position.y, o.x, o.y
            ))
            
            if nearest_obstacle.y < self.position.y:
                avoid_distance = 70 + random.randint(0, 15)
                self.target_y_offset = avoid_distance
            else:
                avoid_distance = -70 - random.randint(0, 15)
                self.target_y_offset = avoid_distance
            
            self.avoidance_timer = 0.8
        else:
            self.target_y_offset = lerp(self.target_y_offset, 0, 0.1)
    
    def _execute_paddling(self, dt: float):
        """执行划桨动作 - 保持稳定节奏"""
        if self.is_stunned:
            return
        
        self.next_paddle_time -= dt
        
        if self.next_paddle_time <= 0:
            interval_variation = (1 - self.skill_level) * 0.05
            actual_interval = self.paddle_interval * (1 + random.uniform(-interval_variation, interval_variation))
            
            self.current_paddle_side = 'right' if self.current_paddle_side == 'left' else 'left'
            
            self.paddle(self.current_paddle_side, self.current_time)
            self.next_paddle_time = actual_interval
    
    def _execute_steering(self, dt: float, river: River):
        """执行方向控制 - 平滑转向河道中心"""
        if self.is_stunned:
            return
        
        target_y = self.position.y
        
        if self.obstacle_avoidance_target and self.avoidance_timer > 0:
            target_y = self.obstacle_avoidance_target[1]
        elif self.target_path_point:
            target_y = lerp(self.position.y, self.target_path_point[1], 0.3)
        
        min_y, max_y = river.get_river_bounds(self.position.x + 80)
        margin = 60
        target_y = clamp(target_y, min_y + margin, max_y - margin)
        
        y_diff = target_y - self.position.y
        steer_direction = clamp(y_diff / 40, -1, 1)
        
        steer_direction *= lerp(0.6, 1.0, self.skill_level)
        
        if abs(y_diff) < 5:
            steer_direction *= 0.3
        
        self.steer(steer_direction, dt)


class AIRaceManager:
    """AI竞赛管理器"""
    
    def __init__(self, river: River, difficulty: str = 'normal'):
        self.river = river
        self.difficulty = difficulty
        self.ai_boats: List[AIBoat] = []
    
    def create_ai_opponents(self, count: int = 3) -> List[AIBoat]:
        """创建AI对手"""
        self.ai_boats = []
        
        for i in range(count):
            start_x = 50 - i * 100
            start_y = SCREEN_HEIGHT // 2 + (i - count // 2) * 55
            
            color_variation = random.randint(-40, 40)
            color = (
                clamp(COLORS['boat_ai'][0] + color_variation, 50, 255),
                clamp(COLORS['boat_ai'][1] + color_variation, 150, 255),
                clamp(COLORS['boat_ai'][2] - color_variation, 50, 200)
            )
            
            ai_boat = AIBoat(start_x, start_y, color, player_id=i + 2, 
                            difficulty=self.difficulty)
            self.ai_boats.append(ai_boat)
        
        return self.ai_boats
    
    def update_all(self, dt: float, all_boats: List[Boat], fluid_system=None):
        """更新所有AI对手"""
        for ai_boat in self.ai_boats:
            ai_boat.update_ai(dt, self.river, all_boats, fluid_system)
    
    def get_rankings(self, all_boats: List[Boat]) -> List[Boat]:
        """获取排名"""
        return sorted(all_boats, key=lambda b: b.position.x, reverse=True)
    
    def get_leading_boat(self, all_boats: List[Boat]) -> Optional[Boat]:
        """获取领先的船只"""
        rankings = self.get_rankings(all_boats)
        return rankings[0] if rankings else None
