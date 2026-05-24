"""
AI对手模块
实现智能划船决策和路径规划
适配新操控系统：左划、右划、冲刺
"""

import random
import math
from typing import List, Tuple, Optional, Dict
from config.constants import *
from game.boat_physics import Boat
from game.river_terrain import River
from utils.helpers import Vector2, lerp, clamp, distance


class AIBoat(Boat):
    """AI控制的船体"""
    
    def __init__(self, x: float, y: float, color: Tuple[int, int, int], 
                 player_id: int = 2, difficulty: str = 'normal'):
        super().__init__(x, y, color, player_id=player_id, is_ai=True)
        
        self.difficulty = difficulty
        self.skill_level = self._get_skill_level(difficulty)
        
        self.paddle_timer = 0.0
        self.paddle_interval = 0.22
        
        self.target_look_ahead = 200
        self.avoidance_look_ahead = 150
        
        self.path_memory = []
        self.last_decision = 0
        
        self.reaction_delay = 0.0
        self.pending_action = None
        
        self.aggressiveness = 0.5 + self.skill_level * 0.3
        
        self.boost_decision_timer = 0.0
    
    def _get_skill_level(self, difficulty: str) -> float:
        """根据难度获取技能等级"""
        levels = {
            'easy': 0.35,
            'normal': 0.6,
            'hard': 0.85,
            'hell': 0.98,
        }
        return levels.get(difficulty, 0.6)
    
    def decide_action(self, river: River, player_position: Optional[Vector2] = None, dt: float = 0.016) -> str:
        """决策下一个动作
        
        Returns:
            'left', 'right', 'boost', 或 'none'
        """
        self.reaction_delay -= dt
        if self.reaction_delay > 0:
            return 'none'
        
        target_y = self._calculate_target_y(river)
        y_diff = target_y - self.position.y
        
        obstacle_avoid = self._detect_obstacle(river)
        
        if obstacle_avoid != 0:
            action = 'left' if obstacle_avoid > 0 else 'right'
            self.reaction_delay = 0.08
            return action
        
        abs_y_diff = abs(y_diff)
        
        if abs_y_diff < 8:
            self.paddle_timer += dt
            if self.paddle_timer >= self.paddle_interval:
                self.paddle_timer = 0.0
                self.last_decision += 1
                return 'left' if self.last_decision % 2 == 0 else 'right'
            return 'none'
        
        steer_strength = clamp(abs_y_diff / 50, 0.2, 1.0)
        
        self.paddle_timer += dt
        required_interval = self.paddle_interval / (0.5 + steer_strength * 0.5)
        
        if self.paddle_timer >= required_interval:
            self.paddle_timer = 0.0
            
            base_reaction = 0.05 / self.skill_level
            self.reaction_delay = base_reaction * random.uniform(0.7, 1.3)
            
            if y_diff > 0:
                return 'right'
            else:
                return 'left'
        
        return 'none'
    
    def decide_boost(self, river: River, player_position: Optional[Vector2] = None, dt: float = 0.016) -> bool:
        """决策是否使用冲刺"""
        if self.boost_cooldown > 0:
            return False
        
        if self.stamina < BOAT['stamina_per_boost']:
            return False
        
        self.boost_decision_timer += dt
        if self.boost_decision_timer < 0.5:
            return False
        
        self.boost_decision_timer = 0.0
        
        current_speed = self.velocity.x
        in_straight = self._is_in_straight_section(river)
        
        if in_straight and current_speed > 3:
            if random.random() < self.aggressiveness * 0.4:
                return True
        
        if player_position:
            dist_to_player = self.position.x - player_position.x
            if -50 < dist_to_player < 150 and in_straight:
                if random.random() < self.aggressiveness * 0.7:
                    return True
        
        river_progress = self.position.x / river.total_length
        if river_progress > 0.7 and in_straight:
            if random.random() < self.aggressiveness * 0.5:
                return True
        
        return False
    
    def _calculate_target_y(self, river: River) -> float:
        """计算目标Y坐标"""
        look_x = self.position.x + self.target_look_ahead
        center_y = river.get_center_y(look_x)
        
        if center_y is None:
            return self.position.y
        
        center_y += 15 * math.sin(self.position.x / 200)
        
        return center_y
    
    def _detect_obstacle(self, river: River) -> int:
        """检测前方障碍物
        
        Returns:
            1: 需要向右避让, -1: 需要向左避让, 0: 无障碍物
        """
        detect_x = self.position.x + self.avoidance_look_ahead
        
        for obstacle in river.obstacles:
            dx = obstacle.x - self.position.x
            if 0 < dx < self.avoidance_look_ahead + 100:
                dy = obstacle.y - self.position.y
                if abs(dy) < 80:
                    avoid_side = 1 if dy < 0 else -1
                    return avoid_side
        
        min_y, max_y = river.get_river_bounds(detect_x)
        if min_y is None or max_y is None:
            return 0
        
        margin = 60
        if self.position.y < min_y + margin:
            return 1
        if self.position.y > max_y - margin:
            return -1
        
        return 0
    
    def _is_in_straight_section(self, river: River) -> bool:
        """检查是否在直道区域"""
        look_range = 200
        y_start = river.get_center_y(self.position.x)
        y_end = river.get_center_y(self.position.x + look_range)
        
        if y_start is None or y_end is None:
            return True
        
        y_diff = abs(y_end - y_start)
        return y_diff < 50
    
    def update_ai(self, river: River, player_position: Optional[Vector2] = None, dt: float = 0.016):
        """更新AI状态和决策"""
        action = self.decide_action(river, player_position, dt)
        
        if action == 'left':
            self.paddle_left()
        elif action == 'right':
            self.paddle_right()
        
        if self.decide_boost(river, player_position, dt):
            self.boost()


class AIRaceManager:
    """AI比赛管理器"""
    
    def __init__(self, river: River, num_ai: int = 3, difficulty: str = 'normal'):
        self.river = river
        self.difficulty = difficulty
        self.ai_boats: List[AIBoat] = []
        self._initialize_ai_boats(num_ai)
    
    def _initialize_ai_boats(self, num_ai: int):
        """初始化AI船队"""
        colors = [
            (255, 200, 100),
            (150, 255, 150),
            (255, 150, 255),
            (150, 220, 255),
            (255, 180, 120),
        ]
        
        start_y_base = 360
        spacing = 70
        
        for i in range(num_ai):
            start_y = start_y_base + (i - num_ai // 2) * spacing
            color = colors[i % len(colors)]
            
            ai_boat = AIBoat(
                x=100 - (i + 1) * 60,
                y=start_y,
                color=color,
                player_id=i + 2,
                difficulty=self.difficulty
            )
            self.ai_boats.append(ai_boat)
    
    def update(self, dt: float, player_positions: Optional[List[Vector2]] = None):
        """更新所有AI船"""
        for i, ai_boat in enumerate(self.ai_boats):
            player_pos = player_positions[0] if player_positions else None
            ai_boat.update_ai(self.river, player_pos, dt)
            
            water_resistance = self.river.get_water_resistance(ai_boat.position.x)
            current_force = self.river.get_current_force(ai_boat.position)
            
            ai_boat.update(dt, water_resistance, current_force)
            
            hit, side, push_force = self.river.check_boundary_collision(ai_boat)
            if hit:
                ai_boat.velocity.y += push_force
                ai_boat.take_damage(5, cause='collision')
    
    def get_boats(self) -> List[AIBoat]:
        """获取所有AI船"""
        return self.ai_boats
    
    def get_rankings(self, player_position: Vector2) -> List[Tuple[int, str, float]]:
        """获取排名"""
        all_boats = []
        
        all_boats.append((0, "玩家", player_position.x))
        
        for ai_boat in self.ai_boats:
            all_boats.append((ai_boat.player_id, f"AI{ai_boat.player_id}", ai_boat.position.x))
        
        all_boats.sort(key=lambda x: x[2], reverse=True)
        
        rankings = []
        for rank, (pid, name, pos) in enumerate(all_boats, 1):
            rankings.append((rank, name, pos))
        
        return rankings
    
    def reset(self):
        """重置所有AI船"""
        start_y_base = 360
        spacing = 70
        num_ai = len(self.ai_boats)
        
        for i, ai_boat in enumerate(self.ai_boats):
            start_y = start_y_base + (i - num_ai // 2) * spacing
            ai_boat.reset(100 - (i + 1) * 60, start_y)
