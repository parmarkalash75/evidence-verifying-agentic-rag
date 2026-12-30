"""Why does word search score higher in Qdrant than in the pilot?

Suspect: how each treats very common words such as "the". The pilot's library gives any word
found in more than half the passages a fixed, fairly large weight. Qdrant gives it almost none.
Here we do the word search by hand and change only that one ingredient.
"""

import math
from collections import defaultdict

import numpy as np

from ragsearch.data import load_pages, load_questions
from ragsearch.evaluate import rank_of, top
from ragsearch.keywords import KeywordEncoder, words
from ragsearch.passages import make_passages

pages, questions = load_pages(), load_questions("dev")
for name, labelled in (("plain", False), ("labelled", True)):
    passages = make_passages(pages, labelled)
    page_ids = np.array([p.page_id for p in passages])
    encoder = KeywordEncoder([p.text for p in passages])
    postings = defaultdict(lambda: ([], []))
    for i, vector in enumerate(encoder.passages()):
        for word, value in zip(vector.indices, vector.values):
            postings[word][0].append(i)
            postings[word][1].append(value)
    total = len(passages)
    found_in = {w: len(ids) for w, (ids, _) in postings.items()}
    raw = {w: math.log((total - n + 0.5) / (n + 0.5)) for w, n in found_in.items()}
    floor = 0.25 * sum(raw.values()) / len(raw)
    rarity = {
        "pilot's rule": {w: (v if v >= 0 else floor) for w, v in raw.items()},
        "Qdrant's rule": {
            w: math.log((total - n + 0.5) / (n + 0.5) + 1) for w, n in found_in.items()
        },
    }
    the = encoder.vocabulary["the"]
    print(f"{name}: 'the' is in {found_in[the] / total:.0%} of passages")
    for rule, weight in rarity.items():
        ranks = []
        for question, answer in zip(questions.question, questions.context_id):
            scores = np.zeros(total)
            for w in words(question):
                if w in encoder.vocabulary:
                    word = encoder.vocabulary[w]
                    ids, values = postings[word]
                    scores[ids] += np.array(values) * weight[word]
            order = np.argsort(-scores)[:100]
            ranks.append(rank_of(answer, list(dict.fromkeys(page_ids[order]))))
        print(f"  {rule}: weight of 'the' {weight[the]:.2f}, top-3 {top(np.array(ranks), 3):.1f}%")
