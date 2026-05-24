"""
游戏常量配置模块
包含所有游戏参数、物理常量、颜色定义等
"""

import pygame
import os

# ==================== 基础路径配置 ====================
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(BASE_DIR, 'assets')
SAVE_DIR = os.path.join(BASE_DIR, 'saves')

# 确保目录存在
os.makedirs(ASSETS_DIR, exist_ok=True)
os.makedirs(SAVE_DIR, exist_ok=True)

# ==================== 屏幕配置 ====================
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60
TITLE = "Rowboat Racing - 水上划船竞速"

# ==================== 颜色定义 ====================
COLORS = {
    'water_light': (64, 164, 223),
    'water_deep': (25, 100, 160),
    'water_shadow': (15, 70, 120),
    'water_foam': (220, 240, 255),
    'sand': (210, 180, 140),
    'rock': (100, 90, 80),
    'wood': (139, 90, 43),
    'grass': (34, 139, 34),
    'boat_player1': (255, 100, 100),
    'boat_player2': (100, 150, 255),
    'boat_ai': (255, 200, 100),
    'ui_bg': (20, 30, 50, 200),
    'ui_border': (100, 200, 255),
    'text_white': (255, 255, 255),
    'text_gold': (255, 215, 0),
    'text_green': (100, 255, 100),
    'text_red': (255, 100, 100),
    'buff_speed': (0, 255, 255),
    'buff_shield': (255, 255, 0),
    'buff_boost': (255, 100, 255),
    'buff_correct': (100, 255, 100),
}

# ==================== 物理常量 ====================
PHYSICS = {
    'gravity': 0.3,
    'water_density': 1.0,
    'air_resistance': 0.02,
    'water_resistance_base': 0.03,
    'turbulent_resistance': 0.1,
    'max_speed': 12.0,
    'acceleration_base': 0.8,
    'deceleration': 0.98,
    'rotation_speed': 2.0,
    'drift_factor': 0.3,
    'bounce_factor': 0.5,
    'auto_flow_speed': 2.0,
}

# ==================== 船体参数 ====================
BOAT = {
    'width': 85,
    'height': 28,
    'mass': 100,
    'max_health': 100,
    'health_decay_per_hit': 15,
    'paddle_length': 55,
    'paddle_width': 8,
    'paddle_cooldown': 0.35,
    'boost_cooldown': 3.0,
    'boost_duration': 1.0,
    'boost_power_multiplier': 2.5,
    'max_stamina': 100,
    'stamina_regen': 0.5,
    'stamina_per_paddle': 5,
    'stamina_per_boost': 25,
}

# ==================== 划桨机制 ====================
PADDLE = {
    'left_power': 1.8,
    'right_power': 1.8,
    'boost_power': 4.0,
    'left_turn': 0.25,
    'right_turn': -0.25,
}

# ==================== 河道配置 ====================
RIVER = {
    'min_width': 200,
    'max_width': 400,
    'segment_length': 100,
    'total_length': 10000,
    'curve_factor': 0.3,
    'obstacle_density': {
        'easy': 0.05,
        'normal': 0.1,
        'hard': 0.15,
        'hell': 0.25,
    },
    'current_strength': {
        'easy': 0.3,
        'normal': 0.6,
        'hard': 1.0,
        'hell': 1.5,
    },
}

# ==================== 地形类型 ====================
TERRAIN_TYPES = [
    'straight',
    'curve_left',
    'curve_right',
    's_curve',
    'narrow',
    'fork',
    'shoal',
    'rapid',
]

# ==================== 障碍类型 ====================
OBSTACLE_TYPES = [
    'log',
    'rock',
    'seaweed',
    'floating',
    'wave',
]

# ==================== Buff类型 ====================
BUFF_TYPES = {
    'speed_current': {'duration': 5000, 'effect': 1.5, 'color': COLORS['buff_speed']},
    'shield': {'duration': 8000, 'effect': 1.0, 'color': COLORS['buff_shield']},
    'boost': {'duration': 3000, 'effect': 2.0, 'color': COLORS['buff_boost']},
    'correct': {'duration': 6000, 'effect': 0.5, 'color': COLORS['buff_correct']},
}

# ==================== AI配置 ====================
AI = {
    'reaction_time': {
        'easy': 0.5,
        'normal': 0.3,
        'hard': 0.15,
        'hell': 0.05,
    },
    'skill_level': {
        'easy': 0.6,
        'normal': 0.8,
        'hard': 0.95,
        'hell': 1.0,
    },
    'aggression': {
        'easy': 0.3,
        'normal': 0.5,
        'hard': 0.7,
        'hell': 0.9,
    },
}

# ==================== 游戏模式 ====================
GAME_MODES = [
    'time_trial',
    'versus',
    'relay',
    'survival',
]

# ==================== 难度级别 ====================
DIFFICULTIES = ['easy', 'normal', 'hard', 'hell']
DIFFICULTY_NAMES = {
    'easy': '简易',
    'normal': '普通',
    'hard': '困难',
    'hell': '地狱',
}

# ==================== 玩家按键配置 ====================
CONTROLS = {
    'player1': {
        'left_paddle': pygame.K_a,
        'right_paddle': pygame.K_d,
        'boost': pygame.K_w,
    },
    'player2': {
        'left_paddle': pygame.K_LEFT,
        'right_paddle': pygame.K_RIGHT,
        'boost': pygame.K_UP,
    },
}

# ==================== 字体配置 ====================
FONTS = {
    'small': 20,
    'medium': 28,
    'large': 48,
    'title': 72,
}

# ==================== 特效配置 ====================
EFFECTS = {
    'ripple_max': 20,
    'ripple_speed': 2,
    'trail_length': 50,
    'particle_count': 30,
    'splash_particles': 15,
    'camera_shake_intensity': 5,
}

# ==================== 段位系统 ====================
RANKS = [
    {'name': '青铜', 'min_score': 0, 'color': (150, 100, 50)},
    {'name': '白银', 'min_score': 1000, 'color': (200, 200, 220)},
    {'name': '黄金', 'min_score': 3000, 'color': (255, 215, 0)},
    {'name': '铂金', 'min_score': 6000, 'color': (100, 200, 255)},
    {'name': '钻石', 'min_score': 10000, 'color': (180, 230, 255)},
    {'name': '大师', 'min_score': 15000, 'color': (255, 100, 255)},
    {'name': '王者', 'min_score': 25000, 'color': (255, 50, 100)},
]

# ==================== 存档文件 ====================
SAVE_FILE = os.path.join(SAVE_DIR, 'game_data.json')
