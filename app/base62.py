"""Base62 short-code encoding.

A monotonic integer id is encoded to a compact [0-9A-Za-z] string. This gives
collision-free, short, guessable-resistant-enough codes without storing a
lookup for generation — the id *is* the code. 62^7 ≈ 3.5 trillion codes.
"""
ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
BASE = len(ALPHABET)


def encode(num: int) -> str:
    if num < 0:
        raise ValueError("num must be non-negative")
    if num == 0:
        return ALPHABET[0]
    out = []
    while num:
        num, rem = divmod(num, BASE)
        out.append(ALPHABET[rem])
    return "".join(reversed(out))


def decode(code: str) -> int:
    num = 0
    for ch in code:
        num = num * BASE + ALPHABET.index(ch)
    return num
