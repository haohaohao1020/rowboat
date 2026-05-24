"""
中文字体管理模块
解决pygame中文显示乱码问题，自动查找并加载支持中文的系统字体
"""

import pygame
import os
import sys
from typing import Optional, Dict
from config.constants import FONTS


class FontManager:
    """中文字体管理器"""
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self.font_cache: Dict[int, pygame.font.Font] = {}
        self.chinese_font_path = self._find_chinese_font()
        self._initialized = True
    
    def _find_chinese_font(self) -> Optional[str]:
        """查找系统中的中文字体"""
        font_candidates = []
        
        if sys.platform.startswith('win'):
            font_candidates = [
                "C:\\Windows\\Fonts\\msyh.ttc",
                "C:\\Windows\\Fonts\\msyhbd.ttc",
                "C:\\Windows\\Fonts\\simhei.ttf",
                "C:\\Windows\\Fonts\\simsun.ttc",
                "C:\\Windows\\Fonts\\simkai.ttf",
                "C:\\Windows\\Fonts\\simli.ttf",
            ]
        elif sys.platform.startswith('darwin'):
            font_candidates = [
                "/System/Library/Fonts/PingFang.ttc",
                "/System/Library/Fonts/STHeiti Medium.ttc",
                "/Library/Fonts/Arial Unicode.ttf",
            ]
        else:
            font_candidates = [
                "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
                "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
            ]
        
        for font_path in font_candidates:
            if os.path.exists(font_path):
                try:
                    pygame.font.Font(font_path, 12)
                    return font_path
                except:
                    continue
        
        return None
    
    def get_font(self, size: int) -> pygame.font.Font:
        """获取指定大小的字体"""
        if size in self.font_cache:
            return self.font_cache[size]
        
        try:
            if self.chinese_font_path:
                font = pygame.font.Font(self.chinese_font_path, size)
            else:
                font = pygame.font.SysFont("microsoftyahei,simhei,arial", size)
        except:
            font = pygame.font.Font(None, size)
        
        self.font_cache[size] = font
        return font
    
    def render_text(self, text: str, size: int, color: tuple, 
                    antialias: bool = True) -> pygame.Surface:
        """渲染文本，自动处理中文"""
        font = self.get_font(size)
        return font.render(text, antialias, color)
    
    def get_small(self) -> pygame.font.Font:
        return self.get_font(FONTS['small'])
    
    def get_medium(self) -> pygame.font.Font:
        return self.get_font(FONTS['medium'])
    
    def get_large(self) -> pygame.font.Font:
        return self.get_font(FONTS['large'])
    
    def get_title(self) -> pygame.font.Font:
        return self.get_font(FONTS['title'])


_font_manager = None

def get_font_manager() -> FontManager:
    """获取字体管理器单例"""
    global _font_manager
    if _font_manager is None:
        _font_manager = FontManager()
    return _font_manager

def get_font(size: int) -> pygame.font.Font:
    """便捷函数：获取字体"""
    return get_font_manager().get_font(size)

def render_text(text: str, size: int, color: tuple, 
                antialias: bool = True) -> pygame.Surface:
    """便捷函数：渲染文本"""
    return get_font_manager().render_text(text, size, color, antialias)
