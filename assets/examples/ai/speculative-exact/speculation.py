from collections import defaultdict
from fractions import Fraction as F
from itertools import product

VOCAB = ("A", "B")


def target(prefix):
    return (F(3, 10), F(7, 10)) if not prefix or prefix[-1] == "A" else (F(3, 5), F(2, 5))


def draft(prefix):
    return (F(4, 5), F(1, 5)) if not prefix or prefix[-1] == "A" else (F(1, 10), F(9, 10))


def repaired(p, q):
    weights = tuple(max(pi - qi, F(0)) for pi, qi in zip(p, q))
    mass = sum(weights)
    if not mass:
        raise ValueError("repair is undefined when rejection probability is zero")
    return tuple(w / mass for w in weights)


def one_step(p, q):
    """Exact mass of the final token, including rejected proposals."""
    accepted = tuple(min(pi, qi) for pi, qi in zip(p, q))
    rejected = 1 - sum(accepted)
    if not rejected:
        return accepted
    repair = repaired(p, q)
    return tuple(a + rejected * r for a, r in zip(accepted, repair))


def block_distribution(prefix, width=2):
    """Enumerate every draft, acceptance, repair and bonus branch, without sampling."""
    outcomes = defaultdict(F)
    for proposals in product(VOCAB, repeat=width):
        proposal_mass = F(1)
        p_rows, q_rows = [], []
        history = prefix
        for token in proposals:
            p_rows.append(target(history))
            q_rows.append(draft(history))
            proposal_mass *= q_rows[-1][VOCAB.index(token)]
            history += (token,)
        if not proposal_mass:
            continue
        surviving = proposal_mass
        for i, token in enumerate(proposals):
            index = VOCAB.index(token)
            acceptance = min(F(1), p_rows[i][index] / q_rows[i][index])
            rejected = surviving * (1 - acceptance)
            if rejected:
                for replacement, mass in zip(VOCAB, repaired(p_rows[i], q_rows[i])):
                    outcomes[proposals[:i] + (replacement,)] += rejected * mass
            surviving *= acceptance
        for bonus, mass in zip(VOCAB, target(prefix + proposals)):
            outcomes[proposals + (bonus,)] += surviving * mass
    assert sum(outcomes.values()) == 1
    return {suffix: mass for suffix, mass in outcomes.items() if mass}


def speculative_distribution(prefix, length):
    if len(prefix) >= length:
        return {prefix[:length]: F(1)}
    result = defaultdict(F)
    for suffix, block_mass in block_distribution(prefix).items():
        for sequence, remaining_mass in speculative_distribution(prefix + suffix, length).items():
            result[sequence] += block_mass * remaining_mass
    return dict(result)


def target_probability(sequence):
    probability = F(1)
    for i, token in enumerate(sequence):
        probability *= target(sequence[:i])[VOCAB.index(token)]
    return probability


if __name__ == "__main__":
    for p, q in (
        ((F(3, 10), F(7, 10)), (F(4, 5), F(1, 5))),
        ((F(1, 2), F(1, 2)), (F(1, 2), F(1, 2))),
        ((F(0), F(1)), (F(1), F(0))),
        ((F(1, 3), F(2, 3)), (F(1), F(0))),
    ):
        assert one_step(p, q) == p
    print("one-position edge cases=4, exact equality=ok")
    blocks = block_distribution(())
    for size in (1, 2, 3):
        mass = sum(m for s, m in blocks.items() if len(s) == size)
        print(f"block emitted={size}, probability={mass}")
    distribution = speculative_distribution((), 3)
    for sequence in product(VOCAB, repeat=3):
        actual = distribution.get(sequence, F(0))
        expected = target_probability(sequence)
        assert actual == expected, (sequence, actual, expected)
        print(f"{''.join(sequence)}: speculative={actual}, target={expected}")
    assert sum(distribution.values()) == 1
    print("all 8 sequences: exact equality=ok")
