"""Exact numerical asymptotic complexity comparison and Landauer thermodynamic bounds.

Compares log2 operation complexities across bit lengths b = 256 .. 131,072 for:
  1. Generic Pollard's Rho / BSGS: 2^(b/2)
  2. Meru-Pingala (Q_b) Hamming strata: C(b, k) for weak keys (k in {1,2,3,4,8})
     and central full-entropy stratum C(b, floor(b/2)) ~ 2^b / sqrt(pi*b/2)
  3. Liu, Zhang & Ren (23 Nov 2026) subexponential curve: 2^(c * b / sqrt(log2(log2(b))))
     demonstrating the exact analytical crossover at b = 2^16 = 65,536 bits (for c = 1).
  4. Landauer irreversible bit-erasure thermodynamic bound at T = 300 K.
"""

from __future__ import annotations

import math
from typing import Dict, List, Sequence

# Exact 2019 SI Boltzmann constant (J/K) and standard room temperature (K).
BOLTZMANN_K_J_PER_K: float = 1.380649e-23
STANDARD_TEMP_K: float = 300.0
LANDAUER_JOULES_PER_BIT: float = BOLTZMANN_K_J_PER_K * STANDARD_TEMP_K * math.log(2.0)

DEFAULT_BIT_SIZES: tuple[int, ...] = (
    256,
    384,
    521,
    1024,
    2048,
    4096,
    8192,
    16384,
    32768,
    65536,
    131072,
)


def log2_pollard_rho(b: int) -> float:
    """Exact log2 complexity of generic Pollard's Rho / BSGS: b / 2."""
    if b < 1:
        raise ValueError("Bit size b must be >= 1")
    return b / 2.0


def log2_binom(b: int, k: int) -> float:
    """Exact log2(C(b, k)) using lgamma (and exact integer math.comb when small)."""
    if k < 0 or k > b:
        return float("-inf")
    if k == 0 or k == b:
        return 0.0
    if k <= 16 and b <= 200_000:
        return math.log2(math.comb(b, k))
    ln_val = math.lgamma(b + 1) - math.lgamma(k + 1) - math.lgamma(b - k + 1)
    return ln_val / math.log(2.0)


def log2_meru_cumulative_stratum(b: int, k_max: int) -> float:
    """Compute log2(sum_{i=1}^{k_max} C(b, i)) accurately via log-sum-exp."""
    if k_max < 1:
        return float("-inf")
    k_eff = min(k_max, b)
    terms = [log2_binom(b, i) for i in range(1, k_eff + 1)]
    m = max(terms)
    acc = sum(2.0 ** (t - m) for t in terms if (t - m) > -1000.0)
    return m + math.log2(acc)


def log2_meru_central_stratum(b: int) -> float:
    """Exact log2(C(b, floor(b/2))), the dominant full-entropy Meru-Prastara stratum."""
    return log2_binom(b, b // 2)


def log2_liu_zhang_ren(b: int, constant_c: float = 1.0) -> float:
    """Evaluate log2(2^(c * b / sqrt(log2(log2(b))))) = c * b / sqrt(log2(log2(b))).

    Valid for b > 2. For c = 1.0:
      - b = 256    -> 256 / sqrt(3)     = 147.8017 > 128   (worse than Pollard's Rho)
      - b = 65,536 -> 65536 / sqrt(4)   = 32768.0  = b / 2 (exact crossover)
      - b = 131,072 -> 131072 / sqrt(log2(17)) = 64830.98 < 65536 (beats Rho)
    """
    if b <= 2:
        raise ValueError("Bit size b must be > 2 for double-logarithm evaluation")
    if constant_c <= 0.0:
        raise ValueError("Asymptotic constant c must be > 0")
    ll_b = math.log2(math.log2(b))
    return (constant_c * b) / math.sqrt(ll_b)


def liu_zhang_ren_crossover_bits(constant_c: float = 1.0) -> float:
    """Analytical bit-length crossover where c * b / sqrt(log2(log2(b))) == b / 2.

    Solving sqrt(log2(log2(b))) = 2c gives b* = 2^(2^(4 * c^2)).
    For c = 1.0, b* = 2^16 = 65,536 bits exactly.
    """
    if constant_c <= 0.0:
        raise ValueError("constant_c must be > 0")
    exponent = 4.0 * (constant_c ** 2)
    return float(2.0 ** (2.0 ** exponent))


def critical_weak_key_weight(b: int) -> int:
    """Largest Hamming weight k* such that sum_{i=1}^{k*} C(b, i) < 2^(b/2)."""
    target = log2_pollard_rho(b)
    k_star = 0
    for k in range(1, b // 2 + 1):
        if log2_meru_cumulative_stratum(b, k) < target:
            k_star = k
        else:
            break
    return k_star


def landauer_energy_report(log2_bit_erasures: float, temp_k: float = STANDARD_TEMP_K) -> Dict[str, float]:
    """Compute minimum thermodynamic dissipation E >= N_bits * k_B * T * ln(2) in Joules."""
    e_bit = BOLTZMANN_K_J_PER_K * temp_k * math.log(2.0)
    log10_total_j = log2_bit_erasures * math.log10(2.0) + math.log10(e_bit)
    # 1 kWh = 3.6e6 J
    log10_kwh = log10_total_j - math.log10(3.6e6)
    out: Dict[str, float] = {
        "temperature_k": temp_k,
        "joules_per_bit_erasure": e_bit,
        "log2_bit_erasures": log2_bit_erasures,
        "log10_total_joules": round(log10_total_j, 6),
        "log10_total_kwh": round(log10_kwh, 6),
    }
    if log10_total_j < 300.0:
        out["total_joules"] = 10.0 ** log10_total_j
    return out


def compute_asymptotic_table(bit_sizes: Sequence[int] = DEFAULT_BIT_SIZES) -> List[Dict[str, object]]:
    """Generate exact numerical log2 complexity rows across bit lengths b = 256 .. 131,072."""
    rows: List[Dict[str, object]] = []
    for b in bit_sizes:
        rho = log2_pollard_rho(b)
        lzr_c1 = log2_liu_zhang_ren(b, constant_c=1.0)
        central = log2_meru_central_stratum(b)
        k1 = log2_binom(b, 1)
        k2 = log2_binom(b, 2)
        k3 = log2_binom(b, 3)
        k4 = log2_binom(b, 4)
        k8 = log2_binom(b, 8)
        rows.append(
            {
                "bits": int(b),
                "log2_pollard_rho": round(rho, 4),
                "log2_meru_k1": round(k1, 4),
                "log2_meru_k2": round(k2, 4),
                "log2_meru_k3": round(k3, 4),
                "log2_meru_k4": round(k4, 4),
                "log2_meru_k8": round(k8, 4),
                "log2_meru_central_stratum": round(central, 4),
                "log2_liu_zhang_ren_c1": round(lzr_c1, 4),
                "lzr_beats_rho_c1": bool(lzr_c1 < rho),
                "lzr_minus_rho_log2": round(lzr_c1 - rho, 4),
                "meru_k3_beats_rho": bool(k3 < rho),
                "meru_central_beats_rho": bool(central < rho),
            }
        )
    return rows
