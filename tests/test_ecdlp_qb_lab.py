"""Comprehensive verification test suite for the ECDLP Meru-Pingala (Q_b) Benchmark Lab."""

from __future__ import annotations

import copy
import math

import pytest

from src.asymptotics import (
    LANDAUER_JOULES_PER_BIT,
    compute_asymptotic_table,
    critical_weak_key_weight,
    landauer_energy_report,
    liu_zhang_ren_crossover_bits,
    log2_binom,
    log2_liu_zhang_ren,
    log2_meru_central_stratum,
    log2_meru_cumulative_stratum,
    log2_pollard_rho,
)
from src.ec_group import CERTIFIED_CURVES, INFINITY, is_prime_deterministic
from src.meru_pingala_qb import (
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
from src.run_benchmark import DETERMINISTIC_WEAK_KEY_SUPPORTS, run_all
from src.verification_gate import (
    evaluate_ashta,
    generate_chained_receipt,
    verify_receipt_chain,
)


def test_primality_and_certified_prime_order_curves() -> None:
    assert is_prime_deterministic(65521)
    assert not is_prime_deterministic(561)  # Carmichael number
    assert not is_prime_deterministic(65535)

    for bits in (16, 20, 24):
        curve = CERTIFIED_CURVES[bits]
        cert = curve.certify_prime_order()
        assert cert["certified"] is True, f"Curve {curve.name} failed certification: {cert}"
        assert cert["bits"] == bits
        assert cert["p_prime"] is True
        assert cert["n_prime"] is True
        assert cert["non_singular"] is True
        assert cert["nG_equals_O"] is True
        assert cert["hasse_lagrange_unique"] is True


def test_elliptic_curve_group_axioms() -> None:
    curve = CERTIFIED_CURVES[16]
    G = curve.G
    assert curve.add(INFINITY, G) == G
    assert curve.add(G, INFINITY) == G
    assert curve.add(G, curve.neg(G)) == INFINITY
    assert curve.add(G, G) == curve.double(G)

    p1 = curve.scalar_mul(17)
    p2 = curve.scalar_mul(29)
    p3 = curve.scalar_mul(43)
    # Commutativity and associativity
    assert curve.add(p1, p2) == curve.add(p2, p1)
    assert curve.add(curve.add(p1, p2), p3) == curve.add(p1, curve.add(p2, p3))
    # Scalar homomorphism: (a + b)G == aG + bG
    assert curve.scalar_mul(17 + 29) == curve.add(p1, p2)
    assert curve.scalar_mul(curve.n) == INFINITY
    assert curve.scalar_mul(curve.n - 1) == curve.neg(G)


def test_uddishta_nashta_binary_and_gray_bijections() -> None:
    b = 10
    seen_gray = set()
    for r in range(1 << b):
        bits = nashta_binary(r, b)
        assert len(bits) == b
        assert uddishta_binary(bits) == r
        assert sum(bits) == hamming_weight(r)
        g = gray_code(r)
        assert inverse_gray_code(g) == r
        seen_gray.add(g)
        if r > 0:
            prev_g = gray_code(r - 1)
            assert (g ^ prev_g).bit_count() == 1
    assert len(seen_gray) == (1 << b)

    with pytest.raises(ValueError):
        nashta_binary(-1, 8)
    with pytest.raises(ValueError):
        nashta_binary(256, 8)
    with pytest.raises(ValueError):
        uddishta_binary([0, 2, 1])


def test_combinadic_stratum_bijection_and_meru_prastara_sum() -> None:
    for b in (8, 12):
        row = meru_prastara_row(b)
        assert sum(row) == (1 << b)
        assert row[0] == 1 and row[b] == 1

    b, k = 12, 4
    total = math.comb(b, k)
    seen = set()
    for rank in range(total):
        support = nashta_stratum(rank, b, k)
        assert len(support) == k
        assert list(support) == sorted(support)
        assert uddishta_stratum(support, b) == rank
        seen.add(support)
    assert len(seen) == total

    with pytest.raises(ValueError):
        nashta_stratum(total, b, k)
    with pytest.raises(ValueError):
        uddishta_stratum((3, 3, 5), b)


def test_dyadic_base_exact_scalar_multiplication_parity() -> None:
    for bits in (16, 20, 24):
        curve = CERTIFIED_CURVES[bits]
        base = DyadicBase(curve)
        assert base.stored_points == bits
        assert base.precompute_counter.doublings == bits - 1
        for k in (1, 2, 3):
            support = DETERMINISTIC_WEAK_KEY_SUPPORTS[bits][k]
            d = support_to_scalar(support)
            q_std = curve.scalar_mul(d)
            q_dyadic_vec = base.eval_vector(nashta_binary(d, bits))
            q_dyadic_idx = base.eval_indices(support)
            assert q_std == q_dyadic_vec == q_dyadic_idx


@pytest.mark.parametrize("bits", [16, 20, 24])
@pytest.mark.parametrize("k", [1, 2, 3])
def test_weak_key_recovery_meru_vs_bsgs(bits: int, k: int) -> None:
    curve = CERTIFIED_CURVES[bits]
    support = DETERMINISTIC_WEAK_KEY_SUPPORTS[bits][k]
    d = support_to_scalar(support)
    target_q = curve.scalar_mul(d)

    meru = meru_stratum_search(curve, target_q, max_weight=k)
    bsgs = bsgs_search(curve, target_q)

    assert meru.found is True
    assert meru.verified_q_match is True
    assert meru.recovered_d == d
    assert meru.hamming_weight == k
    assert meru.deterministic_zero_rng is True
    assert meru.stored_points == bits

    assert bsgs.found is True
    assert bsgs.verified_q_match is True
    assert bsgs.recovered_d == d
    assert meru.stored_points < bsgs.stored_points

    if bits == 24:
        assert meru.ec_total_ops < bsgs.ec_total_ops


def test_combinadic_shard_zero_coordination_recovery() -> None:
    curve = CERTIFIED_CURVES[16]
    support = DETERMINISTIC_WEAK_KEY_SUPPORTS[16][3]
    d = support_to_scalar(support)
    target_q = curve.scalar_mul(d)
    exact_rank = uddishta_stratum(support, 16)

    # Worker whose shard contains exact_rank finds d; disjoint shard returns not found.
    hit = meru_stratum_shard_search(curve, target_q, weight_k=3, start_rank=exact_rank, end_rank=exact_rank + 1)
    assert hit.found and hit.recovered_d == d and hit.verified_q_match

    miss = meru_stratum_shard_search(curve, target_q, weight_k=3, start_rank=0, end_rank=exact_rank)
    assert not miss.found and miss.recovered_d is None


def test_asymptotic_curves_crossover_and_landauer_bound() -> None:
    # Exact b = 256 numbers matching paper Table 1
    assert log2_pollard_rho(256) == 128.0
    exact_mid_256 = math.log2(math.comb(256, 128))
    assert abs(log2_meru_central_stratum(256) - exact_mid_256) < 1e-9
    assert round(log2_meru_central_stratum(256), 1) == 251.7
    assert abs(log2_liu_zhang_ren(256, constant_c=1.0) - (256.0 / math.sqrt(3.0))) < 1e-9
    assert log2_liu_zhang_ren(256, constant_c=1.0) > 147.8
    assert critical_weak_key_weight(256) == 29
    assert sum(math.comb(256, i) for i in range(1, 30)) < (1 << 128) < sum(math.comb(256, i) for i in range(1, 31))
    assert log2_meru_cumulative_stratum(256, 29) < 128.0 < log2_meru_cumulative_stratum(256, 30)

    # Exact crossover at b = 2^16 = 65,536 bits (even with leading constant c = 1)
    assert liu_zhang_ren_crossover_bits(1.0) == 65536.0
    assert abs(log2_liu_zhang_ren(65536, 1.0) - log2_pollard_rho(65536)) < 1e-9
    assert log2_liu_zhang_ren(32768, 1.0) > log2_pollard_rho(32768)
    assert log2_liu_zhang_ren(131072, 1.0) < log2_pollard_rho(131072)

    # Asymptotic table spans 256 .. 131072
    table = compute_asymptotic_table()
    assert table[0]["bits"] == 256 and table[-1]["bits"] == 131072
    assert not any(r["lzr_beats_rho_c1"] for r in table if r["bits"] <= 65536)
    assert table[-1]["lzr_beats_rho_c1"] is True
    assert log2_binom(256, 3) < 22.0  # C(256, 3) = 2,763,520 ~ 2^21.4

    # Landauer thermodynamic bound at 300 K
    assert abs(LANDAUER_JOULES_PER_BIT - 2.8705e-21) < 1e-23
    landauer_128 = landauer_energy_report(128.0, temp_k=300.0)
    assert 9.7e17 < landauer_128["total_joules"] < 9.85e17


def test_ashta_gate_fail_closed_veto_and_receipt_chain_determinism() -> None:
    # 1. Fail-closed veto when hard aspects (prithvi or agni) are missing
    bad_trace = {
        "question": "Does Q_b break ECDSA?",
        "answer": "Unverified claim.",
        "claims": [{"text": "Unsubstantiated claim", "evidence": ""}],
        "falsifiable_by": "",
    }
    bad_eval = evaluate_ashta(bad_trace)
    assert bad_eval["verdict"] == "veto"
    assert any("prithvi=0" in r for r in bad_eval["reasons"])
    assert any("agni=0" in r for r in bad_eval["reasons"])

    # 2. Full benchmark run produces PASS verdict, verified SHA-256 chain, and deterministic receipt hash
    results_1, receipt_1 = run_all()
    results_2, receipt_2 = run_all()

    assert receipt_1["verdict"] == "PASS"
    assert receipt_1["all_invariants_passed"] is True
    assert receipt_1["ashta_gate"]["verdict"] == "pass"
    assert receipt_1["ashta_gate"]["weighted_mean"] >= 0.90
    assert verify_receipt_chain(receipt_1) is True

    # Re-execution produces bit-for-bit identical receipt SHA-256 and Ashta certificate
    assert receipt_1["receipt_sha256"] == receipt_2["receipt_sha256"]
    assert receipt_1["ashta_gate"]["certificate"] == receipt_2["ashta_gate"]["certificate"]

    # 3. Tamper-evidence: modifying any chain link invalidates verification
    tampered = copy.deepcopy(receipt_1)
    tampered["chain"][2]["payload_sha256"] = "0" * 64
    assert verify_receipt_chain(tampered) is False

    # 4. Invariant tampering fails closed with VETO
    corrupted_results = copy.deepcopy(results_1)
    corrupted_results["certified_curves"][0]["certified"] = False
    vetoed_receipt = generate_chained_receipt(corrupted_results)
    assert vetoed_receipt["verdict"] == "VETO"
    assert vetoed_receipt["invariant_checks"]["curves_all_certified"] is False
