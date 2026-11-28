#!/usr/bin/env python3
"""Deterministic CLI runner for the ECDLP Meru-Pingala (Q_b) Benchmark & Verification Lab.

Executes:
  1. Prime-order elliptic curve certification (b in {16, 20, 24}) via Hasse-Lagrange.
  2. Complete Uddishta/Nashta binary & combinadic stratum bijection verification.
  3. Deterministic weak-key recovery benchmarks (k in {1, 2, 3}) comparing Meru-Pingala (Q_b)
     against Shanks Baby-Step Giant-Step (BSGS).
  4. Uniform-weight control experiment demonstrating the scientific honesty boundary.
  5. Exact log2 asymptotic complexity comparison (b = 256 .. 131,072) + Landauer bound.
  6. Deterministic Ashta-Gate verification and SHA-256 chained receipt generation.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .asymptotics import (
    DEFAULT_BIT_SIZES,
    compute_asymptotic_table,
    critical_weak_key_weight,
    landauer_energy_report,
    liu_zhang_ren_crossover_bits,
)
from .ec_group import CERTIFIED_CURVES, EllipticCurve
from .meru_pingala_qb import (
    DyadicBase,
    bsgs_search,
    gray_code,
    hamming_weight,
    inverse_gray_code,
    meru_prastara_row,
    meru_stratum_search,
    meru_stratum_shard_search,
    nashta_binary,
    nashta_stratum,
    support_to_scalar,
    uddishta_binary,
    uddishta_stratum,
)
from .verification_gate import generate_chained_receipt, verify_receipt_chain


# Deterministic low-Hamming-weight weak keys (zero RNG): chosen at non-trivial bit positions
# strictly below each curve's prime order n, spanning low, mid, and high bit strata.
DETERMINISTIC_WEAK_KEY_SUPPORTS: Dict[int, Dict[int, Tuple[int, ...]]] = {
    16: {
        1: (13,),
        2: (4, 14),
        3: (2, 9, 14),
    },
    20: {
        1: (17,),
        2: (5, 18),
        3: (3, 11, 18),
    },
    24: {
        1: (21,),
        2: (7, 22),
        3: (4, 13, 22),
    },
}


def run_bijection_checks() -> Dict[str, Any]:
    """Exhaustively verify Q_10 binary Uddishta/Nashta, Gray code, and combinadic strata."""
    # Exhaustive binary Uddishta/Nashta and Gray code check on Q_10 (1,024 vertices).
    binary_ok = True
    for r in range(1 << 10):
        vec = nashta_binary(r, 10)
        if uddishta_binary(vec) != r:
            binary_ok = False
            break
        if inverse_gray_code(gray_code(r)) != r:
            binary_ok = False
            break

    # Exhaustive combinadic Uddishta/Nashta check on Q_12, k=4 (C(12,4) = 495 states).
    b_comb, k_comb = 12, 4
    expected_card = math.comb(b_comb, k_comb)
    seen = set()
    comb_ok = True
    for rank in range(expected_card):
        idx = nashta_stratum(rank, b_comb, k_comb)
        if uddishta_stratum(idx, b_comb) != rank:
            comb_ok = False
            break
        seen.add(idx)
    comb_ok = comb_ok and (len(seen) == expected_card)

    # Exact Meru-Prastara binomial sum check across b in {16, 20, 24}.
    binomial_sum_ok = all(sum(meru_prastara_row(b)) == (1 << b) for b in (16, 20, 24))

    # Combinadic shard recovery check on E16 with k=3 split across 4 deterministic workers.
    curve16 = CERTIFIED_CURVES[16]
    support = DETERMINISTIC_WEAK_KEY_SUPPORTS[16][3]
    d_target = support_to_scalar(support)
    q_target = curve16.scalar_mul(d_target)
    total_s3 = math.comb(16, 3)
    shard_size = (total_s3 + 3) // 4
    shard_found = None
    for worker_id in range(4):
        res = meru_stratum_shard_search(
            curve16,
            q_target,
            weight_k=3,
            start_rank=worker_id * shard_size,
            end_rank=(worker_id + 1) * shard_size,
        )
        if res.found:
            shard_found = (worker_id, res.recovered_d, res.verified_q_match)
            break

    return {
        "q10_vertices_checked": 1 << 10,
        "binary_roundtrip_ok": binary_ok,
        "combinadic_b": b_comb,
        "combinadic_k": k_comb,
        "combinadic_states_checked": expected_card,
        "combinadic_roundtrip_ok": comb_ok,
        "binomial_sum_exact": binomial_sum_ok,
        "combinadic_shard_workers": 4,
        "combinadic_shard_worker_hit": shard_found[0] if shard_found else None,
        "combinadic_shard_recovery_ok": bool(
            shard_found is not None and shard_found[1] == d_target and shard_found[2]
        ),
    }


def run_weak_key_benchmarks() -> List[Dict[str, Any]]:
    """Run deterministic Meru-Pingala Q_b vs BSGS across b in {16, 20, 24}, k in {1, 2, 3}."""
    records: List[Dict[str, Any]] = []
    for bits in (16, 20, 24):
        curve: EllipticCurve = CERTIFIED_CURVES[bits]
        base = DyadicBase(curve)
        for k in (1, 2, 3):
            support = DETERMINISTIC_WEAK_KEY_SUPPORTS[bits][k]
            secret_d = support_to_scalar(support)
            assert 1 <= secret_d < curve.n
            assert hamming_weight(secret_d) == k
            target_q = curve.scalar_mul(secret_d)

            meru_res = meru_stratum_search(
                curve,
                target_q,
                max_weight=k,
                dyadic_base=base,
                include_precompute_ops=True,
            )
            bsgs_res = bsgs_search(curve, target_q)

            op_speedup = bsgs_res.ec_total_ops / max(meru_res.ec_total_ops, 1)
            mem_ratio = bsgs_res.stored_points / max(meru_res.stored_points, 1)
            stratum_cum_volume = sum(math.comb(bits, i) for i in range(1, k + 1))

            records.append(
                {
                    "curve": curve.name,
                    "bits": bits,
                    "hamming_weight_k": k,
                    "bit_support": list(support),
                    "secret_d": secret_d,
                    "target_Q": target_q.to_list(),
                    "cumulative_stratum_volume": stratum_cum_volume,
                    "meru": meru_res.to_dict(),
                    "bsgs": bsgs_res.to_dict(),
                    "op_reduction_factor_vs_bsgs": round(op_speedup, 3),
                    "memory_reduction_factor_vs_bsgs": round(mem_ratio, 3),
                }
            )
    return records


def run_uniform_weight_control() -> Dict[str, Any]:
    """Explicit scientific honesty control on E16 with balanced Hamming weight k = b/2 = 8."""
    curve16 = CERTIFIED_CURVES[16]
    # Balanced alternating bits 0b0101_0101_0101_0101 = 21845 (wt = 8 = b/2, < n = 65353).
    uniform_d = 0b0101010101010101
    assert uniform_d < curve16.n
    assert hamming_weight(uniform_d) == 8
    target_q = curve16.scalar_mul(uniform_d)
    bsgs_res = bsgs_search(curve16, target_q)
    central_stratum_card = math.comb(16, 8)
    cumulative_up_to_8 = sum(math.comb(16, i) for i in range(1, 9))
    return {
        "curve": curve16.name,
        "bits": 16,
        "secret_d": uniform_d,
        "hamming_weight_k": 8,
        "central_stratum_cardinality": central_stratum_card,
        "cumulative_volume_up_to_k8": cumulative_up_to_8,
        "bsgs_ec_total_ops": bsgs_res.ec_total_ops,
        "bsgs_stored_points": bsgs_res.stored_points,
        "bsgs_recovered_uniform_key": bsgs_res.verified_q_match and bsgs_res.recovered_d == uniform_d,
        "central_stratum_exceeds_bsgs": central_stratum_card > bsgs_res.ec_total_ops,
        "honesty_note": (
            "At balanced weight k = b/2, the Meru-Prastara central stratum C(b, b/2) >> sqrt(n), "
            "confirming experimentally that pure Q_b stratification does NOT beat BSGS/Pollard's Rho "
            "on full-entropy keys and does NOT break 256-bit ECDSA."
        ),
    }


def run_all() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Execute full benchmark suite and generate SHA-256 chained Ashta-Gate receipt."""
    certified = [CERTIFIED_CURVES[b].certify_prime_order() for b in (16, 20, 24)]
    bijections = run_bijection_checks()
    weak_benchmarks = run_weak_key_benchmarks()
    uniform_ctrl = run_uniform_weight_control()
    asymptotics = compute_asymptotic_table(DEFAULT_BIT_SIZES)
    crossover_c1 = liu_zhang_ren_crossover_bits(constant_c=1.0)
    k_star_256 = critical_weak_key_weight(256)
    landauer_128 = landauer_energy_report(128.0)
    landauer_256 = landauer_energy_report(256.0)

    results: Dict[str, Any] = {
        "lab_name": "ECDLP Meru-Pingala (Q_b) Weak-Key & Asymptotic Complexity Benchmark Lab",
        "author": "Axel Domingo Padilla Arriaga",
        "baseline_doi": "10.5281/zenodo.23054158",
        "repository": "https://github.com/deliciosoradha/ecdlp-hypercube-qb-benchmark",
        "deterministic_zero_rng": True,
        "certified_curves": certified,
        "bijection_checks": bijections,
        "weak_key_benchmarks": weak_benchmarks,
        "uniform_weight_control": uniform_ctrl,
        "asymptotic_comparison": asymptotics,
        "liu_zhang_ren_crossover_bits_c1": crossover_c1,
        "critical_weak_key_weight_b256": k_star_256,
        "landauer_bound_256_rho": landauer_128,
        "landauer_bound_256_bruteforce": landauer_256,
    }
    receipt = generate_chained_receipt(results)
    assert verify_receipt_chain(receipt), "Generated verification receipt chain failed self-check"
    return results, receipt


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ECDLP Meru-Pingala (Q_b) Benchmark Lab")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "results",
        help="Directory to write benchmark_results.json and verification_receipt.json",
    )
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    results, receipt = run_all()

    results_path = args.out_dir / "benchmark_results.json"
    receipt_path = args.out_dir / "verification_receipt.json"
    results_path.write_text(json.dumps(results, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=False) + "\n", encoding="utf-8")

    print(f"BENCHMARK_OK: wrote {results_path}")
    print(f"RECEIPT_OK:   wrote {receipt_path}")
    print(f"VERDICT:      {receipt['verdict']} (ashta_mean={receipt['ashta_gate']['weighted_mean']})")
    print(f"ASHTA_CERT:   {receipt['ashta_gate']['certificate']}")
    print(f"RECEIPT_SHA:  {receipt['receipt_sha256']}")


if __name__ == "__main__":
    main()
