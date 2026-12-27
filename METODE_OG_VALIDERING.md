# LT-screening, Fase 1: LTReady Del A på de 13 bekræftede boliger

Dato: 27. december 2026. Arbejdsmappe: repo-roden.
Originalerne i LTReady-koden og LTP-screeningsarkene er kun læst og ikke ændret.

## 1. Afgrænsning

Fase 1 omfatter de 13 boliger, der har et bekræftet Excel-ark i mappen `LTP screeninger - Peter`. Dashboardet og valideringen læser det gemte udtræk i `data/excel_udtraek_13_boliger.json`, når Excel-arkene ikke ligger lokalt.
`LTP beregning.xlsx` er udeladt, fordi det ikke er bekræftet.

De 13 boliger er: Borgager 38, Elmehusene 2, Elmehusene 114, Elmehusene 144, Elmehusene 193, Flintager 9, Kratager 9, Kratager 21, Mørkager 43, Mørkager 44, Pilehusene 6, Pilehusene 152 og Randager 52.

De er en delmængde af de 20 boliger i `ground_truth_70_40_20_gulvvarme.csv`. De øvrige 7 (Snebærhaven 33, 86 og 89, Tranehusene 36, Ulfbuen 40, Valnøddegården 17 og 26) har ikke et af Peters bekræftede Excel-ark og indgår ikke i Fase 1.

Borgager 38 er engelsksproget og bruger fanen `Calculations` i stedet for `Beregning`. Udtrækket håndterer begge.

Primært input er de 13 Excel-ark. Der er ikke brugt eksterne EMOData-opslag som beregningsgrundlag.

## 2. Kildemærkning

Hvert input i beregningssporet er mærket med én af disse kilder:

| Mærke | Betydning |
|---|---|
| Dokumenteret fra Excel | Værdi eller formel læst i Peters screening-ark, med cellehenvisning hvor den er registreret |
| LTReady-standard | Værdi, tabel eller formel fra LTReady-koden (A3, A4, A5 og run_LTReady) |
| Egen antagelse | Værdi valgt her, fordi hverken Excel eller LTReady giver den for disse ark |
| Opmålt ground truth | Peters registrerede varmefladeydelse ved 70/40/20 |
| Beregnet | Mellemresultat eller resultat af formlerne |

## 3. LTReady Del A, kort

- A1 finder energimærkets identifikator via EMOWeb.
- A2 henter fuld energimærke-XML.
- A3 sætter design-U = max(energimærkets U, byggeskik-U for opførelsesåret).
- A4 beregner designvarmetab som Min, Max og Current.
- A5 beregner radiatorens K og designmassestrøm ud fra typisk fremløb/retur efter opførelsesår.
- A6–A8 laver flade tabeller og aggregering pr. komponent.

A4, transmission:

- Vinduer, døre og ovenlys: antal · areal · U · B · (Tin − Tout)
- Bygningsdele: areal · U · B · (Tin − Tout)
- Linjetab: længde · ψ · B · (Tin − Tout)

A4, ventilation: naturlig ventilation = q · c · ρ / 1000 · (Tin − Tout), med c = 1005 J/(kg K) og ρ = 1,21 kg/m³. Hvis luftmængden mangler, bruger LTReady q = 0,3 l/s pr. m² opvarmet areal.

Designtemperaturer i A4:

| Opførelsesår | Tin | Tout Min | Tout Max |
|---|---|---|---|
| 1700–1954 | 20 °C | −6 °C | −15 °C |
| 1955–1967 | 20 °C | −15 °C | −15 °C |
| 1968 og senere | 20 °C | −12 °C | −12 °C |

Current bruger Ti = 20 °C, To = −12 °C, energimærkets U og mekanisk ventilation.

A5:

- LMTD = (Tf − Tr) / ln((Tf − Ti) / (Tr − Ti))
- K = fs · Φ_design / LMTD^n
- Massestrøm = fs · Φ_design / (c · ρ · (Tf − Tr))
- n = 1,3. fs = 0,85, 1,00 eller 1,05. Den viste LTReady-værdi er fs = 1,05.

Typisk fremløb/retur:

| Opførelsesår | Fremløb/retur |
|---|---|
| til og med 1960 | 90/70 |
| 1961–1972 | 80/60 |
| 1973–1978 | 80/40 |
| 1979–2012 | 70/40 |
| 2013 og senere | 60/40 |

Del B (B1–B9) estimerer faktisk spidslast ud fra målerdata. Del C (C1–C2) finder mindste fremløb og retur. De er ikke beregnet i Fase 1, men dashboardet har en fane klar til målerdata.

## 4. Datadækning i de 13 Excel-ark

Se `resultater/datadaekning_13_boliger.csv`.

| Bolig | Opførelsesår | Opvarmet areal i Screening | Sum af rumareal | Tag/loft | Ydervægge | Gulve | Vinduer | Døre | Ovenlys | Linjetabstillæg i arket |
|---|---|---|---|---|---|---|---|---|---|---|
| Borgager 38 | 1966 | 130 m² | 129,9 m² | delvis, 7,1 m² uden U | delvis, 14,0 m² uden U | OK | OK | OK | ikke registreret | 0,10 |
| Elmehusene 114 | MANGLER | MANGLER | 98,3 m² | delvis, 53,7 m² uden U | OK | delvis, 44,6 m² uden U | OK | OK | ikke registreret | 0,20 |
| Elmehusene 144 | MANGLER | MANGLER | 98,3 m² | delvis, 53,7 m² uden U | OK | delvis, 44,6 m² uden U | OK | OK | ikke registreret | 0,20 |
| Elmehusene 193 | MANGLER | MANGLER | 98,3 m² | delvis, 53,7 m² uden U | delvis, 4,1 m² uden U | delvis, 44,6 m² uden U | OK | OK | ikke registreret | 0,20 |
| Elmehusene 2 | MANGLER | MANGLER | 98,3 m² | delvis, 53,7 m² uden U | OK | delvis, 44,6 m² uden U | OK | OK | ikke registreret | 0,20 |
| Flintager 9 | 1966 | 157 m² | 149,6 m² | OK | OK | OK | OK | OK | ikke registreret | 0,20 |
| Kratager 21 | 1967 | 120 m² | 115,4 m² | OK | OK | OK | OK | OK | OK, 0,8 m² | 0,15 |
| Kratager 9 | 1967 | 140 m² | 136,4 m² | OK | OK | OK | OK | OK | ikke registreret | 0,20 |
| Pilehusene 152 | MANGLER | MANGLER | 163,9 m² | delvis, 111,9 m² uden U | OK | delvis, 106,7 m² uden U | OK | OK | ikke registreret | 0,20 |
| Pilehusene 6 | MANGLER | MANGLER | 163,9 m² | delvis, 111,9 m² uden U | OK | delvis, 106,7 m² uden U | OK | OK | ikke registreret | 0,20 |
| Mørkager 43 | 1967 | 149 m² | 147,5 m² | OK | OK | OK | OK | OK | ikke registreret | 0,20 |
| Mørkager 44 | 1966 | 169 m² | 171,4 m² | OK | OK | delvis, 18,7 m² uden U | OK | OK | OK, 0,8 m² | 0,15 |
| Randager 52 | 1965 | 101 m² | 98,4 m² | OK | OK | OK | OK | OK | ikke registreret | 0,20 |

Ventilation er beregnet i arkene. De fleste bruger infiltration via klimaskærmsareal. Borgager 38 har også mekanisk ventilation. Pilehusene 6 og 152 bruger 0,24 l/s pr. m² gulv.

### Felter som Excel ikke har, og hvad der bruges i stedet

| EMO-XML-felt | Findes i Excel? | Baseline | Kilde i baseline | Dokumenteret alternativ |
|---|---|---|---|---|
| B-faktor | Nej | 1,0 for alle flader | Egen antagelse | Arkets temperaturfaktor for gulve og kældervægge, omregnet til B = anvendt ΔT / arkets ΔT |
| Linjetab som længde · ψ | Nej | Arkets procenttillæg lagt på transmissionstabet, (1 + Linjetab) | Dokumenteret fra Excel | Fast tillæg eller intet linjetab |
| Ventilationsfelter fra XML | Nej | 0,3 l/s pr. m² | LTReady-standard | Arkets egen ventilationsberegning, skaleret med ΔT |
| Opførelsesår for 6 boliger | Mangler | 1966 | Egen antagelse | Kan ændres i dashboardet |
| Opvarmet areal for de samme 6 | Mangler i Screening | Sum af rumarealer | Dokumenteret fra Excel | – |
| Areal uden U-værdi | Areal findes, U mangler | Udeladt, som i arkets eget varmetab | Dokumenteret fra Excel | Byggeskik Min eller Max kan vælges |

De 6 boliger uden opførelsesår og uden screening-areal er Elmehusene 2, 114, 144 og 193 samt Pilehusene 6 og 152. Det antagne år 1966 ligger i 1961–1972, så designfremløb/retur bliver 80/60 og designudetemperatur −15 °C.

Arealer med areal men uden U-værdi kan være interne flader mellem etager. Det er en hypotese og ikke dokumenteret i arkene.

## 5. Sammenligningsgrundlag

Ground truth er den registrerede varmefladeydelse ved 70/40/20. LTReady A5 giver radiatorens designydelse ved designfremløb/retur, ikke ydelsen ved 70/40/20.

Derfor omregnes designydelsen:

Φ_70/40/20 = fs · Φ_design · (LMTD_70/40/20 / LMTD_design)^n

Middel er gennemsnittet af Min og Max. Det er en egen definition til sammenligning, ikke et LTReady-output.

Ground truth beregner K_rad med aritmetisk overtemperatur, K = Φ / 35^1,3. LTReady bruger logaritmisk middeltemperatur. Sammenligningen sker derfor i watt ved 70/40/20, ikke på K.

## 6. Baseline S0, pr. bolig

Ydelse ved 70/40/20. Afvigelse er Middel minus ground truth.

| Bolig | Min | Max | Middel | GT samlet | GT gulvvarme | GT kun radiatorer | Middel vs. samlet | Middel vs. kun radiatorer | Gulvvarmeandel |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Borgager 38 | 4776 | 8011 | 6393 | 7943 | 540 | 7403 | −19,5 % | −13,6 % | 6,8 % |
| Elmehusene 114 | 3663 | 4335 | 3999 | 6946 | 316 | 6630 | −42,4 % | −39,7 % | 4,5 % |
| Elmehusene 144 | 3703 | 4365 | 4034 | 7430 | 0 | 7430 | −45,7 % | −45,7 % | 0 % |
| Elmehusene 193 | 4682 | 5958 | 5320 | 4346 | 316 | 4031 | +22,4 % | +32,0 % | 7,3 % |
| Elmehusene 2 | 4619 | 6166 | 5393 | 8662 | 1232 | 7430 | −37,7 % | −27,4 % | 14,2 % |
| Flintager 9 | 8156 | 11592 | 9874 | 11380 | 4074 | 7306 | −13,2 % | +35,1 % | 35,8 % |
| Kratager 21 | 6538 | 8735 | 7636 | 7408 | 0 | 7408 | +3,1 % | +3,1 % | 0 % |
| Kratager 9 | 6951 | 10601 | 8776 | 4529 | 640 | 3889 | +93,8 % | +125,7 % | 14,1 % |
| Pilehusene 152 | 6252 | 8802 | 7527 | 8273 | 482 | 7791 | −9,0 % | −3,4 % | 5,8 % |
| Pilehusene 6 | 6164 | 8737 | 7451 | 7325 | 482 | 6843 | +1,7 % | +8,9 % | 6,6 % |
| Mørkager 43 | 8153 | 11083 | 9618 | 6606 | 720 | 5886 | +45,6 % | +63,4 % | 10,9 % |
| Mørkager 44 | 9731 | 12515 | 11123 | 9295 | 6376 | 2919 | +19,7 % | +281,1 % | 68,6 % |
| Randager 52 | 6490 | 8111 | 7301 | 10253 | 0 | 10253 | −28,8 % | −28,8 % | 0 % |

LTReady Current ligger tæt på arkets eget dimensionerende varmetab for de fleste boliger. Pilehusene er undtagelsen: Current er 9228 W mod arkets 6966 W for Pilehusene 152, og 8570 W mod 6308 W for Pilehusene 6. Årsagen er, at kældervægge og kældergulve regnes med B = 1, mens arket bruger ΔT = 7 K.

## 7. Nøgletal, baseline

| Estimat | Reference | Bias W | Bias % | MAE W | MAPE % | RMSE W | Korrelation | GT inden for Min–Max |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Min | samlet | −1578 | −16,3 | 2308 | 30,0 | 2636 | 0,34 | 5/13 |
| Max | samlet | +663 | +14,7 | 2249 | 34,5 | 2787 | 0,28 | 5/13 |
| Middel | samlet | −458 | −0,8 | 2060 | 29,4 | 2423 | 0,31 | 5/13 |
| Min | kun radiatorer | −411 | +10,2 | 2510 | 48,1 | 3004 | −0,33 | 4/13 |
| Max | kun radiatorer | +1830 | +49,9 | 3179 | 67,4 | 4056 | −0,33 | 4/13 |
| Middel | kun radiatorer | +710 | +30,0 | 2601 | 54,5 | 3354 | −0,33 | 4/13 |

Bias i procent er gennemsnittet af de procentvise afvigelser pr. bolig, ikke afvigelsen på summen.

## 8. Opdelt på gulvvarme

Opdelingen følger gulvvarmestatus i `samlet_varmesystem_overblik.csv`.

- Kun radiatorer, status nej: Elmehusene 144, Kratager 21 og Randager 52.
- Med gulvvarme, status ja eller sandsynlig: de øvrige 10.

Middel-estimatet i baseline:

| Gruppe | n | Reference | Bias W | Bias % | MAE W | MAPE % | RMSE W | Korrelation |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| Alle 13 | 13 | samlet | −458 | −0,8 | 2060 | 29,4 | 2423 | 0,31 |
| Alle 13 | 13 | kun radiatorer | +710 | +30,0 | 2601 | 54,5 | 3354 | −0,33 |
| Kun radiatorer | 3 | samlet = kun radiatorer | −2040 | −23,8 | 2192 | 25,9 | 2601 | 0,42 |
| Med gulvvarme | 10 | samlet | +17 | +6,1 | 2020 | 30,5 | 2367 | 0,36 |
| Med gulvvarme | 10 | kun radiatorer | +1535 | +46,2 | 2723 | 63,0 | 3548 | −0,37 |

De tre boliger med kun radiatorer bliver i gennemsnit undervurderet med 24 %. Gruppen er lille.

Boliger med stor gulvvarmeandel trækker sammenligningen mod "kun radiatorer" op. Mørkager 44 har 68,6 % gulvvarme, og Middel ligger 281 % over radiatorandelen. Flintager 9 har 35,8 % gulvvarme.

Fuld tabel, også for Min og Max: `resultater/validering_S0_opdelt_gulvvarme.csv`.

## 9. Scenarier

Middel-estimatet. Tal er bias i W, bias i %, MAE i W.

| Scenarie | Ændring | vs. samlet | vs. kun radiatorer |
|---|---|---|---|
| S0 | LTReady-baseline | −458 W, −0,8 %, MAE 2060 | +710 W, +30,0 %, MAE 2601 |
| S1 | Uden A3-byggeskik | −2211 W, −25,7 %, MAE 2357 | −1043 W, −2,2 %, MAE 2356 |
| S2 | fs = 1,00 | −804 W, −5,5 %, MAE 2096 | +364 W, +23,9 %, MAE 2529 |
| S3 | B for gulv og kældervæg fra arkets temperaturfaktor | −1292 W, −11,9 %, MAE 2313 | −124 W, +15,8 %, MAE 2610 |
| S4 | Ventilation fra Excel | −361 W, +0,6 %, MAE 2115 | +806 W, +32,1 %, MAE 2662 |
| S5 | S3 og S4 sammen | −1195 W, −10,5 %, MAE 2351 | −28 W, +17,9 %, MAE 2675 |
| S6 | Uden A3, plus S3 og S4 | −2685 W, −31,9 %, MAE 2723 | −1517 W, −9,4 %, MAE 2637 |
| S7 | Manglende U = byggeskik Min | +302 W, +9,9 %, MAE 2153 | +1469 W, +41,9 %, MAE 2768 |
| S8 | Intet linjetab | −1422 W, −14,1 %, MAE 2244 | −255 W, +12,9 %, MAE 2488 |
| S9 | Design 20/−12 for alle | −1081 W, −9,3 %, MAE 2169 | +87 W, +18,9 %, MAE 2505 |

Ingen af scenarierne fjerner den store spredning. Korrelationen mod samlet ligger omkring 0,3–0,4, og mod kun radiatorer er den negativ for alle 13 samlet.

## 10. Mønstre

- Undervurderet mod samlet: Elmehusene 114 (−42 %), Elmehusene 144 (−46 %), Elmehusene 2 (−38 %), Randager 52 (−29 %) og Borgager 38 (−20 %).
- Overvurderet: Kratager 9 (+94 %), Mørkager 43 (+46 %) og Elmehusene 193 (+22 %).
- Tæt på: Kratager 21 (+3 %), Pilehusene 6 (+2 %) og Pilehusene 152 (−9 %).
- A3 hæver design-U til byggeskik, så designvarmetabet Min/Max ligger over både arkets varmetab og LTReady Current. Uden A3 falder estimatet, og bias mod samlet bliver −26 %.
- Samlet bias mod samlet ydelse er lille (−0,8 % for Middel), men det dækker over store modsatrettede afvigelser. MAE er cirka 2,1 kW.

## 11. EMOData

- Der ligger ingen EMO-XML lokalt for de 13 boliger.
- EMOData-API'et, som A1/A2 bruger, svarede 401 Unauthorized uden EMOWeb-login. Der blev ikke fundet login på maskinen.
- Den offentlige søgning på sparenergi.dk blev påbegyndt, men ikke afsluttet, og den er ikke brugt som input. Borgager 38 gav "Der er ikke et gyldigt energimærke".
- Excel-arkene er derfor det primære input, som aftalt for Fase 1.

## 12. Dashboard

Start:

```
streamlit run app.py
```

Faner:

1. Overblik og validering: nøgletal mod samlet og mod kun radiatorer, tabel pr. bolig, figurer, og opdeling i boliger med kun radiatorer vs. boliger med gulvvarme.
2. Trin-for-trin inspektion pr. bolig: A1–A2, A3, A4, A5 og A6–A8 med formler, input, kildemærkning, mellemregninger og markering af manglende EMO-XML-felter.
3. Følsomhedsanalyse: n, fs, B-faktorer, linjetab, ventilation, designtemperaturer, fremløb/retur, antaget opførelsesår og håndtering af manglende U. Kurver pr. bolig og MAE for alle 13.
4. Datadækning og EMOData-status.
5. Del B og C: beskrivelse af trinene, upload-skabelon til målerdata og komponentkobling. Del B er ikke implementeret.

Sidebaren styrer de samme antagelser. Hvis designfremløb ikke er højere end designretur, eller retur ikke er højere end indetemperaturen, vises en fejl, og beregningen falder tilbage til LTReady-standard.

## 13. Filer

- `lt_motor/excel_udtraek.py`: udtræk af de 13 ark.
- `lt_motor/del_a.py`: gennemskuelig A3 → A4 → A5 med beregningsspor.
- `lt_motor/validering.py`: scenarier, nøgletal og datadækning.
- `app.py`: Streamlit-dashboard.
- `data/excel_udtraek_13_boliger.json`: cache af udtrækket.
- `data/excel_dump/`: celleudtræk med værdier og formler.
- `resultater/beregningsspor_baseline_13_boliger.json`: alle trin og mellemresultater for baseline.
- `resultater/datadaekning_13_boliger.csv`
- `resultater/validering_S0_baseline_LTReady.csv` til `validering_S9_design_20_-12.csv`
- `resultater/validering_noegletal_scenarier.csv`
- `resultater/validering_S0_opdelt_gulvvarme.csv`

Genberegning: `python -m lt_motor.validering`

## 14. Åbne spørgsmål til Peter

1. Hvad er opførelsesår og opvarmet areal for Elmehusene 2, 114, 144 og 193 samt Pilehusene 6 og 152? Nu bruges antaget 1966 og summen af rumarealer.
2. Er arealer med areal men uden U-værdi interne flader, som skal udelades? Det gælder især tag og gulv i Elmehusene og Pilehusene.
3. Skal B-faktoren for gulve og kældervægge tages fra arkets reducerede temperaturdifferens, eller skal B = 1,0 fastholdes?
4. Skal linjetab fortsat være arkets procenttillæg, eller findes længde og ψ et andet sted?
5. Skal sammenligningen primært være mod samlet ydelse inkl. gulvvarme, eller mod radiatorandelen? LTReady Del A estimerer bygningens varmetab og dermed den samlede varmeflade, ikke kun radiatorerne.
6. Er gulvvarmestatus "sandsynlig" bekræftet for de boliger, hvor den står sådan?
7. Kan der skaffes EMOWeb-login, hvis XML senere skal bruges til at udfylde B-faktorer og linjetab?
8. Er `LTP beregning.xlsx` Mørkager 46, og skal den med senere?
