"""python3 -m unittest -v"""
import math
import random
import unittest

from sampling import (NEG_INF, frequency_presence_penalty, greedy, min_p, process, repetition_penalty,
                      sample, softmax, temperature, top_k, top_p)

LOGITS = {"a": 3.0, "b": 2.0, "c": 1.0, "d": -1.0}


def kept(logits):
    return {t for t, v in logits.items() if v != NEG_INF}


class SamplingTest(unittest.TestCase):
    def test_softmax_sums_to_one(self):
        self.assertAlmostEqual(sum(softmax(LOGITS).values()), 1.0)

    def test_temperature_keeps_order_and_changes_sharpness(self):
        cold, hot = softmax(temperature(LOGITS, 0.5)), softmax(temperature(LOGITS, 2.0))
        self.assertGreater(cold["a"], softmax(LOGITS)["a"])
        self.assertLess(hot["a"], softmax(LOGITS)["a"])
        self.assertEqual(sorted(cold, key=cold.get), sorted(hot, key=hot.get))

    def test_top_k(self):
        self.assertEqual(kept(top_k(LOGITS, 2)), {"a", "b"})

    def test_top_p_includes_token_that_crosses_p(self):
        probs = softmax(LOGITS)
        # a 하나로는 p=0.7을 못 넘으므로 b까지 남는다
        self.assertLess(probs["a"], 0.7)
        self.assertEqual(kept(top_p(LOGITS, 0.7)), {"a", "b"})

    def test_top_p_keeps_at_least_one(self):
        self.assertEqual(kept(top_p(LOGITS, 0.0001)), {"a"})

    def test_min_p_threshold_scales_with_top_probability(self):
        probs = softmax(LOGITS)
        threshold = 0.2 * probs["a"]
        expected = {t for t, pr in probs.items() if pr >= threshold}
        self.assertEqual(kept(min_p(LOGITS, 0.2)), expected)

    def test_repetition_penalty_divides_positive_and_multiplies_negative(self):
        out = repetition_penalty(LOGITS, ["a", "a", "d"], 2.0)
        self.assertEqual(out["a"], 1.5)   # 3.0 / 2, 두 번 나와도 한 번만
        self.assertEqual(out["d"], -2.0)  # -1.0 * 2
        self.assertEqual(out["b"], 2.0)

    def test_frequency_and_presence(self):
        out = frequency_presence_penalty(LOGITS, ["a", "a", "b"], frequency=0.5, presence=1.0)
        self.assertEqual(out["a"], 3.0 - 2 * 0.5 - 1.0)
        self.assertEqual(out["b"], 2.0 - 1 * 0.5 - 1.0)
        self.assertEqual(out["c"], 1.0)

    def test_order_temperature_before_min_p(self):
        # 온도를 먼저 적용한 분포로 min-p 문턱을 잡는다
        manual = min_p(temperature(LOGITS, 3.0), 0.3)
        self.assertEqual(process(LOGITS, [], temp=3.0, mp=0.3), manual)

    def test_sample_only_returns_kept_tokens(self):
        rng = random.Random(0)
        filtered = top_k(LOGITS, 2)
        self.assertTrue(all(sample(filtered, rng) in {"a", "b"} for _ in range(200)))

    def test_greedy_ignores_temperature(self):
        self.assertEqual(greedy(temperature(LOGITS, 5.0)), greedy(LOGITS))


if __name__ == "__main__":
    unittest.main()
