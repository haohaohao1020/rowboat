"""
赛事规则模块
实现多种赛事模式、计时系统、计分系统、胜负判定和结算
"""

import time
import math
from typing import List, Dict, Optional, Tuple
from config.constants import *
from utils.helpers import format_time, format_speed, lerp
from game.boat_physics import Boat


class RaceTimer:
    """赛事计时器"""
    
    def __init__(self):
        self.start_time: Optional[float] = None
        self.elapsed_time = 0.0
        self.is_running = False
        self.is_paused = False
        self.pause_start_time: Optional[float] = None
        self.total_paused_time = 0.0
    
    def start(self):
        """开始计时"""
        self.start_time = time.time()
        self.elapsed_time = 0.0
        self.is_running = True
        self.is_paused = False
        self.total_paused_time = 0.0
    
    def pause(self):
        """暂停计时"""
        if self.is_running and not self.is_paused:
            self.is_paused = True
            self.pause_start_time = time.time()
    
    def resume(self):
        """恢复计时"""
        if self.is_paused:
            self.is_paused = False
            if self.pause_start_time:
                self.total_paused_time += time.time() - self.pause_start_time
            self.pause_start_time = None
    
    def stop(self) -> float:
        """停止计时并返回总时间"""
        self.is_running = False
        return self.get_elapsed_ms()
    
    def get_elapsed_ms(self) -> float:
        """获取已过时间（毫秒）"""
        if not self.start_time:
            return 0.0
        
        if self.is_paused and self.pause_start_time:
            current_time = self.pause_start_time
        else:
            current_time = time.time()
        
        elapsed = (current_time - self.start_time - self.total_paused_time) * 1000
        return max(0.0, elapsed)
    
    def reset(self):
        """重置计时器"""
        self.start_time = None
        self.elapsed_time = 0.0
        self.is_running = False
        self.is_paused = False
        self.pause_start_time = None
        self.total_paused_time = 0.0


class RaceMode:
    """赛事模式基类"""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        self.timer = RaceTimer()
        self.is_finished = False
        self.winner: Optional[Boat] = None
        self.rankings: List[Boat] = []
    
    def start(self):
        """开始比赛"""
        self.timer.start()
        self.is_finished = False
        self.winner = None
    
    def update(self, boats: List[Boat], river_length: float) -> bool:
        """更新比赛状态
        
        Returns:
            bool: 比赛是否结束
        """
        if self.is_finished:
            return True
        
        self.rankings = sorted(boats, key=lambda b: b.position.x, reverse=True)
        
        for boat in self.rankings:
            if boat.position.x >= river_length:
                self.finish_race(boat)
                return True
        
        return False
    
    def finish_race(self, winner: Boat):
        """结束比赛"""
        self.is_finished = True
        self.winner = winner
        self.timer.stop()
    
    def get_race_data(self, boat: Boat) -> Dict:
        """获取船只的比赛数据"""
        return {
            'player_id': boat.player_id,
            'is_ai': boat.is_ai,
            'position': boat.position.x,
            'distance': boat.distance_traveled,
            'speed': boat.velocity.magnitude(),
            'top_speed': boat.top_speed,
            'avg_speed': boat.average_speed,
            'mistakes': boat.mistakes,
            'health': boat.health,
            'time': self.timer.get_elapsed_ms(),
        }
    
    def get_final_results(self) -> Dict:
        """获取最终比赛结果"""
        results = {
            'mode': self.name,
            'total_time': self.timer.get_elapsed_ms(),
            'winner': self.winner.player_id if self.winner else None,
            'rankings': [],
        }
        
        for i, boat in enumerate(self.rankings):
            results['rankings'].append({
                'rank': i + 1,
                'player_id': boat.player_id,
                'is_ai': boat.is_ai,
                'data': self.get_race_data(boat),
            })
        
        return results


class TimeTrialMode(RaceMode):
    """计时闯关模式"""
    
    def __init__(self):
        super().__init__('time_trial', '单人计时闯关')
        self.best_lap_time: Optional[float] = None
        self.current_lap_time = 0.0
    
    def update(self, boats: List[Boat], river_length: float) -> bool:
        player_boats = [b for b in boats if not b.is_ai]
        if not player_boats:
            return False
        
        return super().update(player_boats, river_length)


class VersusMode(RaceMode):
    """双人对抗模式"""
    
    def __init__(self):
        super().__init__('versus', '双人对抗')
        self.player1_score = 0
        self.player2_score = 0
    
    def update(self, boats: List[Boat], river_length: float) -> bool:
        player_boats = [b for b in boats if not b.is_ai]
        return super().update(player_boats, river_length)


class RelayMode(RaceMode):
    """接力模式"""
    
    def __init__(self):
        super().__init__('relay', '接力赛程')
        self.laps = 3
        self.current_lap = 1
        self.team1_time = 0.0
        self.team2_time = 0.0


class SurvivalMode(RaceMode):
    """限时突围模式"""
    
    def __init__(self, time_limit: float = 120000):
        super().__init__('survival', '限时突围')
        self.time_limit = time_limit
        self.survivors: List[Boat] = []
    
    def update(self, boats: List[Boat], river_length: float) -> bool:
        if self.timer.get_elapsed_ms() >= self.time_limit:
            self.is_finished = True
            self.survivors = [b for b in boats if b.health > 0]
            self.winner = max(self.survivors, key=lambda b: b.position.x) if self.survivors else None
            return True
        
        return super().update(boats, river_length)
    
    def get_final_results(self) -> Dict:
        results = super().get_final_results()
        results['time_limit'] = self.time_limit
        results['survivors'] = len(self.survivors)
        return results


class RaceManager:
    """赛事管理器"""
    
    def __init__(self):
        self.current_mode: Optional[RaceMode] = None
        self.modes = {
            'time_trial': TimeTrialMode(),
            'versus': VersusMode(),
            'relay': RelayMode(),
            'survival': SurvivalMode(),
        }
        self.difficulty = 'normal'
        self.is_paused = False
        self.countdown_timer = 0.0
        self.is_counting_down = False
    
    def start_race(self, mode_name: str, difficulty: str = 'normal'):
        """开始比赛"""
        if mode_name in self.modes:
            self.current_mode = self.modes[mode_name]
            self.difficulty = difficulty
            self.is_paused = False
            self.is_counting_down = True
            self.countdown_timer = 3.0
    
    def update_countdown(self, dt: float) -> bool:
        """更新倒计时
        
        Returns:
            bool: 倒计时是否结束
        """
        if not self.is_counting_down:
            return True
        
        self.countdown_timer -= dt
        if self.countdown_timer <= 0:
            self.is_counting_down = False
            if self.current_mode:
                self.current_mode.start()
            return True
        
        return False
    
    def update(self, boats: List[Boat], river_length: float) -> bool:
        """更新比赛状态"""
        if self.is_paused or self.is_counting_down:
            return False
        
        if self.current_mode:
            return self.current_mode.update(boats, river_length)
        
        return False
    
    def pause_race(self):
        """暂停比赛"""
        self.is_paused = True
        if self.current_mode:
            self.current_mode.timer.pause()
    
    def resume_race(self):
        """恢复比赛"""
        self.is_paused = False
        if self.current_mode:
            self.current_mode.timer.resume()
    
    def reset_race(self):
        """重置比赛"""
        if self.current_mode:
            self.current_mode.timer.reset()
            self.current_mode.is_finished = False
            self.current_mode.winner = None
            self.current_mode.rankings = []
        self.is_paused = False
        self.is_counting_down = True
        self.countdown_timer = 3.0
    
    def get_elapsed_time(self) -> float:
        """获取已过时间"""
        if self.current_mode:
            return self.current_mode.timer.get_elapsed_ms()
        return 0.0
    
    def get_rankings(self) -> List[Boat]:
        """获取排名"""
        if self.current_mode:
            return self.current_mode.rankings
        return []
    
    def get_results(self) -> Optional[Dict]:
        """获取比赛结果"""
        if self.current_mode and self.current_mode.is_finished:
            return self.current_mode.get_final_results()
        return None
