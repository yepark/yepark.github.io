"""블로그 Manim 장면이 같이 쓰는 설정. LaTeX 없이 Pango Text만 쓴다."""
from manim import config

FONT = "Noto Sans CJK KR"
BG = "#1f2430"
FG = "#e6e6e6"
MUTED = "#9aa3b2"
ACCENT = "#ffb454"
BLUE = "#5ccfe6"
GREEN = "#95e6cb"
RED = "#f28779"

config.pixel_width = 960
config.pixel_height = 540
config.frame_rate = 30
config.background_color = BG
