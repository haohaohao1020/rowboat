"""
数据存档模块
实现本地持久化存储、成绩记录、段位积分排行系统
"""

import json
import os
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from config.constants import *


class SaveData:
    """存档数据类"""
    
    def __init__(self):
        self.best_times: Dict[str, Dict[str, float]] = {}
        self.fastest_records: Dict[str, Dict[str, float]] = {}
        self.score_history: List[Dict] = []
        self.total_score = 0
        self.games_played = 0
        self.wins = 0
        self.current_rank = 0
        self.settings = {
            'difficulty': 'normal',
            'sound_volume': 0.7,
            'music_volume': 0.5,
        }
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'best_times': self.best_times,
            'fastest_records': self.fastest_records,
            'score_history': self.score_history,
            'total_score': self.total_score,
            'games_played': self.games_played,
            'wins': self.wins,
            'current_rank': self.current_rank,
            'settings': self.settings,
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'SaveData':
        """从字典创建"""
        save_data = cls()
        save_data.best_times = data.get('best_times', {})
        save_data.fastest_records = data.get('fastest_records', {})
        save_data.score_history = data.get('score_history', [])
        save_data.total_score = data.get('total_score', 0)
        save_data.games_played = data.get('games_played', 0)
        save_data.wins = data.get('wins', 0)
        save_data.current_rank = data.get('current_rank', 0)
        save_data.settings = data.get('settings', save_data.settings)
        return save_data


class SaveManager:
    """存档管理器"""
    
    def __init__(self, save_file: str = SAVE_FILE):
        self.save_file = save_file
        self.data = SaveData()
        self.load()
    
    def load(self) -> bool:
        """加载存档"""
        try:
            if os.path.exists(self.save_file):
                with open(self.save_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.data = SaveData.from_dict(data)
                return True
        except (json.JSONDecodeError, IOError, KeyError) as e:
            print(f"加载存档失败: {e}")
            self.data = SaveData()
        
        return False
    
    def save(self) -> bool:
        """保存存档"""
        try:
            os.makedirs(os.path.dirname(self.save_file), exist_ok=True)
            with open(self.save_file, 'w', encoding='utf-8') as f:
                json.dump(self.data.to_dict(), f, indent=2, ensure_ascii=False)
            return True
        except IOError as e:
            print(f"保存存档失败: {e}")
            return False
    
    def record_race_result(self, race_results: Dict, difficulty: str) -> int:
        """记录比赛结果并计算积分
        
        Returns:
            int: 本次获得的积分
        """
        mode = race_results.get('mode', 'unknown')
        total_time = race_results.get('total_time', 0)
        winner_id = race_results.get('winner')
        rankings = race_results.get('rankings', [])
        
        is_win = winner_id == 0 or (winner_id is not None and winner_id < 2)
        
        base_score = 100
        difficulty_multiplier = {
            'easy': 0.5,
            'normal': 1.0,
            'hard': 1.5,
            'hell': 2.5,
        }.get(difficulty, 1.0)
        
        time_bonus = max(0, 50000 - total_time) / 1000
        
        player_rank = 1
        for rank_data in rankings:
            if not rank_data.get('is_ai', True) and rank_data.get('player_id', 0) < 2:
                player_rank = rank_data.get('rank', 1)
                break
        
        rank_penalty = (player_rank - 1) * 20
        
        score_gained = int((base_score + time_bonus - rank_penalty) * difficulty_multiplier)
        score_gained = max(10, score_gained)
        
        if is_win:
            score_gained = int(score_gained * 1.5)
            self.data.wins += 1
        
        self.data.total_score += score_gained
        self.data.games_played += 1
        
        mode_key = f"{mode}_{difficulty}"
        if mode_key not in self.data.best_times or total_time < self.data.best_times[mode_key]:
            self.data.best_times[mode_key] = total_time
        
        if mode not in self.data.fastest_records or total_time < self.data.fastest_records.get(mode, float('inf')):
            self.data.fastest_records[mode] = total_time
        
        self.data.score_history.append({
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'mode': mode,
            'difficulty': difficulty,
            'time': total_time,
            'score': score_gained,
            'rank': player_rank,
            'win': is_win,
        })
        
        if len(self.data.score_history) > 100:
            self.data.score_history = self.data.score_history[-100:]
        
        self._update_rank()
        
        self.save()
        
        return score_gained
    
    def _update_rank(self):
        """更新段位"""
        for i, rank in enumerate(RANKS):
            if self.data.total_score >= rank['min_score']:
                self.data.current_rank = i
    
    def get_current_rank_info(self) -> Dict:
        """获取当前段位信息"""
        rank_idx = min(self.data.current_rank, len(RANKS) - 1)
        current_rank = RANKS[rank_idx]
        
        next_rank = None
        if rank_idx < len(RANKS) - 1:
            next_rank = RANKS[rank_idx + 1]
        
        progress = 0
        if next_rank:
            current_min = current_rank['min_score']
            next_min = next_rank['min_score']
            progress = (self.data.total_score - current_min) / (next_min - current_min)
            progress = max(0.0, min(1.0, progress))
        
        return {
            'name': current_rank['name'],
            'color': current_rank['color'],
            'progress': progress,
            'next_rank': next_rank['name'] if next_rank else None,
            'score': self.data.total_score,
        }
    
    def get_best_time(self, mode: str, difficulty: str = None) -> Optional[float]:
        """获取最佳时间"""
        if difficulty:
            return self.data.best_times.get(f"{mode}_{difficulty}")
        return self.data.fastest_records.get(mode)
    
    def get_statistics(self) -> Dict:
        """获取统计信息"""
        return {
            'total_score': self.data.total_score,
            'games_played': self.data.games_played,
            'wins': self.data.wins,
            'win_rate': self.data.wins / max(1, self.data.games_played) * 100,
            'rank_info': self.get_current_rank_info(),
        }
    
    def get_recent_games(self, count: int = 10) -> List[Dict]:
        """获取最近的游戏记录"""
        return self.data.score_history[-count:]
    
    def update_settings(self, **kwargs):
        """更新设置"""
        self.data.settings.update(kwargs)
        self.save()
    
    def get_setting(self, key: str, default=None):
        """获取设置"""
        return self.data.settings.get(key, default)
    
    def reset_all_data(self):
        """重置所有数据"""
        self.data = SaveData()
        self.save()
