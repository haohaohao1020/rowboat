"""
工具函数模块
包含通用的数学计算、碰撞检测、插值等辅助函数
"""

import math
import random
from typing import Tuple, List, Optional

def clamp(value: float, min_val: float, max_val: float) -> float:
    """将值限制在指定范围内"""
    return max(min_val, min(max_val, value))

def lerp(a: float, b: float, t: float) -> float:
    """线性插值"""
    return a + (b - a) * t

def smooth_step(a: float, b: float, t: float) -> float:
    """平滑插值"""
    t = clamp(t, 0.0, 1.0)
    t = t * t * (3 - 2 * t)
    return lerp(a, b, t)

def distance(x1: float, y1: float, x2: float, y2: float) -> float:
    """计算两点间距离"""
    return math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)

def angle_between(x1: float, y1: float, x2: float, y2: float) -> float:
    """计算两点间的角度（弧度）"""
    return math.atan2(y2 - y1, x2 - x1)

def normalize_angle(angle: float) -> float:
    """将角度标准化到 [-pi, pi] 范围"""
    while angle > math.pi:
        angle -= 2 * math.pi
    while angle < -math.pi:
        angle += 2 * math.pi
    return angle

def angle_difference(angle1: float, angle2: float) -> float:
    """计算两个角度的差值（标准化）"""
    return normalize_angle(angle1 - angle2)

def rotate_point(x: float, y: float, cx: float, cy: float, angle: float) -> Tuple[float, float]:
    """绕中心点旋转点"""
    cos_ang = math.cos(angle)
    sin_ang = math.sin(angle)
    dx = x - cx
    dy = y - cy
    rx = dx * cos_ang - dy * sin_ang + cx
    ry = dx * sin_ang + dy * cos_ang + cy
    return (rx, ry)

def rect_contains(rect_x: float, rect_y: float, rect_w: float, rect_h: float,
                  x: float, y: float) -> bool:
    """检测点是否在矩形内"""
    return (rect_x <= x <= rect_x + rect_w and
            rect_y <= y <= rect_y + rect_h)

def circle_contains(cx: float, cy: float, radius: float, x: float, y: float) -> bool:
    """检测点是否在圆内"""
    return distance(cx, cy, x, y) <= radius

def rect_collision(r1x: float, r1y: float, r1w: float, r1h: float,
                   r2x: float, r2y: float, r2w: float, r2h: float) -> bool:
    """矩形碰撞检测"""
    return (r1x < r2x + r2w and
            r1x + r1w > r2x and
            r1y < r2y + r2h and
            r1y + r1h > r2y)

def circle_collision(c1x: float, c1y: float, r1: float,
                     c2x: float, c2y: float, r2: float) -> bool:
    """圆形碰撞检测"""
    return distance(c1x, c1y, c2x, c2y) <= r1 + r2

def point_in_polygon(point: Tuple[float, float], polygon: List[Tuple[float, float]]) -> bool:
    """检测点是否在多边形内（射线法）"""
    x, y = point
    inside = False
    n = len(polygon)
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside

def perlin_noise(x: float, y: float, seed: int = 0) -> float:
    """简单的2D柏林噪声实现"""
    random.seed(int(x * 1000 + y * 1000 + seed))
    return random.uniform(-1, 1)

def smooth_noise(x: float, y: float, scale: float = 10.0, seed: int = 0) -> float:
    """平滑噪声"""
    x_scaled = x / scale
    y_scaled = y / scale
    
    x0 = math.floor(x_scaled)
    y0 = math.floor(y_scaled)
    x1 = x0 + 1
    y1 = y0 + 1
    
    sx = x_scaled - x0
    sy = y_scaled - y0
    
    n00 = perlin_noise(x0, y0, seed)
    n10 = perlin_noise(x1, y0, seed)
    n01 = perlin_noise(x0, y1, seed)
    n11 = perlin_noise(x1, y1, seed)
    
    nx0 = lerp(n00, n10, sx)
    nx1 = lerp(n01, n11, sx)
    
    return lerp(nx0, nx1, sy)

def random_range(min_val: float, max_val: float) -> float:
    """随机范围值"""
    return random.uniform(min_val, max_val)

def random_int(min_val: int, max_val: int) -> int:
    """随机整数"""
    return random.randint(min_val, max_val)

def random_choice(choices: List) -> any:
    """随机选择"""
    return random.choice(choices)

def weighted_choice(choices: List[Tuple[any, float]]) -> any:
    """带权重的随机选择"""
    total = sum(weight for item, weight in choices)
    r = random.uniform(0, total)
    current = 0
    for item, weight in choices:
        if current + weight >= r:
            return item
        current += weight
    return choices[0][0]

def format_time(ms: float) -> str:
    """格式化时间显示（毫秒 -> 分:秒.毫秒）"""
    seconds = ms / 1000
    minutes = int(seconds // 60)
    seconds = seconds % 60
    return f"{minutes:02d}:{seconds:06.3f}"

def format_speed(speed: float) -> str:
    """格式化速度显示"""
    return f"{speed * 10:.1f} km/h"

def ease_in_out(t: float) -> float:
    """缓入缓出函数"""
    if t < 0.5:
        return 2 * t * t
    return -1 + (4 - 2 * t) * t

def ease_in(t: float) -> float:
    """缓入函数"""
    return t * t

def ease_out(t: float) -> float:
    """缓出函数"""
    return t * (2 - t)

def bounce_ease(t: float) -> float:
    """弹跳缓动函数"""
    if t < 1 / 2.75:
        return 7.5625 * t * t
    elif t < 2 / 2.75:
        t -= 1.5 / 2.75
        return 7.5625 * t * t + 0.75
    elif t < 2.5 / 2.75:
        t -= 2.25 / 2.75
        return 7.5625 * t * t + 0.9375
    else:
        t -= 2.625 / 2.75
        return 7.5625 * t * t + 0.984375

def elastic_ease(t: float) -> float:
    """弹性缓动函数"""
    if t == 0 or t == 1:
        return t
    p = 0.3
    s = p / 4
    t -= 1
    return -(2 ** (10 * t)) * math.sin((t - s) * (2 * math.pi) / p)

class Vector2:
    """2D向量类"""
    
    def __init__(self, x: float = 0, y: float = 0):
        self.x = x
        self.y = y
    
    def __add__(self, other: 'Vector2') -> 'Vector2':
        return Vector2(self.x + other.x, self.y + other.y)
    
    def __sub__(self, other: 'Vector2') -> 'Vector2':
        return Vector2(self.x - other.x, self.y - other.y)
    
    def __mul__(self, scalar: float) -> 'Vector2':
        return Vector2(self.x * scalar, self.y * scalar)
    
    def __truediv__(self, scalar: float) -> 'Vector2':
        if scalar == 0:
            return Vector2(0, 0)
        return Vector2(self.x / scalar, self.y / scalar)
    
    def magnitude(self) -> float:
        """向量长度"""
        return math.sqrt(self.x ** 2 + self.y ** 2)
    
    def normalized(self) -> 'Vector2':
        """单位向量"""
        mag = self.magnitude()
        if mag == 0:
            return Vector2(0, 0)
        return self / mag
    
    def dot(self, other: 'Vector2') -> float:
        """点积"""
        return self.x * other.x + self.y * other.y
    
    def angle(self) -> float:
        """向量角度（弧度）"""
        return math.atan2(self.y, self.x)
    
    def rotate(self, angle: float) -> 'Vector2':
        """旋转向量"""
        cos_ang = math.cos(angle)
        sin_ang = math.sin(angle)
        return Vector2(
            self.x * cos_ang - self.y * sin_ang,
            self.x * sin_ang + self.y * cos_ang
        )
    
    def to_tuple(self) -> Tuple[float, float]:
        """转为元组"""
        return (self.x, self.y)
    
    def __repr__(self) -> str:
        return f"Vector2({self.x:.2f}, {self.y:.2f})"
