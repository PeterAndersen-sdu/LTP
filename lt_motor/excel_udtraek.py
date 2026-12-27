# -*- coding: utf-8 -*-
"""
Udtræk af klimaskærmsdata fra Peters 13 LTP-screeningsark (kun læsning af originalerne).

Hvert rum i fanen 'Beregning' (Borgager 38: 'Calculations') har kolonner for:
  I..L  Tag og loft (m2, type, U, UA)
  M..P  Ydervægge
  Q..T  Gulve
  U..X  Vinduer
  Y..AB Døre
  AC..AF Ovenlys
  AG    Transmissionstab inkl. linjetabstillæg (1+linjetab)
  AK    Ventilationstab (infiltration)
  AQ    Mekanisk ventilationstab
  AR    Totalt tab

Udtrækket gemmer både værdier og formler, så hver værdi kan spores til en celle.
"""
from __future__ import annotations

import glob
import json
import os
import re
import warnings
from pathlib import Path

import openpyxl

ROD = Path(__file__).resolve().parent.parent
DATA = ROD / "data"
BBR_JSON = DATA / "bbr_6_boliger.json"
BBR_FELTER = (
    "bbr_opfoerelsesaar",
    "bbr_ombygningsaar",
    "bbr_boligareal_m2",
    "bbr_kaelderareal_m2",
    "postnummer",
    "bbr_kilde",
)


def _sti_fra_env(navn: str, standard: Path) -> Path:
    vaerdi = os.environ.get(navn)
    return Path(vaerdi).expanduser() if vaerdi else standard


# Kilde- og outputstier: argument, ellers miljøvariabel, ellers repo-relative defaults.
KILDE_MAPPE = str(_sti_fra_env("LTP_EXCEL_MAPPE", DATA / "raw"))
UDTRAEK_JSON = _sti_fra_env("LTP_UDTRAEK_JSON", DATA / "excel_udtraek_13_boliger.json")
UDELAD = {"LTP beregning.xlsx"}  # ikke bekræftet adresse (sandsynligvis Mørkager 46)

KOMPONENTER = {
    "Tag og loft": ("I", "J", "K", "L"),
    "Ydervægge": ("M", "N", "O", "P"),
    "Gulve": ("Q", "R", "S", "T"),
    "Vinduer": ("U", "V", "W", "X"),
    "Døre": ("Y", "Z", "AA", "AB"),
    "Ovenlys": ("AC", "AD", "AE", "AF"),
}


def adresse_fra_filnavn(f: str) -> str:
    a = os.path.basename(f).replace(".xlsx", "").strip()
    if a.startswith("LTP "):
        a = a[4:]
    return a


def _num(v):
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    return None


def _screening_felter(ws):
    """Finder opførelsesår, opvarmet areal og adresse skrevet i arket."""
    ud = {"opfoerelsesaar": None, "opfoerelsesaar_celle": None,
          "opvarmet_areal_m2": None, "opvarmet_areal_celle": None,
          "adresse_i_ark": None}
    for row in ws.iter_rows():
        for c in row:
            if not isinstance(c.value, str):
                continue
            t = c.value.strip().lower()
            r = c.row
            if t.startswith("opførelsesår") or t.startswith("opfoerelsesaar"):
                for col in ("C", "D", "E"):
                    v = _num(ws[f"{col}{r}"].value)
                    if v:
                        ud["opfoerelsesaar"] = int(v)
                        ud["opfoerelsesaar_celle"] = f"Screening!{col}{r}"
                        break
            if t.startswith("opvarmet areal") or t.startswith("samlet areal"):
                for col in ("C", "D", "E", "F"):
                    v = _num(ws[f"{col}{r}"].value)
                    if v:
                        ud["opvarmet_areal_m2"] = v
                        ud["opvarmet_areal_celle"] = f"Screening!{col}{r}"
                        break
            if t.startswith("adresse"):
                for col in ("C", "D", "E", "F"):
                    v = ws[f"{col}{r}"].value
                    if isinstance(v, str) and v.strip():
                        ud["adresse_i_ark"] = v.strip()
                        break
    return ud


def _screening_typer(ws):
    """Klimaskærmstyper og U-værdier som registreret på fanen Screening (dokumentation)."""
    typer = []
    sektion = None
    for row in ws.iter_rows():
        a = row[0].value
        if isinstance(a, str) and a.strip() in ("Tag og loft", "Ydervægge", "Gulve", "Døre", "Vinduer", "Ovenlys"):
            sektion = a.strip()
            continue
        if isinstance(a, str) and a.strip().startswith("Type ") and sektion:
            b = ws[f"B{row[0].row}"].value
            f = ws[f"F{row[0].row}"].value
            h = ws[f"H{row[0].row}"].value
            if b is None and _num(f) is None:
                continue
            typer.append({"sektion": sektion, "type": a.strip(),
                          "beskrivelse": b if isinstance(b, str) else None,
                          "u_vaerdi": _num(f), "u_raa": f if not isinstance(f, (int, float)) else None,
                          "kommentar": h if isinstance(h, str) else None,
                          "celle": f"Screening!F{row[0].row}"})
    return typer


def udtraek_bolig(path: str) -> dict:
    warnings.filterwarnings("ignore")
    wbv = openpyxl.load_workbook(path, data_only=True)
    wbf = openpyxl.load_workbook(path, data_only=False)
    engelsk = "Calculations" in wbv.sheetnames
    calc_navn = "Calculations" if engelsk else "Beregning"
    cv, cf = wbv[calc_navn], wbf[calc_navn]
    sv = wbv["Screening"]

    bolig = {"adresse": adresse_fra_filnavn(path), "kildefil": os.path.basename(path),
             "beregningsfane": calc_navn, "sprog": "engelsk" if engelsk else "dansk"}
    bolig.update(_screening_felter(sv))
    bolig["screening_typer"] = _screening_typer(sv)

    # Designbetingelser i arket
    def celle(c):
        return _num(cv[c].value)
    bolig["ark_design"] = {
        "fremloeb_C": celle("D3"), "retur_C": celle("D4"),
        "ude_C": celle("D5"), "inde_C": celle("D6"),
        "deltaT_ude_K": celle("D7"),
        "deltaT_gulv_K_celle_D8": None if engelsk else celle("D8"),
        "linjetab_tillaeg": celle("AG10") if engelsk else celle("AG11"),
        "linjetab_celle": f"{calc_navn}!" + ("AG10" if engelsk else "AG11"),
    }

    # Rumrækker
    start = 14 if engelsk else 15
    rum = []
    elementer = []
    for r in range(start, 501):
        navn = cv[f"B{r}"].value if not engelsk else cv[f"C{r}"].value
        rid = cv[f"C{r}"].value if not engelsk else None
        if navn is None and rid is None:
            # Borgager: ekstra rækker uden rum-navn men med ydervæg (fx række 15)
            har_data = any(_num(cv[f"{c}{r}"].value) for c in ("D", "I", "M", "Q", "U", "Y", "AC"))
            if not har_data:
                continue
        if isinstance(navn, str) and navn.strip() in ("-", "Total", "I alt"):
            continue
        # Spring sum-/totalrækker over (fx Elmehusene 114/144 række 475: =SUM(M15:M23))
        if any(isinstance(cf[f"{c}{r}"].value, str) and "SUM(" in cf[f"{c}{r}"].value.upper()
               for c in ("D", "I", "M", "Q", "U", "Y", "AC", "AG")):
            continue
        ag_formel = cf[f"AG{r}"].value if isinstance(cf[f"AG{r}"].value, str) else ""
        ruminfo = {"raekke": r, "rum": navn, "rum_id": rid,
                   "gulvareal_m2": _num(cv[f"D{r}"].value),
                   "gulvareal_formel": cf[f"D{r}"].value if isinstance(cf[f"D{r}"].value, str) else None,
                   "rumhoejde_m": _num(cv[f"E{r}"].value),
                   "ydervaeg_laengde_m": _num(cv[f"F{r}"].value),
                   "transmissionstab_W": _num(cv[f"AG{r}"].value),
                   "transmissionstab_formel": cf[f"AG{r}"].value,
                   "ventilationstab_W": _num(cv[f"AK{r}"].value),
                   "ventilationstab_formel": cf[f"AK{r}"].value,
                   "mek_ventilationstab_W": _num(cv[f"AQ{r}"].value),
                   "totalt_tab_W": _num(cv[f"AR{r}"].value)}
        rum.append(ruminfo)
        for komp, (ca, ct, cu, cua) in KOMPONENTER.items():
            areal = _num(cv[f"{ca}{r}"].value)
            typ = cv[f"{ct}{r}"].value
            u = _num(cv[f"{cu}{r}"].value)
            ua = _num(cv[f"{cua}{r}"].value)
            if areal in (None, 0.0) and u is None and typ is None:
                continue
            # Temperaturfaktor brugt i arkets transmissionsformel for denne komponent
            kol = {"Tag og loft": "L", "Ydervægge": "P", "Gulve": "T", "Vinduer": "X", "Døre": "AB", "Ovenlys": "AF"}[komp]
            m = re.search(kol + str(r) + r'\*(\([^)]*\)|\$D\$\d+)', ag_formel)
            faktor = m.group(1) if m else None
            elementer.append({
                "temperaturfaktor_formel": faktor,
                "raekke": r, "rum": navn, "komponent": komp,
                "areal_m2": areal, "areal_celle": f"{calc_navn}!{ca}{r}",
                "areal_formel": cf[f"{ca}{r}"].value if isinstance(cf[f"{ca}{r}"].value, str) and str(cf[f"{ca}{r}"].value).startswith("=") else None,
                "type": typ, "u_vaerdi": u, "u_celle": f"{calc_navn}!{cu}{r}",
                "u_formel": cf[f"{cu}{r}"].value if isinstance(cf[f"{cu}{r}"].value, str) else None,
                "ua": ua,
            })
    bolig["rum"] = rum
    bolig["elementer"] = elementer
    # Arkets egne totaler
    tot_r = 501 if engelsk else 503
    bolig["ark_total_varmetab_W"] = _num(cv[f"AR{tot_r}"].value)
    bolig["ark_total_celle"] = f"{calc_navn}!AR{tot_r}"
    bolig["sum_rumareal_m2"] = sum(x["gulvareal_m2"] or 0 for x in rum)
    return bolig


def indlaes_bbr(sti: str | Path | None = None) -> dict:
    """Dokumenterede BBR-felter for de 6 boliger uden opførelsesår i Excel."""
    sti = Path(sti) if sti is not None else BBR_JSON
    if not sti.is_file():
        return {"kilde": "Dokumenteret fra BBR", "boliger": {}}
    with open(sti, encoding="utf-8") as fh:
        return json.load(fh)


def anvend_bbr(boliger: list, bbr: dict | None = None) -> list:
    """Læg BBR-metadata på uden at overskrive Excel-felter som opfoerelsesaar."""
    bbr = bbr if bbr is not None else indlaes_bbr()
    kilde = bbr.get("kilde", "Dokumenteret fra BBR")
    opslag = bbr.get("boliger") or {}
    ud = []
    for b in boliger:
        b2 = dict(b)
        rec = opslag.get(b2["adresse"])
        if rec:
            for felt in ("bbr_opfoerelsesaar", "bbr_ombygningsaar", "bbr_boligareal_m2",
                         "bbr_kaelderareal_m2", "postnummer"):
                b2[felt] = rec.get(felt)
            b2["bbr_kilde"] = kilde
        else:
            for felt in BBR_FELTER:
                b2.setdefault(felt, None)
        ud.append(b2)
    return ud


def excel_uden_bbr(boliger: list) -> list:
    """Fjern BBR-overlay, så Excel-cachen kun indeholder udtræk fra arkene."""
    ud = []
    for b in boliger:
        ud.append({k: v for k, v in b.items() if k not in BBR_FELTER})
    return ud


def udtraek_alle(mappe: str | None = None, cache: str | Path | None = None) -> list:
    """Læs de 13 Excel-ark, hvis de findes; ellers den gemte JSON-cache i data/.

    BBR-felter lægges på bagefter og overskriver ikke Excel-opførelsesår.
    """
    mappe = mappe or KILDE_MAPPE
    cache_sti = Path(cache) if cache is not None else UDTRAEK_JSON
    filer = []
    if os.path.isdir(mappe):
        filer = [
            f for f in sorted(glob.glob(os.path.join(mappe, "*.xlsx")))
            if os.path.basename(f) not in UDELAD
        ]
    if filer:
        return anvend_bbr([udtraek_bolig(f) for f in filer])
    if cache_sti.is_file():
        with open(cache_sti, encoding="utf-8") as fh:
            return anvend_bbr(json.load(fh))
    raise FileNotFoundError(
        f"Ingen Excel-ark i {mappe} og ingen cache {cache_sti}. "
        "Læg de 13 ark i kildemappen, eller sæt LTP_EXCEL_MAPPE / LTP_UDTRAEK_JSON."
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Udtræk klimaskærmsdata fra LTP-screeningsark.")
    parser.add_argument("--kilde", default=KILDE_MAPPE, help="Mappe med Excel-ark (env: LTP_EXCEL_MAPPE)")
    parser.add_argument("--ud", default=str(UDTRAEK_JSON), help="Output-JSON (env: LTP_UDTRAEK_JSON)")
    args = parser.parse_args()
    data = udtraek_alle(args.kilde, cache=args.ud)
    ud_sti = Path(args.ud)
    ud_sti.parent.mkdir(parents=True, exist_ok=True)
    with open(ud_sti, "w", encoding="utf-8") as fh:
        json.dump(excel_uden_bbr(data), fh, ensure_ascii=False, indent=1, default=str)
    for b in data:
        print(b["adresse"], b["opfoerelsesaar"], b.get("bbr_opfoerelsesaar"),
              b["opvarmet_areal_m2"], round(b["sum_rumareal_m2"], 1),
              len(b["rum"]), len(b["elementer"]), b["ark_total_varmetab_W"], b["ark_design"])
