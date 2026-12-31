"""ai/using-ai/10-embedding 글의 2차원 예시(사과, 배, 자동차)를 그대로 움직인다.

본문 코드와 같은 벡터를 쓰고, 화면의 숫자는 numpy로 그 자리에서 계산한다.
"""
import numpy as np
from manim import (DOWN, LEFT, RIGHT, UP, UR, Angle, Arrow, Create, FadeIn,
                   FadeOut, NumberPlane, Scene, Text, ValueTracker, VGroup, Write, always_redraw)

from common import ACCENT, BLUE, FG, FONT, GREEN, MUTED, RED

APPLE = np.array([0.9, 0.1])
PEAR = np.array([0.8, 0.2])
CAR = np.array([-0.3, 0.9])


def cos(a, b):
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))


def deg(a, b):
    return float(np.degrees(np.arccos(np.clip(cos(a, b), -1, 1))))


def t(s, size=26, color=FG):
    return Text(s, font=FONT, font_size=size, color=color)


class CosineVsLength(Scene):
    def construct(self):
        title = t("코사인 유사도는 방향만 본다", 38).to_edge(UP, buff=0.3)
        plane = NumberPlane(x_range=[-1, 2, 0.5], y_range=[-0.25, 1.25, 0.5],
                            x_length=7.2, y_length=3.6,
                            background_line_style={"stroke_color": MUTED, "stroke_opacity": 0.25}
                            ).to_edge(LEFT, buff=0.9).shift(DOWN * 0.35)
        o = plane.c2p(0, 0)
        self.play(FadeIn(title), Create(plane), run_time=1)

        other = ValueTracker(0)  # 0: 배, 1: 자동차
        scale = ValueTracker(1.0)

        def target():
            v = PEAR if other.get_value() < 0.5 else CAR
            return v * scale.get_value()

        apple = Arrow(o, plane.c2p(*APPLE), buff=0, color=RED, stroke_width=5)
        apple_lbl = t("사과 [0.9, 0.1]", 24, RED).next_to(plane.c2p(*APPLE), DOWN, buff=0.25).shift(RIGHT * 0.3)
        moving = always_redraw(lambda: Arrow(o, plane.c2p(*target()), buff=0,
                                             color=GREEN if other.get_value() < 0.5 else BLUE,
                                             stroke_width=5))

        def arc():
            v = target()
            a1 = np.arctan2(APPLE[1], APPLE[0])
            a2 = np.arctan2(v[1], v[0])
            from manim import Arc
            return Arc(radius=0.75, start_angle=a1, angle=a2 - a1, arc_center=o, color=ACCENT,
                       stroke_width=4)
        angle_arc = always_redraw(arc)

        def mlabel():
            v = target()
            name = "배" if other.get_value() < 0.5 else "자동차"
            col = GREEN if other.get_value() < 0.5 else BLUE
            return t(f"{name} [{v[0]:.1f}, {v[1]:.1f}]", 24, col).next_to(plane.c2p(*v), UR, buff=0.12)
        moving_lbl = always_redraw(mlabel)

        rows = VGroup(*[t(s, 28, MUTED) for s in ("각도", "코사인", "내적", "길이")]).arrange(
            DOWN, aligned_edge=LEFT, buff=0.38)
        fmt = (lambda: f"{deg(APPLE, target()):.1f}°",
               lambda: f"{cos(APPLE, target()):.2f}",
               lambda: f"{float(APPLE @ target()):.2f}",
               lambda: f"{float(np.linalg.norm(target())):.2f}")
        cols = (ACCENT, ACCENT, FG, FG)
        rows.to_edge(RIGHT, buff=2.4).shift(DOWN * 0.3)
        vals = VGroup(*[always_redraw(lambda f=f, r=r, c=c: t(f(), 34, c).next_to(r, RIGHT, buff=0.5))
                        for f, r, c in zip(fmt, rows, cols)])
        panel = VGroup(rows, vals)

        self.play(Create(apple), FadeIn(apple_lbl), run_time=0.8)
        self.play(Create(moving), FadeIn(moving_lbl), Create(angle_arc), FadeIn(panel),
                  run_time=1)
        self.wait(1.2)

        cap = t("배를 두 배로 늘려도 코사인은 0.99, 내적만 커진다", 28, FG).to_edge(DOWN, buff=0.25)
        self.play(FadeIn(cap))
        self.play(scale.animate.set_value(2.0), run_time=2)
        self.wait(1.2)
        self.play(scale.animate.set_value(1.0), FadeOut(cap), run_time=1)

        cap2 = t("방향이 다른 자동차: 코사인 -0.21", 28, FG).to_edge(DOWN, buff=0.25)
        self.play(other.animate.set_value(1), FadeIn(cap2), run_time=1.2)
        self.wait(1.5)
        cap3 = t("음수는 방향이 반대라는 뜻이지, 말뜻이 반대라는 뜻은 아니다", 26, FG).to_edge(DOWN, buff=0.25)
        self.play(FadeOut(cap2), FadeIn(cap3))
        self.wait(2)
