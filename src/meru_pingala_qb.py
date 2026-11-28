"""Meru-Pingala (Q_b) deterministic hypercube ECDLP operators and BSGS baseline.

Implements:
  - Dyadic precomputed base B = {2^0 G, 2^1 G, ..., 2^{b-1} G} (O(b) memory)
  - Uddishta (rank) and Nashta (unrank) bijections over full Q_b = {0,1}^b
  - Combinadic Uddishta/Nashta bijections over fixed Hamming strata S_k of Meru-Prastara
  - Deterministic zero-RNG Meru-Prastara stratum search with prefix-sum point accumulation
  - Deterministic Shanks Baby-Step Giant-Step (BSGS) O(sqrt(n)) reference baseline
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from .ec_group import ECPoint, EllipticCurve, INFINITY, OpCounter


# ---------------------------------------------------------------------------
# Full hypercube Q_b bijections (Uddishta / Nashta + Gray code)
# ---------------------------------------------------------------------------


def uddishta_binary(bits: Sequence[int]) -> int:
    """Uddishta (rank): map bit vector d = (d_0, ..., d_{b-1}) in Q_b to integer rank."""
    rank = 0
    for j, bit in enumerate(bits):
        if bit not in (0, 1):
            raise ValueError(f"Expected binary entry 0 or 1 at index {j}, got {bit!r}")
        if bit:
            rank |= 1 << j
    return rank


def nashta_binary(rank: int, b: int) -> Tuple[int, ...]:
    """Nashta (unrank): map integer rank in [0, 2^b - 1] to bit vector in Q_b."""
    if b < 1:
        raise ValueError("Dimension b must be >= 1")
    if rank < 0 or rank >= (1 << b):
        raise ValueError(f"Rank {rank} out of bounds for Q_{b} ([0, {(1 << b) - 1}])")
    return tuple((rank >> j) & 1 for j in range(b))


def hamming_weight(value: int) -> int:
    """Hamming weight wt(d) = sum_j d_j."""
    if value < 0:
        raise ValueError("Hamming weight requires non-negative integer")
    return value.bit_count()


def gray_code(value: int) -> int:
    """Binary-reflected Gray code g(r) = r XOR (r >> 1)."""
    if value < 0:
        raise ValueError("Gray code requires non-negative integer")
    return value ^ (value >> 1)


def inverse_gray_code(gray: int) -> int:
    """Inverse binary-reflected Gray code."""
    if gray < 0:
        raise ValueError("Inverse Gray code requires non-negative integer")
    r = 0
    while gray > 0:
        r ^= gray
        gray >>= 1
    return r


def meru_prastara_row(b: int) -> List[int]:
    """Return exact Meru-Prastara (Pascal) row [C(b, 0), ..., C(b, b)]."""
    if b < 0:
        raise ValueError("b must be non-negative")
    return [math.comb(b, k) for k in range(b + 1)]


# ---------------------------------------------------------------------------
# Combinadic Stratum S_k Bijections (zero-coordination GPU/worker sharding)
# ---------------------------------------------------------------------------


def uddishta_stratum(indices: Sequence[int], b: int) -> int:
    """Combinadic rank of strictly increasing support 0 <= c_1 < ... < c_k < b in S_k."""
    k = len(indices)
    if k == 0:
        return 0
    prev = -1
    rank = 0
    for i, c in enumerate(indices, start=1):
        if not (0 <= c < b) or c <= prev:
            raise ValueError(f"Support indices must be strictly increasing in [0, {b - 1}]: {indices}")
        rank += math.comb(c, i)
        prev = c
    return rank


def nashta_stratum(rank: int, b: int, k: int) -> Tuple[int, ...]:
    """Combinadic unrank: map rank in [0, C(b, k) - 1] to strictly increasing support in S_k."""
    if k < 0 or k > b:
        raise ValueError(f"Weight k={k} out of range [0, {b}]")
    total = math.comb(b, k)
    if rank < 0 or rank >= total:
        raise ValueError(f"Stratum rank {rank} out of bounds [0, {total - 1}]")
    if k == 0:
        return ()
    indices: List[int] = [0] * k
    rem = rank
    upper = b - 1
    for i in range(k, 0, -1):
        # Find largest c <= upper such that C(c, i) <= rem via binary search.
        lo = i - 1
        hi = upper
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if math.comb(mid, i) <= rem:
                lo = mid
            else:
                hi = mid - 1
        indices[i - 1] = lo
        rem -= math.comb(lo, i)
        upper = lo - 1
    return tuple(indices)


def support_to_scalar(indices: Sequence[int]) -> int:
    """Convert bit support indices to integer scalar sum_{j in S} 2^j."""
    d = 0
    for j in indices:
        d |= 1 << j
    return d


# ---------------------------------------------------------------------------
# Dyadic Precomputed Base B = {2^j G}_{j=0}^{b-1}
# ---------------------------------------------------------------------------


class DyadicBase:
    """Precomputed dyadic table B = {2^0 G, 2^1 G, ..., 2^{b-1} G} requiring O(b) memory."""

    def __init__(self, curve: EllipticCurve) -> None:
        self.curve = curve
        self.bits = curve.bits
        self.precompute_counter = OpCounter()
        pts: List[ECPoint] = [curve.G]
        cur = curve.G
        for _ in range(1, curve.bits):
            cur = curve.double(cur, counter=self.precompute_counter)
            pts.append(cur)
        self.points: Tuple[ECPoint, ...] = tuple(pts)

    @property
    def stored_points(self) -> int:
        return len(self.points)

    def eval_vector(self, bits: Sequence[int], counter: Optional[OpCounter] = None) -> ECPoint:
        if len(bits) != self.bits:
            raise ValueError(f"Expected {self.bits} bits, got {len(bits)}")
        acc = INFINITY
        for bit, pt in zip(bits, self.points):
            if bit:
                acc = self.curve.add(acc, pt, counter=counter)
        return acc

    def eval_indices(self, indices: Sequence[int], counter: Optional[OpCounter] = None) -> ECPoint:
        acc = INFINITY
        for idx in indices:
            acc = self.curve.add(acc, self.points[idx], counter=counter)
        return acc


# ---------------------------------------------------------------------------
# Search Result & Deterministic Solvers
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SearchResult:
    """Audited metrics for a deterministic ECDLP search execution."""

    algorithm: str
    curve_name: str
    bits: int
    found: bool
    recovered_d: Optional[int]
    verified_q_match: bool
    hamming_weight: Optional[int]
    candidates_checked: int
    ec_additions: int
    ec_doublings: int
    ec_total_ops: int
    stored_points: int
    elapsed_ms: float
    deterministic_zero_rng: bool = True

    def to_dict(self) -> Dict[str, object]:
        return {
            "algorithm": self.algorithm,
            "curve_name": self.curve_name,
            "bits": self.bits,
            "found": self.found,
            "recovered_d": self.recovered_d,
            "verified_q_match": self.verified_q_match,
            "hamming_weight": self.hamming_weight,
            "candidates_checked": self.candidates_checked,
            "ec_additions": self.ec_additions,
            "ec_doublings": self.ec_doublings,
            "ec_total_ops": self.ec_total_ops,
            "stored_points": self.stored_points,
            "elapsed_ms": round(self.elapsed_ms, 4),
            "deterministic_zero_rng": self.deterministic_zero_rng,
        }


def meru_stratum_search(
    curve: EllipticCurve,
    target_q: ECPoint,
    max_weight: int,
    dyadic_base: Optional[DyadicBase] = None,
    include_precompute_ops: bool = True,
) -> SearchResult:
    """Deterministic zero-RNG Meru-Prastara stratum search over S_1, ..., S_{max_weight}.

    Uses recursive prefix-sum point accumulation over the O(b) dyadic base B so each
    candidate leaf requires at most 1 elliptic curve addition and 0 doublings during search.
    """
    t0 = time.perf_counter()
    base = dyadic_base if dyadic_base is not None else DyadicBase(curve)
    counter = OpCounter()
    if include_precompute_ops:
        counter.doublings += base.precompute_counter.doublings
        counter.additions += base.precompute_counter.additions

    b = curve.bits
    pts = base.points
    candidates_checked = 0
    recovered_d: Optional[int] = None

    def _sweep(depth: int, target_k: int, start_idx: int, acc_pt: ECPoint, acc_d: int) -> bool:
        nonlocal candidates_checked, recovered_d
        remaining = target_k - depth
        if remaining == 1:
            for idx in range(start_idx, b):
                cand_d = acc_d | (1 << idx)
                if cand_d >= curve.n:
                    # Strictly increasing bit index implies subsequent indices also >= n.
                    break
                cand_pt = pts[idx] if acc_pt.is_infinity else curve.add(acc_pt, pts[idx], counter=counter)
                candidates_checked += 1
                if cand_pt == target_q:
                    recovered_d = cand_d
                    return True
            return False

        limit = b - remaining + 1
        for idx in range(start_idx, limit):
            next_d = acc_d | (1 << idx)
            if next_d >= curve.n:
                break
            next_pt = pts[idx] if acc_pt.is_infinity else curve.add(acc_pt, pts[idx], counter=counter)
            if _sweep(depth + 1, target_k, idx + 1, next_pt, next_d):
                return True
        return False

    for k in range(1, min(max_weight, b) + 1):
        if _sweep(0, k, 0, INFINITY, 0):
            break

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    verified = (recovered_d is not None) and (curve.scalar_mul(recovered_d) == target_q)
    return SearchResult(
        algorithm="meru_pingala_qb_stratum",
        curve_name=curve.name,
        bits=curve.bits,
        found=recovered_d is not None,
        recovered_d=recovered_d,
        verified_q_match=verified,
        hamming_weight=hamming_weight(recovered_d) if recovered_d is not None else None,
        candidates_checked=candidates_checked,
        ec_additions=counter.additions,
        ec_doublings=counter.doublings,
        ec_total_ops=counter.total,
        stored_points=base.stored_points,
        elapsed_ms=elapsed_ms,
        deterministic_zero_rng=True,
    )


def meru_stratum_shard_search(
    curve: EllipticCurve,
    target_q: ECPoint,
    weight_k: int,
    start_rank: int,
    end_rank: int,
    dyadic_base: Optional[DyadicBase] = None,
) -> SearchResult:
    """Deterministic combinadic shard search over S_{weight_k}[start_rank:end_rank).

    Demonstrates zero-coordination O(1)-state parallel worker partitioning via nashta_stratum.
    """
    t0 = time.perf_counter()
    base = dyadic_base if dyadic_base is not None else DyadicBase(curve)
    counter = OpCounter()
    candidates_checked = 0
    recovered_d: Optional[int] = None

    total = math.comb(curve.bits, weight_k)
    clamped_end = min(end_rank, total)
    for rank in range(max(0, start_rank), clamped_end):
        indices = nashta_stratum(rank, curve.bits, weight_k)
        cand_d = support_to_scalar(indices)
        if cand_d >= curve.n:
            continue
        cand_pt = base.eval_indices(indices, counter=counter)
        candidates_checked += 1
        if cand_pt == target_q:
            recovered_d = cand_d
            break

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    verified = (recovered_d is not None) and (curve.scalar_mul(recovered_d) == target_q)
    return SearchResult(
        algorithm="meru_pingala_qb_combinadic_shard",
        curve_name=curve.name,
        bits=curve.bits,
        found=recovered_d is not None,
        recovered_d=recovered_d,
        verified_q_match=verified,
        hamming_weight=hamming_weight(recovered_d) if recovered_d is not None else None,
        candidates_checked=candidates_checked,
        ec_additions=counter.additions,
        ec_doublings=counter.doublings,
        ec_total_ops=counter.total,
        stored_points=base.stored_points,
        elapsed_ms=elapsed_ms,
        deterministic_zero_rng=True,
    )


def bsgs_search(curve: EllipticCurve, target_q: ECPoint) -> SearchResult:
    """Deterministic Shanks Baby-Step Giant-Step (BSGS) O(sqrt(n)) time / O(sqrt(n)) memory baseline."""
    t0 = time.perf_counter()
    counter = OpCounter()
    m = math.isqrt(curve.n - 1) + 1

    # Baby steps: j*G for j in [0, m - 1].
    baby_table: Dict[ECPoint, int] = {}
    cur = INFINITY
    for j in range(m):
        baby_table[cur] = j
        if j + 1 < m:
            cur = curve.add(cur, curve.G, counter=counter)

    # Giant step stride: -m*G.
    m_g = curve.add(cur, curve.G, counter=counter)
    neg_m_g = curve.neg(m_g)

    # Giant steps: target_q - i * (m * G) for i in [0, m - 1].
    gamma = target_q
    recovered_d: Optional[int] = None
    giant_steps = 0
    for i in range(m):
        giant_steps += 1
        if gamma in baby_table:
            cand = i * m + baby_table[gamma]
            if 0 <= cand < curve.n:
                recovered_d = cand
                break
        if i + 1 < m:
            gamma = curve.add(gamma, neg_m_g, counter=counter)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    verified = (recovered_d is not None) and (curve.scalar_mul(recovered_d) == target_q)
    return SearchResult(
        algorithm="bsgs_shanks_baseline",
        curve_name=curve.name,
        bits=curve.bits,
        found=recovered_d is not None,
        recovered_d=recovered_d,
        verified_q_match=verified,
        hamming_weight=hamming_weight(recovered_d) if recovered_d is not None else None,
        candidates_checked=m + giant_steps,
        ec_additions=counter.additions,
        ec_doublings=counter.doublings,
        ec_total_ops=counter.total,
        stored_points=len(baby_table),
        elapsed_ms=elapsed_ms,
        deterministic_zero_rng=True,
    )
