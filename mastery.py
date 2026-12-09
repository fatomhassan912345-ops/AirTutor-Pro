"""Bayesian Knowledge Tracing (BKT): how well does the student know each skill?

We cannot see what a student knows, we only see right and wrong answers.
For every operation we keep one probability: "the student knows this skill".
After every question we update it in two steps:
  1. Bayes rule: how likely is it that he knows it, after this answer?
  2. Learning: maybe he learned it from this question.

The four numbers below are chosen by hand (we have no big dataset to learn them).
"""

START = 0.30   # knows the skill before the first question
LEARN = 0.15   # chance to learn it from one question
SLIP = 0.10    # knows it, but answers wrong
GUESS = 0.15   # does not know it, but answers right
MASTERED = 0.95  # from this value we say: mastered


def update(known, correct):
    """The new probability, after one answer (first try only)."""
    if correct:
        yes, no = known * (1 - SLIP), (1 - known) * GUESS
    else:
        yes, no = known * SLIP, (1 - known) * (1 - GUESS)
    after = yes / (yes + no)               # step 1: Bayes rule
    return after + (1 - after) * LEARN     # step 2: learning


def chance_correct(known):
    """The expected chance that the next answer is right."""
    return known * (1 - SLIP) + (1 - known) * GUESS


def question_weights(operations, known):
    """The less the student knows an operation, the more often it is asked."""
    weights = {op: 0.15 + (1 - known[op]) for op in operations}
    total = sum(weights.values())
    return {op: w / total for op, w in weights.items()}
