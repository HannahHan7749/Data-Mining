"""Deterministic sparse TF-IDF using only the Python standard library."""
import math
import re
from collections import Counter

TOKEN = re.compile(r"[a-z]+(?:-[a-z]+)*|\d+", re.I)


def tokenize(text):
    return TOKEN.findall((text or "").lower())


class Encoder:
    def __init__(self, texts):
        self.count = len(texts)
        df = Counter(word for text in texts for word in set(tokenize(text)))
        self.idf = {word: math.log((self.count + 1) / (n + 1)) + 1 for word, n in df.items()}

    def encode(self, text):
        counts = Counter(tokenize(text))
        values = {w: (1 + math.log(n)) * self.idf[w] for w, n in counts.items() if w in self.idf}
        length = math.sqrt(sum(v * v for v in values.values())) or 1
        return {w: v / length for w, v in values.items()}

    def encode_texts(self, texts):
        return [self.encode(text) for text in texts]


def encode_texts(texts):
    encoder = Encoder(texts)
    return encoder.encode_texts(texts)


def cosine(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(value * b.get(word, 0) for word, value in a.items())
