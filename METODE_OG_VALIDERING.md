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

For de 6 boliger, hvor Screening mangler opførelsesår, bruges dokumenterede BBR-år fra `data/bbr_6_boliger.json`. Excel-året overskrives ikke. BBR-boligareal og BBR-kælderareal gemmes som reference og erstatter ikke Excel-rumsummen.

## 2. Kildemærkning

Hvert input i beregningssporet er mærket med én af disse kilder:

| Mærke | Betydning |
|---|---|
| Dokumenteret fra Excel | Værdi eller formel læst i Peters screening-ark, med cellehenvisning hvor den er registreret |
| Dokumenteret fra BBR | Opførelsesår og referencefelter fra Bygnings- og Boligregistret for de 6 boliger uden år i Excel |
| LTReady-standard | Værdi, tabel eller formel fra LTReady-koden (A3, A4, A5 og run_LTReady) |
| Egen antagelse | Værdi valgt her, fordi hverken Excel, BBR eller LTReady giver den for disse ark |
| Opmålt ground truth | Peters registrerede varmefladeydelse ved 70/40/20 |
| Beregnet | Mellemresultat eller resultat af formlerne |

I baseline bruger 7 boliger Excel-år og 6 boliger BBR-år. Ingen af de 13 boliger bruger antaget år 1966.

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

## 4. Datadækning i de 13 Excel-ark og BBR

Se `resultater/datadaekning_13_boliger.csv`.

| Bolig | År i Excel | BBR-år | År brugt | Kilde | Screening-areal | Sum af rumareal | BBR-boligareal | BBR-kælder | Tag/loft | Ydervægge | Gulve | Vinduer | Døre | Ovenlys | Linjetabstillæg i arket |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Borgager 38 | 1966 | – | 1966 | Excel | 130 m² | 129,9 m² | – | – | delvis, 7,1 m² uden U | delvis, 14,0 m² uden U | OK | OK | OK | ikke registreret | 0,10 |
| Elmehusene 114 | MANGLER | 1969 | 1969 | BBR | MANGLER | 98,3 m² | 96 m² | None | delvis, 53,7 m² uden U | OK | delvis, 44,6 m² uden U | OK | OK | ikke registreret | 0,20 |
| Elmehusene 144 | MANGLER | 1968 | 1968 | BBR | MANGLER | 98,3 m² | 96 m² | None | delvis, 53,7 m² uden U | OK | delvis, 44,6 m² uden U | OK | OK | ikke registreret | 0,20 |
| Elmehusene 193 | MANGLER | 1968 | 1968 | BBR | MANGLER | 98,3 m² | 100 m² | None | delvis, 53,7 m² uden U | delvis, 4,1 m² uden U | delvis, 44,6 m² uden U | OK | OK | ikke registreret | 0,20 |
| Elmehusene 2 | MANGLER | 1968 | 1968 | BBR | MANGLER | 98,3 m² | 100 m² | None | delvis, 53,7 m² uden U | OK | delvis, 44,6 m² uden U | OK | OK | ikke registreret | 0,20 |
| Flintager 9 | 1966 | – | 1966 | Excel | 157 m² | 149,6 m² | – | – | OK | OK | OK | OK | OK | ikke registreret | 0,20 |
| Kratager 21 | 1967 | – | 1967 | Excel | 120 m² | 115,4 m² | – | – | OK | OK | OK | OK | OK | OK, 0,8 m² | 0,15 |
| Kratager 9 | 1967 | – | 1967 | Excel | 140 m² | 136,4 m² | – | – | OK | OK | OK | OK | OK | ikke registreret | 0,20 |
| Pilehusene 152 | MANGLER | 1973 | 1973 | BBR | MANGLER | 163,9 m² | 114 m² | 57 m² | delvis, 111,9 m² uden U | OK | delvis, 106,7 m² uden U | OK | OK | ikke registreret | 0,20 |
| Pilehusene 6 | MANGLER | 1973 | 1973 | BBR | MANGLER | 163,9 m² | 114 m² | 57 m² | delvis, 111,9 m² uden U | OK | delvis, 106,7 m² uden U | OK | OK | ikke registreret | 0,20 |
| Mørkager 43 | 1967 | – | 1967 | Excel | 149 m² | 147,5 m² | – | – | OK | OK | OK | OK | OK | ikke registreret | 0,20 |
| Mørkager 44 | 1966 | – | 1966 | Excel | 169 m² | 171,4 m² | – | – | OK | OK | delvis, 18,7 m² uden U | OK | OK | OK, 0,8 m² | 0,15 |
| Randager 52 | 1965 | – | 1965 | Excel | 101 m² | 98,4 m² | – | – | OK | OK | OK | OK | OK | ikke registreret | 0,20 |

BBR-referencefelter for de 6 boliger, alle Albertslund Kommune, postnummer 2600 Glostrup:

| Bolig | BBR-år | Om-/tilbygget | BBR-boligareal | BBR-kælder |
|---|---|---|---|---|
| Elmehusene 2 | 1968 | 1984 | 100 m² | None |
| Elmehusene 114 | 1969 | 1985 | 96 m² | None |
| Elmehusene 144 | 1968 | 1985 | 96 m² | None |
| Elmehusene 193 | 1968 | 1983 | 100 m² | None |
| Pilehusene 6 | 1973 | 1998 | 114 m² | 57 m² |
| Pilehusene 152 | 1973 | None | 114 m² | 57 m² |

Ventilation er beregnet i arkene. De fleste bruger infiltration via klimaskærmsareal. Borgager 38 har også mekanisk ventilation. Pilehusene 6 og 152 bruger 0,24 l/s pr. m² gulv.

### Felter som Excel ikke har, og hvad der bruges i stedet

| EMO-XML-felt | Findes i Excel? | Baseline | Kilde i baseline | Dokumenteret alternativ |
|---|---|---|---|---|
| B-faktor | Nej | 1,0 for alle flader | Egen antagelse | Arkets temperaturfaktor for gulve og kældervægge, omregnet til B = anvendt ΔT / arkets ΔT |
| Linjetab som længde · ψ | Nej | Arkets procenttillæg lagt på transmissionstabet, (1 + Linjetab) | Dokumenteret fra Excel | Fast tillæg eller intet linjetab |
| Ventilationsfelter fra XML | Nej | 0,3 l/s pr. m² | LTReady-standard | Arkets egen ventilationsberegning, skaleret med ΔT |
| Opførelsesår for 6 boliger | Mangler i Screening | BBR-år 1968, 1969 eller 1973 | Dokumenteret fra BBR | Excel-år bruges, når Screening har det |
| Opvarmet areal for de samme 6 | Mangler i Screening | Sum af rumarealer | Dokumenteret fra Excel | BBR-boligareal og BBR-kælderareal vises som reference |
| Areal uden U-værdi | Areal findes, U mangler | Udeladt, som i arkets eget varmetab | Dokumenteret fra Excel | Byggeskik Min eller Max kan vælges |

De 6 boliger uden opførelsesår og uden screening-areal er Elmehusene 2, 114, 144 og 193 samt Pilehusene 6 og 152.

Opvarmet areal i baseline er stadig Screening-areal eller sum af rumarealer. For Pilehusene er rumsummen 163,9 m², mens BBR har 114 m² boligareal og 57 m² kælder. Rumsummen dækker det opvarmede areal inklusive kælder og bruges derfor som primært areal. Elmehusene har rumsum 98,3 m² mod BBR-boligareal 96–100 m².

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
| Elmehusene 114 | 3349 | 3963 | 3656 | 6946 | 316 | 6630 | −47,4 % | −44,9 % | 4,5 % |
| Elmehusene 144 | 3386 | 3991 | 3688 | 7430 | 0 | 7430 | −50,4 % | −50,4 % | 0 % |
| Elmehusene 193 | 4281 | 5447 | 4864 | 4346 | 316 | 4030 | +11,9 % | +20,7 % | 7,3 % |
| Elmehusene 2 | 4223 | 5637 | 4930 | 8662 | 1232 | 7430 | −43,1 % | −33,6 % | 14,2 % |
| Flintager 9 | 8156 | 11592 | 9874 | 11380 | 4074 | 7306 | −13,2 % | +35,1 % | 35,8 % |
| Kratager 21 | 6538 | 8735 | 7636 | 7408 | 0 | 7408 | +3,1 % | +3,1 % | 0 % |
| Kratager 9 | 6951 | 10601 | 8776 | 4529 | 640 | 3889 | +93,8 % | +125,7 % | 14,1 % |
| Pilehusene 152 | 8482 | 11943 | 10212 | 8273 | 482 | 7791 | +23,4 % | +31,1 % | 5,8 % |
| Pilehusene 6 | 8363 | 11855 | 10109 | 7325 | 482 | 6843 | +38,0 % | +47,7 % | 6,6 % |
| Mørkager 43 | 8153 | 11083 | 9618 | 6606 | 720 | 5886 | +45,6 % | +63,4 % | 10,9 % |
| Mørkager 44 | 9731 | 12515 | 11123 | 9295 | 6376 | 2919 | +19,7 % | +281,1 % | 68,6 % |
| Randager 52 | 6490 | 8111 | 7301 | 10253 | 0 | 10253 | −28,8 % | −28,8 % | 0 % |

LTReady Current ligger tæt på arkets eget dimensionerende varmetab for de fleste boliger. Pilehusene er undtagelsen: Current er 9228 W mod arkets 6966 W for Pilehusene 152, og 8570 W mod 6308 W for Pilehusene 6. Årsagen er, at kældervægge og kældergulve regnes med B = 1, mens arket bruger ΔT = 7 K. Current bruger 20/−12 og Excel-U, så BBR-året ændrer ikke Current.

### BBR-år: hvad der ændrede sig

Før BBR-opdateringen brugte de 6 boliger antaget år 1966. Det år ligger i A3-perioden 1961–1976, A4-perioden 1955–1967 med Tout −15 °C og A5-perioden 1961–1972 med 80/60.

**A3-perioden for Pilehusene 6 og 152:** 1973 ligger stadig i byggeskik-perioden 1961–1976. A3-perioden er derfor uændret. Det samme gælder Elmehusene 1968 og 1969.

Det, der ændrer sig, er A4 og for Pilehusene også A5:

| Bolig | År før → efter | A3-periode | A4 Tout før → efter | A5 frem/retur før → efter | Middel 70/40/20 før → efter | Middel vs. samlet før → efter |
|---|---|---|---|---|---|---|
| Elmehusene 2 | 1966 → 1968 | 1961–1976, uændret | −15 → −12 | 80/60, uændret | 5393 → 4930 W | −37,7 % → −43,1 % |
| Elmehusene 114 | 1966 → 1969 | 1961–1976, uændret | −15 → −12 | 80/60, uændret | 3999 → 3656 W | −42,4 % → −47,4 % |
| Elmehusene 144 | 1966 → 1968 | 1961–1976, uændret | −15 → −12 | 80/60, uændret | 4034 → 3688 W | −45,7 % → −50,4 % |
| Elmehusene 193 | 1966 → 1968 | 1961–1976, uændret | −15 → −12 | 80/60, uændret | 5320 → 4864 W | +22,4 % → +11,9 % |
| Pilehusene 6 | 1966 → 1973 | 1961–1976, uændret | −15 → −12 | 80/60 → 80/40 | 7451 → 10109 W | +1,7 % → +38,0 % |
| Pilehusene 152 | 1966 → 1973 | 1961–1976, uændret | −15 → −12 | 80/60 → 80/40 | 7527 → 10212 W | −9,0 % → +23,4 % |

For Elmehusene sænker 1968/1969 designvarmetabet, fordi ΔT går fra 35 K til 32 K, mens 80/60 fastholdes. Middel-ydelsen falder derfor.

For Pilehusene sænker 1973 også designvarmetabet: Pilehusene 6 går fra Min/Max 10001/14177 W til 9144/12962 W, og Pilehusene 152 fra 10143/14282 W til 9274/13058 W. Samtidig skifter A5 fra 80/60 til 80/40. Design-LMTD bliver mindre, K bliver større, og ydelsen omregnet til 70/40/20 stiger. Derfor går Pilehusene fra at ligge tæt på ground truth til at overvurdere den.

De 7 boliger med Excel-år er uændrede.

## 7. Nøgletal, baseline

| Estimat | Reference | Bias W | Bias % | MAE W | MAPE % | RMSE W | Korrelation | GT inden for Min–Max |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Min | samlet | −1348 | −13,6 | 2217 | 28,8 | 2688 | 0,32 | 4/13 |
| Max | samlet | +1007 | +18,7 | 2789 | 41,1 | 3267 | 0,27 | 4/13 |
| Middel | samlet | −170 | +2,5 | 2410 | 33,7 | 2695 | 0,29 | 4/13 |
| Min | kun radiatorer | −180 | +13,0 | 2557 | 48,5 | 3085 | −0,21 | 2/13 |
| Max | kun radiatorer | +2174 | +54,2 | 3719 | 74,4 | 4435 | −0,21 | 2/13 |
| Middel | kun radiatorer | +997 | +33,6 | 3024 | 59,9 | 3593 | −0,21 | 2/13 |

Bias i procent er gennemsnittet af de procentvise afvigelser pr. bolig, ikke afvigelsen på summen.

Før BBR-årene var Middel mod samlet −458 W, −0,8 %, MAE 2060 W. Efter BBR-årene er Middel mod samlet −170 W, +2,5 %, MAE 2410 W. Den samlede bias forbliver lille, mens MAE stiger, især fordi Pilehusene nu overvurderer.

## 8. Opdelt på gulvvarme

Opdelingen følger gulvvarmestatus i `samlet_varmesystem_overblik.csv`.

- Kun radiatorer, status nej: Elmehusene 144, Kratager 21 og Randager 52.
- Med gulvvarme, status ja eller sandsynlig: de øvrige 10.

Middel-estimatet i baseline:

| Gruppe | n | Reference | Bias W | Bias % | MAE W | MAPE % | RMSE W | Korrelation |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| Alle 13 | 13 | samlet | −170 | +2,5 | 2410 | 33,7 | 2695 | 0,29 |
| Alle 13 | 13 | kun radiatorer | +997 | +33,6 | 3024 | 59,9 | 3593 | −0,21 |
| Kun radiatorer | 3 | samlet = kun radiatorer | −2155 | −25,4 | 2307 | 27,4 | 2755 | 0,43 |
| Med gulvvarme | 10 | samlet | +425 | +10,9 | 2440 | 35,6 | 2677 | 0,36 |
| Med gulvvarme | 10 | kun radiatorer | +1943 | +51,3 | 3239 | 69,7 | 3808 | −0,15 |

De tre boliger med kun radiatorer bliver i gennemsnit undervurderet med 25 %. Gruppen er lille. Elmehusene 144 er den ene af de tre og bliver mere undervurderet efter BBR-året 1968.

Boliger med stor gulvvarmeandel trækker sammenligningen mod "kun radiatorer" op. Mørkager 44 har 68,6 % gulvvarme, og Middel ligger 281 % over radiatorandelen. Flintager 9 har 35,8 % gulvvarme.

Fuld tabel, også for Min og Max: `resultater/validering_S0_opdelt_gulvvarme.csv`.

## 9. Scenarier

Middel-estimatet. Tal er bias i W, bias i %, MAE i W.

| Scenarie | Ændring | vs. samlet | vs. kun radiatorer |
|---|---|---|---|
| S0 | LTReady-baseline | −170 W, +2,5 %, MAE 2410 | +997 W, +33,6 %, MAE 3024 |
| S1 | Uden A3-byggeskik | −1984 W, −23,1 %, MAE 2222 | −816 W, +0,5 %, MAE 2324 |
| S2 | fs = 1,00 | −530 W, −2,3 %, MAE 2334 | +637 W, +27,2 %, MAE 2876 |
| S3 | B for gulv og kældervæg fra arkets temperaturfaktor | −1091 W, −9,6 %, MAE 2128 | +77 W, +18,2 %, MAE 2526 |
| S4 | Ventilation fra Excel | −91 W, +3,7 %, MAE 2390 | +1076 W, +35,4 %, MAE 3032 |
| S5 | S3 og S4 sammen | −1012 W, −8,5 %, MAE 2126 | +156 W, +20,0 %, MAE 2524 |
| S6 | Uden A3, plus S3 og S4 | −2541 W, −30,4 %, MAE 2557 | −1373 W, −7,8 %, MAE 2434 |
| S7 | Manglende U = byggeskik Min | +694 W, +14,5 %, MAE 2765 | +1861 W, +46,8 %, MAE 3380 |
| S8 | Intet linjetab | −1174 W, −11,2 %, MAE 2258 | −7 W, +16,0 %, MAE 2624 |
| S9 | Design 20/−12 for alle | −571 W, −2,7 %, MAE 2386 | +597 W, +25,9 %, MAE 2870 |

Ingen af scenarierne fjerner den store spredning. Korrelationen mod samlet ligger omkring 0,2–0,4, og mod kun radiatorer er den negativ for alle 13 samlet.

S9 sætter 20/−12 for alle. Efter BBR-årene bruger de 6 BBR-boliger allerede −12 °C i baseline, så S9 ændrer nu kun de 7 boliger med Excel-år 1965–1967.

## 10. Mønstre

- Undervurderet mod samlet: Elmehusene 144 (−50 %), Elmehusene 114 (−47 %), Elmehusene 2 (−43 %), Randager 52 (−29 %) og Borgager 38 (−20 %).
- Overvurderet: Kratager 9 (+94 %), Mørkager 43 (+46 %), Pilehusene 6 (+38 %), Pilehusene 152 (+23 %) og Mørkager 44 (+20 %).
- Tættest på: Kratager 21 (+3 %) og Elmehusene 193 (+12 %).
- A3 hæver design-U til byggeskik, så designvarmetabet Min/Max ligger over både arkets varmetab og LTReady Current. Uden A3 falder estimatet, og bias mod samlet bliver −23 %.
- Samlet bias mod samlet ydelse er lille (+2,5 % for Middel), men det dækker over store modsatrettede afvigelser. MAE er cirka 2,4 kW.
- BBR-årene fjerner den udokumenterede antagelse 1966. De gør ikke Del A mere præcis som punktestimat: Pilehusene går fra tæt match til overvurdering, fordi 1973 skifter designfremløb/retur til 80/40.

## 11. EMOData

- Der ligger ingen EMO-XML lokalt for de 13 boliger.
- EMOData-API'et, som A1/A2 bruger, svarede 401 Unauthorized uden EMOWeb-login. Der blev ikke fundet login på maskinen.
- Den offentlige søgning på sparenergi.dk blev påbegyndt, men ikke afsluttet, og den er ikke brugt som input. Borgager 38 gav "Der er ikke et gyldigt energimærke".
- Excel-arkene er derfor det primære input, som aftalt for Fase 1. BBR-år og BBR-arealer er lagt ind som dokumenteret supplement for de 6 boliger uden år i Screening.

## 12. Dashboard

Start:

```
streamlit run app.py
```

Faner:

1. Overblik og validering: nøgletal mod samlet og mod kun radiatorer, tabel pr. bolig med Excel-år, BBR-år og BBR-arealer, figurer, og opdeling i boliger med kun radiatorer vs. boliger med gulvvarme.
2. Trin-for-trin inspektion pr. bolig: A1–A2, A3, A4, A5 og A6–A8 med formler, input, kildemærkning, mellemregninger og markering af manglende EMO-XML-felter. A1–A2 viser BBR-opførelsesår, BBR-ombygningsår, BBR-boligareal og BBR-kælderareal.
3. Følsomhedsanalyse: n, fs, B-faktorer, linjetab, ventilation, designtemperaturer, fremløb/retur, antaget opførelsesår når både Excel og BBR mangler, og håndtering af manglende U. Kurver pr. bolig og MAE for alle 13.
4. Datadækning og EMOData-status, inkl. BBR-felter.
5. Del B og C: beskrivelse af trinene, upload-skabelon til målerdata og komponentkobling. Del B er ikke implementeret.

Sidebaren styrer de samme antagelser. Hvis designfremløb ikke er højere end designretur, eller retur ikke er højere end indetemperaturen, vises en fejl, og beregningen falder tilbage til LTReady-standard.

## 13. Filer

- `lt_motor/excel_udtraek.py`: udtræk af de 13 ark og overlay af BBR-felter uden at overskrive Excel-år.
- `lt_motor/del_a.py`: gennemskuelig A3 → A4 → A5 med beregningsspor.
- `lt_motor/validering.py`: scenarier, nøgletal og datadækning.
- `app.py`: Streamlit-dashboard.
- `data/excel_udtraek_13_boliger.json`: cache af Excel-udtrækket.
- `data/bbr_6_boliger.json`: dokumenterede BBR-felter for de 6 boliger.
- `data/excel_dump/`: celleudtræk med værdier og formler.
- `resultater/beregningsspor_baseline_13_boliger.json`: alle trin og mellemresultater for baseline.
- `resultater/datadaekning_13_boliger.csv`
- `resultater/validering_S0_baseline_LTReady.csv` til `validering_S9_design_20_-12.csv`
- `resultater/validering_noegletal_scenarier.csv`
- `resultater/validering_S0_opdelt_gulvvarme.csv`

Genberegning: `python -m lt_motor.validering`

## 14. Åbne spørgsmål til Peter

1. Opførelsesår for Elmehusene 2, 114, 144 og 193 samt Pilehusene 6 og 152 er nu dokumenteret fra BBR. Skal BBR-boligareal eller BBR-boligareal plus kælder nogensinde erstatte rumsummen som opvarmet areal? Baseline beholder rumsummen, fordi Pilehusene har 57 m² kælder ud over 114 m² boligareal.
2. Er arealer med areal men uden U-værdi interne flader, som skal udelades? Det gælder især tag og gulv i Elmehusene og Pilehusene.
3. Skal B-faktoren for gulve og kældervægge tages fra arkets reducerede temperaturdifferens, eller skal B = 1,0 fastholdes?
4. Skal linjetab fortsat være arkets procenttillæg, eller findes længde og ψ et andet sted?
5. Skal sammenligningen primært være mod samlet ydelse inkl. gulvvarme, eller mod radiatorandelen? LTReady Del A estimerer bygningens varmetab og dermed den samlede varmeflade, ikke kun radiatorerne.
6. Er gulvvarmestatus "sandsynlig" bekræftet for de boliger, hvor den står sådan?
7. Kan der skaffes EMOWeb-login, hvis XML senere skal bruges til at udfylde B-faktorer og linjetab?
8. Er `LTP beregning.xlsx` Mørkager 46, og skal den med senere?
9. Skal BBR-ombygningsår bruges til andet end reference? LTReady Del A bruger opførelsesår.
