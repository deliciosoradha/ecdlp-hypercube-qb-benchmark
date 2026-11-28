"""Exact prime-field elliptic curve group arithmetic and Hasse-Lagrange prime-order certification.

Implements short Weierstrass curves over prime fields F_p:
    E(F_p): y^2 = x^3 + a*x + b (mod p),  4*a^3 + 27*b^2 != 0 (mod p)
with deterministic operation counters and mathematically certified prime-order
test curves for b in {16, 20, 24}.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class ECPoint:
    """Affine point on E(F_p), with (None, None) representing the point at infinity O."""

    x: Optional[int]
    y: Optional[int]

    @property
    def is_infinity(self) -> bool:
        return self.x is None and self.y is None

    def to_list(self) -> Optional[list[int]]:
        if self.is_infinity:
            return None
        return [int(self.x), int(self.y)]


INFINITY = ECPoint(None, None)


@dataclass
class OpCounter:
    """Exact deterministic counter for elliptic curve group operations."""

    additions: int = 0
    doublings: int = 0

    @property
    def total(self) -> int:
        return self.additions + self.doublings

    def reset(self) -> None:
        self.additions = 0
        self.doublings = 0


def is_prime_deterministic(n: int) -> bool:
    """Deterministic Miller-Rabin primality test (exact for all n < 3.3e24)."""
    if n < 2:
        return False
    small_primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for p in small_primes:
        if n == p:
            return True
        if n % p == 0:
            return False
    d = n - 1
    s = 0
    while (d & 1) == 0:
        d >>= 1
        s += 1
    # Deterministic witness set valid for all 64-bit integers and beyond.
    for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if a >= n:
            continue
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


@dataclass(frozen=True)
class EllipticCurve:
    """Short Weierstrass elliptic curve over prime field F_p with prime-order generator G."""

    name: str
    bits: int
    p: int
    a: int
    b: int
    n: int
    G: ECPoint

    def discriminant_mod_p(self) -> int:
        """Compute -16 * (4a^3 + 27b^2) mod p (non-zero iff curve is non-singular)."""
        return (-16 * (4 * pow(self.a, 3, self.p) + 27 * pow(self.b, 2, self.p))) % self.p

    def is_non_singular(self) -> bool:
        return (4 * pow(self.a, 3, self.p) + 27 * pow(self.b, 2, self.p)) % self.p != 0

    def is_on_curve(self, pt: ECPoint) -> bool:
        if pt.is_infinity:
            return True
        assert pt.x is not None and pt.y is not None
        lhs = (pt.y * pt.y) % self.p
        rhs = (pow(pt.x, 3, self.p) + self.a * pt.x + self.b) % self.p
        return lhs == rhs

    def neg(self, pt: ECPoint) -> ECPoint:
        if pt.is_infinity:
            return INFINITY
        assert pt.x is not None and pt.y is not None
        return ECPoint(pt.x, (-pt.y) % self.p)

    def double(self, pt: ECPoint, counter: Optional[OpCounter] = None) -> ECPoint:
        if pt.is_infinity:
            return INFINITY
        assert pt.x is not None and pt.y is not None
        if pt.y % self.p == 0:
            return INFINITY
        if counter is not None:
            counter.doublings += 1
        lam = ((3 * pt.x * pt.x + self.a) * pow(2 * pt.y, -1, self.p)) % self.p
        x3 = (lam * lam - 2 * pt.x) % self.p
        y3 = (lam * (pt.x - x3) - pt.y) % self.p
        return ECPoint(x3, y3)

    def add(self, p1: ECPoint, p2: ECPoint, counter: Optional[OpCounter] = None) -> ECPoint:
        if p1.is_infinity:
            return p2
        if p2.is_infinity:
            return p1
        assert p1.x is not None and p1.y is not None
        assert p2.x is not None and p2.y is not None
        if p1.x == p2.x:
            if (p1.y + p2.y) % self.p == 0:
                return INFINITY
            return self.double(p1, counter=counter)
        if counter is not None:
            counter.additions += 1
        lam = ((p2.y - p1.y) * pow((p2.x - p1.x) % self.p, -1, self.p)) % self.p
        x3 = (lam * lam - p1.x - p2.x) % self.p
        y3 = (lam * (p1.x - x3) - p1.y) % self.p
        return ECPoint(x3, y3)

    def scalar_mul(self, d: int, pt: Optional[ECPoint] = None, counter: Optional[OpCounter] = None) -> ECPoint:
        """Exact binary double-and-add scalar multiplication d * pt."""
        base = self.G if pt is None else pt
        if d == 0 or base.is_infinity:
            return INFINITY
        if d < 0:
            base = self.neg(base)
            d = -d
        result = INFINITY
        addend = base
        while d > 0:
            if d & 1:
                result = self.add(result, addend, counter=counter)
            d >>= 1
            if d > 0:
                addend = self.double(addend, counter=counter)
        return result

    def certify_prime_order(self) -> Dict[str, object]:
        """Unconditionally verify #E(F_p) = n via primality, Lagrange, and Hasse's theorem.

        By Hasse's theorem, |#E(F_p) - (p + 1)| <= 2 * sqrt(p). If n is prime,
        G != O, n * G = O, n lies inside the Hasse interval, and p + 1 + 2*sqrt(p) < 2*n,
        then n is the unique multiple of ord(G) in the Hasse interval, proving #E(F_p) = n.
        """
        p_prime = is_prime_deterministic(self.p)
        n_prime = is_prime_deterministic(self.n)
        non_sing = self.is_non_singular()
        g_valid = (not self.G.is_infinity) and self.is_on_curve(self.G)
        ng_is_inf = self.scalar_mul(self.n, self.G).is_infinity
        n_minus_1_is_neg_g = self.scalar_mul(self.n - 1, self.G) == self.neg(self.G)
        trace = self.p + 1 - self.n
        hasse_bound = 2.0 * math.sqrt(self.p)
        within_hasse = abs(trace) <= hasse_bound
        unique_multiple = (self.p + 1 + hasse_bound) < (2.0 * self.n)
        exact_bit_length = self.n.bit_length() == self.bits
        certified = all(
            [
                p_prime,
                n_prime,
                non_sing,
                g_valid,
                ng_is_inf,
                n_minus_1_is_neg_g,
                within_hasse,
                unique_multiple,
                exact_bit_length,
            ]
        )
        return {
            "curve": self.name,
            "bits": self.bits,
            "p": self.p,
            "a": self.a,
            "b": self.b,
            "n": self.n,
            "G": self.G.to_list(),
            "frobenius_trace": trace,
            "hasse_bound": round(hasse_bound, 4),
            "p_prime": p_prime,
            "n_prime": n_prime,
            "non_singular": non_sing,
            "generator_on_curve": g_valid,
            "nG_equals_O": ng_is_inf,
            "hasse_lagrange_unique": within_hasse and unique_multiple,
            "exact_bit_length": exact_bit_length,
            "certified": certified,
        }


# Certified short-Weierstrass prime-order curves (a = 0, secp256k1 family) for b in {16, 20, 24}.
CERTIFIED_CURVES: Dict[int, EllipticCurve] = {
    16: EllipticCurve(
        name="E16_Koblitz_p65521",
        bits=16,
        p=65521,
        a=0,
        b=17,
        n=65353,
        G=ECPoint(1, 1086),
    ),
    20: EllipticCurve(
        name="E20_Koblitz_p1048423",
        bits=20,
        p=1048423,
        a=0,
        b=6,
        n=1046701,
        G=ECPoint(1, 997607),
    ),
    24: EllipticCurve(
        name="E24_secp_family_p16777213",
        bits=24,
        p=16777213,
        a=0,
        b=7,
        n=16770451,
        G=ECPoint(6, 8949508),
    ),
}
