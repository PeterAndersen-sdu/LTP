# -*- coding: utf-8 -*-
"""
Gennemskuelig beregningsmotor for LTReady Del A (A3 → A4 → A5),
med Peters 13 LTP-screeningsark som primært input i Fase 1.

Hvert trin gemmes som et "spor" (audit trail) med:
  - formel (LaTeX)
  - inputværdier med kilde-mærkning
  - antagelser/konstanter
  - mellemregninger
  - output

Kilde-mærkninger (bruges konsekvent i motor, dashboard og rapport):
  DOK_EXCEL   = Dokumenteret fra Excel (Peters screeningsark)
  DOK_BBR     = Dokumenteret fra BBR (Bygnings- og Boligregistret)
  LTREADY     = LTReady-standard (originalkodens konstanter/tabeller)
  ANTAGELSE   = Egen antagelse (bruges hvor Excel mangler EMO-XML-felter)
  GT          = Opmålt ground truth (Peters radiatorregistrering)
  BEREGNET    = Beregnet mellemresultat

Originalkoden (kun læst): LTReady/A. RadModel/
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, asdict
from datetime import datetime

DOK_EXCEL = "Dokumenteret fra Excel"
DOK_BBR = "Dokumenteret fra BBR"
LTREADY = "LTReady-standard"
ANTAGELSE = "Egen antagelse"
GT = "Opmålt ground truth"
BEREGNET = "Beregnet"

NOW_YR = datetime.now().year

# ---------------------------------------------------------------------------
# LTReady-standardtabeller (kopieret 1:1 fra originalkoden)
# ---------------------------------------------------------------------------
# A3_get_design_values.py, linje 44-50
TYPISKE_UVAERDIER = {
    (1700, 1929): {"Exterior wall": {"min": 1.08, "max": 1.87}, "Floor": {"min": 0.49, "max": 1.96}, "Roof": {"min": 0.78, "max": 1.47}, "Window": {"min": 4.10, "max": 4.7}},
    (1930, 1960): {"Exterior wall": {"min": 1.37, "max": 1.46}, "Floor": {"min": 0.49, "max": 1.96}, "Roof": {"min": 0.78, "max": 1.47}, "Window": {"min": 2.00, "max": 2.8}},
    (1961, 1976): {"Exterior wall": {"min": 0.43, "max": 1.30}, "Floor": {"min": 0.34, "max": 0.60}, "Roof": {"min": 0.34, "max": 0.45}, "Window": {"min": 2.00, "max": 2.8}},
    (1977, 2008): {"Exterior wall": {"min": 0.20, "max": 0.40}, "Floor": {"min": 0.20, "max": 0.40}, "Roof": {"min": 0.15, "max": 0.20}, "Window": {"min": 1.50, "max": 2.8}},
    (2009, NOW_YR): {"Exterior wall": {"min": 0.30, "max": 0.40}, "Floor": {"min": 0.20, "max": 0.40}, "Roof": {"min": 0.20, "max": 0.25}, "Window": {"min": 0.80, "max": 1.5}},
}

# A3: SEEB/BI-klassifikation → kategori
KOMPONENT_TIL_KATEGORI = {
    "Tag og loft": "Roof",
    "Ydervægge": "Exterior wall",
    "Gulve": "Floor",
    "Vinduer": "Window",
    "Døre": "Window",
    "Ovenlys": "Window",
}
KOMPONENT_TIL_SEEB = {
    "Tag og loft": "1-1-x-0", "Ydervægge": "1-2-x-0", "Gulve": "1-4-x-0",
    "Vinduer": "1-3-1-0", "Døre": "1-3-3-0", "Ovenlys": "1-3-2-0",
}

# A4_get_heatloss.py, linje 50-61
MECHVENT_REQ_YEAR = 1961
TI_DS418 = 20.0
TO_DS418 = -12.0
TYPISKE_DESIGNTEMP = {
    (1700, 1954): {"Tin": TI_DS418, "Tout_min": -6.0, "Tout_max": -15.0},
    (1955, 1967): {"Tin": TI_DS418, "Tout_min": -15.0, "Tout_max": -15.0},
    (1968, NOW_YR): {"Tin": TI_DS418, "Tout_min": TO_DS418, "Tout_max": TO_DS418},
}

# A5_get_DHTemperatures.py, linje 172-179
TYPISKE_FREM_RETUR = {
    (1700, 1960): (90.0, 70.0),
    (1961, 1972): (80.0, 60.0),
    (1973, 1978): (80.0, 40.0),
    (1979, 1998): (70.0, 40.0),
    (1999, 2012): (70.0, 40.0),
    (2013, NOW_YR): (60.0, 40.0),
}


def _slaa_op(tabel: dict, aar):
    if aar is None:
        return None, None
    for (a, b), v in tabel.items():
        if a <= aar <= b:
            return (a, b), v
    return None, None


# ---------------------------------------------------------------------------
# Parametre (konfigurerbare til følsomhedsanalyse; standard = LTReady-baseline)
# ---------------------------------------------------------------------------
@dataclass
class Parametre:
    # A5 / run_LTReady
    n: float = 1.3                       # radiatoreksponent (run_LTReady: Radn = 1.3)
    fs_liste: tuple = (0.85, 1.0, 1.05)  # radiatordimensioneringsfaktor (run_LTReady: fs)
    fs_valgt: float = 1.05               # run_LTReady: ifs = 2 → fs[2] = 1.05
    c_vand: float = 4189.0               # J/(kg K), A5
    rho_vand: float = 980.0              # kg/m3, A5
    # A4
    c_luft: float = 1005.0               # J/(kg K)
    rho_luft: float = 1.21               # kg/m3
    qa_foer_1961: float = 0.3            # l/s pr. m² (kun bygninger < 1961)
    ti_current: float = 20.0             # DS418, "Design Heatloss Current"
    to_current: float = -12.0
    # Overstyringer af designtemperaturer (None = LTReady-tabel efter opførelsesår)
    tin_design_override: float | None = None
    tout_min_override: float | None = None
    tout_max_override: float | None = None
    t_frem_override: float | None = None
    t_retur_override: float | None = None
    # Opførelsesår når både Excel og BBR mangler (Egen antagelse). Baseline bruger ikke denne værdi for de 13 boliger.
    antaget_opfoerelsesaar: int = 1966
    # A3-korrektion: 'ltready' = Design U = max(U_excel, byggeskik) ; 'fra' = brug U_excel direkte
    a3_korrektion: str = "ltready"
    # Elementer med areal men uden U-værdi i Excel: 'udelad' (som Excel selv) | 'byggeskik_min' | 'byggeskik_max'
    manglende_u: str = "udelad"
    # B-faktorer (mangler i Excel). Standard 1,0 = flade mod det fri
    b_tag: float = 1.0
    b_ydervaeg: float = 1.0
    b_gulv: float = 1.0
    b_vindue: float = 1.0
    b_doer: float = 1.0
    b_ovenlys: float = 1.0
    brug_excel_gulvfaktor: bool = False   # True: B-faktor for gulve OG kælderydervægge = arkets temperaturfaktor / arkets ΔT (dokumenteret i Excel-formel)
    # Linjetab (mangler i Excel som længde·psi). Tillæg som andel af transmissionstabet
    linjetab_metode: str = "excel_tillaeg"  # 'excel_tillaeg' | 'fast' | 'ingen'
    linjetab_fast: float = 0.10
    # Ventilation: 'ltready' (XML-felter; fallback 0,3 l/s pr m² hvis ingen ventilationsdata) | 'excel' (arkets ventilationstab, skaleret til LTReady-ΔT)
    ventilation_metode: str = "ltready"
    ventilation_l_s_m2: float = 0.3
    # Referencebetingelse for sammenligning med ground truth
    ref_frem: float = 70.0
    ref_retur: float = 40.0
    ref_inde: float = 20.0

    def b_for(self, komp: str) -> float:
        return {"Tag og loft": self.b_tag, "Ydervægge": self.b_ydervaeg, "Gulve": self.b_gulv,
                "Vinduer": self.b_vindue, "Døre": self.b_doer, "Ovenlys": self.b_ovenlys}[komp]

    def som_dict(self):
        d = asdict(self)
        d["fs_liste"] = list(self.fs_liste)
        return d


# ---------------------------------------------------------------------------
# Spor-hjælpere
# ---------------------------------------------------------------------------
def spor(trin, titel, formel_latex, inputs, konstanter, mellem, output, noter=None, tabeller=None):
    return {"trin": trin, "titel": titel, "formel_latex": formel_latex,
            "inputs": inputs, "konstanter": konstanter, "mellemregninger": mellem,
            "output": output, "noter": noter or [], "tabeller": tabeller or {}}


def iv(navn, vaerdi, enhed, kilde, kilde_detalje=""):
    return {"navn": navn, "vaerdi": vaerdi, "enhed": enhed, "kilde": kilde, "kilde_detalje": kilde_detalje}


def _r(x, nd=3):
    if x is None:
        return None
    try:
        return round(float(x), nd)
    except Exception:
        return x


# ---------------------------------------------------------------------------
# A1/A2 – datagrundlag (Excel i stedet for EMOData)
# ---------------------------------------------------------------------------
def _fmt_bbr(vaerdi, enhed=""):
    if vaerdi is None:
        return "None"
    if enhed:
        return f"{vaerdi} {enhed}".strip()
    return vaerdi


def a1_a2_datagrundlag(bolig: dict, p: Parametre) -> dict:
    aar_excel = bolig.get("opfoerelsesaar")
    aar_bbr = bolig.get("bbr_opfoerelsesaar")
    if aar_excel:
        aar_brugt, aar_kilde, aar_det = int(aar_excel), DOK_EXCEL, bolig.get("opfoerelsesaar_celle")
    elif aar_bbr:
        aar_brugt, aar_kilde = int(aar_bbr), DOK_BBR
        aar_det = (f"BBR opførelsesår for {bolig['adresse']}, {bolig.get('postnummer') or 'ukendt postnummer'}; "
                   "Excel-Screening har ikke udfyldt opførelsesår")
    else:
        aar_brugt, aar_kilde, aar_det = int(p.antaget_opfoerelsesaar), ANTAGELSE, "Opførelsesår mangler i både Excel og BBR; antaget værdi (parameter)"
    areal = bolig.get("opvarmet_areal_m2")
    if areal:
        areal_brugt, areal_kilde, areal_det = float(areal), DOK_EXCEL, bolig.get("opvarmet_areal_celle")
    else:
        areal_brugt, areal_kilde, areal_det = float(bolig["sum_rumareal_m2"]), DOK_EXCEL, f"Sum af rumarealer i fanen {bolig['beregningsfane']} (Screening!opvarmet areal ikke udfyldt)"

    # Elementliste med status
    elem = []
    mangler = []
    for e in bolig["elementer"]:
        e2 = dict(e)
        if e["areal_m2"] and e["u_vaerdi"] is None:
            e2["status"] = "Areal uden U-værdi (type ikke valgt i Excel → UA blank → ikke medregnet i arkets varmetab)"
            mangler.append(e2)
        elif not e["areal_m2"]:
            e2["status"] = "U-værdi uden areal → ingen betydning"
        else:
            e2["status"] = "OK"
        elem.append(e2)

    emo_felter = [
        {"emo_xml_felt": "BBR/YearOfConstruction", "bruges_i": "A3, A4, A5",
         "excel_daekning": "Opførelsesår i Screening" if aar_excel else ("MANGLER i Excel" + (f"; BBR {int(aar_bbr)}" if aar_bbr else "")),
         "haandtering": f"Brugt: {aar_brugt} ({aar_kilde})"},
        {"emo_xml_felt": "Zone/TotalHeatedFloorArea", "bruges_i": "A4 (ventilation, fallback)",
         "excel_daekning": "Opvarmet areal i Screening" if areal else "MANGLER i Screening – sum af rumarealer brugt",
         "haandtering": (f"Brugt: {_r(areal_brugt,1)} m² ({areal_kilde}). "
                         f"BBR boligareal {_fmt_bbr(bolig.get('bbr_boligareal_m2'), 'm²')}, "
                         f"BBR kælderareal {_fmt_bbr(bolig.get('bbr_kaelderareal_m2'), 'm²')} vises som reference og erstatter ikke Excel-rumsummen.")},
        {"emo_xml_felt": "BuildingPart Area/UValue (tag, ydervæg, gulv)", "bruges_i": "A3, A4", "excel_daekning": "Rumvis m² og U pr. komponent", "haandtering": "Brugt direkte"},
        {"emo_xml_felt": "Window Area/UValue/NumberOfWindows", "bruges_i": "A3, A4", "excel_daekning": "Rumvis m² og U for vinduer, døre, ovenlys", "haandtering": "Brugt direkte (Number = 1 pr. række, areal er samlet areal)"},
        {"emo_xml_felt": "BFactor (alle flader)", "bruges_i": "A4", "excel_daekning": "MANGLER som felt; arkets formler bruger dog reduceret ΔT for gulve/kælder", "haandtering": "Parameter (standard 1,0) eller udledt af arkets gulv-ΔT"},
        {"emo_xml_felt": "LinearThermalTransmittance Length/HeatLoss", "bruges_i": "A4", "excel_daekning": "MANGLER; arket bruger procenttillæg 'Linjetab'", "haandtering": "Arkets linjetabstillæg (dokumenteret) som standard"},
        {"emo_xml_felt": "Ventilation (NaturalVentilationWinter, MechanicalVentilationWinter, TemperatureEfficiency, UsageFactor, Area)", "bruges_i": "A4", "excel_daekning": "MANGLER som EMO-felter; arket har egen ventilationsberegning", "haandtering": "LTReady-fallback 0,3 l/s pr. m² (standard) eller arkets ventilationstab"},
        {"emo_xml_felt": "HeatDistributionSystem TypeOfSystem", "bruges_i": "A5 (1-streng → retur = frem − 10)", "excel_daekning": "Screening: Direkte/1-streng/2-streng (ofte ikke udfyldt)", "haandtering": "Ikke brugt i baseline (antaget 2-streng/ukendt)"},
        {"emo_xml_felt": "DimensioningOuterTemperature / DimensioningInnerTemperature", "bruges_i": "ikke direkte i A3-A5", "excel_daekning": "Arkets D5/D6", "haandtering": "Kun til sammenligning"},
    ]
    s = spor(
        "A1–A2", "Datagrundlag: Excel-ark i stedet for EMOData-opslag",
        r"\text{Inputdata pr. bolig fra fanerne Screening og Beregning/Calculations}",
        [iv("Opførelsesår brugt", aar_brugt, "år", aar_kilde, aar_det),
         iv("Opførelsesår i Excel", int(aar_excel) if aar_excel else None, "år", DOK_EXCEL,
            bolig.get("opfoerelsesaar_celle") or "Ikke udfyldt i Screening-fanen"),
         iv("BBR opførelsesår", int(aar_bbr) if aar_bbr else None, "år", DOK_BBR if aar_bbr else DOK_EXCEL,
            bolig.get("bbr_kilde") or "Ingen BBR-registrering lagt ind for denne bolig"),
         iv("BBR om-/tilbygningsår", bolig.get("bbr_ombygningsaar"), "år", DOK_BBR if bolig.get("bbr_kilde") else DOK_EXCEL,
            "Referencefelt; LTReady bruger opførelsesår, ikke ombygningsår"),
         iv("Opvarmet areal brugt", _r(areal_brugt, 1), "m²", areal_kilde, areal_det),
         iv("BBR boligareal", bolig.get("bbr_boligareal_m2"), "m²", DOK_BBR if bolig.get("bbr_kilde") else DOK_EXCEL,
            "Referencefelt; erstatter ikke Excel-rumsummen som opvarmet areal"),
         iv("BBR kælderareal", bolig.get("bbr_kaelderareal_m2"), "m²", DOK_BBR if bolig.get("bbr_kilde") else DOK_EXCEL,
            "Referencefelt. Pilehusene har 57 m² kælder ud over 114 m² boligareal; Excel-rumsummen dækker det opvarmede areal"),
         iv("Postnummer", bolig.get("postnummer"), "-", DOK_BBR if bolig.get("postnummer") else DOK_EXCEL,
            bolig.get("bbr_kilde") or "Ikke lagt ind fra BBR"),
         iv("Antal rumrækker", len(bolig["rum"]), "-", DOK_EXCEL, bolig["beregningsfane"]),
         iv("Antal klimaskærmselementer", len(elem), "-", DOK_EXCEL, bolig["beregningsfane"]),
         iv("Elementer med areal men uden U-værdi", len(mangler), "-", DOK_EXCEL, ", ".join(m["areal_celle"] for m in mangler))],
        [], [],
        {"opfoerelsesaar_brugt": aar_brugt, "opfoerelsesaar_kilde": aar_kilde,
         "opfoerelsesaar_excel": int(aar_excel) if aar_excel else None,
         "bbr_opfoerelsesaar": int(aar_bbr) if aar_bbr else None,
         "bbr_ombygningsaar": bolig.get("bbr_ombygningsaar"),
         "bbr_boligareal_m2": bolig.get("bbr_boligareal_m2"),
         "bbr_kaelderareal_m2": bolig.get("bbr_kaelderareal_m2"),
         "postnummer": bolig.get("postnummer"),
         "opvarmet_areal_brugt_m2": areal_brugt, "opvarmet_areal_kilde": areal_kilde},
        ["LTReadys A1/A2 henter energimærke-ID og EMO-XML via EMOWeb (kræver login). I Fase 1 bruges Peters screeningsark som primært input.",
         "Når Screening mangler opførelsesår, bruges dokumenteret BBR-opførelsesår. Excel-året overskrives ikke.",
         "Opvarmet areal er Screening-areal eller sum af rumarealer. BBR-boligareal og BBR-kælderareal vises som reference.",
         "Felter som EMO-XML har, men Excel mangler, er listet i tabellen 'EMO-XML-felter'."],
        {"elementer": elem, "emo_felter": emo_felter, "screening_typer": bolig.get("screening_typer", [])},
    )
    return {"spor": s, "aar": aar_brugt, "aar_kilde": aar_kilde, "areal": areal_brugt, "areal_kilde": areal_kilde,
            "elementer": elem, "emo_felter": emo_felter}


# ---------------------------------------------------------------------------
# A3 – design U-værdier
# ---------------------------------------------------------------------------
def a3_design_u(grundlag: dict, p: Parametre) -> dict:
    aar = grundlag["aar"]
    periode, typ = _slaa_op(TYPISKE_UVAERDIER, aar)
    raekker = []
    for e in grundlag["elementer"]:
        if not e["areal_m2"]:
            continue
        kat = KOMPONENT_TIL_KATEGORI[e["komponent"]]
        bmin = typ[kat]["min"] if typ else None
        bmax = typ[kat]["max"] if typ else None
        u = e["u_vaerdi"]
        u_kilde = DOK_EXCEL
        noter = ""
        if u is None:
            if p.manglende_u == "udelad":
                raekker.append({**_elem_basis(e), "kategori": kat, "byggeskik_min": bmin, "byggeskik_max": bmax,
                                "u_brugt": None, "u_kilde": DOK_EXCEL, "design_u_min": None, "design_u_max": None,
                                "medregnet": False, "note": "Udeladt: areal uden U-værdi (som i Excel)"})
                continue
            u = bmin if p.manglende_u == "byggeskik_min" else bmax
            u_kilde = LTREADY
            noter = f"U manglede i Excel; sat til byggeskik-{p.manglende_u.split('_')[1]} for perioden"
        if p.a3_korrektion == "ltready" and bmin is not None:
            dmin = u if u > bmin else bmin
            dmax = u if u > bmax else bmax
        else:
            dmin = dmax = u
        raekker.append({**_elem_basis(e), "kategori": kat, "byggeskik_min": bmin, "byggeskik_max": bmax,
                        "u_brugt": u, "u_kilde": u_kilde, "design_u_min": dmin, "design_u_max": dmax,
                        "medregnet": True, "note": noter})
    s = spor(
        "A3", "Design U-værdier ud fra byggeskik og opførelsesår",
        r"U_{\text{design,min}} = \max(U_{\text{Excel}}, U_{\text{byggeskik,min}}), \qquad U_{\text{design,max}} = \max(U_{\text{Excel}}, U_{\text{byggeskik,max}})",
        [iv("Opførelsesår", aar, "år", grundlag["aar_kilde"]),
         iv("Byggeskik-periode", f"{periode[0]}–{periode[1]}" if periode else None, "", LTREADY, "A3_get_design_values.py typical_uvalues")],
        [{"navn": f"Byggeskik {k}", "min": v["min"], "max": v["max"], "kilde": LTREADY} for k, v in (typ or {}).items()],
        [], {"antal_elementer_medregnet": sum(1 for r in raekker if r["medregnet"]),
             "antal_elementer_udeladt": sum(1 for r in raekker if not r["medregnet"]),
             "a3_korrektion": p.a3_korrektion},
        ["LTReady vælger den STØRSTE af energimærkets U-værdi og byggeskik-værdien, dvs. design-U kan kun blive højere end den registrerede.",
         "Kilde til byggeskik: historiske bygningsreglementer og byggeskik (Byggeskik.dk, J. Engelmark) jf. A3-docstring."],
        {"elementer": raekker},
    )
    return {"spor": s, "raekker": raekker, "periode": periode}


def _elem_basis(e):
    return {"raekke": e["raekke"], "rum": e["rum"], "komponent": e["komponent"], "areal_m2": e["areal_m2"],
            "areal_celle": e["areal_celle"], "type": e["type"], "u_excel": e["u_vaerdi"], "u_celle": e["u_celle"],
            "temperaturfaktor_formel": e.get("temperaturfaktor_formel")}


# ---------------------------------------------------------------------------
# A4 – designvarmetab
# ---------------------------------------------------------------------------
def _b_fra_excel(e, bolig):
    """Udleder gulvets 'B-faktor' af arkets temperaturfaktor: ΔT_gulv / ΔT_ude."""
    f = (e.get("temperaturfaktor_formel") or "").strip("()")
    d = bolig["ark_design"]
    dt_ude = d["deltaT_ude_K"]
    if f == "$D$7":
        dt = dt_ude
    elif f == "$D$6-8":
        dt = d["inde_C"] - 8
    elif f == "$D$8":
        dt = d["deltaT_gulv_K_celle_D8"]
    else:
        return None, f
    if dt is None or not dt_ude:
        return None, f
    return dt / dt_ude, f


def a4_varmetab(grundlag: dict, a3: dict, bolig: dict, p: Parametre) -> dict:
    aar = grundlag["aar"]
    periode, dt = _slaa_op(TYPISKE_DESIGNTEMP, aar)
    tin = dt["Tin"]
    tout_min = dt["Tout_min"]
    tout_max = dt["Tout_max"]
    t_kilde = LTREADY
    if p.tin_design_override is not None:
        tin = p.tin_design_override; t_kilde = ANTAGELSE
    if p.tout_min_override is not None:
        tout_min = p.tout_min_override; t_kilde = ANTAGELSE
    if p.tout_max_override is not None:
        tout_max = p.tout_max_override; t_kilde = ANTAGELSE
    inkl_mek = not (aar < MECHVENT_REQ_YEAR)

    # linjetabstillæg
    if p.linjetab_metode == "excel_tillaeg":
        lt = bolig["ark_design"]["linjetab_tillaeg"] or 0.0
        lt_kilde, lt_det = DOK_EXCEL, bolig["ark_design"]["linjetab_celle"] + " ('Linjetab', tillæg til transmissionstab)"
    elif p.linjetab_metode == "fast":
        lt, lt_kilde, lt_det = p.linjetab_fast, ANTAGELSE, "Fast tillæg valgt i følsomhedsanalyse"
    else:
        lt, lt_kilde, lt_det = 0.0, ANTAGELSE, "Linjetab udeladt"

    # ventilation
    areal = grundlag["areal"]
    excel_vent = sum((r["ventilationstab_W"] or 0) + (r["mek_ventilationstab_W"] or 0) for r in bolig["rum"])
    dt_ark = bolig["ark_design"]["deltaT_ude_K"]

    varianter = {
        "Min": {"u_kol": "design_u_min", "tin": tin, "tout": tout_min},
        "Max": {"u_kol": "design_u_max", "tin": tin, "tout": tout_max},
        "Current": {"u_kol": "u_brugt", "tin": p.ti_current, "tout": p.to_current},
    }
    resultater = {}
    for navn, v in varianter.items():
        dT = v["tin"] - v["tout"]
        linjer = []
        sum_vinduer = 0.0   # vinduer, døre, ovenlys (LTReady 'windows')
        sum_dele = {"Tag og loft": 0.0, "Ydervægge": 0.0, "Gulve": 0.0}
        for e in a3["raekker"]:
            if not e["medregnet"]:
                linjer.append({**e, "b_faktor": None, "b_kilde": None, "varmetab_W": 0.0})
                continue
            komp = e["komponent"]
            b = p.b_for(komp)
            b_kilde = ANTAGELSE if b == 1.0 else ANTAGELSE
            b_det = "B-faktor findes ikke i Excel; standard 1,0 (flade mod det fri)"
            if komp in ("Gulve", "Ydervægge") and p.brug_excel_gulvfaktor:
                bg, f = _b_fra_excel(e, bolig)
                if bg is not None:
                    b, b_kilde, b_det = bg, DOK_EXCEL, f"Udledt af arkets gulvformel: faktor {f} / ΔT_ude ({dt_ark} K)"
            if komp == "Ydervægge" and (e.get("temperaturfaktor_formel") or "") == "$D$8":
                b_det += "; bemærk: arket bruger kælder-ΔT for denne væg (kælderydervæg)"
            u = e[v["u_kol"]]
            q = e["areal_m2"] * u * b * dT
            if komp in ("Vinduer", "Døre", "Ovenlys"):
                sum_vinduer += q
            else:
                sum_dele[komp] += q
            linjer.append({**e, "u_anvendt": u, "b_faktor": b, "b_kilde": b_kilde, "b_detalje": b_det, "varmetab_W": q})
        transmission = sum_vinduer + sum(sum_dele.values())
        linjetab = lt * transmission
        if p.ventilation_metode == "excel":
            vent = excel_vent * dT / dt_ark if dt_ark else 0.0
            vent_kilde = DOK_EXCEL
            vent_det = f"Arkets ventilationstab {_r(excel_vent,1)} W ved arkets ΔT {dt_ark} K, skaleret med {dT}/{dt_ark}"
            q_vent = None
        else:
            q_vent = p.ventilation_l_s_m2 * areal
            vent = q_vent * p.c_luft * p.rho_luft / 1000 * dT
            vent_kilde = LTREADY
            vent_det = ("LTReadys fallback når XML ikke har ventilationsdata: q = 0,3 l/s pr. m² · opvarmet areal. "
                        "For bygninger ≥ 1961 bruges i LTReady de naturlige ventilationsdata fra XML; de findes ikke i Excel.")
        total = transmission + linjetab + vent
        resultater[navn] = {
            "tin": v["tin"], "tout": v["tout"], "deltaT": dT,
            "vinduer_doere_ovenlys_W": sum_vinduer, "tag_W": sum_dele["Tag og loft"],
            "ydervaegge_W": sum_dele["Ydervægge"], "gulve_W": sum_dele["Gulve"],
            "transmission_W": transmission, "linjetab_tillaeg": lt, "linjetab_W": linjetab,
            "ventilation_W": vent, "ventilation_kilde": vent_kilde, "ventilation_detalje": vent_det,
            "total_W": total, "linjer": linjer,
        }

    s = spor(
        "A4", "Designvarmetab (Min, Max og Current)",
        r"\Phi = \left[\sum_j A_j U_j b_j\right](1 + f_{\text{linje}})\,(T_{ude,design}) + \dot{V}\,\rho c\,(T_{inde}-T_{ude})"
        r"\\ \Phi_{\text{trans}} = \sum A\,U\,b\,(T_{inde}-T_{ude})",
        [iv("Tin design", tin, "°C", t_kilde, f"A4 typical_designTemperature, periode {periode}"),
         iv("Tout design (Min)", tout_min, "°C", t_kilde, f"periode {periode}"),
         iv("Tout design (Max)", tout_max, "°C", t_kilde, f"periode {periode}"),
         iv("Ti / To (Current)", f"{p.ti_current} / {p.to_current}", "°C", LTREADY, "A4: Ti = 20, To = -12 (DS418)"),
         iv("Opvarmet areal", _r(areal, 1), "m²", grundlag["areal_kilde"]),
         iv("Linjetabstillæg", lt, "-", lt_kilde, lt_det),
         iv("Mekanisk ventilation medregnet (LTReady)", inkl_mek, "-", LTREADY, "A4: False for opførelsesår < 1961")],
        [{"navn": "c_luft", "vaerdi": p.c_luft, "enhed": "J/(kg K)", "kilde": LTREADY},
         {"navn": "rho_luft", "vaerdi": p.rho_luft, "enhed": "kg/m³", "kilde": LTREADY},
         {"navn": "qa fallback", "vaerdi": p.ventilation_l_s_m2, "enhed": "l/s pr. m²", "kilde": LTREADY}],
        [{"variant": k, **{kk: _r(vv, 2) for kk, vv in v.items() if kk != "linjer"}} for k, v in resultater.items()],
        {k: _r(v["total_W"], 1) for k, v in resultater.items()},
        ["LTReady beregner linjetab som Σ længde·ψ·b·ΔT fra XML. Excel har kun et procenttillæg; tillægget lægges her på transmissionstabet (som i Excel: (1+Linjetab)).",
         "B-faktorer findes ikke i Excel. Standard 1,0 for alle flader (Egen antagelse). Arkets gulv-temperaturfaktor kan bruges som dokumenteret alternativ.",
         f"Til sammenligning: arkets eget dimensionerende varmetab = {_r(bolig.get('ark_total_varmetab_W'),1)} W ({bolig.get('ark_total_celle')})."],
        {f"linjer_{k}": v["linjer"] for k, v in resultater.items()},
    )
    return {"spor": s, "resultater": resultater, "tin": tin, "tout_min": tout_min, "tout_max": tout_max}


# ---------------------------------------------------------------------------
# A5 – nominelle radiatorparametre
# ---------------------------------------------------------------------------
def lmtd(ts, tr, ti):
    return (ts - tr) / math.log((ts - ti) / (tr - ti))


def a5_radiator(grundlag: dict, a4: dict, bolig: dict, p: Parametre, anlaegstype: str | None = None) -> dict:
    aar = grundlag["aar"]
    periode, fr = _slaa_op(TYPISKE_FREM_RETUR, aar)
    ts, tr = fr
    f_kilde = LTREADY
    noter = []
    etstreng = bool(anlaegstype and "1-streng" in str(anlaegstype))
    if etstreng:
        tr = ts - 10
        noter.append("Screening markerer 1-streng: LTReady sætter retur = frem − 10 for 'Unified'-systemer. Ikke brugt i baseline.")
    if p.t_frem_override is not None:
        ts = p.t_frem_override; f_kilde = ANTAGELSE
    if p.t_retur_override is not None:
        tr = p.t_retur_override; f_kilde = ANTAGELSE
    ti = a4["tin"]
    L = lmtd(ts, tr, ti)
    L_ref = lmtd(p.ref_frem, p.ref_retur, p.ref_inde)
    ud = {}
    for variant in ("Min", "Max"):
        phi = a4["resultater"][variant]["total_W"]
        rækker = []
        for fs in p.fs_liste:
            P = phi * fs
            K = P / L ** p.n
            m = P / (p.c_vand * p.rho_vand * (ts - tr)) * 3600.0  # kg/h for læsbarhed
            phi_ref = K * L_ref ** p.n
            rækker.append({"fs": fs, "radiator_power_W": P, "K_W_pr_Kn": K, "design_massflow_kg_s": m / 3600.0,
                           "design_massflow_kg_h": m, "ydelse_ved_ref_W": phi_ref})
        ud[variant] = rækker
    # Current: varmetab ved 20/-12 omregnet til reference via samme K-forhold – kun informativt
    s = spor(
        "A5", "Nominelle radiatorparametre (K, massestrøm) og ydelse ved 70/40/20",
        r"\Delta T_{ln} = \frac{T_f - T_r}{\ln\frac{T_f - T_i}{T_r - T_i}}, \qquad K = \frac{f_s\,\Phi_{\text{design}}}{\Delta T_{ln}^{\,n}}, \qquad \dot m = \frac{f_s\,\Phi_{\text{design}}}{c\,\rho\,(T_f - T_r)}"
        r"\\ \Phi_{70/40/20} = K \cdot \Delta T_{ln,70/40/20}^{\,n} = f_s\,\Phi_{\text{design}}\left(\frac{\Delta T_{ln,70/40/20}}{\Delta T_{ln,design}}\right)^{n}",
        [iv("Design fremløb", ts, "°C", f_kilde, f"A5 typical_supplyreturn, periode {periode}"),
         iv("Design retur", tr, "°C", f_kilde, f"A5 typical_supplyreturn, periode {periode}"),
         iv("Tin design", ti, "°C", LTREADY),
         iv("Radiatoreksponent n", p.n, "-", LTREADY, "run_LTReady: Radn = 1.3"),
         iv("Dimensioneringsfaktor fs", list(p.fs_liste), "-", LTREADY, "run_LTReady: fs = [0.85, 1.0, 1.05], ifs = 2"),
         iv("Designvarmetab Min / Max", f"{_r(a4['resultater']['Min']['total_W'],1)} / {_r(a4['resultater']['Max']['total_W'],1)}", "W", BEREGNET, "fra A4")],
        [{"navn": "c_vand", "vaerdi": p.c_vand, "enhed": "J/(kg K)", "kilde": LTREADY},
         {"navn": "rho_vand", "vaerdi": p.rho_vand, "enhed": "kg/m³", "kilde": LTREADY}],
        [{"navn": "LMTD design", "vaerdi": _r(L, 3), "enhed": "K"},
         {"navn": f"LMTD {p.ref_frem:g}/{p.ref_retur:g}/{p.ref_inde:g}", "vaerdi": _r(L_ref, 3), "enhed": "K"},
         {"navn": "Forhold (LMTD_ref/LMTD_design)^n", "vaerdi": _r((L_ref / L) ** p.n, 4)}],
        {"Min": [{k: _r(v, 4) for k, v in r.items()} for r in ud["Min"]],
         "Max": [{k: _r(v, 4) for k, v in r.items()} for r in ud["Max"]]},
        ["LTReady A5 beregner K og massestrøm ved de historiske designfrem-/returtemperaturer. Ydelsen ved 70/40/20 er afledt her (samme K), så den kan sammenlignes med Peters ground truth.",
         "Ground truth K_rad er defineret med aritmetisk overtemperatur: K = Φ/(35 K)^1,3. LTReadys K bruger logaritmisk middeltemperatur. Sammenligningen sker derfor på ydelse i W ved 70/40/20."] + noter,
        {},
    )
    return {"spor": s, "ts": ts, "tr": tr, "ti": ti, "lmtd_design": L, "lmtd_ref": L_ref, "varianter": ud, "etstreng_markeret": etstreng}


# ---------------------------------------------------------------------------
# A6–A8 – flade tabeller og aggregering (pr. bolig = pr. komponent i Fase 1)
# ---------------------------------------------------------------------------
def a6_a8_aggregering(grundlag, a3, a4, a5, bolig) -> dict:
    rækker = []
    for variant in ("Min", "Max"):
        res = a4["resultater"][variant]
        for r in a5["varianter"][variant]:
            rækker.append({"variant": variant, "fs": r["fs"], "Tin design": a4["tin"],
                           "Tout design": res["tout"], "T design supply": a5["ts"], "T design return": a5["tr"],
                           "windows (vinduer+døre+ovenlys)": res["vinduer_doere_ovenlys_W"],
                           "buildingparts (tag+væg+gulv)": res["tag_W"] + res["ydervaegge_W"] + res["gulve_W"],
                           "linelosses (tillæg)": res["linjetab_W"], "ventilation": res["ventilation_W"],
                           "TotalHeatloss": res["total_W"], "Radiator power": r["radiator_power_W"],
                           "K": r["K_W_pr_Kn"], "Design massFlow": r["design_massflow_kg_s"]})
    cur = a4["resultater"]["Current"]
    s = spor(
        "A6–A8", "Flade tabeller (A6 BBR, A7 design) og aggregering pr. komponent (A8)",
        r"\text{A8: sum af varmetab, K, massestrøm og radiatorydelse pr. component\_id; arealvægtede temperaturer}",
        [iv("Opførelsesår brugt", grundlag["aar"], "år", grundlag["aar_kilde"]),
         iv("Opvarmet areal brugt", _r(grundlag["areal"], 1), "m²", grundlag["areal_kilde"])],
        [], [],
        {"current_TotalHeatloss_W": _r(cur["total_W"], 1)},
        ["Hver bolig er her sin egen 'component' (én bolig = én komponent), så A8-aggregeringen ændrer ikke tallene.",
         "A8 vælger desuden det nyeste energimærke pr. komponent (get_latest_EPC). Ikke relevant uden EMO-data."],
        {"design_tabel": rækker,
         "current": {k: _r(v, 2) for k, v in cur.items() if k != "linjer"}},
    )
    return {"spor": s}


def beregn_bolig(bolig: dict, p: Parametre | None = None, anlaegstype: str | None = None) -> dict:
    p = p or Parametre()
    g = a1_a2_datagrundlag(bolig, p)
    a3 = a3_design_u(g, p)
    a4 = a4_varmetab(g, a3, bolig, p)
    a5 = a5_radiator(g, a4, bolig, p, anlaegstype)
    a8 = a6_a8_aggregering(g, a3, a4, a5, bolig)

    def valg(variant):
        for r in a5["varianter"][variant]:
            if abs(r["fs"] - p.fs_valgt) < 1e-9:
                return r
        return a5["varianter"][variant][-1]

    v_min, v_max = valg("Min"), valg("Max")
    return {
        "adresse": bolig["adresse"],
        "parametre": p.som_dict(),
        "grundlag": g, "a3": a3, "a4": a4, "a5": a5, "a8": a8,
        "resultat": {
            "fs_valgt": p.fs_valgt,
            "Min_design_varmetab_W": a4["resultater"]["Min"]["total_W"],
            "Max_design_varmetab_W": a4["resultater"]["Max"]["total_W"],
            "Current_varmetab_W": a4["resultater"]["Current"]["total_W"],
            "Min_radiator_power_W": v_min["radiator_power_W"],
            "Max_radiator_power_W": v_max["radiator_power_W"],
            "Min_K": v_min["K_W_pr_Kn"], "Max_K": v_max["K_W_pr_Kn"],
            "Min_ydelse_70_40_20_W": v_min["ydelse_ved_ref_W"],
            "Max_ydelse_70_40_20_W": v_max["ydelse_ved_ref_W"],
            "Middel_ydelse_70_40_20_W": 0.5 * (v_min["ydelse_ved_ref_W"] + v_max["ydelse_ved_ref_W"]),
            "T_design_frem": a5["ts"], "T_design_retur": a5["tr"],
        },
        "spor": [g["spor"], a3["spor"], a4["spor"], a5["spor"], a8["spor"]],
    }
