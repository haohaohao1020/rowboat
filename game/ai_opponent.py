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
        self.path_lookahead = 200
        
        self.obstacle_avoidance_target: Optional[Tuple[float, float]] = None
        self.avoidance_timer = 0.0
        
        self.racing_target: Optional[Boat] = None
        self.blocking_position: Optional[Tuple[float, float]] = None
        
        self.perfect_paddle_chance = 0.7 * self.skill_level
        self.good_paddle_chance = 0.9 * self.skill_level
        
        self.current_time = 0.0
    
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
        
        if self.decision_timer >= self.reaction_time:
            self.decision_timer = 0.0
            self._make_decisions(river, all_boats)
        
        self._execute_paddling(dt)
        self._execute_steering(dt, river)
    
    def _make_decisions(self, river: River, all_boats: List[Boat]):
        """进行决策"""
        self._update_path_target(river)
        self._check_obstacles(river)
        self._update_racing_strategy(all_boats)
    
    def _update_path_target(self, river: River):
        """更新路径目标点"""
        lookahead_x = self.position.x + self.path_lookahead
        
        segment = river.get_segment_at(lookahead_x)
        if segment:
            t = (lookahead_x - segment.start_x) / max(1, segment.end_x - segment.start_x)
            target_x, target_y = segment.get_center_at(t)
            
            y_offset = (random.random() - 0.5) * 50 * (1 - self.skill_level)
            target_y += y_offset
            
            self.target_path_point = (target_x, target_y)
        else:
            self.target_path_point = (lookahead_x, self.position.y)
    
    def _check_obstacles(self, river: River):
        """检测并规避障碍物"""
        self.avoidance_timer -= 0.1
        
        if self.avoidance_timer > 0 and self.obstacle_avoidance_target:
            return
        
        lookahead_dist = 150
        danger_zone = []
        
        for obstacle in river.obstacles:
            if not obstacle.active:
                continue
            
            dx = obstacle.x - self.position.x
            if 0 < dx < lookahead_dist:
                dy = obstacle.y - self.position.y
                if abs(dy) < 80:
                    danger_zone.append(obstacle)
        
        if danger_zone:
            nearest_obstacle = min(danger_zone, key=lambda o: distance(
                self.position.x, self.position.y, o.x, o.y
            ))
            
            avoid_side = 1 if nearest_obstacle.y < self.position.y else -1
            avoid_distance = 60 + random.randint(0, 20)
            
            self.obstacle_avoidance_target = (
                nearest_obstacle.x + 50,
                self.position.y + avoid_side * avoid_distance
            )
            self.avoidance_timer = 1.0
    
    def _update_racing_strategy(self, all_boats: List[Boat]):
        """更新竞速策略（抢道卡位）"""
        if self.aggression < 0.3:
            return
        
        player_boats = [b for b in all_boats if not b.is_ai]
        if not player_boats:
            return
        
        nearest_player = min(player_boats, key=lambda b: abs(
            b.position.x - self.position.x
        ))
        
        dx_diff = nearest_player.position.x - self.position.x
        
        if -100 < dx_diff < 100 and self.aggression > 0.5:
            self.racing_target = nearest_player
            
            if dx_diff > 0:
                block_y = nearest_player.position.y + (random.random() - 0.5) * 40
                self.blocking_position = (nearest_player.position.x - 30, block_y)
            else:
                self.blocking_position = None
        else:
            self.racing_target = None
            self.blocking_position = None
    
    def _execute_paddling(self, dt: float):
        """执行划桨动作"""
        if self.is_stunned:
            return
        
        self.next_paddle_time -= dt
        
        if self.next_paddle_time <= 0:
            paddle_quality = random.random()
            
            if paddle_quality < self.perfect_paddle_chance:
                interval = BOAT['perfect_timing_window'] * 1.1
            elif paddle_quality < self.good_paddle_chance:
                interval = BOAT['good_timing_window'] * 1.1
            else:
                interval = random.uniform(0.3, 0.5)
            
            interval *= lerp(1.0, 0.85, self.skill_level)
            
            self.current_paddle_side = 'right' if self.current_paddle_side == 'left' else 'left'
            
            self.paddle(self.current_paddle_side, self.current_time)
            self.next_paddle_time = interval
    
    def _execute_steering(self, dt: float, river: River):
        """执行方向控制"""
        if self.is_stunned:
            return
        
        target_y = self.position.y
        
        if self.obstacle_avoidance_target and self.avoidance_timer > 0:
            target_y = self.obstacle_avoidance_target[1]
        elif self.blocking_position:
            target_y = lerp(self.position.y, self.blocking_position[1], 0.3)
        elif self.target_path_point:
            target_y = lerp(self.position.y, self.target_path_point[1], 0.5)
        
        min_y, max_y = river.get_river_bounds(self.position.x + 50)
        if min_y is not None and max_y is not None:
            margin = 40
            target_y = clamp(target_y, min_y + margin, max_y - margin)
        
        y_diff = target_y - self.position.y
        steer_direction = clamp(y_diff / 50, -1, 1)
        
        steer_direction *= lerp(0.5, 1.0, self.skill_level)
        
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
            start_x = 100 - i * 120
            start_y = SCREEN_HEIGHT // 2 + (i - count // 2) * 60
            
            color_variation = random.randint(-30, 30)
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
