"""ai/using-ai/20-speculative-decoding 글의 첫 표(p=3/10·7/10, q=4/5·1/5)를 움직인다.

승인된 질량 min(p,q)와 거절된 질량이 보정 분포 r=max(p-q,0)/Z로 옮겨 가 p가 되는 과정,
그리고 거절 뒤 p에서 다시 뽑으면 p가 되지 않는 경우를 Fraction으로 계산해 보여 준다.
"""
from fractions import Fraction as F

from manim import (DOWN, LEFT, RIGHT, UP, DashedVMobject, FadeIn, FadeOut, Rectangle, Scene, Text,
                   Transform, VGroup)

from common import ACCENT, BLUE, FG, FONT, GREEN, MUTED, RED

P = {"A": F(3, 10), "B": F(7, 10)}
Q = {"A": F(4, 5), "B": F(1, 5)}
ACC = {k: min(P[k], Q[k]) for k in P}
ALPHA = sum(ACC.values())
RES = {k: max(P[k] - Q[k], 0) for k in P}
WRONG = {k: ACC[k] + (1 - ALPHA) * P[k] for k in P}

H = 4.2
BASE = -2.0
X = {"A": -4.8, "B": -2.6}
W = 1.5


def t(s, size=26, color=FG):
    return Text(s, font=FONT, font_size=size, color=color)


def bar(x, y0, h, color, opacity=0.9):
    r = Rectangle(width=W, height=max(float(h) * H, 0.001), stroke_width=0, fill_color=color, fill_opacity=opacity)
    r.move_to([x, BASE + float(y0) * H + float(h) * H / 2, 0])
    return r


def outline(x, h):
    r = Rectangle(width=W + 0.1, height=float(h) * H, stroke_color=FG, stroke_width=3, fill_opacity=0)
    r.move_to([x, BASE + float(h) * H / 2, 0])
    return DashedVMobject(r, num_dashes=40)


def frac(v):
    return f"{v.numerator}/{v.denominator}" if v.denominator != 1 else str(v.numerator)


class SpeculativeResidual(Scene):
    def construct(self):
        title = t("거절된 질량은 모자란 곳으로만 간다", 34).to_edge(UP, buff=0.3)
        self.play(FadeIn(title))
        names = VGroup(*[t(k, 30).move_to([X[k], BASE - 0.35, 0]) for k in X])
        p_out = VGroup(*[outline(X[k], P[k]) for k in X])
        p_lbl = VGroup(*[t(f"p {frac(P[k])}", 22, FG).next_to(p_out[i], UP, buff=0.08)
                         for i, k in enumerate(X)])
        q_bars = VGroup(*[bar(X[k], 0, Q[k], BLUE, 0.55) for k in X])
        q_lbl = t("파랑: 초안 q가 제안하는 확률   점선: 목표 p", 22, MUTED).to_edge(DOWN, buff=0.25)
        self.play(FadeIn(names), FadeIn(q_bars), FadeIn(q_lbl), run_time=1)
        self.play(FadeIn(p_out), FadeIn(p_lbl), run_time=1)
        self.wait(1)

        acc = VGroup(*[bar(X[k], 0, ACC[k], GREEN) for k in X])
        rej = bar(X["A"], ACC["A"], Q["A"] - ACC["A"], RED, 0.8)
        side = VGroup(t("승인 질량 min(p, q)", 24, GREEN),
                      t(f"α = {frac(ACC['A'])} + {frac(ACC['B'])} = {frac(ALPHA)}", 24, GREEN),
                      t(f"거절 질량 1-α = {frac(1 - ALPHA)}", 24, RED)).arrange(DOWN, aligned_edge=LEFT, buff=0.25)
        side.move_to([2.6, 0.9, 0])
        self.play(FadeOut(q_bars), FadeIn(acc), FadeIn(rej), FadeIn(side[0]), FadeIn(side[1]), run_time=1.2)
        self.play(FadeIn(side[2]))
        self.wait(1)

        fill = bar(X["B"], ACC["B"], RES["B"], RED, 0.8)
        note = t(f"r = max(p-q, 0)/Z: B에만 {frac(RES['B'])}", 24, ACCENT).next_to(side, DOWN, buff=0.4, aligned_edge=LEFT)
        self.play(FadeIn(note))
        self.play(Transform(rej, fill), run_time=1.8)
        done = t(f"결과 A {frac(ACC['A'])}, B {frac(ACC['B'] + RES['B'])} = p", 26, FG).to_edge(DOWN, buff=0.25)
        self.play(FadeOut(q_lbl), FadeIn(done))
        self.wait(2)

        self.play(FadeOut(rej), FadeOut(note), FadeOut(done))
        wrong = VGroup(*[bar(X[k], ACC[k], (1 - ALPHA) * P[k], ACCENT, 0.8) for k in X])
        wl = t(f"거절 뒤 p에서 다시 뽑으면 A {frac(WRONG['A'])}, B {frac(WRONG['B'])}: p와 다르다", 24, ACCENT)
        wl.to_edge(DOWN, buff=0.25)
        self.play(FadeIn(wrong), FadeIn(wl), run_time=1.5)
        self.wait(2.5)
