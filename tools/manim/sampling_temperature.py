"""ai/using-ai/22-sampling-parameters 글의 '대한민국의 수도는' 분포에 온도를 바꿔 가며
top-p=0.9와 min-p=0.1이 남기는 후보 수를 보여 준다.

확률은 글의 예제 assets/examples/ai/sampling/sampling.py 함수로 계산한다.
"""
import os
import sys

from manim import (DOWN, LEFT, RIGHT, UP, DashedLine, FadeIn, FadeOut, Rectangle,
                   Scene, Text, ValueTracker, VGroup, always_redraw)

from common import ACCENT, BLUE, FG, FONT, GREEN, MUTED

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "assets", "examples", "ai", "sampling"))
from sampling import NEG_INF, min_p, softmax, temperature, top_p  # noqa: E402

CAPITAL = {"서울": 6.0, "세종": 2.5, "부산": 1.0, "평양": 0.5, "도쿄": 0.2, "인천": 0.1}
TOKENS = list(CAPITAL)


def probs(t):
    return softmax(temperature(CAPITAL, t))


def kept(fn, t, x):
    out = fn(temperature(CAPITAL, t), x)
    return [k for k in TOKENS if out[k] != NEG_INF]


def txt(s, size=24, color=FG):
    return Text(s, font=FONT, font_size=size, color=color)


class TemperatureTopPMinP(Scene):
    def construct(self):
        title = txt("온도를 올리면 top-p와 min-p가 남기는 후보 수가 갈린다", 32).to_edge(UP, buff=0.3)
        sub = txt("'대한민국의 수도는' 다음 토큰, 글의 예제와 같은 점수", 22, MUTED).next_to(title, DOWN, buff=0.12)
        self.play(FadeIn(title), FadeIn(sub))

        T = ValueTracker(1.0)
        base_y = -1.9
        height = 4.2
        xs = [-5.6 + i * 1.35 for i in range(len(TOKENS))]

        def bars():
            t = T.get_value()
            p = probs(t)
            kp = set(kept(top_p, t, 0.9))
            km = set(kept(min_p, t, 0.1))
            g = VGroup()
            for x, k in zip(xs, TOKENS):
                h = max(p[k] * height, 0.02)
                col = GREEN if k in km else (BLUE if k in kp else MUTED)
                r = Rectangle(width=0.9, height=h, stroke_width=0, fill_color=col, fill_opacity=0.9)
                r.move_to([x, base_y + h / 2, 0])
                v = txt(f"{p[k]:.2f}", 22, FG).next_to(r, UP, buff=0.06)
                name = txt(k, 24, FG).move_to([x, base_y - 0.35, 0])
                g.add(r, v, name)
            return g

        def threshold():
            t = T.get_value()
            th = 0.1 * max(probs(t).values())
            y = base_y + th * height
            line = DashedLine([xs[0] - 0.6, y, 0], [xs[-1] + 0.6, y, 0], color=ACCENT, dash_length=0.12)
            lbl = txt(f"min-p 문턱 {th:.3f}", 20, ACCENT).next_to(line, RIGHT, buff=0.1).shift(UP * 0.12)
            return VGroup(line, lbl)

        def counts():
            t = T.get_value()
            a = txt(f"top-p 0.9: {len(kept(top_p, t, 0.9))}개", 30, BLUE)
            b = txt(f"min-p 0.1: {len(kept(min_p, t, 0.1))}개", 30, GREEN)
            return VGroup(a, b).arrange(DOWN, aligned_edge=LEFT, buff=0.2).to_edge(RIGHT, buff=0.5).shift(UP * 1.0)

        temp = always_redraw(lambda: txt(f"온도 {T.get_value():.2f}", 40, ACCENT)
                             .to_edge(RIGHT, buff=0.9).shift(DOWN * 0.3))
        legend = txt("초록: 둘 다 남김   파랑: top-p만 남김   회색: 둘 다 버림", 20, MUTED).to_edge(DOWN, buff=0.2)

        b = always_redraw(bars)
        th = always_redraw(threshold)
        c = always_redraw(counts)
        self.play(FadeIn(b), FadeIn(th), FadeIn(c), FadeIn(temp), FadeIn(legend), run_time=1)
        self.wait(1.5)
        self.play(T.animate.set_value(1.5), run_time=2.5)
        cap = txt("온도 1.5: 세종 0.08이 문턱 0.083 아래라 min-p만 버린다", 24, FG)
        cap.next_to(legend, UP, buff=0.12)
        self.play(FadeIn(cap))
        self.wait(2.5)
        self.play(FadeOut(cap), run_time=0.5)
        self.play(T.animate.set_value(2.5), run_time=2.5)
        self.wait(1.5)
        self.play(T.animate.set_value(1.0), run_time=1.5)
        self.wait(0.5)
