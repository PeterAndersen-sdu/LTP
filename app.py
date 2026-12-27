# -*- coding: utf-8 -*-
"""
LT-screening – interaktivt dashboard (dansk) for LTReady Del A.

Start:
    streamlit run app.py
"""
from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lt_motor.del_a import Parametre, beregn_bolig, DOK_EXCEL, DOK_BBR, LTREADY, ANTAGELSE, GT
from lt_motor.excel_udtraek import udtraek_alle
from lt_motor.validering import koer_scenarie, noegletal, datadaekning, GT_CSV, OVERBLIK_CSV

ROD = Path(__file__).resolve().parent

st.set_page_config(page_title="LT-screening – LTReady Del A", layout="wide")

KILDE_FARVE = {DOK_EXCEL: "#1f77b4", DOK_BBR: "#17becf", LTREADY: "#2ca02c", ANTAGELSE: "#ff7f0e", GT: "#d62728", "Beregnet": "#7f7f7f"}


@st.cache_data(show_spinner=False)
def hent_data():
    boliger = udtraek_alle()
    gt = pd.read_csv(GT_CSV)
    ov = pd.read_csv(OVERBLIK_CSV)
    return boliger, gt, ov


boliger, gt, ov = hent_data()
adresser = [b["adresse"] for b in boliger]


def anlaeg_for(a):
    o = ov[ov["adresse"] == a]
    return o["anlaegstype_screening"].iloc[0] if len(o) else None


def kilde_badge(k):
    farve = KILDE_FARVE.get(k, "#7f7f7f")
    return f"<span style='background:{farve};color:white;padding:1px 6px;border-radius:4px;font-size:0.85em'>{k}</span>"


# ---------------------------------------------------------------------------
# Sidebar: parametre (bruges af alle faner)
# ---------------------------------------------------------------------------
st.sidebar.title("Parametre (Del A)")
st.sidebar.caption("Standardværdier = LTReadys dokumenterede baseline. Ændringer gælder alle faner.")
basis = Parametre()

with st.sidebar.expander("Radiator (A5)", expanded=True):
    n = st.slider("Radiatoreksponent n", 1.0, 1.6, basis.n, 0.01, help="run_LTReady: Radn = 1.3")
    fs_valgt = st.select_slider("Dimensioneringsfaktor fs", options=[0.85, 1.0, 1.05], value=basis.fs_valgt,
                                help="run_LTReady: fs = [0.85, 1.0, 1.05], ifs = 2 → 1.05")
with st.sidebar.expander("Designtemperaturer (A4/A5)", expanded=True):
    brug_design_override = st.checkbox("Overstyr designtemperaturer (ellers LTReady-tabel efter opførelsesår)", value=False)
    tin_o = st.slider("Tin design [°C]", 18.0, 24.0, 20.0, 0.5, disabled=not brug_design_override)
    tout_min_o = st.slider("Tout design, Min [°C]", -20.0, 0.0, -15.0, 0.5, disabled=not brug_design_override)
    tout_max_o = st.slider("Tout design, Max [°C]", -20.0, 0.0, -15.0, 0.5, disabled=not brug_design_override)
    brug_fr_override = st.checkbox("Overstyr design fremløb/retur", value=False)
    tf_o = st.slider("Design fremløb [°C]", 50.0, 95.0, 80.0, 1.0, disabled=not brug_fr_override)
    tr_o = st.slider("Design retur [°C]", 25.0, 80.0, 60.0, 1.0, disabled=not brug_fr_override)
    ti_cur = st.slider("Ti for 'Current' varmetab [°C]", 18.0, 24.0, 20.0, 0.5)
    to_cur = st.slider("To for 'Current' varmetab [°C]", -20.0, 0.0, -12.0, 0.5)
with st.sidebar.expander("Byggeskik og opførelsesår (A3)", expanded=False):
    a3k = st.radio("A3-korrektion (Design U = max(U_Excel, byggeskik))", ["ltready", "fra"],
                   format_func=lambda x: "LTReady-standard (til)" if x == "ltready" else "Fra (brug U fra Excel)")
    antaget_aar = st.slider("Antaget opførelsesår når både Excel og BBR mangler", 1955, 1976, 1966, 1,
                            help="Baseline bruger Excel-år eller dokumenteret BBR-år. Slideren gælder kun, hvis begge kilder mangler.")
    mangl_u = st.radio("Elementer med areal men uden U-værdi i Excel", ["udelad", "byggeskik_min", "byggeskik_max"],
                       format_func=lambda x: {"udelad": "Udelad (som Excel selv)", "byggeskik_min": "Sæt byggeskik-min", "byggeskik_max": "Sæt byggeskik-max"}[x])
with st.sidebar.expander("Manglende EMO-XML-felter: B-faktor, linjetab, ventilation", expanded=True):
    b_gulv = st.slider("B-faktor gulv", 0.2, 1.2, 1.0, 0.05)
    b_tag = st.slider("B-faktor tag/loft", 0.5, 1.2, 1.0, 0.05)
    b_ydv = st.slider("B-faktor ydervæg", 0.5, 1.2, 1.0, 0.05)
    b_vin = st.slider("B-faktor vinduer/døre/ovenlys", 0.5, 1.2, 1.0, 0.05)
    excel_gulv = st.checkbox("Brug arkets temperaturfaktor som B-faktor for gulve og kældervægge (dokumenteret i Excel)", value=False)
    lt_metode = st.radio("Linjetab", ["excel_tillaeg", "fast", "ingen"],
                         format_func=lambda x: {"excel_tillaeg": "Arkets linjetabstillæg (dokumenteret)", "fast": "Fast tillæg", "ingen": "Intet linjetab"}[x])
    lt_fast = st.slider("Fast linjetabstillæg (andel af transmissionstab)", 0.0, 0.4, 0.10, 0.01, disabled=(lt_metode != "fast"))
    vent_m = st.radio("Ventilation", ["ltready", "excel"],
                      format_func=lambda x: "LTReady-fallback 0,3 l/s pr. m²" if x == "ltready" else "Arkets ventilationstab (dokumenteret)")
    vent_q = st.slider("Ventilationsluftmængde [l/s pr. m²]", 0.1, 0.6, 0.3, 0.01, disabled=(vent_m != "ltready"))

p = Parametre(
    n=n, fs_valgt=fs_valgt,
    tin_design_override=tin_o if brug_design_override else None,
    tout_min_override=tout_min_o if brug_design_override else None,
    tout_max_override=tout_max_o if brug_design_override else None,
    t_frem_override=tf_o if brug_fr_override else None,
    t_retur_override=tr_o if brug_fr_override else None,
    ti_current=ti_cur, to_current=to_cur,
    a3_korrektion=a3k, antaget_opfoerelsesaar=antaget_aar, manglende_u=mangl_u,
    b_gulv=b_gulv, b_tag=b_tag, b_ydervaeg=b_ydv, b_vindue=b_vin, b_doer=b_vin, b_ovenlys=b_vin,
    brug_excel_gulvfaktor=excel_gulv,
    linjetab_metode=lt_metode, linjetab_fast=lt_fast,
    ventilation_metode=vent_m, ventilation_l_s_m2=vent_q,
)

if brug_fr_override and tf_o <= tr_o:
    st.sidebar.error("Designfremløb skal være højere end designretur. Beregningen bruger LTReady-standard fremløb/retur, indtil det er rettet.")
    p = replace(p, t_frem_override=None, t_retur_override=None)
if brug_fr_override and p.t_retur_override is not None and p.t_retur_override <= max(tin_o if brug_design_override else 20.0, 20.0):
    st.sidebar.error("Designretur skal være højere end indetemperaturen. Beregningen bruger LTReady-standard fremløb/retur, indtil det er rettet.")
    p = replace(p, t_frem_override=None, t_retur_override=None)

st.sidebar.markdown("---")
st.sidebar.markdown("**Kilde-mærkning**")
st.sidebar.markdown(" ".join(kilde_badge(k) for k in (DOK_EXCEL, DOK_BBR, LTREADY, ANTAGELSE, GT)), unsafe_allow_html=True)

df = koer_scenarie(boliger, gt, ov, p)
df_basis = koer_scenarie(boliger, gt, ov, Parametre())

st.title("LT-screening: LTReady Del A valideret mod 13 bekræftede boliger i Albertslund")
st.caption("Fase 1: Peters egne Excel-ark (LTP-screeninger) som primært input til A3 → A4 → A5. "
           "Når Screening mangler opførelsesår, bruges dokumenteret BBR-år. "
           "Opvarmet areal er Screening eller sum af rumarealer; BBR-boligareal og BBR-kælderareal vises som reference. "
           "Ground truth = Peters registrerede varmefladeydelse ved 70/40/20.")

faner = st.tabs(["1. Overblik & validering", "2. Trin-for-trin inspektion", "3. Følsomhedsanalyse",
                 "4. Datadækning & EMOData", "5. Del B & C (klar til målerdata)"])

# ---------------------------------------------------------------------------
# Fane 1
# ---------------------------------------------------------------------------
with faner[0]:
    st.subheader("Nøgletal for aktuelle parametre")
    est = st.radio("LTReady-estimat", ["Middel", "Min", "Max"], horizontal=True,
                   help="LTReady giver et Min- og et Max-design (byggeskik-interval). Middel = gennemsnit af Min og Max (egen definition til sammenligning).")
    kols = st.columns(2)
    for i, ref in enumerate(("samlet", "kun_radiatorer")):
        k = noegletal(df, est, ref)
        kb = noegletal(df_basis, est, ref)
        with kols[i]:
            st.markdown(f"**Mod ground truth: {'samlet (inkl. gulvvarme)' if ref == 'samlet' else 'kun radiatorer'}**")
            c = st.columns(4)
            c[0].metric("Bias [W]", f"{k['bias_W']:.0f}", f"{k['bias_W'] - kb['bias_W']:+.0f} ift. baseline", delta_color="off")
            c[1].metric("Bias [%]", f"{k['bias_pct']:.1f}")
            c[2].metric("MAE [W]", f"{k['MAE_W']:.0f}", f"{k['MAE_W'] - kb['MAE_W']:+.0f}", delta_color="inverse")
            c[3].metric("RMSE [W]", f"{k['RMSE_W']:.0f}", f"{k['RMSE_W'] - kb['RMSE_W']:+.0f}", delta_color="inverse")
            st.caption(f"MAPE {k['MAPE_pct']:.1f} % · korrelation {k['korrelation']:.2f} · "
                       f"ground truth inden for LTReady Min–Max: {k['indenfor_GT_MinMax_interval']} af {k['n']} boliger")

    st.subheader("Sammenligning pr. bolig")
    vis = df[["adresse", "opfoerelsesaar_excel", "bbr_opfoerelsesaar", "opfoerelsesaar_brugt", "opfoerelsesaar_kilde",
              "opvarmet_areal_brugt_m2", "bbr_boligareal_m2", "bbr_kaelderareal_m2",
              "ark_varmetab_W", "LTReady_Current_varmetab_W", "LTReady_Min_design_varmetab_W", "LTReady_Max_design_varmetab_W",
              "LTReady_Min_70_40_20_W", "LTReady_Max_70_40_20_W", "LTReady_Middel_70_40_20_W",
              "GT_samlet_70_40_20_W", "GT_heraf_gulvvarme_W", "GT_kun_radiatorer_W", "gulvvarme_andel_pct", "GT_gulvvarme_status",
              "afv_Min_vs_samlet_pct", "afv_Max_vs_samlet_pct", "afv_Middel_vs_samlet_pct",
              "afv_Middel_vs_kun_radiatorer_pct"]].copy()
    vis["opfoerelsesaar_excel"] = vis["opfoerelsesaar_excel"].apply(lambda x: "MANGLER" if pd.isna(x) else str(int(x)))
    vis["bbr_opfoerelsesaar"] = vis["bbr_opfoerelsesaar"].apply(lambda x: "MANGLER" if pd.isna(x) else str(int(x)))
    vis["bbr_boligareal_m2"] = [
        "MANGLER" if pd.isna(aar) else areal
        for aar, areal in zip(df["bbr_opfoerelsesaar"], df["bbr_boligareal_m2"])
    ]
    vis["bbr_kaelderareal_m2"] = [
        "MANGLER" if pd.isna(aar) else ("None" if pd.isna(kaelder) else kaelder)
        for aar, kaelder in zip(df["bbr_opfoerelsesaar"], df["bbr_kaelderareal_m2"])
    ]
    st.dataframe(vis.round(1), width="stretch", hide_index=True)
    st.caption("Kolonner: ark_* og opførelsesår i Excel = dokumenteret fra Excel · BBR-felter = dokumenteret fra BBR · "
               "LTReady_* = beregnet med Del A · GT_* = opmålt ground truth. "
               "Opvarmet areal er Screening eller sum af rumarealer; BBR-arealer er reference.")

    st.subheader("LTReady Del A vs. opmålt ground truth (ydelse ved 70/40/20)")
    fig = go.Figure()
    x = df["adresse"]
    fig.add_bar(x=x, y=df["GT_kun_radiatorer_W"], name="Ground truth – kun radiatorer", marker_color="#d62728")
    fig.add_bar(x=x, y=df["GT_heraf_gulvvarme_W"], name="Ground truth – heraf gulvvarme", marker_color="#ff9896")
    fig.add_bar(x=x, y=df["LTReady_" + est + "_70_40_20_W"], name=f"LTReady Del A ({est})", marker_color="#1f77b4")
    fig.add_scatter(x=x, y=df["LTReady_Min_70_40_20_W"], name="LTReady Min", mode="markers", marker=dict(symbol="triangle-down", size=9, color="#17becf"))
    fig.add_scatter(x=x, y=df["LTReady_Max_70_40_20_W"], name="LTReady Max", mode="markers", marker=dict(symbol="triangle-up", size=9, color="#9467bd"))
    fig.update_layout(barmode="group", yaxis_title="Ydelse ved 70/40/20 [W]", height=480, legend=dict(orientation="h", y=-0.25))
    st.plotly_chart(fig, width="stretch")

    c1, c2 = st.columns(2)
    with c1:
        fig2 = go.Figure()
        mx = max(df["GT_samlet_70_40_20_W"].max(), df["LTReady_Max_70_40_20_W"].max()) * 1.05
        fig2.add_scatter(x=[0, mx], y=[0, mx], mode="lines", line=dict(dash="dash", color="grey"), name="1:1")
        fig2.add_scatter(x=df["GT_samlet_70_40_20_W"], y=df["LTReady_" + est + "_70_40_20_W"], mode="markers+text",
                         text=df["adresse"], textposition="top center", name="vs. samlet", marker=dict(size=10, color="#d62728"))
        fig2.add_scatter(x=df["GT_kun_radiatorer_W"], y=df["LTReady_" + est + "_70_40_20_W"], mode="markers",
                         name="vs. kun radiatorer", marker=dict(size=10, color="#ff7f0e", symbol="diamond"))
        fig2.update_layout(xaxis_title="Ground truth [W]", yaxis_title=f"LTReady {est} [W]", height=450)
        st.plotly_chart(fig2, width="stretch")
    with c2:
        fig3 = go.Figure()
        fig3.add_bar(x=x, y=df["afv_Middel_vs_samlet_pct"], name="Middel vs. samlet", marker_color="#d62728")
        fig3.add_bar(x=x, y=df["afv_Middel_vs_kun_radiatorer_pct"], name="Middel vs. kun radiatorer", marker_color="#ff7f0e")
        fig3.update_layout(barmode="group", yaxis_title="Afvigelse [%]", height=450, legend=dict(orientation="h", y=-0.25))
        st.plotly_chart(fig3, width="stretch")

    st.subheader("Varmetab: arkets eget dimensionerende varmetab vs. LTReady")
    fig4 = go.Figure()
    fig4.add_bar(x=x, y=df["ark_varmetab_W"], name="Arkets dimensionerende varmetab (Excel)", marker_color="#1f77b4")
    fig4.add_bar(x=x, y=df["LTReady_Current_varmetab_W"], name="LTReady 'Current' (Excel-U, 20/−12)", marker_color="#2ca02c")
    fig4.add_bar(x=x, y=df["LTReady_Min_design_varmetab_W"], name="LTReady design Min", marker_color="#17becf")
    fig4.add_bar(x=x, y=df["LTReady_Max_design_varmetab_W"], name="LTReady design Max", marker_color="#9467bd")
    fig4.add_scatter(x=x, y=df["GT_samlet_70_40_20_W"], name="Ground truth samlet 70/40/20", mode="markers", marker=dict(size=10, color="#d62728"))
    fig4.update_layout(barmode="group", yaxis_title="W", height=450, legend=dict(orientation="h", y=-0.25))
    st.plotly_chart(fig4, width="stretch")

    st.subheader("Opdelt: boliger med kun radiatorer vs. boliger med gulvvarme")
    st.caption("Opdelingen følger gulvvarmestatus i samlet_varmesystem_overblik.csv (opmålt/registreret). "
               "'nej' = kun radiatorer registreret. 'ja' og 'sandsynlig' = med gulvvarme. "
               "For boliger med kun radiatorer er ground truth samlet og kun radiatorer identiske.")
    grupper = [
        ("Alle 13 boliger", df),
        ("Kun radiatorer (gulvvarme = nej)", df[df["GT_gulvvarme_status"] == "nej"]),
        ("Med gulvvarme (ja eller sandsynlig)", df[df["GT_gulvvarme_status"] != "nej"]),
    ]
    opdelt = []
    for navn, del_ in grupper:
        if len(del_) == 0:
            continue
        for ref in ("samlet", "kun_radiatorer"):
            k = noegletal(del_, est, ref)
            opdelt.append({
                "gruppe": navn, "reference": "samlet (inkl. gulvvarme)" if ref == "samlet" else "kun radiatorer",
                "n": k["n"], "bias_W": k["bias_W"], "bias_pct": k["bias_pct"],
                "MAE_W": k["MAE_W"], "MAPE_pct": k["MAPE_pct"], "RMSE_W": k["RMSE_W"],
                "korrelation": k["korrelation"],
                "GT inden for Min-Max": f"{k['indenfor_GT_MinMax_interval']}/{k['n']}",
            })
    st.dataframe(pd.DataFrame(opdelt).round(1).astype(str), width="stretch", hide_index=True)

    st.download_button("Download sammenligning (CSV)", df.to_csv(index=False).encode("utf-8"),
                       "validering_aktuelle_parametre.csv", "text/csv")

# ---------------------------------------------------------------------------
# Fane 2
# ---------------------------------------------------------------------------
with faner[1]:
    a = st.selectbox("Vælg bolig", adresser)
    b = next(bb for bb in boliger if bb["adresse"] == a)
    r = beregn_bolig(b, p, anlaeg_for(a))
    g = gt[gt["adresse"] == a].iloc[0]
    x = r["resultat"]
    c = st.columns(5)
    c[0].metric("LTReady Min 70/40/20 [W]", f"{x['Min_ydelse_70_40_20_W']:.0f}")
    c[1].metric("LTReady Max 70/40/20 [W]", f"{x['Max_ydelse_70_40_20_W']:.0f}")
    c[2].metric("GT samlet [W]", f"{g['samlet_70_40_20_W']:.0f}")
    c[3].metric("GT kun radiatorer [W]", f"{g['heraf_radiatorer_W']:.0f}")
    c[4].metric("GT gulvvarme [W]", f"{g['heraf_gulvvarme_W']:.0f}")
    g_aar = r["grundlag"]
    st.markdown(
        f"**Opførelsesår brugt:** {g_aar['aar']} ({g_aar['aar_kilde']}) · "
        f"**Excel-år:** {b.get('opfoerelsesaar') if b.get('opfoerelsesaar') else 'MANGLER'} · "
        f"**BBR-år:** {b.get('bbr_opfoerelsesaar') if b.get('bbr_opfoerelsesaar') is not None else 'MANGLER'} · "
        f"**BBR om-/tilbygget:** {b.get('bbr_ombygningsaar') if b.get('bbr_kilde') else 'MANGLER'}"
    )
    st.markdown(
        f"**Opvarmet areal brugt:** {g_aar['areal']:.1f} m² ({'Screening' if b.get('opvarmet_areal_m2') else 'sum af rumarealer'}) · "
        f"**BBR boligareal:** {b.get('bbr_boligareal_m2') if b.get('bbr_boligareal_m2') is not None else 'MANGLER'} m² · "
        f"**BBR kælderareal:** {b.get('bbr_kaelderareal_m2') if b.get('bbr_kilde') else 'MANGLER'} · "
        f"**Postnummer:** {b.get('postnummer') or 'MANGLER'}"
    )

    for s in r["spor"]:
        with st.expander(f"{s['trin']}: {s['titel']}", expanded=(s["trin"] in ("A1–A2", "A4", "A5"))):
            st.latex(s["formel_latex"])
            if s["inputs"]:
                st.markdown("**Input**")
                st.dataframe(pd.DataFrame(s["inputs"]).astype(str), width="stretch", hide_index=True)
            if s["konstanter"]:
                st.markdown("**Konstanter / antagelser**")
                st.dataframe(pd.DataFrame(s["konstanter"]).astype(str), width="stretch", hide_index=True)
            if s["mellemregninger"]:
                st.markdown("**Mellemregninger**")
                st.dataframe(pd.DataFrame(s["mellemregninger"]).astype(str), width="stretch", hide_index=True)
            st.markdown("**Output**")
            st.json(s["output"], expanded=False)
            for nn in s["noter"]:
                st.markdown(f"- {nn}")
            for navn, tab in s["tabeller"].items():
                if not tab:
                    continue
                st.markdown(f"**Tabel: {navn}**")
                if isinstance(tab, dict):
                    tt = pd.DataFrame([{"felt": k, "vaerdi": v} for k, v in tab.items()])
                else:
                    tt = pd.DataFrame(tab)
                tt = tt.astype(str)
                if navn == "emo_felter":
                    def farve(v):
                        return "background-color:#ffe0b2" if isinstance(v, str) and "MANGLER" in v else ""
                    try:
                        vis_emo = tt.style.map(farve)
                    except (AttributeError, ImportError):
                        vis_emo = tt
                    st.dataframe(vis_emo, width="stretch", hide_index=True)
                else:
                    st.dataframe(tt, width="stretch", hide_index=True)

    st.download_button("Download beregningsspor for boligen (JSON)",
                       json.dumps({"parametre": r["parametre"], "resultat": r["resultat"], "spor": r["spor"]},
                                  ensure_ascii=False, indent=1, default=str).encode("utf-8"),
                       f"beregningsspor_{a.replace(' ', '_')}.json", "application/json")

# ---------------------------------------------------------------------------
# Fane 3
# ---------------------------------------------------------------------------
with faner[2]:
    st.subheader("Følsomhedsanalyse")
    st.markdown("Brug sliderne i venstre side. Alle faner opdateres med det samme. "
                "Nedenfor sammenlignes aktuelle parametre med LTReady-baseline.")
    rows = []
    for e in ("Min", "Max", "Middel"):
        for ref in ("samlet", "kun_radiatorer"):
            k = noegletal(df, e, ref)
            kb = noegletal(df_basis, e, ref)
            rows.append({"estimat": e, "reference": ref,
                         "bias_W": k["bias_W"], "bias_W_baseline": kb["bias_W"],
                         "MAE_W": k["MAE_W"], "MAE_W_baseline": kb["MAE_W"],
                         "RMSE_W": k["RMSE_W"], "RMSE_W_baseline": kb["RMSE_W"],
                         "MAPE_pct": k["MAPE_pct"], "MAPE_pct_baseline": kb["MAPE_pct"]})
    st.dataframe(pd.DataFrame(rows).round(1), width="stretch", hide_index=True)

    a2 = st.selectbox("Bolig til følsomhedskurver", adresser, key="fol_bolig")
    b2 = next(bb for bb in boliger if bb["adresse"] == a2)
    g2 = gt[gt["adresse"] == a2].iloc[0]
    par = st.selectbox("Parameter", ["n", "fs_valgt", "b_gulv", "b_tag", "b_ydervaeg", "linjetab_fast",
                                     "ventilation_l_s_m2", "tout_min_override", "antaget_opfoerelsesaar", "t_frem_override"])
    omraader = {"n": np.arange(1.0, 1.61, 0.05), "fs_valgt": np.array([0.85, 1.0, 1.05]),
                "b_gulv": np.arange(0.2, 1.21, 0.05), "b_tag": np.arange(0.5, 1.21, 0.05),
                "b_ydervaeg": np.arange(0.5, 1.21, 0.05), "linjetab_fast": np.arange(0.0, 0.41, 0.02),
                "ventilation_l_s_m2": np.arange(0.1, 0.61, 0.025), "tout_min_override": np.arange(-20, 0.5, 1.0),
                "antaget_opfoerelsesaar": np.arange(1955, 1977, 1), "t_frem_override": np.arange(55, 96, 2.5)}
    xs, ymin, ymax, mae_s, mae_r = [], [], [], [], []
    for v in omraader[par]:
        kw = {par: (int(v) if par == "antaget_opfoerelsesaar" else float(v))}
        if par == "linjetab_fast":
            kw["linjetab_metode"] = "fast"
        if par == "tout_min_override":
            kw["tout_max_override"] = float(v)
        if par == "t_frem_override":
            kw["t_retur_override"] = p.t_retur_override if p.t_retur_override is not None else float(v) - 20
        pp = replace(p, **kw)
        if par == "t_frem_override" and pp.t_retur_override is not None and pp.t_frem_override <= pp.t_retur_override:
            continue  # ugyldig kombination: fremløb skal være højere end retur
        rr = beregn_bolig(b2, pp, anlaeg_for(a2))["resultat"]
        xs.append(v); ymin.append(rr["Min_ydelse_70_40_20_W"]); ymax.append(rr["Max_ydelse_70_40_20_W"])
        dd = koer_scenarie(boliger, gt, ov, pp)
        mae_s.append(noegletal(dd, "Middel", "samlet")["MAE_W"])
        mae_r.append(noegletal(dd, "Middel", "kun_radiatorer")["MAE_W"])
    c1, c2 = st.columns(2)
    with c1:
        f = go.Figure()
        f.add_scatter(x=xs, y=ymin, name="LTReady Min", line=dict(color="#17becf"))
        f.add_scatter(x=xs, y=ymax, name="LTReady Max", line=dict(color="#9467bd"))
        f.add_hline(y=g2["samlet_70_40_20_W"], line_dash="dash", line_color="#d62728", annotation_text="GT samlet")
        f.add_hline(y=g2["heraf_radiatorer_W"], line_dash="dot", line_color="#ff7f0e", annotation_text="GT kun radiatorer")
        f.update_layout(title=f"{a2}: ydelse ved 70/40/20", xaxis_title=par, yaxis_title="W", height=430)
        st.plotly_chart(f, width="stretch")
    with c2:
        f = go.Figure()
        f.add_scatter(x=xs, y=mae_s, name="MAE vs. samlet (13 boliger)", line=dict(color="#d62728"))
        f.add_scatter(x=xs, y=mae_r, name="MAE vs. kun radiatorer (13 boliger)", line=dict(color="#ff7f0e"))
        f.update_layout(title="Samlet validering: MAE (Middel-estimat)", xaxis_title=par, yaxis_title="MAE [W]", height=430)
        st.plotly_chart(f, width="stretch")
    if par == "t_frem_override":
        st.caption("Ved sweep af designfremløb sættes designretur = fremløb − 20 K, medmindre retur er overstyret i sidebaren.")

    st.markdown("**Aktuelle parametre**")
    st.json(p.som_dict(), expanded=False)

# ---------------------------------------------------------------------------
# Fane 4
# ---------------------------------------------------------------------------
with faner[3]:
    st.subheader("Datadækning i de 13 Excel-ark")
    dd = datadaekning(boliger)
    st.dataframe(dd.astype(str), width="stretch", hide_index=True)
    st.markdown("""
**Manglende EMO-XML-felter i Excel-arkene**
- **B-faktor**: findes ikke som felt. Arkets formler bruger dog reduceret temperaturdifferens for gulve mod jord (Tin − 8 °C) og for kælder (D8). Standard i motoren: B = 1,0 (egen antagelse).
- **Linjetab (længde · ψ)**: findes ikke. Arket bruger et procenttillæg "Linjetab" (0,10–0,20), som bruges som dokumenteret standard.
- **Ventilation (EMO-felter)**: findes ikke. LTReadys fallback 0,3 l/s pr. m² bruges som standard; arkets egen ventilationsberegning kan vælges.
- **Opførelsesår**: mangler i Excel for Elmehusene 2, 114, 144, 193 og Pilehusene 6 og 152. Baseline bruger dokumenteret BBR-år (1968/1969 for Elmehusene, 1973 for Pilehusene).
- **Opvarmet areal**: mangler i Screening for de samme 6 boliger → sum af rumarealer bruges. BBR-boligareal og BBR-kælderareal vises som reference. Pilehusene har 114 m² boligareal og 57 m² kælder; rumsummen er 163,9 m².
- **Areal uden U-værdi**: nogle rækker har areal men ingen valgt type/U. De er ikke medregnet i arkets eget varmetab og udelades også i baseline.
""")
    st.subheader("EMOData / energimærke")
    st.markdown("""
- Der findes ingen EMO-XML-filer lokalt for de 13 boliger.
- EMOData-API'et (emoweb.dk/EMOData/EMOData.svc, som A1/A2 bruger) svarer **401 Unauthorized** uden EMOWeb-login. Der er ikke fundet loginoplysninger på maskinen.
- Den offentlige side sparenergi.dk viser kun **gyldige** energimærker og ikke XML. Et udløbet mærke giver "Der er ikke et gyldigt energimærke på denne bolig" (fx Borgager 38).
- Når EMOWeb-login foreligger, kan XML hentes og caches i data/emod_xml/, og samme motor kan køre på XML-felterne.
""")

# ---------------------------------------------------------------------------
# Fane 5
# ---------------------------------------------------------------------------
with faner[4]:
    st.subheader("Del B – SHModel (forudsiger faktisk spidslast for rumvarme)")
    st.markdown("""
| Trin | Indhold | Krævede input |
|---|---|---|
| B1 | Rensning af rå timedata fra varmemålere | timestamp, serial, location_id, energy [Wh], volume [m³], heat_power [W], volume_flow [m³/s], inlet_flow_temperature, return_flow_temperature |
| B2 | Opdeling i rumvarme og brugsvand (sommermetoden, august som reference) | helt år inkl. juni–august |
| B3 | Vejrdata fra DMI (udetemperatur, vindretning, vindhastighed, solindstråling) | stations-ID'er |
| B4 | Krydsårskontrol (OLS-hældning, >20 % og ikke-overlappende CI) | to år (valgfrit) |
| B5 | Daglige middelværdier, fjernelse af outliers > 99 %-fraktil | B2 + B3 |
| B6 | Grey-box-model: HL = LSE[(UA0 + Ws·UAw)(Tb0 − Tout) − gA·Ig, Φ0] | daglige data, RANDOM_STATE |
| B7 | Forudsagt varmetab ved designbetingelser (Tin, Tout, Ws) | modelparametre, Tout = −12 °C, Ws = 5 m/s, Tin = 20 °C |
| B8 | Årligt rumvarmeforbrug, graddagekorrigeret | HD_year1 / HD_year2 |
| B9 | Aggregering pr. component_id | component_ids |
""")
    st.subheader("Del C – Mapping (mindste fremløbs- og returtemperatur)")
    st.markdown("""
| Trin | Indhold |
|---|---|
| C1 | Mindste fremløb/retur ud fra nominel K og massestrøm (Del A) og faktisk spidslast (Del B). BC = bygningsniveau (nominel massestrøm); NC = netniveau (fast ΔT 20 K for 2-streng, 10 K for 1-streng). Formlen get_supply_return_temperature fra A5 genbruges. |
| C2 | Samlet datasæt, outlier-flag (kWh/m² pr. aldersgruppe), tillæg for veksler (temp_HEX = 5 K) og kort. |
""")
    st.subheader("Grænseflade til målerdata")
    skabelon = pd.DataFrame({
        "timestamp": ["2025-01-01 00:00", "2025-01-01 01:00"],
        "serial": ["MAALER_ID", "MAALER_ID"], "location_id": ["LOKATION", "LOKATION"],
        "adresse": ["Borgager 38", "Borgager 38"],
        "energy": [0, 0], "volume": [0.0, 0.0], "heat_power": [0, 0], "volume_flow": [0.0, 0.0],
        "inlet_flow_temperature": [0.0, 0.0], "return_flow_temperature": [0.0, 0.0],
    })
    st.download_button("Download upload-skabelon til målerdata (CSV)", skabelon.to_csv(index=False).encode("utf-8"),
                       "skabelon_maalerdata.csv", "text/csv")
    up = st.file_uploader("Upload målerdata (CSV eller parquet) – gemmes i data/maalerdata/", type=["csv", "parquet"])
    if up is not None:
        try:
            m = pd.read_csv(up) if up.name.endswith(".csv") else pd.read_parquet(up)
            kraevet = ["timestamp", "serial", "energy", "volume", "heat_power", "volume_flow",
                       "inlet_flow_temperature", "return_flow_temperature"]
            mangler = [k for k in kraevet if k not in m.columns]
            if mangler:
                st.error(f"Mangler kolonner: {mangler}")
            else:
                os.makedirs(ROD / "data" / "maalerdata", exist_ok=True)
                m.to_csv(ROD / "data" / "maalerdata" / (up.name.rsplit(".", 1)[0] + ".csv"), index=False)
                st.success(f"{len(m)} rækker gemt. Del B er ikke implementeret endnu; data ligger klar.")
                st.dataframe(m.head(20), width="stretch")
        except Exception as e:
            st.error(f"Kunne ikke læse filen: {e}")
    komp = pd.DataFrame({"component_id": adresser, "adresse": adresser,
                         "LTReady_Middel_70_40_20_W": df["LTReady_Middel_70_40_20_W"].round(0),
                         "GT_samlet_70_40_20_W": df["GT_samlet_70_40_20_W"]})
    st.markdown("**Komponent-kobling (én bolig = én component_id i Fase 1)**")
    st.dataframe(komp, width="stretch", hide_index=True)
