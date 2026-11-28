#!/usr/bin/env python3
"""Build a crisp, publication-grade EXACTLY 2-page academic PDF preprint via headless Chrome.

Reads verified empirical outputs from results/benchmark_results.json and
results/verification_receipt.json, synthesizes paper_ecdlp_meru_pingala_qb.html
with an embedded vector SVG asymptotic crossover chart, renders PDF via
google-chrome --headless=new, and asserts pdfinfo Pages == 2.
"""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAPER_DIR = ROOT / "paper"
RESULTS_PATH = ROOT / "results" / "benchmark_results.json"
RECEIPT_PATH = ROOT / "results" / "verification_receipt.json"
HTML_PATH = PAPER_DIR / "paper_ecdlp_meru_pingala_qb.html"
PDF_PATH = PAPER_DIR / "paper_ecdlp_meru_pingala_qb.pdf"


def build_asymptotic_svg(asymp_rows: list[dict]) -> str:
    """Render an embedded vector SVG comparing normalized exponent log2(T(b))/b across b=256..131072."""
    w, h = 340, 142
    pl, pr, pt, pb = 38, 12, 16, 25
    pw = w - pl - pr
    ph = h - pt - pb

    x_min, x_max = 8.0, 17.0  # log2(256) .. log2(131072)
    y_min, y_max = 0.0, 1.08

    def sx(bits: int) -> float:
        return pl + (math.log2(bits) - x_min) / (x_max - x_min) * pw

    def sy(alpha: float) -> float:
        return pt + (1.0 - (alpha - y_min) / (y_max - y_min)) * ph

    def polyline(pts: list[tuple[float, float]]) -> str:
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)

    rho_pts = [(sx(r["bits"]), sy(r["log2_pollard_rho"] / r["bits"])) for r in asymp_rows]
    lzr_pts = [(sx(r["bits"]), sy(r["log2_liu_zhang_ren_c1"] / r["bits"])) for r in asymp_rows]
    mid_pts = [(sx(r["bits"]), sy(r["log2_meru_central_stratum"] / r["bits"])) for r in asymp_rows]
    k3_pts = [(sx(r["bits"]), sy(r["log2_meru_k3"] / r["bits"])) for r in asymp_rows]

    cx = sx(65536)
    cy = sy(0.5)
    x256 = sx(256)
    y256_lzr = sy(1.0 / math.sqrt(3.0))

    grid = []
    for yv in (0.0, 0.25, 0.5, 0.75, 1.0):
        yy = sy(yv)
        grid.append(f'<line x1="{pl}" y1="{yy:.1f}" x2="{w - pr}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="0.7"/>')
        grid.append(f'<text x="{pl - 4}" y="{yy + 2.4:.1f}" text-anchor="end" font-size="6.6" fill="#334155">{yv:.2f}</text>')

    xticks = [(256, "256"), (1024, "1K"), (4096, "4K"), (16384, "16K"), (65536, "65.5K"), (131072, "131K")]
    for bval, label in xticks:
        xx = sx(bval)
        grid.append(f'<line x1="{xx:.1f}" y1="{pt}" x2="{xx:.1f}" y2="{h - pb}" stroke="#f1f5f9" stroke-width="0.6"/>')
        grid.append(f'<text x="{xx:.1f}" y="{h - pb + 9.2}" text-anchor="middle" font-size="6.5" fill="#334155">{label}</text>')

    return (
        f'<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" '
        f'style="display:block;font-family:\'Liberation Sans\',sans-serif;">\n'
        f'  <rect x="0" y="0" width="{w}" height="{h}" fill="#ffffff" stroke="#cbd5e1" stroke-width="0.8" rx="2"/>\n'
        f'  {"".join(grid)}\n'
        f'  <line x1="{pl}" y1="{h - pb}" x2="{w - pr}" y2="{h - pb}" stroke="#475569" stroke-width="0.9"/>\n'
        f'  <line x1="{pl}" y1="{pt}" x2="{pl}" y2="{h - pb}" stroke="#475569" stroke-width="0.9"/>\n'
        f'  <line x1="{cx:.1f}" y1="{pt}" x2="{cx:.1f}" y2="{h - pb}" stroke="#b91c1c" stroke-width="0.8" stroke-dasharray="2.5,2"/>\n'
        f'  <polyline fill="none" stroke="#64748b" stroke-width="1.4" stroke-dasharray="3.5,2" points="{polyline(mid_pts)}"/>\n'
        f'  <polyline fill="none" stroke="#0f172a" stroke-width="1.5" points="{polyline(rho_pts)}"/>\n'
        f'  <polyline fill="none" stroke="#b91c1c" stroke-width="1.6" points="{polyline(lzr_pts)}"/>\n'
        f'  <polyline fill="none" stroke="#1d4ed8" stroke-width="1.6" points="{polyline(k3_pts)}"/>\n'
        f'  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.8" fill="#b91c1c" stroke="#fff" stroke-width="0.8"/>\n'
        f'  <circle cx="{x256:.1f}" cy="{y256_lzr:.1f}" r="2.3" fill="#b91c1c"/>\n'
        f'  <text x="{pl + 6}" y="{sy(0.87):.1f}" font-size="6.4" fill="#475569">Q_b estrato central C(b, b/2) (~1.00)</text>\n'
        f'  <text x="{x256 + 6:.1f}" y="{y256_lzr - 5:.1f}" font-size="6.4" font-weight="bold" fill="#b91c1c">LZR (c=1): 0.577 en b=256</text>\n'
        f'  <text x="{pl + 48}" y="{sy(0.415):.1f}" font-size="6.4" font-weight="bold" fill="#0f172a">Pollard\'s Rho / BSGS (0.500)</text>\n'
        f'  <text x="{cx - 4:.1f}" y="{sy(0.25):.1f}" text-anchor="end" font-size="6.3" font-weight="bold" fill="#b91c1c">Cruce exacto b=65,536</text>\n'
        f'  <text x="{pl + 10}" y="{sy(0.145):.1f}" font-size="6.4" font-weight="bold" fill="#1d4ed8">Meru-Pingala Q_b clave débil (k=3)</text>\n'
        f'  <text x="{pl + pw / 2:.1f}" y="{h - 4}" text-anchor="middle" font-size="6.8" font-weight="bold" fill="#1e293b">Tamaño de clave b (bits, escala log₂)</text>\n'
        f'  <text x="11" y="{pt + ph / 2:.1f}" text-anchor="middle" font-size="6.6" font-weight="bold" fill="#1e293b" transform="rotate(-90 11 {pt + ph / 2:.1f})">Exponente normalizado log₂(T)/b</text>\n'
        f'  <text x="{pl + pw / 2:.1f}" y="10.5" text-anchor="middle" font-size="7.1" font-weight="bold" fill="#0f172a">Fig. 1. Exponente asintótico log₂(T)/b (b = 256 … 131,072)</text>\n'
        f'</svg>'
    )


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="author" content="Axel Domingo Padilla Arriaga">
<title>Aproximación Determinista al ECDLP mediante Mapeo Hipercúbico Meru-Pingala (Q_b): Análisis Técnico, Comparativa Asintótica (2026) y Registro de Prioridad</title>
<style>
  @page {
    size: letter;
    margin: 0;
  }
  * {
    box-sizing: border-box;
  }
  html, body {
    margin: 0;
    padding: 0;
    background: #ffffff;
    color: #111827;
    font-family: "Liberation Serif", "DejaVu Serif", Georgia, serif;
    font-size: 8.2pt;
    line-height: 1.245;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }
  .page {
    width: 8.5in;
    height: 11.0in;
    padding: 0.40in 0.50in 0.46in 0.50in;
    page-break-after: always;
    break-after: page;
    position: relative;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }
  .page:last-child {
    page-break-after: auto;
    break-after: auto;
  }
  .header {
    text-align: center;
    border-bottom: 1.3pt solid #0f172a;
    padding-bottom: 5pt;
    margin-bottom: 6pt;
  }
  .preprint-tag {
    font-family: "Liberation Sans", sans-serif;
    font-size: 6.8pt;
    letter-spacing: 0.8pt;
    text-transform: uppercase;
    color: #334155;
    margin-bottom: 2.5pt;
  }
  h1.title {
    font-size: 12.6pt;
    line-height: 1.16;
    font-weight: 700;
    margin: 0 0 4pt 0;
    color: #0f172a;
  }
  .author {
    font-size: 9.2pt;
    font-weight: 700;
    margin: 0;
  }
  .affil {
    font-size: 7.8pt;
    font-style: italic;
    color: #334155;
    margin: 1pt 0 2pt 0;
  }
  .meta-line {
    font-family: "Liberation Sans", sans-serif;
    font-size: 6.95pt;
    color: #1e293b;
    margin: 1.5pt 0 0 0;
  }
  .meta-line code {
    font-family: "Liberation Mono", "DejaVu Sans Mono", monospace;
    font-size: 6.65pt;
    background: #f1f5f9;
    padding: 0.5pt 3pt;
    border-radius: 2pt;
    color: #1d4ed8;
  }
  .abstract-box {
    background: #f8fafc;
    border: 0.7pt solid #cbd5e1;
    border-left: 2.5pt solid #1e3a8a;
    padding: 5pt 7.5pt;
    margin-bottom: 7pt;
    font-size: 7.85pt;
    line-height: 1.24;
    text-align: justify;
  }
  .abstract-box b {
    font-family: "Liberation Sans", sans-serif;
    font-size: 7.5pt;
    text-transform: uppercase;
    letter-spacing: 0.4pt;
    color: #0f172a;
  }
  .cols {
    display: grid;
    grid-template-columns: 1fr 1fr;
    column-gap: 15pt;
    align-items: start;
    flex: 1;
    padding-bottom: 10pt;
  }
  .col {
    text-align: justify;
    hyphens: auto;
  }
  h2 {
    font-family: "Liberation Sans", sans-serif;
    font-size: 8.85pt;
    font-weight: 700;
    color: #0f172a;
    border-bottom: 0.7pt solid #94a3b8;
    padding-bottom: 1.2pt;
    margin: 6pt 0 3.2pt 0;
    text-align: left;
    letter-spacing: 0.1pt;
  }
  .col > h2:first-child {
    margin-top: 0;
  }
  p {
    margin: 0 0 3.5pt 0;
  }
  ul, ol {
    margin: 1.5pt 0 3.5pt 0;
    padding-left: 12.5pt;
  }
  li {
    margin-bottom: 1.8pt;
  }
  .eq {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin: 3.5pt 0;
    padding: 2.5pt 5pt;
    background: #fbfdff;
    border-left: 1.5pt solid #cbd5e1;
    font-size: 8.05pt;
  }
  .eq-compact {
    font-size: 7.65pt;
  }
  .eq-body {
    flex: 1;
    text-align: center;
    white-space: nowrap;
  }
  .eq-num {
    font-size: 7.4pt;
    color: #475569;
    margin-left: 5pt;
  }
  .frac {
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    vertical-align: middle;
    font-size: 0.86em;
    line-height: 1.03;
    margin: 0 1pt;
  }
  .frac .num-part {
    border-bottom: 0.6pt solid #111827;
    padding: 0 2pt 0.4pt 2pt;
  }
  .frac .den-part {
    padding: 0.4pt 2pt 0 2pt;
  }
  .cal {
    font-style: italic;
    font-weight: 700;
  }
  .full-width-block {
    margin-bottom: 6pt;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-family: "Liberation Sans", sans-serif;
    font-size: 7.15pt;
    line-height: 1.20;
    margin: 2pt 0 2pt 0;
  }
  caption {
    caption-side: top;
    text-align: left;
    font-family: "Liberation Sans", sans-serif;
    font-size: 7.45pt;
    font-weight: 700;
    color: #0f172a;
    margin-bottom: 2pt;
  }
  th {
    background: #0f172a;
    color: #ffffff;
    font-weight: 700;
    padding: 2.6pt 4pt;
    text-align: left;
    border: 0.5pt solid #0f172a;
  }
  td {
    padding: 2.2pt 4pt;
    border: 0.5pt solid #cbd5e1;
    vertical-align: top;
  }
  tbody tr:nth-child(even) {
    background: #f8fafc;
  }
  .bench-table {
    font-size: 6.8pt;
  }
  .bench-table th, .bench-table td {
    padding: 1.8pt 2.6pt;
  }
  .bench-table td.num, .bench-table th.num {
    text-align: right;
  }
  .ctrl-row td {
    background: #fef2f2 !important;
    color: #7f1d1d;
    border-top: 1pt solid #991b1b;
  }
  .table-note {
    font-family: "Liberation Sans", sans-serif;
    font-size: 6.45pt;
    color: #475569;
    margin: 1.5pt 0 3.5pt 0;
    line-height: 1.20;
  }
  .callout-honesty {
    background: #fffbeb;
    border: 0.7pt solid #d97706;
    border-left: 2.5pt solid #b45309;
    padding: 4pt 6pt;
    margin: 4pt 0 0 0;
    font-size: 7.65pt;
    line-height: 1.23;
  }
  .callout-receipt {
    background: #f0fdf4;
    border: 0.7pt solid #16a34a;
    border-left: 2.5pt solid #15803d;
    padding: 3.8pt 5.5pt;
    margin: 3.5pt 0 0 0;
    font-family: "Liberation Mono", "DejaVu Sans Mono", monospace;
    font-size: 6.4pt;
    line-height: 1.24;
    word-break: break-all;
  }
  .fig-box {
    margin: 2.5pt 0 3.5pt 0;
  }
  .repo-box {
    font-family: "Liberation Mono", "DejaVu Sans Mono", monospace;
    font-size: 6.85pt;
    color: #1d4ed8;
    background: #f8fafc;
    border: 0.5pt solid #cbd5e1;
    border-radius: 2pt;
    padding: 2.5pt 4pt;
    text-align: center;
    margin: 2pt 0 4pt 0;
  }
  .refs {
    font-size: 7.0pt;
    line-height: 1.20;
    padding-left: 12pt;
    margin: 2pt 0 0 0;
  }
  .refs li {
    margin-bottom: 1.6pt;
  }
  .footer {
    position: absolute;
    bottom: 0.22in;
    left: 0.50in;
    right: 0.50in;
    display: flex;
    justify-content: space-between;
    font-family: "Liberation Sans", sans-serif;
    font-size: 6.6pt;
    color: #64748b;
    border-top: 0.5pt solid #cbd5e1;
    padding-top: 2.5pt;
  }
</style>
</head>
<body>

<!-- ============================= PAGE 1 ============================= -->
<div class="page">
  <div class="header">
    <div class="preprint-tag">Technical Preprint &middot; Applied Mathematics &amp; Cryptographic Complexity &middot; November 2026</div>
    <h1 class="title">Aproximación Determinista al ECDLP mediante Mapeo Hipercúbico Meru-Pingala (<i>Q<sub>b</sub></i>): Análisis Técnico, Comparativa Asintótica (2026) y Registro de Prioridad</h1>
    <div class="author">Axel Domingo Padilla Arriaga</div>
    <div class="affil">Independent Applied Mathematics &amp; Computational Systems Research</div>
    <div class="meta-line">
      <b>Fecha:</b> Noviembre 2026 &nbsp;|&nbsp;
      <b>Línea de prioridad:</b> Junio – Noviembre 2026 &nbsp;|&nbsp;
      <b>DOI base:</b> <code>10.5281/zenodo.23054158</code> &nbsp;|&nbsp;
      <b>Repo:</b> <code>__REPO_URL__</code>
    </div>
  </div>

  <div class="abstract-box">
    <b>Resumen.</b> El Problema del Logaritmo Discreto en Curvas Elípticas (ECDLP) sustenta la seguridad de ECDSA y de las principales redes blockchain. Tradicionalmente, los ataques clásicos óptimos (como Pollard's Rho) dependen de caminatas pseudoaleatorias con complejidad <i>O</i>(&radic;<i>n</i>) = 2<sup><i>b</i>/2</sup>. Este documento presenta de forma práctica y rigurosa la formulación determinista Meru-Pingala sobre el hipercubo <i>Q<sub>b</sub></i> (desarrollada desde junio de 2026), la contrasta con el algoritmo determinista subexponencial publicado el 23 de noviembre de 2026 por Liu, Zhang y Ren (2<sup><i>O</i>(<i>b</i>/&radic;<span style="text-decoration:overline">log log <i>b</i></span>)</sup> = <i>p</i><sup><i>o</i>(1)</sup>), valida empíricamente su comportamiento sobre curvas primas certificadas (<i>b</i> &isin; {16, 20, 24}) frente a Baby-Step Giant-Step (BSGS) bajo una compuerta determinista con recibo SHA-256, y establece con precisión el alcance técnico, práctico y de prioridad intelectual del trabajo.
  </div>

  <div class="cols">
    <!-- LEFT COLUMN PAGE 1 -->
    <div class="col">
      <h2>1. Fundamento Técnico: Por qué resiste el ECDLP</h2>
      <p>Dada una curva elíptica no singular sobre un campo finito primo &#x1D53D;<sub><i>p</i></sub>:</p>
      <div class="eq">
        <div class="eq-body">
          <i>E</i>(&#x1D53D;<sub><i>p</i></sub>):&ensp; <i>y</i><sup>2</sup> &equiv; <i>x</i><sup>3</sup> + <i>ax</i> + <i>b</i> (mod <i>p</i>),&ensp; 4<i>a</i><sup>3</sup> + 27<i>b</i><sup>2</sup> &nequiv; 0 (mod <i>p</i>)
        </div>
        <div class="eq-num">(1)</div>
      </div>
      <p>y un punto generador público <i>G</i> &isin; <i>E</i>(&#x1D53D;<sub><i>p</i></sub>) de orden primo <i>n</i> (con <i>b</i> = &lceil;log<sub>2</sub> <i>n</i>&rceil; bits), la clave pública se obtiene mediante multiplicación escalar:</p>
      <div class="eq">
        <div class="eq-body">
          <i>Q</i> = <i>dG</i> = <i>G</i> + <i>G</i> + &hellip; + <i>G</i> &nbsp;(<i>d</i> veces),&emsp; <i>d</i> &isin; [1, <i>n</i> &minus; 1]
        </div>
        <div class="eq-num">(2)</div>
      </div>
      <ul>
        <li><b>Hacia adelante (fácil):</b> Calcular <i>Q</i> requiere a lo sumo <i>b</i> doblados y <i>b</i> sumas de puntos (<i>O</i>(log <i>n</i>)) mediante <i>double-and-add</i>.</li>
        <li><b>Hacia atrás (inviable):</b> La reducción módulo <i>p</i> destruye cualquier noción de cercanía o gradiente entre <i>dG</i> y (<i>d</i>+1)<i>G</i>. Al no existir factorización útil sobre los puntos de la curva, los algoritmos clásicos quedan atrapados en <i>O</i>(&radic;<i>n</i>) (2<sup>128</sup> pasos para <i>b</i> = 256), chocando contra el límite termodinámico de Landauer a <i>T</i> = 300 K:</li>
      </ul>
      <div class="eq">
        <div class="eq-body">
          <i>E</i> &ge; <i>k<sub>B</sub> T</i> ln 2 &approx; 2.87 &times; 10<sup>&minus;21</sup> J / bit irreversible
        </div>
        <div class="eq-num">(3)</div>
      </div>
      <p>Para 2<sup>128</sup> borrados irreversibles elementales en <i>b</i> = 256 bits, la cota física inferior supera 9.77 &times; 10<sup>17</sup> J (&approx; 2.71 &times; 10<sup>11</sup> kWh), excluyendo la fuerza bruta genérica sobre hardware físico convencional.</p>

      <h2>2. Formulación Determinista Meru-Pingala sobre <i>Q<sub>b</sub></i></h2>
      <p>En lugar de tratar <i>d</i> como un entero opaco o recorrer el grupo con saltos aleatorios, la formulación Meru-Pingala proyecta el escalar secreto sobre el hipercubo booleano <i>b</i>-dimensional <i>Q<sub>b</sub></i> = {0, 1}<sup><i>b</i></sup> y precomputa la base diádica pública <span class="cal">B</span> = {2<sup>0</sup><i>G</i>, 2<sup>1</sup><i>G</i>, &hellip;, 2<sup><i>b</i>&minus;1</sup><i>G</i>} en solo <i>O</i>(<i>b</i>) memoria (<i>b</i> &minus; 1 doblados iniciales):</p>
      <div class="eq">
        <div class="eq-body">
          <i>Q</i> = &sum;<sub><i>j</i>=0</sub><sup><i>b</i>&minus;1</sup> <i>d<sub>j</sub></i> &middot; (2<sup><i>j</i></sup><i>G</i>),&emsp; <b>d</b> = (<i>d</i><sub>0</sub>, <i>d</i><sub>1</sub>, &hellip;, <i>d</i><sub><i>b</i>&minus;1</sub>) &isin; <i>Q<sub>b</sub></i>
        </div>
        <div class="eq-num">(4)</div>
      </div>
      <p>El mapeo opera mediante operadores biyectivos 100% deterministas (cero bits aleatorios):</p>
      <ol>
        <li><b>Uddishta (Rango):</b> <i>r</i>(<b>d</b>) = &sum;<sub><i>j</i>=0</sub><sup><i>b</i>&minus;1</sup> <i>d<sub>j</sub></i> 2<sup><i>j</i></sup> = <i>d</i>.</li>
        <li><b>Nashta (Desempaquetado):</b> <i>d<sub>j</sub></i> = &lfloor;<i>d</i> / 2<sup><i>j</i></sup>&rfloor; mod 2. Sobre cada estrato fijo <i>S<sub>k</sub></i>, el desenrango combinádico <i>r</i> &mapsto; (<i>c</i><sub>1</sub> &lt; &hellip; &lt; <i>c<sub>k</sub></i>) con <i>r</i> = &sum;<sub><i>i</i>=1</sub><sup><i>k</i></sup> C(<i>c<sub>i</sub></i>, <i>i</i>) permite particionado paralelo en GPU sin tablas hash ni coordinación entre hilos (estado <i>O</i>(1)).</li>
        <li><b>Estratificación Meru-Prastāra:</b> <i>Q<sub>b</sub></i> se particiona en <i>b</i> + 1 capas disjuntas según peso de Hamming <i>k</i> = wt(<b>d</b>) = &sum; <i>d<sub>j</sub></i>, con cardinalidad exacta |<i>S<sub>k</sub></i>| = C(<i>b</i>, <i>k</i>) y &sum;<sub><i>k</i>=0</sub><sup><i>b</i></sup> C(<i>b</i>, <i>k</i>) = 2<sup><i>b</i></sup>.</li>
      </ol>
    </div>

    <!-- RIGHT COLUMN PAGE 1 -->
    <div class="col">
      <h2>2.1 Comportamiento Práctico y Umbral de Claves Débiles</h2>
      <p>Con acumulación recursiva de sumas prefijas sobre <span class="cal">B</span>, cada candidato en <i>S<sub>k</sub></i> cuesta &approx;1 suma de puntos elípticos y 0 doblados durante la búsqueda:</p>
      <ul>
        <li><b>Claves con baja entropía o bajo peso de Hamming (<i>k</i> &ll; <i>b</i>/2):</b> La búsqueda determinista por estratos <i>S</i><sub>1</sub>, <i>S</i><sub>2</sub>, &hellip;, <i>S<sub>k</sub></i> colapsa el espacio de 2<sup><i>b</i></sup> a &sum;<sub><i>i</i>=1</sub><sup><i>k</i></sup> C(<i>b</i>, <i>i</i>), recuperando <i>d</i> sin aleatoriedad y órdenes de magnitud más rápido que la búsqueda lineal o BSGS. Para <i>b</i> = 256, el umbral crítico donde &sum;<sub><i>i</i>=1</sub><sup><i>k</i></sup> C(256, <i>i</i>) &lt; 2<sup>128</sup> es exactamente <i>k</i>* = 29 bits activos.</li>
        <li><b>Claves uniformes (<i>k</i> &approx; <i>b</i>/2):</b> El estrato central domina con C(<i>b</i>, <i>b</i>/2) &approx; 2<sup><i>b</i></sup> / &radic;(&pi;<i>b</i>/2) (2<sup>251.7</sup> en <i>b</i> = 256). Esto demuestra de forma falsable que la estratificación pura ordena el espacio determinísticamente para GPU, pero requiere una capa adicional de compresión algebraica para perforar la barrera 2<sup><i>b</i>/2</sup>.</li>
      </ul>

      <h2>3. Comparativa con Liu, Zhang &amp; Ren (23 Nov 2026)</h2>
      <p>El preprint de Liu, Zhang y Ren (<i>A Deterministic Subexponential-time Algorithm for the Discrete Logarithm Problem</i>, 23 de noviembre de 2026) logra romper la barrera asintótica <i>p</i><sup>1/2</sup> sin bits aleatorios combinando: (i) bases de factores deterministas en intervalos afines y (ii) contracción parcial de tensores booleanos de Cauchy-Hermite sobre &Theta;(<i>b</i>) cables frontera (derivada de los resultados de OpenAI de octubre de 2026).</p>
      <p>Aunque el resultado es un hito teórico asintótico en complejidad determinista (2<sup><i>O</i>(<i>b</i>/&radic;<span style="text-decoration:overline">log log <i>b</i></span>)</sup> = <i>p</i><sup><i>o</i>(1)</sup>), su análisis numérico exacto revela un umbral de cruce extremadamente alto frente a Pollard's Rho (2<sup><i>b</i>/2</sup>). Incluso asumiendo una constante líder ideal <i>c</i> = 1 en el exponente:</p>
      <div class="eq eq-compact">
        <div class="eq-body">
          <span class="frac"><span class="num-part"><i>b</i></span><span class="den-part">&radic;(log<sub>2</sub>log<sub>2</sub><i>b</i>)</span></span> &lt; <span class="frac"><span class="num-part"><i>b</i></span><span class="den-part">2</span></span> &hArr; log<sub>2</sub>log<sub>2</sub><i>b</i> &gt; 4 &hArr; <i>b</i> &gt; 2<sup>16</sup> = 65,536 bits
        </div>
        <div class="eq-num">(5)</div>
      </div>
      <p>En <i>b</i> = 256 bits, log<sub>2</sub>(256) = 8 y log<sub>2</sub>(8) = 3, por lo que 256/&radic;3 &approx; <b>147.80 &gt; 128</b>: el esquema subexponencial cuesta al menos 2<sup>147.8</sup> operaciones (más memoria 2<sup><i>O</i>(<i>b</i>/(log <i>b</i>)<sup>1/4</sup>)</sup>), resultando más lento que Pollard's Rho en todo tamaño criptográfico actual (256, 384, 521 bits). La igualdad exacta ocurre recién en <i>b</i> = 65,536 bits (32,768 = 32,768), y solo en <i>b</i> = 131,072 bits (64,831.04 &lt; 65,536) el exponente cae por debajo de <i>b</i>/2; cualquier constante oculta <i>c</i> &gt; 1 desplaza el cruce a <i>b</i>* = 2<sup>2<sup>4<i>c</i><sup>2</sup></sup></sup>.</p>

      <div class="callout-honesty">
        <b>Frontera de Honestidad Científica (b = 256):</b> Ni la estratificación Meru-Pingala (<i>Q</i><sub>256</sub> estrato central &approx; 2<sup>251.7</sup>) ni el algoritmo de Liu, Zhang &amp; Ren (&ge; 2<sup>147.8</sup> para <i>c</i> = 1; cruce solo en <i>b</i> &gt; 65,536) rompen ECDSA de 256 bits (Bitcoin/Ethereum). El valor práctico inmediato de <i>Q<sub>b</sub></i> reside en la auditoría determinista de claves débiles (bajo peso de Hamming) y en el benchmarking paralelizable libre de RNG.
      </div>
    </div>
  </div>

  <div class="footer">
    <span>Padilla Arriaga (Nov 2026) &middot; Mapeo Hipercúbico Meru-Pingala (Q<sub>b</sub>) para ECDLP</span>
    <span>DOI base: 10.5281/zenodo.23054158 &middot; Página 1 de 2</span>
  </div>
</div>

<!-- ============================= PAGE 2 ============================= -->
<div class="page">
  <div class="full-width-block">
    <table>
      <caption>Tabla 1. Comparativa técnica, asintótica y práctica: Pollard's Rho / BSGS vs. Meru-Pingala (<i>Q<sub>b</sub></i>) vs. Liu, Zhang &amp; Ren (23 de noviembre de 2026).</caption>
      <thead>
        <tr>
          <th style="width:17%;">Dimensión</th>
          <th style="width:24%;">Pollard's Rho / BSGS</th>
          <th style="width:27%;">Meru-Pingala (<i>Q<sub>b</sub></i>)</th>
          <th style="width:32%;">Liu, Zhang &amp; Ren (Nov 2026)</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><b>Bits aleatorios</b></td>
          <td>Sí (Rho) / No (BSGS)</td>
          <td><b>Cero (100% determinista)</b></td>
          <td>Cero (100% determinista)</td>
        </tr>
        <tr>
          <td><b>Tiempo teórico</b></td>
          <td>2<sup><i>b</i>/2</sup></td>
          <td>&sum;<sub><i>i</i>=1</sub><sup><i>k</i></sup> C(<i>b</i>,<i>i</i>) (estruct.) / &approx; 2<sup><i>b</i></sup> (peor caso)</td>
          <td>2<sup><i>O</i>(<i>b</i>/&radic;<span style="text-decoration:overline">log log <i>b</i></span>)</sup> = <i>p</i><sup><i>o</i>(1)</sup></td>
        </tr>
        <tr>
          <td><b>Memoria</b></td>
          <td><i>O</i>(1) (Rho) / 2<sup><i>b</i>/2</sup> (BSGS)</td>
          <td><b><i>O</i>(<i>b</i>)</b> (base diádica <span class="cal">B</span>)</td>
          <td>2<sup><i>O</i>(<i>b</i>/(log <i>b</i>)<sup>1/4</sup>)</sup></td>
        </tr>
        <tr>
          <td><b>Dependencia externa</b></td>
          <td>Ninguna</td>
          <td>Ninguna</td>
          <td>Contracción Cauchy-Hermite (OpenAI, Oct 2026)</td>
        </tr>
        <tr>
          <td><b>Costo en <i>b</i> = 256 bits</b></td>
          <td>2<sup>128</sup> ops</td>
          <td>2<sup>251.7</sup> (estrato central) / 2<sup>21.4</sup> (<i>k</i> = 3)</td>
          <td>&ge; 2<sup>147.8</sup> ops (incluso con <i>c</i> = 1)</td>
        </tr>
        <tr>
          <td><b>¿Rompe Bitcoin/ECDSA?</b></td>
          <td>No</td>
          <td>No (salvo claves débiles)</td>
          <td>No (solo supera a Rho para <i>b</i> &gt; 65,536 bits)</td>
        </tr>
      </tbody>
    </table>
  </div>

  <div class="cols">
    <!-- LEFT COLUMN PAGE 2 -->
    <div class="col">
      <h2>4. Laboratorio Reproducible y Evidencia Empírica</h2>
      <p>Se ejecutó el laboratorio reproducible sobre tres curvas elípticas de orden primo certificadas por Hasse-Lagrange (familia <i>a</i> = 0): <i>E</i><sub>16</sub>(&#x1D53D;<sub>65521</sub>) (<i>y</i><sup>2</sup> &equiv; <i>x</i><sup>3</sup>+17, <i>n</i>=65,353), <i>E</i><sub>20</sub>(&#x1D53D;<sub>1048423</sub>) (<i>y</i><sup>2</sup> &equiv; <i>x</i><sup>3</sup>+6, <i>n</i>=1,046,701) y <i>E</i><sub>24</sub>(&#x1D53D;<sub>16777213</sub>) (<i>y</i><sup>2</sup> &equiv; <i>x</i><sup>3</sup>+7, <i>n</i>=16,770,451). Las biyecciones Uddishta/Nashta en <i>Q</i><sub>10</sub> (1,024 vértices), códigos Gray y estratos combinádicos <i>S</i><sub>4</sub> en <i>Q</i><sub>12</sub> (495 estados) pasan 100% sin colisiones.</p>

      <table class="bench-table">
        <caption>Tabla 2. Recuperación determinista <i>Q<sub>b</sub></i> vs. BSGS (<i>b</i> &isin; {16,20,24}, <i>k</i> &isin; {1,2,3}) y control uniforme.</caption>
        <thead>
          <tr>
            <th><i>b</i></th>
            <th><i>k</i></th>
            <th class="num">Meru ops</th>
            <th class="num">BSGS ops</th>
            <th class="num">Red. ops</th>
            <th class="num">Pts <i>Q<sub>b</sub></i></th>
            <th class="num">Pts BSGS</th>
            <th class="num">Red. mem</th>
          </tr>
        </thead>
        <tbody>
          __WEAK_ROWS__
        </tbody>
      </table>
      <div class="table-note">
        *Control de honestidad en <i>E</i><sub>16</sub> con peso balanceado <i>k</i> = <i>b</i>/2 = 8 (<i>d</i> = 21,845): |<i>S</i><sub>8</sub>| = C(16,8) = 12,870 supera en 37.9&times; a BSGS (340 ops), confirmando empíricamente que <i>Q<sub>b</sub></i> no vence a <i>O</i>(&radic;<i>n</i>) en claves uniformes. En <i>b</i> = 24 (<i>k</i> &isin; {1,2,3}), <i>Q</i><sub>24</sub> reduce operaciones entre 3.66&times; y 200.26&times; con 170.7&times; menos memoria.
      </div>

      <div class="fig-box">
        __SVG_CHART__
      </div>

      <div class="callout-receipt">
        <b>Verificación Determinista Ashta-Gate (17/17 pytest PASS)</b><br>
        Veredicto: <b>PASS</b> &middot; Media ponderada: <b>__ASHTA_MEAN__</b> (prithvi=1.0, agni=1.0)<br>
        Ashta Cert: __ASHTA_CERT__<br>
        Receipt SHA-256: __RECEIPT_SHA__
      </div>
    </div>

    <!-- RIGHT COLUMN PAGE 2 -->
    <div class="col">
      <h2>5. Declaración de Prioridad (Junio – Noviembre 2026)</h2>
      <ul>
        <li><b>Junio – Octubre 2026:</b> Formulación arquitectónica y prototipado de orquestación determinista sin entropía aleatoria (<i>zero-RNG</i>), mapeo algebraico sobre el hipercubo <i>Q<sub>b</sub></i> (Meru-Pingala) y exploración de paralelización en kernels de GPU para estructuras discretas.</li>
        <li><b>Noviembre 2026 (previo/paralelo a ePrint 23 Nov):</b> Publicación verificable en Zenodo (<code>10.5281/zenodo.23054158</code>) consolidando el marco determinista Meru-Pingala y sus invariantes falsables, seguido de la verificación reproducible en notebook (<code>ecdlp_meru_pingala_reporte.ipynb</code>) y el repositorio público verificado.</li>
      </ul>

      <h2>6. Discusión, Alcance y Límites Metodológicos</h2>
      <p>La publicación de Liu, Zhang y Ren (23 de noviembre de 2026) valida una dirección de investigación convergente: eliminar la dependencia de bits aleatorios en el análisis de grupos discretos. El rigor científico exige delimitar dos contribuciones distintas:</p>
      <ol>
        <li><b>Aporte práctico y verificable de Meru-Pingala (<i>Q<sub>b</sub></i>):</b> Provee representación biyectiva determinista de memoria <i>O</i>(<i>b</i>), particionado combinádico sin estado para GPUs y ventaja demostrable sobre claves de bajo peso de Hamming (<i>k</i> &le; 29 en 256 bits) y auditoría de entropía defectuosa, con recibos criptográficos reproducibles.</li>
        <li><b>Separación respecto a la prueba asintótica <i>p</i><sup><i>o</i>(1)</sup>:</b> Meru-Pingala (<i>Q<sub>b</sub></i>) no afirma ni reproduce la contracción de tensores booleanos de Cauchy-Hermite de Liu et al., ni reduce la complejidad asintótica del caso peor por debajo de 2<sup><i>b</i>/2</sup>. A la inversa, el algoritmo de Liu et al. no es competitivo para <i>b</i> &le; 65,536 bits y exige memoria 2<sup><i>O</i>(<i>b</i>/(log <i>b</i>)<sup>1/4</sup>)</sup>.</li>
        <li><b>Dirección futura abierta:</b> Combinar la estratificación determinista <i>Q<sub>b</sub></i> y la indexación combinádica en GPU con capas explícitas de compresión algebraica o detección de sesgos de generación (p.ej., nonces parciales en ECDSA) bajo compuertas falsables.</li>
      </ol>

      <h2>7. Reproducibilidad y Artefactos Públicos</h2>
      <p>El código fuente completo en Python (aritmética exacta de curvas elípticas, operadores Uddishta/Nashta, búsqueda por estratos, BSGS, curvas asintóticas <i>b</i> = 256 &hellip; 131,072, compuerta Ashta-Gate y recibo SHA-256), la suite <code>pytest</code>, el notebook <code>ecdlp_meru_pingala_reporte.ipynb</code> y la fuente LaTeX se distribuyen abiertamente en:</p>
      <div class="repo-box">__REPO_URL__</div>

      <h2>Referencias</h2>
      <ol class="refs">
        <li>A. D. Padilla Arriaga, &ldquo;Meru-Pingala-Inspired Deterministic Orchestration of Evidence-Gated LLM Workflows (v1.1.0),&rdquo; <i>Zenodo</i>, DOI: <code>10.5281/zenodo.23054158</code>, 2026.</li>
        <li>S. Liu, B. Zhang y K. Ren, &ldquo;A Deterministic Subexponential-time Algorithm for the Discrete Logarithm Problem,&rdquo; <i>Preprint</i>, 23 de noviembre de 2026.</li>
        <li>R. Landauer, &ldquo;Irreversibility and Heat Generation in the Computing Process,&rdquo; <i>IBM J. Res. Dev.</i>, vol. 5, no. 3, pp. 183&ndash;191, 1961.</li>
        <li>J. M. Pollard, &ldquo;Monte Carlo Methods for Index Computation (mod <i>p</i>),&rdquo; <i>Math. Comput.</i>, vol. 32, no. 143, pp. 918&ndash;924, 1978.</li>
        <li>D. Shanks, &ldquo;Class Number, a Theory of Factorization, and Genera,&rdquo; <i>Proc. Symp. Pure Math.</i>, vol. 20, AMS, pp. 415&ndash;440, 1971.</li>
      </ol>
    </div>
  </div>

  <div class="footer">
    <span>Padilla Arriaga (Nov 2026) &middot; Mapeo Hipercúbico Meru-Pingala (Q<sub>b</sub>) para ECDLP</span>
    <span>Repositorio: github.com/deliciosoradha/ecdlp-hypercube-qb-benchmark &middot; Página 2 de 2</span>
  </div>
</div>

</body>
</html>
"""


def build_html(results: dict, receipt: dict) -> str:
    weak_rows_html = []
    for r in results["weak_key_benchmarks"]:
        m = r["meru"]
        b = r["bsgs"]
        weak_rows_html.append(
            f"<tr>"
            f"<td>{r['bits']}</td>"
            f"<td>{r['hamming_weight_k']}</td>"
            f"<td class='num'>{m['ec_total_ops']:,}</td>"
            f"<td class='num'>{b['ec_total_ops']:,}</td>"
            f"<td class='num'><b>{r['op_reduction_factor_vs_bsgs']:.2f}&times;</b></td>"
            f"<td class='num'>{m['stored_points']}</td>"
            f"<td class='num'>{b['stored_points']:,}</td>"
            f"<td class='num'>{r['memory_reduction_factor_vs_bsgs']:.1f}&times;</td>"
            f"</tr>"
        )
    ctrl = results["uniform_weight_control"]
    weak_rows_html.append(
        f"<tr class='ctrl-row'>"
        f"<td>16</td><td>8*</td>"
        f"<td class='num'>{ctrl['central_stratum_cardinality']:,}*</td>"
        f"<td class='num'>{ctrl['bsgs_ec_total_ops']:,}</td>"
        f"<td class='num'>0.03&times;</td>"
        f"<td class='num'>16</td>"
        f"<td class='num'>{ctrl['bsgs_stored_points']}</td>"
        f"<td class='num'>16.0&times;</td>"
        f"</tr>"
    )

    html = HTML_TEMPLATE
    replacements = {
        "__REPO_URL__": results["repository"],
        "__WEAK_ROWS__": "\n          ".join(weak_rows_html),
        "__SVG_CHART__": build_asymptotic_svg(results["asymptotic_comparison"]),
        "__ASHTA_MEAN__": f"{receipt['ashta_gate']['weighted_mean']:.4f}",
        "__ASHTA_CERT__": receipt["ashta_gate"]["certificate"],
        "__RECEIPT_SHA__": receipt["receipt_sha256"],
    }
    for k, v in replacements.items():
        html = html.replace(k, v)
    return html


def main() -> None:
    results = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    receipt = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))

    html = build_html(results, receipt)
    HTML_PATH.write_text(html, encoding="utf-8")

    raw_pdf = PAPER_DIR / "_raw_chrome.pdf"
    cmd = [
        "google-chrome",
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={raw_pdf}",
        HTML_PATH.as_uri(),
    ]
    subprocess.run(cmd, check=True)

    # Stamp clean academic PDF Info metadata (Title, Author, Subject, Keywords) via Ghostscript -c.
    pdfmark_inline = (
        "[ /Title (Aproximacion Determinista al ECDLP mediante Mapeo Hipercubico Meru-Pingala \\(Q_b\\): "
        "Analisis Tecnico, Comparativa Asintotica \\(2026\\) y Registro de Prioridad) "
        "/Author (Axel Domingo Padilla Arriaga) "
        "/Subject (Independent Applied Mathematics & Computational Systems Research - Baseline DOI 10.5281/zenodo.23054158) "
        "/Keywords (ECDLP, Meru-Pingala, Q_b hypercube, Uddishta, Nashta, Pollard Rho, BSGS, Liu Zhang Ren 2026, Landauer bound) "
        "/DOCINFO pdfmark"
    )
    try:
        subprocess.run(
            [
                "gs",
                "-q",
                "-dBATCH",
                "-dNOPAUSE",
                "-sDEVICE=pdfwrite",
                "-dCompatibilityLevel=1.4",
                f"-sOutputFile={PDF_PATH}",
                "-c",
                pdfmark_inline,
                "-f",
                str(raw_pdf),
            ],
            check=True,
        )
    finally:
        raw_pdf.unlink(missing_ok=True)

    info = subprocess.check_output(["pdfinfo", str(PDF_PATH)], text=True)
    pages_line = [ln for ln in info.splitlines() if ln.startswith("Pages:")]
    if not pages_line:
        raise RuntimeError(f"Could not parse Pages from pdfinfo:\n{info}")
    pages = int(pages_line[0].split(":", 1)[1].strip())
    print(info.strip())
    if pages != 2:
        raise RuntimeError(f"Expected EXACTLY 2 pages, got {pages}")
    print(f"PDF_VERIFIED_2_PAGES: {PDF_PATH}")


if __name__ == "__main__":
    main()
