"""
游戏核心模块包
包含船体物理、河道地形、流体力学、AI对手、赛事规则、特效动画、数据存档等子模块
"""
from .boat_physics import Boat, Paddle
from .river_terrain import River, RiverSegment, Obstacle, MovingObstacle, BuffZone
from .fluid_dynamics import FluidSystem, Vortex, CurrentZone, WaterEffectSystem, WaterParticle
from .ai_opponent import AIBoat, AIRaceManager
from .race_rules import RaceManager, RaceTimer, RaceMode, TimeTrialMode, VersusMode, RelayMode, SurvivalMode
from .data_save import SaveManager, SaveData
