# Quality Minus Junk in Borsa Istanbul (2011–2026)

A survivorship-bias-reduced replication of **Asness, Frazzini & Pedersen (2019), "Quality Minus Junk"** (*Review of Accounting Studies* 24, 34–112) for the Turkish equity market.

Most factor backtests for Borsa Istanbul rely on commercial databases that only contain **currently listed** firms. This project rebuilds a point-in-time firm panel from 2008 onward from primary public sources: the daily Borsa Istanbul bulletins and the KAP (Public Disclosure Platform) financial-statement archive. As a result, **delisted companies are included** in the test.

> Türkçe özet aşağıda.

## Headline results

TL, value-weighted, 2011-07 to 2026-09, 183 months, non-financial firms. Alphas are monthly, in %.

| Portfolio | Mean excess ret. | CAPM α | 3-factor α | 4-factor α |
|---|---|---|---|---|
| QMJ (VW, AFP construction) | 0.51 (t 1.60) | 0.63 (t 2.01) | **0.81 (t 2.76)** | 0.64 (t 2.05) |
| QMJ (equal-weighted) | 0.77 (t 2.90) | 0.85 (t 3.20) | 0.94 (t 3.60) | 0.74 (t 2.70) |
| Junk decile (D1) | — | −0.94 (t −2.07) | −1.06 (t −2.43) | −1.04 (t −2.23) |

The 3-factor and 4-factor models add size (SMB), value (HML) and momentum (UMD) factors, all built locally on the same universe.

- **Crash protection.** In the worst 20% of market months (market −6.7% on average), QMJ earned **+2.5%**. Its downside beta is about −0.5 (t ≈ −5). QMJ was positive in 9 of the 10 worst market months.
- **Currency shocks.** QMJ is strongly positive in months of sharp lira depreciation and negative when the lira appreciates. This holds after controlling for the market. VIX has little explanatory power.
- **Price of quality.** Quality firms trade at higher P/B, but quality explains only a small share of valuation differences. Quality is persistent over 12 months.
- **Costs.** QMJ loses heavily in junk rallies: mid-2019 to early 2020, the 2020 Covid rebound and 2022.

Full numbers are in [`results/tables/`](results/tables) and figures in [`results/figures/`](results/figures). The figure labels are in Turkish.

## What is in this repository

```
bulten/     download + parse Borsa Istanbul daily bulletins (2008–2022)
kap/        parse KAP financial statements (old MT_*.xls template, new HTML template, scanned PDFs via OCR),
            build prices/shares/dividends for delisted firms from bulletins + KAP paid-in capital
ext/        long-sample extension: İş Yatırım statements → panel, merging with the 2016+ panel
bt_long/    core pipeline
  me.py        market equity, total-return monthly returns, corporate-action checks
  build.py     point-in-time monthly quality scores (profitability, growth, safety; 16 AFP variables)
  bt.py        portfolio sorts, QMJ / SMB / HML / UMD factors, CAPM / 3F / 4F alphas (TL and USD)
  analysis.py  crises, price of quality, persistence
  robust.py    equal-weighted, sector-neutral, FX / CDS / VIX tests, controls
  dm*.py       Daniel & Moskowitz (2016)-style bear-market / rebound analysis
  legs.py, short_bist50.py   long vs short leg, short leg restricted to shortable BIST 50 stocks
  charts.py, chart*.py       figures
  tools/, sql/, cq/, evq/    SQL generators / queries used to pull the 2016+ panel from a data vendor
results/
  tables/     summary statistics, robustness tables, JSON outputs (aggregate only)
  figures/    main charts
docs/PIPELINE.md   methodology details, data decisions, known limitations
```

## Data policy

This repository contains **code and aggregate results only**. It does not redistribute:

- raw vendor data (Fintables, Forinvest, İş Yatırım),
- Borsa Istanbul bulletin files,
- KAP filings,
- firm-level panels or firm-level scores,
- monthly factor or portfolio return series.

**Removed on 19 December 2026.** The monthly factor and decile return files (`results/factors/`) and three monthly series tables (`legs_main_TL.csv`, `umd_by_quality.csv`, `price_of_quality.csv`) were removed from the repository. From 2016 they depend on a commercial provider's data, and its user agreement limits that data to personal use and non-systematic limited quotation. Summary statistics, robustness tables and figures remain.

The public sources can be re-downloaded with the scripts provided:

- **Borsa Istanbul bulletins:** `bulten/fetch_bulten.py`. It makes serial requests with randomized waits and caches results on disk; keep it that way.
- **KAP filings:** downloadable per period from kap.org.tr. Put the zip/PDF files in `raw/kap/`, or set the `KAP_RAW` environment variable.

The 2016+ quarterly panel and prices were pulled from a commercial data provider (Fintables). The SQL in `bt_long/sql`, `bt_long/cq`, `bt_long/evq` and `ext/*.sql` documents exactly what was requested. The İş Yatırım download step (`isy/raw`, `isy/px`) is not included as a script.

**Rebuilding from public sources with bistpanel.** The 2008–2016 part of this study was already built from public bulletins and KAP. [bistpanel](https://github.com/onuryuksel17/bistpanel) packages that pipeline and extends it: `bulletin.download`/`parse_dir` for daily bulletins after 2022, `kap.archive` and `kap.items.from_html` for the 2016+ KAP HTML statements, and `panel.quarterly_panel` for TTM flows with publication dates. Replacing the vendor panel also needs a few statement items that bistpanel does not extract yet (cost of sales, operating profit, working capital detail, operating cash flow: bistpanel issues [#1](https://github.com/onuryuksel17/bistpanel/issues/1)–[#4](https://github.com/onuryuksel17/bistpanel/issues/4)). The rebuild is tracked in [#1](https://github.com/onuryuksel17/qmj-bist/issues/1). Once it is done, factor series built only from public sources can be published again.

## Running

Requirements: Python ≥ 3.10 (`pip install -r requirements.txt`). The PDF step also needs `pdftotext`/`pdftoppm` (poppler) and `tesseract` with the Turkish language pack.

All scripts locate files relative to the repository root. Override the root with `QMJ_ROOT=/path/to/data`. Intermediate data files are expected in the same sub-folders as the scripts (`bt_long/*.csv`, `ext/*.csv`, `kap/*.parquet`, `bulten/*.parquet`).

```bash
python bulten/fetch_bulten.py && python bulten/parse_bulten.py
python kap/parse_mt.py && python kap/parse_new.py && python kap/map_kap.py
python kap/pdf_kap2.py && python kap/integrate_dl.py && python kap/fill_survivors.py
python ext/ispx.py && python ext/isy2panel.py && python ext/merge_panel2.py
cd bt_long
python me.py && python build.py && python bt.py
python analysis.py && python robust.py && python dm.py && python charts.py
```

Note that the chart scripts and `short_b_detail.py` must be run from inside `bt_long/`.

## Methodology in brief

- **Universe:** non-financial BIST firms, including about 57 firms delisted between 2008 and 2022.
- **Point in time:** each month, only statements with a KAP publication time on or before month-end are used. Where the publication time is missing, the statutory filing deadline is applied (Q1/Q3 +50 days, Q2 +70, Q4 +75).
- **Quality** = z(Profitability + Growth + Safety), with the variable definitions of AFP (2019):
  - **Profitability:** GPOA, ROE, ROA, CFOA, GMAR, −ACC.
  - **Growth:** 5-year per-share changes in profitability, computed in USD.
  - **Safety:** −beta (Frazzini–Pedersen), −leverage, −Ohlson O, Altman Z, −earnings volatility.
- **Portfolios:** QMJ = ½(small quality + big quality) − ½(small junk + big junk). The size breakpoint is the 80th percentile of market equity (AFP international rule); the quality breakpoints are the 30th and 70th percentiles.
- **Returns:** total-return monthly series (splits, rights issues, dividends), with explicit checks for corporate actions that the vendor adjusted late.

See [`docs/PIPELINE.md`](docs/PIPELINE.md) for details and the list of known limitations.

## Limitations

- Transaction costs and short-sale constraints are not modelled in the main results. See `short_bist50.py` for a BIST 50–restricted short leg.
- Some 2016–2022 KAP files are missing for a few delisted firms. Delisting returns are assumed; results are unchanged under −30% / −50% assumptions.
- `PMJ` (profitability minus junk) is missing for 2018-06 and 2018-07 (one month, 2018-07, in the 2018 subsample). These months are left as missing, not set to zero; drop them rather than filling them. This applies to any rebuilt factor file.
- Firms delisted after 2022 are not yet covered, because the bulletin download currently stops at 2022.
- The sample is 15 years in a high-inflation, high-rate economy. September 2026 alone has a large effect on cumulative returns, but the 3-factor alpha excluding it is 0.73 (t 2.6).

## Use of AI tools

Coding and data processing were done with AI assistance (Claude; later Google Antigravity for independent code audits). Data sourcing decisions, the recovery of missing filings from KAP, methodology choices and the auditing of results were done by the author.

## Citation

See [`CITATION.cff`](CITATION.cff). Please also cite the original paper:

> Asness, C. S., Frazzini, A., & Pedersen, L. H. (2019). Quality minus junk. *Review of Accounting Studies*, 24(1), 34–112.

## License

- **Code:** MIT (see [`LICENSE`](LICENSE)).
- **Aggregate results** in `results/` (summary tables and figures): CC BY 4.0. These licenses cover the author's own work; they grant no rights in third-party data used to produce it.

This is research, not investment advice.

---

## Türkçe özet

Bu repo, AQR'ın "Quality Minus Junk" makalesinin Borsa İstanbul'da baştan kurulmuş bir uygulamasıdır. Veri 2008–2022 arasındaki 3.770 günlük borsa bülteninden ve KAP arşivindeki yaklaşık 12 bin mali tablodan kuruldu; böylece kottan çıkan şirketler de teste dahil.

Ana bulgu (2011–2026): kaliteliyi al, çöpü sat portföyü piyasa, büyüklük ve değer etkileri arındırıldıktan sonra ayda yaklaşık %0,8 alfa üretiyor (t ≈ 2,8). Kazancın büyük kısmı piyasa çöküşlerinde ve kur şoklarında geliyor.

Repoda yalnızca kod ve özet sonuçlar var. Ham ve lisanslı veri ile aylık faktör serileri paylaşılmıyor. 2016 sonrası kısmı ticari veriye dayandığı için faktör serileri 19 Aralık 2026'da depodan ve geçmişinden kaldırıldı; kamu kaynaklarından (bülten ve KAP) [bistpanel](https://github.com/onuryuksel17/bistpanel) ile yeniden üretimi [#1](https://github.com/onuryuksel17/qmj-bist/issues/1)'de takip ediliyor.
