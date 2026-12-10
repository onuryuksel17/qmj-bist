# Pipeline, data decisions and known limitations

This is a condensed lab notebook. Variable names in the code follow short Turkish abbreviations, listed below.

## 1. Data sources

| Source | Period | Used for |
|---|---|---|
| Borsa Istanbul daily bulletins (`bulten/`) | 2008-01 → 2022-12, 3,770 trading days | raw prices, volume and value for all equities, including delisted ones |
| KAP financial statements (`kap/`) | 2009Q1 → 2022Q4 | statements of delisted firms; real publication timestamps; cash-flow items for 2009–2015 |
| KAP PDFs, partly scanned (`kap/pdf_kap*.py`) | 2016–2022 | gaps in the KAP bulk downloads (15 firms, 70 files); OCR with Tesseract (Turkish) |
| İş Yatırım MaliTablo / HisseTekil (`ext/`) | 2008 → 2017 | statements and adjusted prices of surviving firms before 2016 |
| Fintables (SQL in `bt_long/sql`, `cq`, `evq`) | 2016 → 2026 | quarterly panel, prices, 5-year correlations, corporate actions |
| TCMB EVDS | 2004 → 2026 | USD/TRY, TL deposit rate (risk-free), CPI |
| XU100, TR 5y CDS, VIX | 2005 → 2026 | market factor for beta; macro tests |

The universe contains non-financial firms only: 456 currently listed firms plus 58 delisted ones. Four delisted holding-group entries and ADNAC are excluded, because their share classes cannot be priced reliably.

## 2. Panel columns (`panel_q.csv`)

Units:
- TL values are in units of 1e4 TL.
- USD values are in units of 1e3 USD.
- `ps` (shares) is in units of 1e3.

Income statement:
- TTM, in TL: `sat` sales, `bk` gross profit, `nk` net income to parent, `eb` EBIT, `pt` pre-tax income.
- TTM, in USD: `su`, `bu`, `nu`.
- Quarterly, in TL: `nq` net income.

Cash flow, TTM:
- `ak` = depreciation + working-capital change.
- `cx` = capex (negative).
- `cu` = the same items in USD.

Balance sheet:
- `ta` total assets, `oz` parent equity, `mi` minority interest.
- `ac` current assets, `lc` current liabilities, `fb` financial debt.
- `wa` = −cash + short-term financial debt + current tax payable.
- `re` retained earnings.

Derived variables:
- `CFOA = (nk + ak + cx) / ta`
- `ACC = ak / ta`
- `WC = ac − lc + wa`

## 3. Point-in-time scores (`bt_long/build.py`)

- **Timing.** Each month-end (2009-12 → 2026-09) uses the latest statements whose publication time is on or before that month-end. Where the publication time is a placeholder, the statutory deadlines are applied: Q1/Q3 +50 days, Q2 +70, Q4 +75.
- **TTM gaps.**
  - Gaps in TTM figures are rebuilt with the year-to-date identity (TTM = YTD + prior year − prior-year YTD).
  - 2023Q1–Q3 TTM: TTM(22Q4) + YTD(23Qx) − YTD(22Qx).
- **Growth.** Computed in USD, per share, as 5-year changes. In the early sample the longest available lag is used, with a minimum of 1 year. A "strict" sample requires at least 3 years.
- **Safety.**
  - BAB uses the Frazzini–Pedersen beta = 0.6 · ρ(5 years of overlapping 3-day log returns, at least 750 days) · σi/σm (1 year of daily returns, at least 120 days) + 0.4, measured against XU100.
  - LEV = −(fb + mi)/ta.
  - Ohlson O and Altman Z are computed with monthly market equity.
  - EVOL is the standard deviation of quarterly ROE over at least 12 quarters.
- **Aggregation.** Every variable is rank-z-scored each month. Each component = z(mean of its variables). Quality = z(P + G + S).

## 4. Returns and market equity (`bt_long/me.py`, `evflags.py`)

- `ME_t = shares_t × adjusted price_t × A_t`, where A_t is the product of the adjustment factors after t.
- **Late vendor adjustments.** The vendor adjusts some corporate actions late. About 25 bonus issues in 2026 and 25–40% of dividends after 2022 were not adjusted. Each event is checked against the daily price ratio on the event day; returns are corrected with the split factor where needed.
- **Pre-2017 sources.** Returns, market equity and volatility before 2017 come from İş Yatırım prices. For delisted firms they come from bulletin prices combined with KAP paid-in capital: bonus and rights issues are detected as a raw price drop of more than 20% confirmed by a change in paid-in capital, and dividends are taken from cash-flow statements.
- **Validation.** For surviving firms the rebuilt series match the vendor series: the median monthly return difference is 0 and the ME ratio is 1.000.

## 5. Portfolios and tests (`bt.py`, `analysis.py`, `robust.py`, `dm*.py`)

- **Factor construction.**
  - QMJ uses a size breakpoint at the 80th percentile of ME and quality breakpoints at the 30th and 70th percentiles.
  - `QMJ_med` is the version with a median size breakpoint.
  - SMB, HML and UMD are built on the same universe.
- **Samples.**
  - main: formation from 2011-06 (first return 2011-07, 183 months).
  - s2010, s2014, s2018: alternative start dates.
  - strict: growth window of at least 3 years.
- **Tests.**
  - CAPM, 3-factor and 4-factor alphas; value- and equal-weighted deciles.
  - Crisis months, downside beta.
  - Price of quality: monthly cross-sectional regression of log(P/B) on quality.
  - Persistence of quality.
  - FX, CDS and VIX regressions.
  - Daniel–Moskowitz-style bear-market indicators.
- **Robustness checks.**
  - Sector-neutral scores.
  - Excluding delisted firms.
  - Delisting return of −30% or −50%.
  - Excluding September 2026.
  - 2011–2024 only.
  - Short leg restricted to BIST 50.

## 6. Audit log (issues found and fixed)

1. Kardemir's three share classes were counted as three firms; they are merged with class-weighted ME.
2. One-month ME spikes in vendor data (GOODY 2016-05 and others) are filtered out.
3. Delisted firms had been tagged with a "delisted" sector, which created look-ahead in the sector-neutral test. They are replaced with their real sectors.
4. Adana Çimento was excluded because its share-class counts are unknown.
5. Scale mismatches between KAP and İş Yatırım rows were resolved: a row is replaced only if total assets agree within 5%.
6. Missing quarters for semi-annual reporters were filled via the YTD identity, raising coverage from 68% to 75%.
7. Missing 2008–2017 prices for three surviving firms were filled from bulletins and KAP data.

## 7. Known limitations

- Per-share growth may be distorted by merger-related share issues, for example CRFSA–Kiler.
- Some KAP period files are missing in the bulk downloads. A few remaining small-firm PDFs were not processed.
- The bulletin download ends in 2022, so firms delisted after 2022 are not yet in the sample.
- Results exclude transaction costs.

## 8. Vendor SQL quirks (Fintables)

Hard limits:
- At most 300 rows and 50 columns per query.
- Output is silently truncated at about 134k characters, so keep results under about 120k.

Unsupported syntax:
- `LN`, `||`, `string_agg`, `%`, `make_date`, unary minus (write `0-x` instead).

Workarounds:
- Log returns are computed in SQL with the series `r = 2(u + u³/3 + u⁵/5)`, where `u = (p1−p0)/(p1+p0)`.
- Timestamps are in UTC. Add 3 hours to get Turkish trading days.
