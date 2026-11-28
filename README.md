# ECDLP Meru-Pingala ($Q_b$) Weak-Key & Asymptotic Complexity Benchmark Lab

**Author:** Axel Domingo Padilla Arriaga — Independent Applied Mathematics & Computational Systems Research  
**Date:** November 2026 (Priority Research Line: June – November 2026)  
**Baseline DOI:** [`10.5281/zenodo.23054158`](https://doi.org/10.5281/zenodo.23054158)  
**Preprint:** [`paper/paper_ecdlp_meru_pingala_qb.pdf`](paper/paper_ecdlp_meru_pingala_qb.pdf) (2-page academic preprint) & [`paper/paper_ecdlp_meru_pingala_qb.tex`](paper/paper_ecdlp_meru_pingala_qb.tex)

---

## Overview & Scientific Honesty Boundary

This repository provides a completely self-contained, zero-RNG reproducible benchmark lab and 2-page technical preprint analyzing the **Meru-Pingala ($Q_b$) hypercube formulation** for the Elliptic Curve Discrete Logarithm Problem (ECDLP), alongside an exact numerical asymptotic comparison against **Pollard's Rho / Shanks BSGS** ($2^{b/2}$) and **Liu, Zhang & Ren (23 Nov 2026)** ($2^{O(b/\sqrt{\log\log b})} = p^{o(1)}$).

> **Scientific Honesty Boundary (Explicit Limit):**
> - **Does NOT break 256-bit ECDSA (Bitcoin / Ethereum).** For uniform 256-bit keys ($k \approx 128$), the central Meru-Prastāra stratum contains $\binom{256}{128} \approx 2^{251.7}$ states — vastly larger than Pollard's Rho ($2^{128}$).
> - **Effective domain of $Q_b$:** Deterministic auditing of **low-Hamming-weight / low-entropy weak keys** ($k \ll b/2$; critical threshold $k^*(256) = 29$ below $2^{128}$) with **$O(b)$ dyadic base memory** and stateless combinadic sharding (`nashta_stratum`) for parallel CPU/GPU benchmarking.
> - **Liu, Zhang & Ren (23 Nov 2026) crossover:** Even with ideal leading constant $c = 1$, $b/\sqrt{\log_2\log_2 b} < b/2 \iff b > 2^{16} = 65{,}536\text{ bits}$. At $b = 256$ bits, $256/\sqrt{3} \approx 147.80 > 128$, so neither approach threatens standard 256-bit elliptic-curve cryptography.

---

## Mathematical Formulation

Given a non-singular elliptic curve $E(\mathbb{F}_p): y^2 \equiv x^3 + ax + b \pmod p$ ($4a^3 + 27b^2 \not\equiv 0 \pmod p$) and prime-order generator $G$ of order $n$ ($b = \lceil \log_2 n \rceil$):

$$Q = dG = \sum_{j=0}^{b-1} d_j \cdot (2^j G), \qquad \mathbf{d} = (d_0, \dots, d_{b-1}) \in Q_b = \{0,1\}^b$$

- **Dyadic precomputed base:** $\mathcal{B} = \{2^0 G, 2^1 G, \dots, 2^{b-1} G\}$ ($O(b)$ stored EC points, $b-1$ initial doublings).
- **Uddishta (rank) / Nashta (unrank):** Exact zero-RNG bijections over full $Q_b$ ($r(\mathbf{d}) = \sum d_j 2^j$, $d_j = \lfloor d / 2^j \rfloor \bmod 2$) and over fixed Hamming strata $S_k$ via combinadics $r = \sum_{i=1}^{k} \binom{c_i}{i}$.
- **Meru-Prastāra stratification:** $Q_b = \bigsqcup_{k=0}^{b} S_k$ with $|S_k| = \binom{b}{k}$ and $\sum_{k=0}^{b} \binom{b}{k} = 2^b$.

---

## Verified Benchmark Results (`b in {16, 20, 24}`, `k in {1, 2, 3}`)

All three test curves are unconditionally certified prime-order short-Weierstrass curves ($a=0$, `secp256k1` family) via deterministic Miller-Rabin primality + Lagrange + Hasse's theorem:
- `E16_Koblitz_p65521`: $y^2 \equiv x^3 + 17 \pmod{65521}$, $n = 65{,}353$
- `E20_Koblitz_p1048423`: $y^2 \equiv x^3 + 6 \pmod{1048423}$, $n = 1{,}046{,}701$
- `E24_secp_family_p16777213`: $y^2 \equiv x^3 + 7 \pmod{16777213}$, $n = 16{,}770{,}451$

| $b$ | $k$ | Secret $d$ | Meru $Q_b$ Ops | BSGS Ops | Op Reduction | $Q_b$ Mem (pts) | BSGS Mem (pts) | Mem Reduction |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 16 | 1 | `8,192` | `15` | `286` | **19.07×** | `16` | `256` | **16.0×** |
| 16 | 2 | `16,400` | `79` | `319` | **4.04×** | `16` | `256` | **16.0×** |
| 16 | 3 | `16,900` | `427` | `321` | `0.75×` | `16` | `256` | **16.0×** |
| 20 | 1 | `131,072` | `19` | `1,150` | **60.53×** | `20` | `1,024` | **51.2×** |
| 20 | 2 | `262,176` | `117` | `1,279` | **10.93×** | `20` | `1,024` | **51.2×** |
| 20 | 3 | `264,200` | `819` | `1,281` | **1.56×** | `20` | `1,024` | **51.2×** |
| 24 | 1 | `2,097,152` | `23` | `4,606` | **200.26×** | `24` | `4,096` | **170.7×** |
| 24 | 2 | `4,194,432` | `178` | `5,119` | **28.76×** | `24` | `4,096` | **170.7×** |
| 24 | 3 | `4,202,512` | `1,399` | `5,121` | **3.66×** | `24` | `4,096` | **170.7×** |
| 16 | 8* | `21,845` | `12,870*` | `340` | `0.026×` | `16` | `256` | **16.0×** |

*\*Uniform-weight honesty control ($k = b/2 = 8$): central stratum cardinality $\binom{16}{8} = 12{,}870$ exceeds BSGS ($340$ ops) by $37.9\times$, experimentally confirming that pure $Q_b$ stratification does not outperform $O(\sqrt{n})$ on full-entropy keys.*

### Asymptotic Complexity & Exact Crossover ($b = 256 \dots 131{,}072$)

| Bits $b$ | Pollard's Rho ($b/2$) | Meru $Q_b$ ($k=3$) | Meru $Q_b$ Central $\binom{b}{b/2}$ | Liu–Zhang–Ren ($c=1$) | LZR < Rho? |
|---:|---:|---:|---:|---:|:---:|
| `256` | `128.0` | `21.40` | `251.67` | `147.80` | No |
| `521` | `260.5` | `24.48` | `516.16` | `292.44` | No |
| `4,096` | `2,048.0` | `33.41` | `4,089.67` | `2,163.30` | No |
| `32,768` | `16,384.0` | `42.41` | `32,760.17` | `16,578.08` | No |
| `65,536` | `32,768.0` | `45.41` | `65,527.67` | `32,768.00` | Exact tie |
| `131,072` | `65,536.0` | `48.41` | `131,063.17` | `64,831.04` | **Yes** |

---

## Deterministic Ashta-Gate Verification Receipt

All benchmark outputs pass the fail-closed 8-aspect deterministic **Ashta-Gate** verifier (`src/verification_gate.py`) and emit a tamper-evident SHA-256 chained receipt (`results/verification_receipt.json`):

- **Verdict:** `PASS` (`weighted_mean = 0.9667`, hard gates `prithvi = 1.0`, `agni = 1.0`, `all_invariants_passed = true`)
- **Ashta-Gate Certificate SHA-256:** `eba16cda4e39c21a1b5a5d86248adfe16632e228ef7ab3712bb6738e08c36248`
- **Chained Receipt Head SHA-256:** `9c3f92f6b860e8689a2b1a5e1cf98c9a4e23432b185e32a63bec23d0d0a70ad2`

---

## Reproduce Locally (Zero External Dependencies Beyond Python + `pytest`)

```bash
# 1. Run deterministic benchmark & emit SHA-256 chained verification receipt
python3 -m src.run_benchmark

# 2. Run full verification test suite (17 tests)
pytest -v

# 3. Rebuild the verified 2-page academic PDF preprint (requires google-chrome + pdfinfo)
python3 paper/build_pdf.py
```

## Repository Layout

- `src/ec_group.py` — Exact prime-field short-Weierstrass EC arithmetic & Hasse-Lagrange prime-order certifier
- `src/meru_pingala_qb.py` — Dyadic base $\mathcal{B}$, Uddishta/Nashta bijections (binary & combinadic), Meru-Prastāra stratum search, BSGS baseline
- `src/asymptotics.py` — Exact $\log_2$ complexity curves ($b=256 \dots 131{,}072$), $b^*=65{,}536$ crossover proof, Landauer thermodynamic bound
- `src/verification_gate.py` — Fail-closed 8-aspect Ashta-Gate evaluator & SHA-256 chained receipt verifier
- `src/run_benchmark.py` — Deterministic CLI runner writing `results/benchmark_results.json` and `results/verification_receipt.json`
- `tests/test_ecdlp_qb_lab.py` — 17-test `pytest` verification suite
- `notebooks/ecdlp_meru_pingala_reporte.ipynb` — Reproducible Jupyter notebook with captured outputs
- `paper/` — LaTeX source (`paper_ecdlp_meru_pingala_qb.tex`), HTML/SVG source, builder script, and verified 2-page PDF preprint (`paper_ecdlp_meru_pingala_qb.pdf`)
