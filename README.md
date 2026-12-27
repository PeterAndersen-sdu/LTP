# LT-screening, Fase 1

Gennemskuelig implementering af **LTReady Del A** (A3 → A4 → A5) valideret mod 13 bekræftede boliger i Albertslund. Primært input er Peters egne LTP-screeningsark. Når Screening mangler opførelsesår, bruges dokumenteret BBR-år. Ground truth er den registrerede varmefladeydelse ved 70/40/20.

Dashboardet har fem faner på dansk: overblik og validering, trin-for-trin inspektion, følsomhedsanalyse, datadækning og en klargjort fane til Del B/C.

Metode, kildemærkning og valideringsnøgletal står i [`METODE_OG_VALIDERING.md`](METODE_OG_VALIDERING.md).

## Struktur

```
app.py                      Streamlit-dashboard
lt_motor/
  del_a.py                  Beregningsmotor med beregningsspor
  excel_udtraek.py          Udtræk fra Excel-ark (falder tilbage til JSON-cache)
  validering.py             Scenarier S0–S9, nøgletal og datadækning
data/
  excel_udtraek_13_boliger.json
  bbr_6_boliger.json
  ground_truth_70_40_20_gulvvarme.csv
  samlet_varmesystem_overblik.csv
resultater/                 Baseline, scenarier og beregningsspor
METODE_OG_VALIDERING.md
requirements.txt
```

Alle stier er relative til repo-roden. Excel-udtrækket kan pege på en anden mappe med `--kilde` / `--ud` eller miljøvariablerne `LTP_EXCEL_MAPPE` og `LTP_UDTRAEK_JSON`. Standard er `data/raw/` og `data/excel_udtraek_13_boliger.json`. Hvis Excel-arkene ikke ligger i kildemappen, bruges JSON-cachen.

## Kør dashboardet lokalt

Kræver Python 3.10 eller nyere.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

Åbn derefter den lokale adresse, som Streamlit viser (typisk `http://localhost:8501`).

Genberegn valideringen:

```bash
python -m lt_motor.validering
```

## Streamlit Community Cloud

1. Læg repoet på GitHub.
2. Gå til [share.streamlit.io](https://share.streamlit.io) og vælg **New app**.
3. Vælg dette repository, branch og `app.py` som hovedfil.
4. Deploy. Cloud læser `requirements.txt` automatisk.

Der skal ikke angives hemmeligheder for Fase 1.
