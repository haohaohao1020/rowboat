"""
Rowboat Racing - 水上划船竞速游戏
主入口文件，整合所有游戏模块

核心特性:
- 双人同屏竞技，各自独立按键组
- 划桨节奏判定系统，影响船速与姿态
- 多层流体物理效果（水流、漩涡、阻力）
- 随机生成蜿蜒河道，含多种地形和障碍物
- AI对手具备智能避障和竞速策略
- 四种赛事模式，四档难度选择
- 完整的段位积分和数据存档系统
"""

import sys
import math
import pygame
from typing import List, Tuple, Optional

from config.constants import *
from utils.helpers import lerp
from game import (
    Boat, River, FluidSystem, WaterEffectSystem,
    AIBoat, AIRaceManager, RaceManager, SaveManager
)
from ui import HUD, MainMenu, ResultsScreen


class GameState:
    """游戏状态枚举"""
    MENU = 'menu'
    COUNTDOWN = 'countdown'
    PLAYING = 'playing'
    PAUSED = 'paused'
    RESULTS = 'results'


class Camera:
    """摄像机系统"""
    
    def __init__(self):
        self.offset = [0.0, 0.0]
        self.target_offset = [0.0, 0.0]
        self.shake_intensity = 0.0
        self.shake_duration = 0.0
    
    def update(self, dt: float, target_x: float, target_y: float):
        """更新摄像机位置"""
        self.target_offset[0] = target_x - SCREEN_WIDTH // 2
        self.target_offset[1] = target_y - SCREEN_HEIGHT // 2
        
        self.offset[0] = lerp(self.offset[0], self.target_offset[0], dt * 3)
        self.offset[1] = lerp(self.offset[1], self.target_offset[1], dt * 3)
        
        if self.shake_duration > 0:
            self.shake_duration -= dt
            shake_x = (math.sin(pygame.time.get_ticks() * 0.05) * self.shake_intensity)
            shake_y = (math.cos(pygame.time.get_ticks() * 0.07) * self.shake_intensity)
            self.offset[0] += shake_x
            self.offset[1] += shake_y
    
    def shake(self, intensity: float = 5.0, duration: float = 0.3):
        """触发摄像机震动"""
        self.shake_intensity = max(self.shake_intensity, intensity)
        self.shake_duration = max(self.shake_duration, duration)


class Game:
    """游戏主类"""
    
    def __init__(self):
        try:
            pygame.init()
            pygame.display.set_caption(TITLE)
            
            self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
            self.clock = pygame.time.Clock()
            self.running = True
            
            self.state = GameState.MENU
            self.dt = 0.0
            
            self.save_manager = SaveManager()
            
            self.hud = HUD()
            self.main_menu = MainMenu(self.save_manager, self._start_game_from_menu)
            self.results_screen = ResultsScreen(self.save_manager, 
                                               self._replay_game, 
                                               self._back_to_menu)
            
            self.camera = Camera()
            
            self.river: Optional[River] = None
            self.fluid_system: Optional[FluidSystem] = None
            self.water_effects: Optional[WaterEffectSystem] = None
            self.race_manager: Optional[RaceManager] = None
            self.ai_manager: Optional[AIRaceManager] = None
            
            self.player_boats: List[Boat] = []
            self.all_boats: List[Boat] = []
            
            self.score_gained = 0
            self.current_difficulty = 'normal'
            
        except Exception as e:
            print(f"游戏初始化失败: {e}")
            self._cleanup()
            sys.exit(1)
    
    def _start_game_from_menu(self, mode: str, difficulty: str):
        """从菜单开始游戏"""
        self.current_difficulty = difficulty
        self._start_game(mode, difficulty)
    
    def _start_game(self, mode: str = None, difficulty: str = None):
        """开始新游戏"""
        try:
            if mode is None:
                mode = self.main_menu.selected_mode
            if difficulty is None:
                difficulty = self.main_menu.selected_difficulty
            
            self.current_difficulty = difficulty
            
            self.river = River(RIVER['total_length'], difficulty)
            self.fluid_system = FluidSystem(RIVER['total_length'], difficulty)
            self.water_effects = WaterEffectSystem()
            self.race_manager = RaceManager()
            
            ai_count = 3 if mode != 'versus' else 0
            self.ai_manager = AIRaceManager(self.river, ai_count, difficulty)
            
            self.player_boats = []
            self.all_boats = []
            
            start_y = SCREEN_HEIGHT // 2
            if mode == 'versus':
                boat1 = Boat(200, start_y - 40, COLORS['boat_player1'], player_id=0)
                boat2 = Boat(200, start_y + 40, COLORS['boat_player2'], player_id=1)
                self.player_boats = [boat1, boat2]
            else:
                boat1 = Boat(200, start_y, COLORS['boat_player1'], player_id=0)
                self.player_boats = [boat1]
            
            self.all_boats.extend(self.player_boats)
            
            if ai_count > 0:
                ai_boats = self.ai_manager.get_boats()
                self.all_boats.extend(ai_boats)
            
            self.race_manager.start_race(mode, difficulty)
            self.state = GameState.COUNTDOWN
            
        except Exception as e:
            print(f"开始游戏失败: {e}")
            self.state = GameState.MENU
    
    def _replay_game(self):
        """重新开始游戏"""
        self._start_game(None, self.current_difficulty)
    
    def _back_to_menu(self):
        """返回主菜单"""
        self.state = GameState.MENU
        self.results_screen.results = None
    
    def _handle_events(self):
        """处理事件"""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            
            if event.type == pygame.KEYDOWN:
                self._handle_key_down(event)
            
            if event.type == pygame.KEYUP:
                self._handle_key_up(event)
            
            if self.state == GameState.MENU:
                self.main_menu.handle_event(event)
            elif self.state == GameState.RESULTS:
                self.results_screen.handle_event(event)
    
    def _handle_key_down(self, event: pygame.event.Event):
        """处理按键按下"""
        current_time = pygame.time.get_ticks() / 1000.0
        
        if event.key == pygame.K_ESCAPE:
            if self.state == GameState.PLAYING:
                self.state = GameState.PAUSED
                if self.race_manager:
                    self.race_manager.pause_race()
            elif self.state == GameState.PAUSED:
                self.state = GameState.PLAYING
                if self.race_manager:
                    self.race_manager.resume_race()
            elif self.state == GameState.MENU:
                self.running = False
        
        if event.key == pygame.K_r and self.state in [GameState.PLAYING, GameState.PAUSED]:
            self._start_game()
            return
        
        if self.state == GameState.PLAYING:
            if len(self.player_boats) > 0:
                boat1 = self.player_boats[0]
                if event.key == CONTROLS['player1']['left_paddle']:
                    if boat1.paddle_left():
                        self._on_paddle(boat1)
                elif event.key == CONTROLS['player1']['right_paddle']:
                    if boat1.paddle_right():
                        self._on_paddle(boat1)
                elif event.key == CONTROLS['player1']['boost']:
                    if boat1.boost():
                        self._on_boost(boat1)
            
            if len(self.player_boats) > 1:
                boat2 = self.player_boats[1]
                if event.key == CONTROLS['player2']['left_paddle']:
                    if boat2.paddle_left():
                        self._on_paddle(boat2)
                elif event.key == CONTROLS['player2']['right_paddle']:
                    if boat2.paddle_right():
                        self._on_paddle(boat2)
                elif event.key == CONTROLS['player2']['boost']:
                    if boat2.boost():
                        self._on_boost(boat2)
    
    def _handle_key_up(self, event: pygame.event.Event):
        """处理按键释放"""
        pass
    
    def _on_paddle(self, boat: Boat):
        """划桨时触发特效"""
        if self.water_effects:
            self.water_effects.create_splash(
                boat.position.x,
                boat.position.y + boat.height // 2,
                count=8
            )
        
        self.camera.shake(intensity=1.5, duration=0.08)
    
    def _on_boost(self, boat: Boat):
        """冲刺时触发特效"""
        if self.water_effects:
            self.water_effects.create_splash(
                boat.position.x,
                boat.position.y,
                count=15
            )
        
        self.camera.shake(intensity=3.0, duration=0.15)
    
    def _update(self):
        """更新游戏状态"""
        self.dt = self.clock.tick(FPS) / 1000.0
        self.dt = min(self.dt, 0.05)
        
        if self.state == GameState.MENU:
            self.main_menu.update(self.dt)
        
        elif self.state == GameState.COUNTDOWN:
            if self.race_manager:
                if self.race_manager.update_countdown(self.dt):
                    self.state = GameState.PLAYING
        
        elif self.state == GameState.PLAYING:
            self._update_game()
        
        elif self.state == GameState.PAUSED:
            pass
        
        elif self.state == GameState.RESULTS:
            self.results_screen.update(self.dt)
    
    def _update_game(self):
        """更新游戏逻辑"""
        try:
            if self.ai_manager:
                player_positions = [boat.position for boat in self.player_boats]
                self.ai_manager.update(self.dt, player_positions)
            
            for boat in self.all_boats:
                if self.fluid_system:
                    water_resistance = self.fluid_system.get_water_resistance(
                        boat.position.x, boat.position.y, 
                        boat.velocity.magnitude()
                    )
                    fluid_force = self.fluid_system.get_total_force(
                        boat.position.x, boat.position.y
                    )
                else:
                    water_resistance = 1.0
                    fluid_force = None
                
                boat.update(self.dt, water_resistance, fluid_force)
                
                if self.river:
                    hit, side, push_force = self.river.check_boundary_collision(boat)
                    if hit:
                        boat.velocity.y += push_force
                        boat.velocity.x *= 0.6
                        boat.take_damage(3, cause='collision')
            
            if self.river:
                self.river.update(self.dt)
            
            if self.fluid_system:
                self.fluid_system.update(self.dt)
            
            if self.water_effects:
                self.water_effects.update(self.dt)
                for boat in self.all_boats:
                    if boat.velocity.magnitude() > 1.5:
                        self.water_effects.create_wake(
                            boat.position.x, boat.position.y, boat.angle
                        )
            
            self._check_collisions()
            self._check_buffs()
            
            leading_boat = max(self.all_boats, key=lambda b: b.position.x)
            self.camera.update(self.dt, leading_boat.position.x, leading_boat.position.y)
            
            if self.race_manager and self.river:
                race_finished = self.race_manager.update(self.all_boats, self.river.total_length)
                if race_finished:
                    self._finish_race()
        
        except Exception as e:
            print(f"游戏更新错误: {e}")
            import traceback
            traceback.print_exc()
    
    def _check_collisions(self):
        """检测碰撞"""
        if not self.river:
            return
        
        for boat in self.all_boats:
            collision = self.river.check_obstacle_collisions(boat)
            if collision:
                boat.take_damage(collision.get('damage', 10), 'collision')
                boat.velocity *= collision.get('slowdown', 0.5)
                
                if self.water_effects:
                    self.water_effects.create_splash(boat.position.x, boat.position.y, 15)
                
                self.camera.shake(intensity=8.0, duration=0.3)
    
    def _check_buffs(self):
        """检测增益拾取"""
        if not self.river:
            return
        
        for boat in self.player_boats:
            buff = self.river.check_buff_collisions(boat)
            if buff:
                boat.apply_buff(buff['type'], buff['duration'], buff['effect'])
                
                if self.water_effects:
                    self.water_effects.create_splash(boat.position.x, boat.position.y, 20)
    
    def _finish_race(self):
        """完成比赛"""
        if not self.race_manager:
            return
        
        results = self.race_manager.get_results()
        if results:
            self.score_gained = self.save_manager.record_race_result(
                results, self.race_manager.difficulty
            )
            self.results_screen.set_results(results, self.score_gained)
        
        self.state = GameState.RESULTS
    
    def _draw(self):
        """绘制游戏"""
        self.screen.fill(COLORS['water_deep'])
        
        if self.state == GameState.MENU:
            self.main_menu.draw(self.screen)
        
        elif self.state in [GameState.COUNTDOWN, GameState.PLAYING, 
                           GameState.PAUSED, GameState.RESULTS]:
            self._draw_game()
        
        pygame.display.flip()
    
    def _draw_game(self):
        """绘制游戏画面"""
        camera_offset = (int(self.camera.offset[0]), int(self.camera.offset[1]))
        view_range = (camera_offset[0] - 200, camera_offset[0] + SCREEN_WIDTH + 200)
        
        if self.river:
            self.river.draw(self.screen, camera_offset, view_range)
        
        if self.fluid_system:
            self.fluid_system.draw(self.screen, camera_offset)
        
        if self.water_effects:
            self.water_effects.draw(self.screen, camera_offset)
        
        for boat in sorted(self.all_boats, key=lambda b: b.position.y):
            boat.draw(self.screen, camera_offset)
        
        self._draw_hud()
        
        if self.state == GameState.COUNTDOWN and self.race_manager:
            self.hud.draw_countdown(self.screen, self.race_manager.countdown_timer)
        
        if self.state == GameState.PAUSED:
            self.hud.draw_pause_menu(self.screen)
        
        if self.state == GameState.RESULTS:
            self.results_screen.draw(self.screen)
    
    def _draw_hud(self):
        """绘制HUD"""
        if not self.race_manager:
            return
        
        if self.state == GameState.PLAYING or self.state == GameState.PAUSED:
            elapsed_time = self.race_manager.get_elapsed_time()
            self.hud.draw_timer(self.screen, elapsed_time)
        
        for i, boat in enumerate(self.player_boats):
            is_left = i == 0
            position = (10, 10) if is_left else (10, 10)
            self.hud.draw_player_info(self.screen, boat, position, is_left)
        
        rankings = self.race_manager.get_rankings()
        if rankings:
            self.hud.draw_rankings(self.screen, rankings)
        
        if self.state == GameState.PLAYING:
            self.hud.draw_controls_help(self.screen)
    
    def run(self):
        """运行游戏主循环"""
        try:
            while self.running:
                self._handle_events()
                self._update()
                self._draw()
        except Exception as e:
            print(f"游戏运行错误: {e}")
        finally:
            self._cleanup()
    
    def _cleanup(self):
        """清理资源"""
        try:
            pygame.quit()
        except:
            pass


def main():
    """主函数"""
    game = Game()
    game.run()


if __name__ == '__main__':
    main()
