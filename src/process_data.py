from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT_DIR / "cache"
PROCESSED_DIR = ROOT_DIR / "processed"


def lade_json(pfad: Path, default: Any) -> Any:
    if not pfad.exists() or pfad.stat().st_size == 0:
        return default
    with pfad.open("r", encoding="utf-8") as f:
        return json.load(f)


def speichere_json(pfad: Path, daten: Any) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")


def bewerte_baender_tag_nacht(sfu: float, ap: float) -> list[dict[str, Any]]:
    if ap >= 30:
        b10_tag = ("Gestört / Zu", "#f8d7da", "#842029")
    elif sfu >= 140 and ap < 15:
        b10_tag = ("Sehr gut (DX)", "#d1e7dd", "#0f5132")
    elif sfu >= 105 and ap < 22:
        b10_tag = ("Mittel / Süd-DX", "#fff3cd", "#664d03")
    else:
        b10_tag = ("Schwach / Zu", "#e2e3e5", "#41464b")
    b10_nacht = ("Geschlossen", "#e2e3e5", "#41464b")

    if ap >= 35:
        b15_tag = ("Gestört", "#f8d7da", "#842029")
    elif sfu >= 110 and ap < 20:
        b15_tag = ("Sehr gut (DX)", "#d1e7dd", "#0f5132")
    elif sfu >= 85 and ap < 28:
        b15_tag = ("Gut", "#d1e7dd", "#0f5132")
    else:
        b15_tag = ("Mittel", "#fff3cd", "#664d03")

    if sfu >= 165 and ap < 15:
        b15_nacht = ("Spätöffnung (Süd/West)", "#fff3cd", "#664d03")
    else:
        b15_nacht = ("Geschlossen", "#e2e3e5", "#41464b")

    if ap >= 40:
        b20_tag = ("Gestört", "#f8d7da", "#842029")
        b20_nacht = ("Gestört / Zu", "#f8d7da", "#842029")
    elif ap >= 20:
        b20_tag = ("Mittel (Europa)", "#fff3cd", "#664d03")
        b20_nacht = ("Schwach / Zu", "#e2e3e5", "#41464b")
    else:
        b20_tag = ("Sehr gut (DX)", "#d1e7dd", "#0f5132")
        if sfu >= 130:
            b20_nacht = ("Gut (DX bis spät)", "#d1e7dd", "#0f5132")
        elif sfu >= 95:
            b20_nacht = ("Mittel (Abend-DX)", "#fff3cd", "#664d03")
        else:
            b20_nacht = ("Schwach / Früh zu", "#e2e3e5", "#41464b")

    if ap >= 30:
        b40_tag = ("Gestört / QSB", "#f8d7da", "#842029")
        b40_nacht = ("Gestört (Polarpfade)", "#f8d7da", "#842029")
    elif ap >= 15:
        b40_tag = ("Mittel (DL / EU)", "#fff3cd", "#664d03")
        b40_nacht = ("Mittel (EU stabil)", "#fff3cd", "#664d03")
    else:
        b40_tag = ("Gut (DL / Nahbereich)", "#d1e7dd", "#0f5132")
        b40_nacht = ("Sehr gut (DX & EU)", "#d1e7dd", "#0f5132")

    raw = [
        ("10m / 12m", b10_tag, b10_nacht),
        ("15m / 17m", b15_tag, b15_nacht),
        ("20m", b20_tag, b20_nacht),
        ("40m / 80m", b40_tag, b40_nacht),
    ]
    return [
        {
            "band": name,
            "tag": {"label": tag[0], "bg": tag[1], "fg": tag[2]},
            "nacht": {"label": nacht[0], "bg": nacht[1], "fg": nacht[2]},
        }
        for name, tag, nacht in raw
    ]


def lade_wettzell_daily(pfad: Path) -> pd.DataFrame:
    if not pfad.exists() or pfad.stat().st_size == 0:
        return pd.DataFrame(columns=["date", "sfu"])
    zeilen = []
    with pfad.open("r", encoding="latin1") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            teile = line.split(":")
            if len(teile) >= 4:
                datum = teile.pop(0).strip()
                stunde = teile.pop(0).strip()
                _ = teile.pop(0)
                wert = teile.pop(0).strip()
                zeilen.append({"date": datum, "hour": stunde, "sfu": wert})
    if not zeilen:
        return pd.DataFrame(columns=["date", "sfu"])

    df = pd.DataFrame(zeilen)
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce")
    df["hour"] = pd.to_numeric(df["hour"], errors="coerce")
    df["sfu"] = pd.to_numeric(df["sfu"], errors="coerce")
    df = df.dropna(subset=["date", "sfu"])
    if df.empty:
        return pd.DataFrame(columns=["date", "sfu"])

    df_noon = df[df["hour"] == 12].groupby("date", as_index=False)["sfu"].mean()
    df_all = df.groupby("date", as_index=False)["sfu"].mean()
    df_daily = pd.merge(df_all, df_noon, on="date", how="left", suffixes=("_all", "_noon"))
    df_daily["sfu"] = df_daily["sfu_noon"].fillna(df_daily["sfu_all"])
    return df_daily[["date", "sfu"]].sort_values("date").reset_index(drop=True)


def lade_gfz_daten(pfad: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    if not pfad.exists() or pfad.stat().st_size == 0:
        return pd.DataFrame(columns=["date", "ap", "sn", "sfu"]), pd.DataFrame(columns=["time", "kp"])

    gfz_rows = []
    kp_rows = []
    with pfad.open("r", encoding="latin1") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            teile = line.split()
            if len(teile) >= 15:
                y_str, m_str, d_str = teile[0], teile[1], teile[2]
                if y_str.isdigit() and int(y_str) >= 2025:
                    for idx_3h in range(8):
                        kp_str = teile[7 + idx_3h]
                        try:
                            kp_val = float(kp_str)
                            if kp_val >= 0:
                                kp_rows.append({
                                    "time": f"{y_str}-{m_str.zfill(2)}-{d_str.zfill(2)} {str(idx_3h * 3).zfill(2)}:00",
                                    "kp": kp_val,
                                })
                        except ValueError:
                            pass
            if len(teile) >= 27:
                y_str, m_str, d_str = teile[0], teile[1], teile[2]
                if y_str.isdigit() and int(y_str) >= 1947:
                    try:
                        gfz_rows.append({
                            "date": f"{y_str}-{m_str.zfill(2)}-{d_str.zfill(2)}",
                            "ap": float(teile[23]),
                            "sn": float(teile[24]),
                            "sfu": float(teile[26]),
                        })
                    except ValueError:
                        pass

    df_gfz = pd.DataFrame(gfz_rows)
    if not df_gfz.empty:
        df_gfz["date"] = pd.to_datetime(df_gfz["date"], errors="coerce")
        df_gfz = df_gfz.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)

    df_kp = pd.DataFrame(kp_rows)
    if not df_kp.empty:
        df_kp["time"] = pd.to_datetime(df_kp["time"], errors="coerce")
        df_kp = df_kp.dropna(subset=["time", "kp"]).sort_values("time").reset_index(drop=True)

    return df_gfz, df_kp


def verarbeite_ionosonden() -> dict[str, Any]:
    sonden_daten = lade_json(CACHE_DIR / "ionosonden.json", default=[])
    verlauf_pfad = CACHE_DIR / "ionosonden_verlauf.csv"

    verlauf_rows = []
    if verlauf_pfad.exists() and verlauf_pfad.stat().st_size > 0:
        df_v = pd.read_csv(verlauf_pfad)
        if not df_v.empty and {"time", "station", "muf", "fof2"}.issubset(df_v.columns):
            df_v["time_utc"] = pd.to_datetime(df_v["time"], errors="coerce", utc=True)
            df_v["muf"] = pd.to_numeric(df_v["muf"], errors="coerce")
            df_v["fof2"] = pd.to_numeric(df_v["fof2"], errors="coerce")
            df_v = df_v.dropna(subset=["time_utc", "muf", "fof2"]).sort_values("time_utc")
            verlauf_rows = [
                {
                    "time": r["time_utc"].isoformat(),
                    "station": str(r["station"]),
                    "muf": float(r["muf"]),
                    "fof2": float(r["fof2"]),
                }
                for _, r in df_v.iterrows()
            ]

    stationen_clean = []
    if isinstance(sonden_daten, list):
        for eintrag in sonden_daten:
            if not isinstance(eintrag, dict):
                continue
            st = eintrag.get("station") if isinstance(eintrag.get("station"), dict) else {}
            code = str(st.get("code") or eintrag.get("code") or "")
            if not code:
                continue
            lat_val = lon_val = None
            for k_lat in ("latitude", "lat"):
                if st.get(k_lat) is not None:
                    try:
                        lat_val = float(st[k_lat])
                        break
                    except (TypeError, ValueError):
                        pass
            for k_lon in ("longitude", "lon", "lng"):
                if st.get(k_lon) is not None:
                    try:
                        lon_val = float(st[k_lon])
                        break
                    except (TypeError, ValueError):
                        pass

            stationen_clean.append({
                "code": code,
                "name": str(st.get("name") or code),
                "lat": lat_val,
                "lon": lon_val,
                "time": eintrag.get("time"),
                "mufd": eintrag.get("mufd"),
                "fof2": eintrag.get("fof2"),
                "foes": eintrag.get("foes") if eintrag.get("foes") is not None else eintrag.get("foEs"),
            })

    h_f2_km = 300.0
    by_code = {s["code"]: s for s in stationen_clean}
    for kandidat_codes in (["JR055"], ["JR055", "PQ052", "DB049", "RL052"]):
        f_vals, m_vals = [], []
        for c in kandidat_codes:
            st = by_code.get(c)
            if st and st.get("fof2") is not None and st.get("mufd") is not None:
                try:
                    fv, mv = float(st["fof2"]), float(st["mufd"])
                    if 1.5 <= fv <= 16.0 and 3.0 <= mv <= 45.0:
                        f_vals.append(fv)
                        m_vals.append(mv)
                except (TypeError, ValueError):
                    pass
        if f_vals and m_vals:
            m_fak = max(2.6, min(4.0, float(np.mean(m_vals)) / float(np.mean(f_vals))))
            h_f2_km = float(np.clip(1490.0 / m_fak - 176.0, 230.0, 390.0))
            break

    return {
        "h_f2_km": round(h_f2_km, 1),
        "stationen": stationen_clean,
        "verlauf": verlauf_rows,
    }


def verarbeite_solar_daten() -> dict[str, Any]:
    df_daily = lade_wettzell_daily(CACHE_DIR / "clt_f107_nf_final.txt")
    df_gfz, df_kp = lade_gfz_daten(CACHE_DIR / "gfz_since_1932.txt")

    f107_quelle_hinweis = "BKG Wettzell"
    aktueller_sfu = 0.0
    letztes_datum = datetime.now(timezone.utc)

    if not df_daily.empty:
        letztes_datum = df_daily["date"].max()
        aktueller_sfu = float(df_daily.loc[df_daily["date"] == letztes_datum, "sfu"].mean())

    if not df_gfz.empty and not df_daily.empty:
        df_gfz_sfu_neu = df_gfz[
            (df_gfz["sfu"] > 50) & (df_gfz["sfu"] < 600) & (df_gfz["date"] > letztes_datum)
        ][["date", "sfu"]].copy()
        if not df_gfz_sfu_neu.empty:
            df_daily = pd.concat([df_daily, df_gfz_sfu_neu], ignore_index=True).sort_values("date").reset_index(drop=True)
            letztes_datum = df_daily["date"].max()
            aktueller_sfu = float(df_daily.loc[df_daily["date"] == letztes_datum, "sfu"].mean())
            f107_quelle_hinweis = "GFZ / Penticton"

    aktueller_sn = 0
    aktueller_ap = 0
    if not df_gfz.empty:
        df_valid = df_gfz[(df_gfz["sn"] >= 0) & (df_gfz["ap"] >= 0)].sort_values("date")
        if not df_valid.empty:
            aktueller_sn = int(df_valid["sn"].tail(1).mean())
            aktueller_ap = int(df_valid["ap"].tail(1).mean())

    return {
        "aktueller_sfu": round(aktueller_sfu, 2),
        "letztes_datum": pd.Timestamp(letztes_datum).strftime("%Y-%m-%d"),
        "f107_quelle_hinweis": f107_quelle_hinweis,
        "aktueller_sn": aktueller_sn,
        "aktueller_ap": aktueller_ap,
        "baender": bewerte_baender_tag_nacht(aktueller_sfu, aktueller_ap),
        "daily_sfu": [
            {"date": r["date"].strftime("%Y-%m-%d"), "sfu": float(r["sfu"])}
            for _, r in df_daily.iterrows()
        ],
        "gfz_daily": [
            {
                "date": r["date"].strftime("%Y-%m-%d"),
                "ap": float(r["ap"]),
                "sn": float(r["sn"]),
                "sfu": float(r["sfu"]),
            }
            for _, r in df_gfz.iterrows()
        ],
        "kp_3h": [
            {"time": r["time"].strftime("%Y-%m-%d %H:%M"), "kp": float(r["kp"])}
            for _, r in df_kp.iterrows()
        ],
    }


def verarbeite_swpc_daten() -> dict[str, Any]:
    xray_raw = lade_json(CACHE_DIR / "goes_xrays_7d.json", default=[])
    plasma_raw = lade_json(CACHE_DIR / "dscovr_plasma_7d.json", default=[])
    mag_raw = lade_json(CACHE_DIR / "dscovr_mag_7d.json", default=[])

    xray_rows = []
    if isinstance(xray_raw, list):
        for eintrag in xray_raw:
            if not isinstance(eintrag, dict):
                continue
            energie = str(eintrag.get("energy") or "")
            if energie and "0.1-0.8" not in energie:
                continue
            flux_val = eintrag.get("flux")
            if flux_val is None:
                flux_val = eintrag.get("observed_flux")
            t_str = eintrag.get("time_tag") or eintrag.get("time")
            try:
                f_num = float(flux_val)
                if f_num > 0 and t_str:
                    xray_rows.append({"time": str(t_str), "flux": f_num})
            except (TypeError, ValueError):
                pass

    if xray_rows:
        df_x = pd.DataFrame(xray_rows)
        df_x["t_dt"] = pd.to_datetime(df_x["time"], errors="coerce", utc=True)
        df_x = df_x.dropna(subset=["t_dt", "flux"]).sort_values("t_dt")
        max_tx = df_x["t_dt"].max()
        df_x = df_x[df_x["t_dt"] >= (max_tx - pd.Timedelta(days=7))]
        xray_rows = [
            {"time": r["t_dt"].isoformat(), "flux": float(r["flux"])}
            for _, r in df_x.iterrows()
        ]

    def _parse_wind_rows(raw_data: Any, mode: str) -> pd.DataFrame:
        if not isinstance(raw_data, list) or not raw_data:
            return pd.DataFrame()

        if isinstance(raw_data[0], list) and len(raw_data) > 1:
            rows = []
            if mode == "plasma":
                for r in raw_data[1:]:
                    if isinstance(r, list) and len(r) >= 3 and r[0]:
                        try:
                            sp = float(r[2]) if r[2] is not None else np.nan
                            if np.isfinite(sp) and 150.0 <= sp <= 2500.0:
                                rows.append({"time": str(r[0]), "speed": sp})
                        except (TypeError, ValueError):
                            pass
            else:
                for r in raw_data[1:]:
                    if isinstance(r, list) and len(r) >= 4 and r[0]:
                        try:
                            bz = float(r[3]) if r[3] is not None else np.nan
                            bt = float(r[6]) if len(r) > 6 and r[6] is not None else np.nan
                            if np.isfinite(bz) and -150.0 <= bz <= 150.0:
                                rows.append({
                                    "time": str(r[0]),
                                    "bz": bz,
                                    "bt": bt if np.isfinite(bt) else np.nan,
                                })
                        except (TypeError, ValueError):
                            pass
            if not rows:
                return pd.DataFrame()
            df = pd.DataFrame(rows)
            df["t_dt"] = pd.to_datetime(df["time"], errors="coerce", utc=True)
            return df.dropna(subset=["t_dt"]).sort_values("t_dt")

        dict_items = [x for x in raw_data if isinstance(x, dict)]
        if not dict_items:
            return pd.DataFrame()

        active_items = [x for x in dict_items if x.get("active") is True]
        auswahl = active_items if active_items else dict_items

        rows = []
        for item in auswahl:
            t_val = item.get("time_tag") or item.get("time")
            if not t_val:
                continue
            if mode == "plasma":
                sp_raw = (
                    item.get("proton_speed")
                    if item.get("proton_speed") is not None
                    else (
                        item.get("wind_speed")
                        if item.get("wind_speed") is not None
                        else item.get("speed")
                    )
                )
                if sp_raw is not None:
                    try:
                        sp = float(sp_raw)
                        if np.isfinite(sp) and 150.0 <= sp <= 2500.0:
                            rows.append({"time": str(t_val), "speed": sp})
                    except (TypeError, ValueError):
                        pass
            else:
                bz_raw = (
                    item.get("bz_gsm")
                    if item.get("bz_gsm") is not None
                    else (item.get("bz_gse") if item.get("bz_gse") is not None else item.get("bz"))
                )
                bt_raw = item.get("bt")
                if bz_raw is not None:
                    try:
                        bz = float(bz_raw)
                        bt = float(bt_raw) if bt_raw is not None else np.nan
                        if np.isfinite(bz) and -150.0 <= bz <= 150.0:
                            rows.append({
                                "time": str(t_val),
                                "bz": bz,
                                "bt": bt if np.isfinite(bt) else np.nan,
                            })
                    except (TypeError, ValueError):
                        pass

        if not rows:
            return pd.DataFrame()
        df = pd.DataFrame(rows)
        df["t_dt"] = pd.to_datetime(df["time"], errors="coerce", utc=True)
        return df.dropna(subset=["t_dt"]).sort_values("t_dt").drop_duplicates(subset=["t_dt"], keep="last")

    df_p = _parse_wind_rows(plasma_raw, "plasma")
    df_m = _parse_wind_rows(mag_raw, "mag")

    wind_merged = []
    if not df_p.empty and not df_m.empty:
        df_p_s = (
            df_p[["t_dt", "speed"]]
            .dropna(subset=["speed"])
            .rename(columns={"t_dt": "t_p"})
            .sort_values("t_p")
        )
        df_m_s = (
            df_m[["t_dt", "bz", "bt"]]
            .dropna(subset=["bz"])
            .rename(columns={"t_dt": "t_m"})
            .sort_values("t_m")
        )
        if not df_p_s.empty and not df_m_s.empty:
            df_w = pd.merge_asof(
                df_p_s,
                df_m_s,
                left_on="t_p",
                right_on="t_m",
                direction="nearest",
                tolerance=pd.Timedelta(minutes=10),
            ).dropna(subset=["speed", "bz"])
            if not df_w.empty:
                max_tw = df_w["t_p"].max()
                df_w = df_w[df_w["t_p"] >= (max_tw - pd.Timedelta(days=7))]
                wind_merged = [
                    {
                        "time": r["t_p"].isoformat(),
                        "speed": float(r["speed"]),
                        "bz": float(r["bz"]),
                        "bt": float(r["bt"]) if pd.notna(r["bt"]) else None,
                    }
                    for _, r in df_w.iterrows()
                ]

    return {"xray": xray_rows, "solar_wind": wind_merged}

def berechne_bz_kp_untere_baender(
    df_spots: pd.DataFrame,
    swpc_payload: dict[str, Any],
    solar_payload: dict[str, Any],
) -> dict[str, Any]:
    """Verknüpft WSPR-Spots auf 40m/80m/160m zeitlich mit Bz (SWPC) und Kp (GFZ)."""
    untere_baender = ["40m", "80m", "160m"]
    leer_ergebnis: dict[str, Any] = {
        "baender": untere_baender,
        "ueberlappende_spots": 0,
        "korrelation_bz_snr": None,
        "korrelation_kp_snr": None,
        "nach_bz": [],
        "nach_kp": [],
        "zeitreihe": [],
    }

    if df_spots.empty or "t_dt" not in df_spots.columns:
        return leer_ergebnis

    df_low = df_spots[
        df_spots["band_label"].isin(untere_baender) & df_spots["t_dt"].notna()
    ].copy()
    if df_low.empty:
        return leer_ergebnis

    df_low["t_dt"] = pd.to_datetime(df_low["t_dt"], errors="coerce", utc=True)
    df_low["snr"] = pd.to_numeric(df_low.get("snr"), errors="coerce")
    df_low["distance"] = pd.to_numeric(df_low.get("distance"), errors="coerce")
    df_low = df_low.dropna(subset=["t_dt"]).sort_values("t_dt").reset_index(drop=True)
    if df_low.empty:
        return leer_ergebnis

    # 1. Sonnenwind / Bz aufbereiten (UTC)
    wind_rows = swpc_payload.get("solar_wind", []) if isinstance(swpc_payload, dict) else []
    df_w = pd.DataFrame(wind_rows)
    if not df_w.empty and {"time", "bz"}.issubset(df_w.columns):
        df_w["t_w"] = pd.to_datetime(df_w["time"], errors="coerce", utc=True)
        df_w["bz"] = pd.to_numeric(df_w["bz"], errors="coerce")
        df_w["speed"] = pd.to_numeric(df_w.get("speed"), errors="coerce")
        df_w = df_w.dropna(subset=["t_w", "bz"]).sort_values("t_w").reset_index(drop=True)
    else:
        df_w = pd.DataFrame(columns=["t_w", "bz", "speed"])

    # 2. 3h-Kp aufbereiten (UTC)
    kp_rows = solar_payload.get("kp_3h", []) if isinstance(solar_payload, dict) else []
    df_k = pd.DataFrame(kp_rows)
    if not df_k.empty and {"time", "kp"}.issubset(df_k.columns):
        df_k["t_k"] = pd.to_datetime(df_k["time"], errors="coerce", utc=True)
        df_k["kp"] = pd.to_numeric(df_k["kp"], errors="coerce")
        df_k = df_k.dropna(subset=["t_k", "kp"]).sort_values("t_k").reset_index(drop=True)
    else:
        df_k = pd.DataFrame(columns=["t_k", "kp"])

    df_joined = df_low.copy()
    if not df_w.empty:
        df_joined = pd.merge_asof(
            df_joined,
            df_w[["t_w", "bz", "speed"]],
            left_on="t_dt",
            right_on="t_w",
            direction="nearest",
            tolerance=pd.Timedelta(minutes=30),
        )
    else:
        df_joined["bz"] = np.nan
        df_joined["speed"] = np.nan

    if not df_k.empty:
        df_joined = pd.merge_asof(
            df_joined,
            df_k[["t_k", "kp"]],
            left_on="t_dt",
            right_on="t_k",
            direction="backward",
            tolerance=pd.Timedelta(hours=3),
        )
    else:
        df_joined["kp"] = np.nan

    valid_any = df_joined[df_joined["bz"].notna() | df_joined["kp"].notna()]
    if valid_any.empty:
        return leer_ergebnis

    corr_bz_snr: float | None = None
    sub_bz = df_joined.dropna(subset=["bz", "snr"])
    if len(sub_bz) >= 10 and sub_bz["bz"].nunique() > 1 and sub_bz["snr"].nunique() > 1:
        val = float(sub_bz["bz"].corr(sub_bz["snr"]))
        if np.isfinite(val):
            corr_bz_snr = round(val, 3)

    corr_kp_snr: float | None = None
    sub_kp = df_joined.dropna(subset=["kp", "snr"])
    if len(sub_kp) >= 10 and sub_kp["kp"].nunique() > 1 and sub_kp["snr"].nunique() > 1:
        val = float(sub_kp["kp"].corr(sub_kp["snr"]))
        if np.isfinite(val):
            corr_kp_snr = round(val, 3)

    def _bz_klasse(bz_val: Any) -> str | None:
        if pd.isna(bz_val):
            return None
        v = float(bz_val)
        if v <= -5.0:
            return "Süd stark (Bz ≤ -5 nT)"
        if v < 0.0:
            return "Süd leicht (-5 < Bz < 0 nT)"
        return "Nord / Ruhig (Bz ≥ 0 nT)"

    def _kp_klasse(kp_val: Any) -> str | None:
        if pd.isna(kp_val):
            return None
        v = float(kp_val)
        if v < 3.0:
            return "Ruhig (Kp < 3)"
        if v < 4.5:
            return "Unruhig (Kp 3–4)"
        return "Sturm / Aktiv (Kp ≥ 4,5)"

    df_joined["bz_regime"] = df_joined["bz"].map(_bz_klasse)
    df_joined["kp_regime"] = df_joined["kp"].map(_kp_klasse)

    def _aggregiere_regime(spalte: str, reihenfolge: list[str]) -> list[dict[str, Any]]:
        ausgabe: list[dict[str, Any]] = []
        sub = df_joined.dropna(subset=[spalte])
        for reg in reihenfolge:
            grp_reg = sub[sub[spalte] == reg]
            band_werte: dict[str, Any] = {}
            for b_lbl in untere_baender:
                g_b = grp_reg[grp_reg["band_label"] == b_lbl]
                snr_med = g_b["snr"].median() if not g_b.empty and g_b["snr"].notna().any() else np.nan
                dist_max = g_b["distance"].max() if not g_b.empty and g_b["distance"].notna().any() else np.nan
                band_werte[b_lbl] = {
                    "spots": int(len(g_b)),
                    "snr_median": round(float(snr_med), 1) if pd.notna(snr_med) else None,
                    "dist_max_km": int(round(float(dist_max))) if pd.notna(dist_max) else None,
                }
            reg_snr_med = grp_reg["snr"].median() if not grp_reg.empty and grp_reg["snr"].notna().any() else np.nan
            ausgabe.append({
                "regime": reg,
                "spots_gesamt": int(len(grp_reg)),
                "snr_median": round(float(reg_snr_med), 1) if pd.notna(reg_snr_med) else None,
                "baender": band_werte,
            })
        return ausgabe

    nach_bz = _aggregiere_regime(
        "bz_regime",
        ["Nord / Ruhig (Bz ≥ 0 nT)", "Süd leicht (-5 < Bz < 0 nT)", "Süd stark (Bz ≤ -5 nT)"],
    )
    nach_kp = _aggregiere_regime(
        "kp_regime",
        ["Ruhig (Kp < 3)", "Unruhig (Kp 3–4)", "Sturm / Aktiv (Kp ≥ 4,5)"],
    )

    df_ts = df_joined.dropna(subset=["t_dt"]).copy()
    df_ts["stunde_utc"] = df_ts["t_dt"].dt.floor("1h")
    zeitreihe: list[dict[str, Any]] = []
    for st_dt, grp in df_ts.groupby("stunde_utc"):
        zeitreihe.append({
            "time": st_dt.isoformat(),
            "bz_mean": round(float(grp["bz"].mean()), 2) if grp["bz"].notna().any() else None,
            "kp_mean": round(float(grp["kp"].mean()), 2) if grp["kp"].notna().any() else None,
            "snr_median_low": round(float(grp["snr"].median()), 1) if grp["snr"].notna().any() else None,
            "spots_40m": int((grp["band_label"] == "40m").sum()),
            "spots_80m": int((grp["band_label"] == "80m").sum()),
            "spots_160m": int((grp["band_label"] == "160m").sum()),
        })

    return {
        "baender": untere_baender,
        "ueberlappende_spots": int(len(valid_any)),
        "korrelation_bz_snr": corr_bz_snr,
        "korrelation_kp_snr": corr_kp_snr,
        "nach_bz": nach_bz,
        "nach_kp": nach_kp,
        "zeitreihe": zeitreihe[-168:],
    }


def verarbeite_wspr_daten(
    swpc_payload: dict[str, Any] | None = None,
    solar_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    raw = lade_json(CACHE_DIR / "wspr_spots.json", default=[])
    if not isinstance(raw, list) or not raw:
        return {"spots": [], "band_counts": {}, "count_160m": 0, "count_es": 0}

    df = pd.DataFrame(raw)
    for col in ["tx_lat", "tx_lon", "rx_lat", "rx_lon", "snr", "distance", "azimuth", "band"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        else:
            df[col] = np.nan

    if "time" in df.columns:
        df["t_dt"] = pd.to_datetime(df["time"], errors="coerce", utc=True)
    else:
        df["t_dt"] = pd.NaT

    df = df.dropna(subset=["tx_lat", "tx_lon", "rx_lat", "rx_lon", "snr", "distance"])
    df = df[
        (df["tx_lat"].between(-90, 90))
        & (df["rx_lat"].between(-90, 90))
        & (df["tx_lon"].between(-180, 180))
        & (df["rx_lon"].between(-180, 180))
        & (df["distance"].between(1, 22000))
    ]
    if df.empty:
        return {"spots": [], "band_counts": {}, "count_160m": 0, "count_es": 0}

    band_map = {
        1: "160m", 2: "80m", 3: "80m", 5: "60m", 7: "40m",
        10: "30m", 14: "20m", 18: "17m", 21: "15m", 24: "12m", 28: "10m",
    }
    df["band_label"] = df["band"].map(band_map).fillna(df["band"].astype(str))
    df["az_norm"] = np.mod(df["azimuth"].fillna(0.0), 360.0)

    es_mask = (
        df["band_label"].isin(["10m", "15m"])
        & df["distance"].between(400, 2400)
        & (df["snr"] >= -10)
    )
    df["is_es"] = es_mask

    band_counts = {str(k): int(v) for k, v in df["band_label"].value_counts().items()}
    count_160m = int((df["band_label"] == "160m").sum())
    count_es = int(es_mask.sum())

    spots_out = []
    for _, r in df.head(4000).iterrows():
        spots_out.append({
            "time": r["t_dt"].isoformat() if pd.notna(r["t_dt"]) else None,
            "band": str(r["band_label"]),
            "tx_sign": str(r.get("tx_sign") or ""),
            "rx_sign": str(r.get("rx_sign") or ""),
            "tx_lat": float(r["tx_lat"]),
            "tx_lon": float(r["tx_lon"]),
            "rx_lat": float(r["rx_lat"]),
            "rx_lon": float(r["rx_lon"]),
            "snr": float(r["snr"]),
            "distance": float(r["distance"]),
            "azimuth": float(r["az_norm"]),
            "is_es": bool(r["is_es"]),
        })

    bz_kp_3j = berechne_bz_kp_untere_baender(
        df_spots=df,
        swpc_payload=swpc_payload or {},
        solar_payload=solar_payload or {},
    )

    return {
        "spots": spots_out,
        "band_counts": band_counts,
        "count_160m": count_160m,
        "count_es": count_es,
        "bz_kp_3j": bz_kp_3j,
    }

def run_process() -> dict[str, Any]:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    iono_payload = verarbeite_ionosonden()
    speichere_json(PROCESSED_DIR / "ionosonden.json", iono_payload)

    solar_payload = verarbeite_solar_daten()
    speichere_json(PROCESSED_DIR / "solar_weather.json", solar_payload)

    swpc_payload = verarbeite_swpc_daten()
    speichere_json(PROCESSED_DIR / "swpc.json", swpc_payload)

    wspr_payload = verarbeite_wspr_daten(
        swpc_payload=swpc_payload,
        solar_payload=solar_payload,
    )
    speichere_json(PROCESSED_DIR / "wspr.json", wspr_payload)

    return {
        "ionosonden": iono_payload,
        "solar_weather": solar_payload,
        "swpc": swpc_payload,
        "wspr": wspr_payload,
    }


if __name__ == "__main__":
    run_process()
