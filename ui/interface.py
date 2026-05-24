"""
UI界面模块
实现主菜单、HUD、结算面板、设置界面等用户界面
"""

import math
import pygame
from typing import List, Dict, Tuple, Optional, Callable
from config.constants import *
from utils.helpers import format_time, format_speed, lerp
from utils.font_manager import get_font, render_text
from game.boat_physics import Boat
from game.race_rules import RaceManager
from game.data_save import SaveManager


class Button:
    """按钮类"""
    
    def __init__(self, x: float, y: float, width: float, height: float, text: str,
                 callback: Optional[Callable] = None, font_size: int = FONTS['medium'],
                 color: Tuple[int, int, int] = COLORS['ui_border']):
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.callback = callback
        self.font_size = font_size
        self.color = color
        self.hovered = False
        self.clicked = False
        self.hover_animation = 0.0
    
    def handle_event(self, event: pygame.event.Event) -> bool:
        """处理事件"""
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.hovered:
                self.clicked = True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.hovered and self.clicked:
                if self.callback:
                    try:
                        self.callback()
                    except Exception as e:
                        print(f"按钮回调错误 [{self.text}]: {e}")
            self.clicked = False
        
        return self.hovered
    
    def update(self, dt: float):
        """更新按钮状态"""
        target = 1.0 if self.hovered else 0.0
        self.hover_animation = lerp(self.hover_animation, target, dt * 8)
    
    def draw(self, surface: pygame.Surface):
        """绘制按钮"""
        scale = 1.0 + self.hover_animation * 0.05
        alpha = 180 + int(self.hover_animation * 75)
        
        draw_rect = self.rect.copy()
        draw_rect.width = int(draw_rect.width * scale)
        draw_rect.height = int(draw_rect.height * scale)
        draw_rect.center = self.rect.center
        
        bg_surface = pygame.Surface((draw_rect.width, draw_rect.height), pygame.SRCALPHA)
        bg_color = (*self.color[:3], alpha)
        pygame.draw.rect(bg_surface, bg_color, (0, 0, draw_rect.width, draw_rect.height), border_radius=10)
        pygame.draw.rect(bg_surface, self.color, (0, 0, draw_rect.width, draw_rect.height), 2, border_radius=10)
        
        surface.blit(bg_surface, draw_rect.topleft)
        
        text_color = (255, 255, 255) if not self.hovered else (255, 255, 150)
        text_surface = render_text(self.text, self.font_size, text_color)
        text_rect = text_surface.get_rect(center=draw_rect.center)
        surface.blit(text_surface, text_rect)


class HUD:
    """游戏内抬头显示"""
    
    def __init__(self):
        self.fonts = {
            'small': get_font(FONTS['small']),
            'medium': get_font(FONTS['medium']),
            'large': get_font(FONTS['large']),
            'title': get_font(FONTS['title']),
        }
    
    def draw_player_info(self, surface: pygame.Surface, boat: Boat, 
                        position: Tuple[int, int], is_left: bool = True):
        """绘制玩家信息面板"""
        panel_width = 200
        panel_height = 160
        
        if is_left:
            px, py = position
        else:
            px = SCREEN_WIDTH - panel_width - position[0]
            py = position[1]
        
        bg_surface = pygame.Surface((panel_width, panel_height), pygame.SRCALPHA)
        bg_surface.fill((*COLORS['ui_bg'][:3], 180))
        surface.blit(bg_surface, (px, py))
        
        pygame.draw.rect(surface, COLORS['ui_border'], 
                        (px, py, panel_width, panel_height), 2, border_radius=5)
        
        player_label = "玩家 1" if boat.player_id == 0 else ("玩家 2" if boat.player_id == 1 else "电脑")
        label_surface = render_text(player_label, FONTS['medium'], boat.color)
        surface.blit(label_surface, (px + 10, py + 8))
        
        speed = boat.velocity.magnitude()
        speed_text = f"速度: {format_speed(speed)}"
        speed_surface = render_text(speed_text, FONTS['small'], COLORS['text_white'])
        surface.blit(speed_surface, (px + 10, py + 38))
        
        progress = boat.position.x / RIVER['total_length'] * 100
        progress_text = f"进度: {progress:.1f}%"
        progress_surface = render_text(progress_text, FONTS['small'], COLORS['text_white'])
        surface.blit(progress_surface, (px + 10, py + 58))
        
        mistakes_text = f"失误: {boat.mistakes}"
        mistakes_color = COLORS['text_green'] if boat.mistakes == 0 else (
            COLORS['text_gold'] if boat.mistakes < 5 else COLORS['text_red']
        )
        mistakes_surface = render_text(mistakes_text, FONTS['small'], mistakes_color)
        surface.blit(mistakes_surface, (px + 10, py + 78))
        
        self._draw_health_bar(surface, boat, (px + 10, py + 98), panel_width - 20)
        
        self._draw_boost_cooldown(surface, boat, (px + 10, py + 118), panel_width - 20)
        
        self._draw_stamina_bar(surface, boat, (px + 10, py + 138), panel_width - 20)
    
    def _draw_boost_cooldown(self, surface: pygame.Surface, boat: Boat, 
                             position: Tuple[int, int], width: int):
        """绘制冲刺冷却条"""
        bar_height = 14
        cooldown_pct = boat.get_boost_cooldown_percent()
        
        bg_rect = pygame.Rect(position[0], position[1], width, bar_height)
        pygame.draw.rect(surface, (40, 40, 60), bg_rect)
        
        if cooldown_pct > 0:
            cooldown_color = (200, 150, 50)
            cooldown_rect = pygame.Rect(position[0], position[1], 
                                       int(width * (1 - cooldown_pct)), bar_height)
            pygame.draw.rect(surface, cooldown_color, cooldown_rect)
        else:
            ready_color = (255, 220, 50)
            pygame.draw.rect(surface, ready_color, bg_rect)
        
        pygame.draw.rect(surface, COLORS['ui_border'], bg_rect, 1)
        
        cooldown_seconds = boat.get_boost_cooldown_seconds()
        label = "冲刺就绪" if cooldown_seconds <= 0 else f"冲刺冷却 {cooldown_seconds:.1f}s"
        text_surface = render_text(label, int(FONTS['small']) - 4, COLORS['text_white'])
        text_rect = text_surface.get_rect(center=bg_rect.center)
        surface.blit(text_surface, text_rect)
    
    def _draw_stamina_bar(self, surface: pygame.Surface, boat: Boat, 
                         position: Tuple[int, int], width: int):
        """绘制体力条"""
        bar_height = 12
        stamina_ratio = boat.stamina / boat.max_stamina
        
        bg_rect = pygame.Rect(position[0], position[1], width, bar_height)
        pygame.draw.rect(surface, (40, 40, 60), bg_rect)
        
        stamina_color = (
            (100, 200, 100) if stamina_ratio > 0.6 else
            (200, 180, 80) if stamina_ratio > 0.3 else
            (200, 100, 100)
        )
        stamina_rect = pygame.Rect(position[0], position[1], 
                                  int(width * stamina_ratio), bar_height)
        pygame.draw.rect(surface, stamina_color, stamina_rect)
        
        pygame.draw.rect(surface, COLORS['ui_border'], bg_rect, 1)
    
    def _draw_health_bar(self, surface: pygame.Surface, boat: Boat, 
                        position: Tuple[int, int], width: int):
        """绘制耐久度条"""
        bar_height = 10
        health_ratio = boat.health / boat.max_health
        
        bg_rect = pygame.Rect(position[0], position[1], width, bar_height)
        pygame.draw.rect(surface, (50, 50, 50), bg_rect)
        
        health_color = (
            COLORS['text_green'] if health_ratio > 0.6 else
            COLORS['text_gold'] if health_ratio > 0.3 else
            COLORS['text_red']
        )
        health_rect = pygame.Rect(position[0], position[1], int(width * health_ratio), bar_height)
        pygame.draw.rect(surface, health_color, health_rect)
        
        pygame.draw.rect(surface, COLORS['ui_border'], bg_rect, 1)
        
        health_text = f"{int(boat.health)}%"
        text_surface = render_text(health_text, FONTS['small'], COLORS['text_white'])
        text_rect = text_surface.get_rect(center=bg_rect.center)
        surface.blit(text_surface, text_rect)
    
    def draw_timer(self, surface: pygame.Surface, elapsed_ms: float):
        """绘制计时器"""
        time_text = format_time(elapsed_ms)
        text_surface = render_text(time_text, FONTS['large'], COLORS['text_gold'])
        text_rect = text_surface.get_rect(center=(SCREEN_WIDTH // 2, 50))
        surface.blit(text_surface, text_rect)
    
    def draw_countdown(self, surface: pygame.Surface, countdown: float):
        """绘制倒计时"""
        number = int(math.ceil(countdown))
        
        if number > 0:
            text_surface = render_text(str(number), FONTS['title'], COLORS['text_gold'])
        else:
            text_surface = render_text("出发!", FONTS['title'], COLORS['text_green'])
        
        text_rect = text_surface.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2))
        
        scale = 1.0 + (countdown % 1) * 0.3
        scaled_surface = pygame.transform.scale(
            text_surface,
            (int(text_rect.width * scale), int(text_rect.height * scale))
        )
        scaled_rect = scaled_surface.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2))
        
        surface.blit(scaled_surface, scaled_rect)
    
    def draw_rankings(self, surface: pygame.Surface, rankings: List[Boat]):
        """绘制排名面板"""
        panel_width = 150
        panel_height = 30 + len(rankings) * 25
        px = SCREEN_WIDTH - panel_width - 20
        py = 100
        
        bg_surface = pygame.Surface((panel_width, panel_height), pygame.SRCALPHA)
        bg_surface.fill((*COLORS['ui_bg'][:3], 180))
        surface.blit(bg_surface, (px, py))
        
        pygame.draw.rect(surface, COLORS['ui_border'], 
                        (px, py, panel_width, panel_height), 2, border_radius=5)
        
        title_surface = render_text("排名", FONTS['medium'], COLORS['text_gold'])
        surface.blit(title_surface, (px + 10, py + 5))
        
        for i, boat in enumerate(rankings[:5]):
            y = py + 35 + i * 25
            player_name = f"P{boat.player_id + 1}" if not boat.is_ai else f"AI{boat.player_id - 1}"
            rank_text = f"{i + 1}. {player_name}"
            text_surface = render_text(rank_text, FONTS['small'], boat.color)
            surface.blit(text_surface, (px + 10, y))
    
    def draw_pause_menu(self, surface: pygame.Surface):
        """绘制暂停菜单"""
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        surface.blit(overlay, (0, 0))
        
        text_surface = render_text("游戏暂停", FONTS['title'], COLORS['text_white'])
        text_rect = text_surface.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 50))
        surface.blit(text_surface, text_rect)
        
        hint_surface = render_text("按 ESC 继续 | 按 R 重新开始", FONTS['medium'], COLORS['text_white'])
        hint_rect = hint_surface.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 50))
        surface.blit(hint_surface, hint_rect)
    
    def draw_controls_help(self, surface: pygame.Surface):
        """绘制控制说明"""
        help_texts = [
            "玩家1:  A=左划  D=右划  W=冲刺",
            "玩家2:  ←=左划  →=右划  ↑=冲刺",
        ]
        
        y_start = SCREEN_HEIGHT - 60
        for i, text in enumerate(help_texts):
            text_surface = render_text(text, FONTS['small'], (200, 220, 255))
            text_rect = text_surface.get_rect(center=(SCREEN_WIDTH // 2, y_start + i * 22))
            surface.blit(text_surface, text_rect)


class MainMenu:
    """主菜单"""
    
    def __init__(self, save_manager: SaveManager, start_callback: Callable = None):
        self.save_manager = save_manager
        self.start_callback = start_callback
        self.buttons: List[Button] = []
        self.selected_mode = 'time_trial'
        self.selected_difficulty = 'normal'
        self._create_buttons()
    
    def _create_buttons(self):
        """创建按钮"""
        center_x = SCREEN_WIDTH // 2
        start_y = 250
        button_width = 250
        button_height = 50
        spacing = 70
        
        self.buttons.append(Button(
            center_x - button_width // 2, start_y,
            button_width, button_height,
            "开始游戏", self._start_game, FONTS['large']
        ))
        
        self.buttons.append(Button(
            center_x - button_width // 2, start_y + spacing,
            button_width, button_height,
            "模式选择", self._cycle_mode
        ))
        
        self.buttons.append(Button(
            center_x - button_width // 2, start_y + spacing * 2,
            button_width, button_height,
            "难度选择", self._cycle_difficulty
        ))
        
        self.buttons.append(Button(
            center_x - button_width // 2, start_y + spacing * 3,
            button_width, button_height,
            "游戏统计", self._show_stats
        ))
        
        self.buttons.append(Button(
            center_x - button_width // 2, start_y + spacing * 4,
            button_width, button_height,
            "退出游戏", self._quit_game
        ))
    
    def _start_game(self):
        """开始游戏回调"""
        if self.start_callback:
            try:
                self.start_callback(self.selected_mode, self.selected_difficulty)
            except Exception as e:
                print(f"开始游戏错误: {e}")
    
    def _cycle_mode(self):
        """切换游戏模式"""
        modes = GAME_MODES
        idx = modes.index(self.selected_mode)
        self.selected_mode = modes[(idx + 1) % len(modes)]
    
    def _cycle_difficulty(self):
        """切换难度"""
        idx = DIFFICULTIES.index(self.selected_difficulty)
        self.selected_difficulty = DIFFICULTIES[(idx + 1) % len(DIFFICULTIES)]
    
    def _show_stats(self):
        """显示统计"""
        stats = self.save_manager.get_statistics()
        print(f"\n=== 游戏统计 ===")
        print(f"总积分: {stats['total_score']}")
        print(f"游戏次数: {stats['games_played']}")
        print(f"胜利次数: {stats['wins']}")
        print(f"胜率: {stats['win_rate']:.1f}%")
        print(f"段位: {stats['rank_info']['name']}")
        print(f"================")
    
    def _quit_game(self):
        """退出游戏"""
        pygame.event.post(pygame.event.Event(pygame.QUIT))
    
    def handle_event(self, event: pygame.event.Event):
        """处理事件"""
        for button in self.buttons:
            button.handle_event(event)
    
    def update(self, dt: float):
        """更新菜单"""
        for button in self.buttons:
            button.update(dt)
    
    def draw(self, surface: pygame.Surface):
        """绘制主菜单"""
        self._draw_background(surface)
        
        title_surface = render_text("ROWBOAT RACING", FONTS['title'], COLORS['text_gold'])
        title_rect = title_surface.get_rect(center=(SCREEN_WIDTH // 2, 100))
        surface.blit(title_surface, title_rect)
        
        subtitle_surface = render_text("水上划船竞速", FONTS['large'], COLORS['ui_border'])
        subtitle_rect = subtitle_surface.get_rect(center=(SCREEN_WIDTH // 2, 170))
        surface.blit(subtitle_surface, subtitle_rect)
        
        self._draw_mode_info(surface)
        self._draw_rank_info(surface)
        
        for button in self.buttons:
            button.draw(surface)
        
        self._draw_controls_help(surface)
    
    def _draw_background(self, surface: pygame.Surface):
        """绘制背景"""
        surface.fill(COLORS['water_deep'])
        
        time = pygame.time.get_ticks() / 1000
        for i in range(20):
            x = (i * 100 + time * 50) % (SCREEN_WIDTH + 100) - 50
            y = 100 + math.sin(time + i) * 50 + i * 30
            pygame.draw.circle(surface, (*COLORS['water_light'][:3], 50), 
                              (int(x), int(y)), 20 + i % 5 * 5)
    
    def _draw_mode_info(self, surface: pygame.Surface):
        """绘制模式信息"""
        mode_names = {
            'time_trial': '单人计时',
            'versus': '双人对抗',
            'relay': '接力赛程',
            'survival': '限时突围',
        }
        
        info_text = f"模式: {mode_names[self.selected_mode]} | 难度: {DIFFICULTY_NAMES[self.selected_difficulty]}"
        text_surface = render_text(info_text, FONTS['medium'], COLORS['text_white'])
        text_rect = text_surface.get_rect(center=(SCREEN_WIDTH // 2, 650))
        surface.blit(text_surface, text_rect)
    
    def _draw_rank_info(self, surface: pygame.Surface):
        """绘制段位信息"""
        rank_info = self.save_manager.get_current_rank_info()
        
        info_text = f"段位: {rank_info['name']} | 积分: {rank_info['score']}"
        text_surface = render_text(info_text, FONTS['small'], rank_info['color'])
        text_rect = text_surface.get_rect(center=(SCREEN_WIDTH // 2, 680))
        surface.blit(text_surface, text_rect)
        
        if rank_info['next_rank']:
            bar_width = 200
            bar_height = 8
            bar_x = SCREEN_WIDTH // 2 - bar_width // 2
            bar_y = 700
            
            pygame.draw.rect(surface, (50, 50, 50), (bar_x, bar_y, bar_width, bar_height))
            pygame.draw.rect(surface, rank_info['color'], 
                            (bar_x, bar_y, int(bar_width * rank_info['progress']), bar_height))
    
    def _draw_controls_help(self, surface: pygame.Surface):
        """绘制操作说明"""
        help_text = [
            "玩家1: Q/E 左右划桨 | A/D 调整方向",
            "玩家2: J/L 左右划桨 | ←/→ 调整方向",
            "ESC: 暂停 | R: 重开",
        ]
        
        y = SCREEN_HEIGHT - 80
        
        for text in help_text:
            text_surface = render_text(text, FONTS['small'], (150, 200, 255))
            text_rect = text_surface.get_rect(center=(SCREEN_WIDTH // 2, y))
            surface.blit(text_surface, text_rect)
            y += 20


class ResultsScreen:
    """结算界面"""
    
    def __init__(self, save_manager: SaveManager, 
                 replay_callback: Callable = None, 
                 menu_callback: Callable = None):
        self.save_manager = save_manager
        self.replay_callback = replay_callback
        self.menu_callback = menu_callback
        self.buttons: List[Button] = []
        self.results: Optional[Dict] = None
        self.score_gained = 0
        self._create_buttons()
    
    def _create_buttons(self):
        """创建按钮"""
        center_x = SCREEN_WIDTH // 2
        button_width = 200
        button_height = 50
        
        self.buttons.append(Button(
            center_x - button_width - 20, SCREEN_HEIGHT - 100,
            button_width, button_height,
            "再来一局", self._replay
        ))
        
        self.buttons.append(Button(
            center_x + 20, SCREEN_HEIGHT - 100,
            button_width, button_height,
            "返回菜单", self._back_to_menu
        ))
    
    def _replay(self):
        """再来一局"""
        if self.replay_callback:
            try:
                self.replay_callback()
            except Exception as e:
                print(f"重新开始错误: {e}")
    
    def _back_to_menu(self):
        """返回菜单"""
        if self.menu_callback:
            try:
                self.menu_callback()
            except Exception as e:
                print(f"返回菜单错误: {e}")
    
    def set_results(self, results: Dict, score_gained: int):
        """设置比赛结果"""
        self.results = results
        self.score_gained = score_gained
    
    def handle_event(self, event: pygame.event.Event):
        """处理事件"""
        for button in self.buttons:
            button.handle_event(event)
    
    def update(self, dt: float):
        """更新"""
        for button in self.buttons:
            button.update(dt)
    
    def draw(self, surface: pygame.Surface):
        """绘制结算界面"""
        if not self.results:
            return
        
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))
        surface.blit(overlay, (0, 0))
        
        winner_id = self.results.get('winner')
        winner_text = "玩家胜利!" if winner_id in [0, 1] else "电脑获胜!"
        winner_color = COLORS['text_gold'] if winner_id in [0, 1] else COLORS['text_red']
        title_surface = render_text(winner_text, FONTS['title'], winner_color)
        title_rect = title_surface.get_rect(center=(SCREEN_WIDTH // 2, 100))
        surface.blit(title_surface, title_rect)
        
        time_text = f"总用时: {format_time(self.results.get('total_time', 0))}"
        time_surface = render_text(time_text, FONTS['large'], COLORS['text_white'])
        time_rect = time_surface.get_rect(center=(SCREEN_WIDTH // 2, 180))
        surface.blit(time_surface, time_rect)
        
        score_text = f"获得积分: +{self.score_gained}"
        score_surface = render_text(score_text, FONTS['large'], COLORS['text_green'])
        score_rect = score_surface.get_rect(center=(SCREEN_WIDTH // 2, 240))
        surface.blit(score_surface, score_rect)
        
        self._draw_rankings(surface)
        
        for button in self.buttons:
            button.draw(surface)
    
    def _draw_rankings(self, surface: pygame.Surface):
        """绘制排名列表"""
        rankings = self.results.get('rankings', [])
        
        panel_width = 500
        panel_height = 50 + len(rankings) * 40
        px = SCREEN_WIDTH // 2 - panel_width // 2
        py = 300
        
        bg_surface = pygame.Surface((panel_width, panel_height), pygame.SRCALPHA)
        bg_surface.fill((*COLORS['ui_bg'][:3], 200))
        surface.blit(bg_surface, (px, py))
        
        pygame.draw.rect(surface, COLORS['ui_border'], 
                        (px, py, panel_width, panel_height), 2, border_radius=10)
        
        headers = ["排名", "选手", "用时", "失误", "最高速度"]
        header_x = [px + 30, px + 120, px + 220, px + 340, px + 400]
        
        for i, header in enumerate(headers):
            text_surface = render_text(header, FONTS['medium'], COLORS['text_gold'])
            surface.blit(text_surface, (header_x[i], py + 15))
        
        for i, rank_data in enumerate(rankings):
            y = py + 55 + i * 40
            data = rank_data.get('data', {})
            
            player_name = f"P{data.get('player_id', 0) + 1}" if not data.get('is_ai') else f"AI{data.get('player_id', 2) - 1}"
            
            values = [
                f"{rank_data.get('rank', i + 1)}",
                player_name,
                format_time(data.get('time', 0)),
                str(data.get('mistakes', 0)),
                format_speed(data.get('top_speed', 0)),
            ]
            
            row_color = COLORS['text_gold'] if rank_data.get('rank') == 1 else COLORS['text_white']
            
            for j, value in enumerate(values):
                text_surface = render_text(value, FONTS['small'], row_color)
                surface.blit(text_surface, (header_x[j], y))
