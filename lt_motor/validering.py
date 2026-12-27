# -*- coding: utf-8 -*-
"""
Validering af LTReady Del A (A3→A4→A5) mod Peters opmålte ground truth
for de 13 bekræftede boliger fra Peters egne Excel-ark.

Sammenligning sker på ydelse ved 70/40/20 [W]:
  - LTReady-estimat: K · LMTD(70,40,20)^n, hvor K = fs·Φ_design / LMTD(design)^n
  - Ground truth: registreret ydelse ved 70/40/20, samlet og opdelt i kun radiatorer / heraf gulvvarme

Kør:  .venv/bin/python -m lt_motor.validering
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from lt_motor.del_a import Parametre, beregn_bolig, DOK_EXCEL, GT
from lt_motor.excel_udtraek import udtraek_alle, excel_uden_bbr

ROD = Path(__file__).resolve().parent.parent
GT_CSV = ROD / "data" / "ground_truth_70_40_20_gulvvarme.csv"
OVERBLIK_CSV = ROD / "data" / "samlet_varmesystem_overblik.csv"
UD = ROD / "resultater"

SCENARIER = {
    "S0_baseline_LTReady": dict(),
    "S1_uden_A3_byggeskik": dict(a3_korrektion="fra"),
    "S2_fs_1_00": dict(fs_valgt=1.0),
    "S3_gulv_og_kaelder_bfaktor_fra_excel": dict(brug_excel_gulvfaktor=True),
    "S4_ventilation_fra_excel": dict(ventilation_metode="excel"),
    "S5_excel_gulv_og_ventilation": dict(brug_excel_gulvfaktor=True, ventilation_metode="excel"),
    "S6_uden_A3_excel_gulv_vent": dict(a3_korrektion="fra", brug_excel_gulvfaktor=True, ventilation_metode="excel"),
    "S7_manglende_U_byggeskik_min": dict(manglende_u="byggeskik_min"),
    "S8_linjetab_udeladt": dict(linjetab_metode="ingen"),
    "S9_design_20_-12": dict(tout_min_override=-12.0, tout_max_override=-12.0, tin_design_override=20.0),
}


def indlaes():
    boliger = udtraek_alle()
    gt = pd.read_csv(GT_CSV)
    ov = pd.read_csv(OVERBLIK_CSV)
    return boliger, gt, ov


def koer_scenarie(boliger, gt, ov, p: Parametre) -> pd.DataFrame:
    raekker = []
    for b in boliger:
        a = b["adresse"]
        o = ov[ov["adresse"] == a]
        anlaeg = o["anlaegstype_screening"].iloc[0] if len(o) else None
        r = beregn_bolig(b, p, anlaeg)
        x = r["resultat"]
        g = gt[gt["adresse"] == a].iloc[0]
        oo = o.iloc[0] if len(o) else None
        raekker.append({
            "adresse": a,
            "kildefil": b["kildefil"],
            "opfoerelsesaar_excel": b["opfoerelsesaar"],
            "bbr_opfoerelsesaar": b.get("bbr_opfoerelsesaar"),
            "bbr_ombygningsaar": b.get("bbr_ombygningsaar"),
            "bbr_boligareal_m2": b.get("bbr_boligareal_m2"),
            "bbr_kaelderareal_m2": b.get("bbr_kaelderareal_m2"),
            "postnummer": b.get("postnummer"),
            "opfoerelsesaar_brugt": r["grundlag"]["aar"],
            "opfoerelsesaar_kilde": r["grundlag"]["aar_kilde"],
            "opvarmet_areal_brugt_m2": r["grundlag"]["areal"],
            "opvarmet_areal_kilde": "Screening" if b["opvarmet_areal_m2"] else "Sum af rumarealer",
            "ark_varmetab_W": b["ark_total_varmetab_W"],
            "LTReady_Current_varmetab_W": x["Current_varmetab_W"],
            "LTReady_Min_design_varmetab_W": x["Min_design_varmetab_W"],
            "LTReady_Max_design_varmetab_W": x["Max_design_varmetab_W"],
            "T_design_frem": x["T_design_frem"], "T_design_retur": x["T_design_retur"],
            "fs": x["fs_valgt"],
            "LTReady_Min_70_40_20_W": x["Min_ydelse_70_40_20_W"],
            "LTReady_Max_70_40_20_W": x["Max_ydelse_70_40_20_W"],
            "LTReady_Middel_70_40_20_W": x["Middel_ydelse_70_40_20_W"],
            "GT_samlet_70_40_20_W": g["samlet_70_40_20_W"],
            "GT_heraf_gulvvarme_W": g["heraf_gulvvarme_W"],
            "GT_kun_radiatorer_W": g["heraf_radiatorer_W"],
            "GT_gulvvarme_status": oo["gulvvarme_status"] if oo is not None else None,
            "GT_K_rad_total": g["K_rad_total_W_pr_K1_3"],
            "system": oo["system_kort"] if oo is not None else None,
            "anlaegstype_screening": anlaeg,
        })
    df = pd.DataFrame(raekker)
    for est in ("Min", "Max", "Middel"):
        for ref, kol in (("samlet", "GT_samlet_70_40_20_W"), ("kun_radiatorer", "GT_kun_radiatorer_W")):
            df[f"afv_{est}_vs_{ref}_W"] = df[f"LTReady_{est}_70_40_20_W"] - df[kol]
            df[f"afv_{est}_vs_{ref}_pct"] = 100 * df[f"afv_{est}_vs_{ref}_W"] / df[kol]
    df["gulvvarme_andel_pct"] = 100 * df["GT_heraf_gulvvarme_W"] / df["GT_samlet_70_40_20_W"]
    df["ark_vs_LTReady_Current_pct"] = 100 * (df["LTReady_Current_varmetab_W"] - df["ark_varmetab_W"]) / df["ark_varmetab_W"]
    return df


def noegletal(df: pd.DataFrame, est: str, ref: str) -> dict:
    kol = {"samlet": "GT_samlet_70_40_20_W", "kun_radiatorer": "GT_kun_radiatorer_W"}[ref]
    e = df[f"LTReady_{est}_70_40_20_W"].to_numpy(float)
    g = df[kol].to_numpy(float)
    d = e - g
    return {
        "estimat": est, "reference": ref, "n": int(len(d)),
        "bias_W": float(np.mean(d)),
        "bias_pct": float(100 * np.mean(d / g)),
        "MAE_W": float(np.mean(np.abs(d))),
        "MAPE_pct": float(100 * np.mean(np.abs(d / g))),
        "RMSE_W": float(np.sqrt(np.mean(d ** 2))),
        "median_afv_pct": float(100 * np.median(d / g)),
        "korrelation": float(np.corrcoef(e, g)[0, 1]) if len(d) > 2 else None,
        "indenfor_GT_MinMax_interval": int(((df["LTReady_Min_70_40_20_W"] <= df[kol]) & (df[kol] <= df["LTReady_Max_70_40_20_W"])).sum()),
    }


def datadaekning(boliger) -> pd.DataFrame:
    raekker = []
    for b in boliger:
        row = {"adresse": b["adresse"], "kildefil": b["kildefil"], "beregningsfane": b["beregningsfane"],
               "opfoerelsesaar_excel": b["opfoerelsesaar"] if b["opfoerelsesaar"] else "MANGLER",
               "bbr_opfoerelsesaar": b.get("bbr_opfoerelsesaar") if b.get("bbr_opfoerelsesaar") is not None else "MANGLER",
               "bbr_ombygningsaar": b.get("bbr_ombygningsaar") if b.get("bbr_ombygningsaar") is not None else ("None" if b.get("bbr_kilde") else "MANGLER"),
               "opfoerelsesaar_brugt": b["opfoerelsesaar"] or b.get("bbr_opfoerelsesaar") or "MANGLER",
               "opfoerelsesaar_kilde": ("Dokumenteret fra Excel" if b["opfoerelsesaar"]
                                        else ("Dokumenteret fra BBR" if b.get("bbr_opfoerelsesaar") else "Egen antagelse")),
               "opvarmet_areal_screening_m2": b["opvarmet_areal_m2"] if b["opvarmet_areal_m2"] else "MANGLER",
               "sum_rumareal_m2": round(b["sum_rumareal_m2"], 1),
               "bbr_boligareal_m2": b.get("bbr_boligareal_m2") if b.get("bbr_boligareal_m2") is not None else "MANGLER",
               "bbr_kaelderareal_m2": b.get("bbr_kaelderareal_m2") if b.get("bbr_kaelderareal_m2") is not None else ("None" if b.get("bbr_kilde") else "MANGLER"),
               "postnummer": b.get("postnummer") or "MANGLER",
               "antal_rum": len(b["rum"])}
        for komp in ("Tag og loft", "Ydervægge", "Gulve", "Vinduer", "Døre", "Ovenlys"):
            el = [e for e in b["elementer"] if e["komponent"] == komp]
            med = [e for e in el if e["areal_m2"] and e["u_vaerdi"] is not None]
            uden_u = [e for e in el if e["areal_m2"] and e["u_vaerdi"] is None]
            areal = sum(e["areal_m2"] for e in med)
            areal_uden = sum(e["areal_m2"] for e in uden_u)
            if not el:
                status = "ikke registreret"
            elif uden_u and med:
                status = f"delvis ({len(uden_u)} rækker/{areal_uden:.1f} m² uden U)"
            elif uden_u and not med:
                status = f"areal uden U ({areal_uden:.1f} m²)"
            else:
                status = "OK"
            row[f"{komp}_areal_m2"] = round(areal, 1)
            row[f"{komp}_status"] = status
        vent = sum((r["ventilationstab_W"] or 0) + (r["mek_ventilationstab_W"] or 0) for r in b["rum"])
        row["ventilation_ark_W"] = round(vent, 1)
        row["ventilation_metode_ark"] = "0,24 l/s pr. m² gulv (formel)" if "Pilehusene" in b["adresse"] else "infiltration via klimaskærmsareal" + (" + mekanisk ventilation" if b["sprog"] == "engelsk" else "")
        row["linjetab_tillaeg_ark"] = b["ark_design"]["linjetab_tillaeg"]
        row["B_faktor"] = "MANGLER (EMO-XML-felt)"
        row["linjetab_laengde_psi"] = "MANGLER (EMO-XML-felt)"
        raekker.append(row)
    return pd.DataFrame(raekker)


def opdelt_gulvvarme(df: pd.DataFrame) -> pd.DataFrame:
    grupper = [
        ("alle 13", df),
        ("gulvvarme nej (kun radiatorer registreret)", df[df["GT_gulvvarme_status"] == "nej"]),
        ("gulvvarme ja/sandsynlig", df[df["GT_gulvvarme_status"] != "nej"]),
        ("gulvvarmeandel < 10 %", df[df["gulvvarme_andel_pct"] < 10]),
        ("gulvvarmeandel >= 10 %", df[df["gulvvarme_andel_pct"] >= 10]),
    ]
    raekker = []
    for navn, del_ in grupper:
        if len(del_) == 0:
            continue
        for est in ("Min", "Max", "Middel"):
            for ref in ("samlet", "kun_radiatorer"):
                k = noegletal(del_, est, ref)
                raekker.append({
                    "gruppe": navn, "estimat": est, "reference": ref, "n": k["n"],
                    "bias": round(k["bias_W"]),
                    "bias_pct": round(k["bias_pct"], 1),
                    "MAE": round(k["MAE_W"]),
                    "MAPE": round(k["MAPE_pct"], 1),
                    "RMSE": round(k["RMSE_W"]),
                    "r": None if k["korrelation"] is None else round(k["korrelation"], 2),
                })
    return pd.DataFrame(raekker)


def main():
    os.makedirs(UD, exist_ok=True)
    boliger, gt, ov = indlaes()
    with open(ROD / "data" / "excel_udtraek_13_boliger.json", "w", encoding="utf-8") as fh:
        json.dump(excel_uden_bbr(boliger), fh, ensure_ascii=False, indent=1, default=str)
    dd = datadaekning(boliger)
    dd.to_csv(UD / "datadaekning_13_boliger.csv", index=False)

    alle_n = []
    spor_alle = {}
    for navn, kw in SCENARIER.items():
        p = replace(Parametre(), **kw)
        df = koer_scenarie(boliger, gt, ov, p)
        df.insert(0, "scenarie", navn)
        df.to_csv(UD / f"validering_{navn}.csv", index=False)
        for est in ("Min", "Max", "Middel"):
            for ref in ("samlet", "kun_radiatorer"):
                alle_n.append({"scenarie": navn, **noegletal(df, est, ref)})
        if navn == "S0_baseline_LTReady":
            opdelt_gulvvarme(df).to_csv(UD / "validering_S0_opdelt_gulvvarme.csv", index=False)
            for b in boliger:
                o = ov[ov["adresse"] == b["adresse"]]
                r = beregn_bolig(b, p, o["anlaegstype_screening"].iloc[0] if len(o) else None)
                spor_alle[b["adresse"]] = {"parametre": r["parametre"], "resultat": r["resultat"], "spor": r["spor"]}
    nt = pd.DataFrame(alle_n)
    nt.to_csv(UD / "validering_noegletal_scenarier.csv", index=False)
    with open(UD / "beregningsspor_baseline_13_boliger.json", "w", encoding="utf-8") as fh:
        json.dump(spor_alle, fh, ensure_ascii=False, indent=1, default=str)
    pd.set_option("display.width", 250)
    print(nt.round(1).to_string())
    b0 = pd.read_csv(UD / "validering_S0_baseline_LTReady.csv")
    cols = ["adresse", "ark_varmetab_W", "LTReady_Current_varmetab_W", "LTReady_Min_design_varmetab_W", "LTReady_Max_design_varmetab_W",
            "LTReady_Min_70_40_20_W", "LTReady_Max_70_40_20_W", "GT_samlet_70_40_20_W", "GT_kun_radiatorer_W", "gulvvarme_andel_pct",
            "afv_Middel_vs_samlet_pct", "afv_Middel_vs_kun_radiatorer_pct"]
    print(b0[cols].round(1).to_string())
    return nt


if __name__ == "__main__":
    main()
