import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import json
from urllib.request import urlopen

# --- Sayfa Yapılandırması ---
st.set_page_config(
    page_title="Gayrimenkul & Tapu İstatistikleri",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Sade Tasarım Stilleri ---
st.markdown("""
<style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
</style>
""", unsafe_allow_html=True)

# --- Google E-Tablo Bağlantıları ---
SHEET_ID = "1zSFy8DKqsk8o8xJAr4UQ-2n-WQ1JQdOZQxabhjcf3Bc"
GID_TR_KONUT = "0"
GID_IL_SATIS = "1021709210"
GID_KFE = "2046180002"
GID_KIRA_ENDEKS = "1978549552"
GID_BIRIM_FIYAT = "1934089770"
GID_BIRIM_KIRA = "1482028963"
GID_TICARI_ENDEKS = "1073744952"

NUMERIC_COLS_TR = [
    "GM Satışları", "Tapu Harcı", "Konut Dışı GM Satışları",
    "Toplam Konut Satışı", "1.El Satışlar", "2.El Satışlar",
    "İpotekli Konut Satışı", "İpoteksiz Konut Satışı",
    "İpotekli İlk Satış", "İpotekli 2.El Satış",
    "İpoteksiz İlk Satış", "İpoteksiz 2.El Satış",
    "Yabancıya Satışlar",
    "Toplam İşyeri", "İşyeri İpotekli İlk Satış", "İşyeri İpotekli 2.El Satış",
    "İşyeri İpoteksiz İlk Satış", "İşyeri İpoteksiz 2.El Satış",
]

NUMERIC_COLS_IL = [
    "GM Satışı", "İpotekli 1.El", "İpotekli 2.El", "Diğer 1.El", "Diğer 2.El",
    "1.El", "2.El", "İpotekli", "İpoteksiz", "Konut Satışı",
    "İşyeri İpotekli 1.El", "İşyeri İpotekli 2.El", "İşyeri Diğer 1.El", "İşyeri Diğer 2.El",
    "Toplam İşyeri", "Ruhsat", "İskân"
]

# --- 81 İl -> KFE / Endeks Bölge Kodu Eşleşmesi ---
IL_TO_BOLGE = {
    "Adana": "TR62", "Adıyaman": "TRC", "Afyonkarahisar": "TR33", "Ağrı": "TRA",
    "Aksaray": "TR7", "Amasya": "TR8", "Ankara": "TR51", "Antalya": "TR61",
    "Ardahan": "TRA", "Artvin": "TR9", "Aydın": "TR32", "Balıkesir": "TR22",
    "Bartın": "TR8", "Batman": "TRC", "Bayburt": "TRA", "Bilecik": "TR41",
    "Bingöl": "TRB", "Bitlis": "TRB", "Bolu": "TR42", "Burdur": "TR61",
    "Bursa": "TR41", "Çanakkale": "TR22", "Çankırı": "TR8", "Çorum": "TR8",
    "Denizli": "TR32", "Diyarbakır": "TRC", "Düzce": "TR42", "Edirne": "TR21",
    "Elazığ": "TRB", "Erzincan": "TRA", "Erzurum": "TRA", "Eskişehir": "TR41",
    "Gaziantep": "TRC", "Giresun": "TR9", "Gümüşhane": "TR9", "Hakkari": "TRB",
    "Hatay": "TR63", "Iğdır": "TRA", "Isparta": "TR61", "İstanbul": "TR10",
    "İzmir": "TR31", "Kahramanmaraş": "TR63", "Karabük": "TR8", "Karaman": "TR52",
    "Kars": "TRA", "Kastamonu": "TR8", "Kayseri": "TR7", "Kırıkkale": "TR7",
    "Kırklareli": "TR21", "Kırşehir": "TR7", "Kilis": "TRC", "Kocaeli": "TR42",
    "Konya": "TR52", "Kütahya": "TR33", "Malatya": "TRB", "Manisa": "TR33",
    "Mardin": "TRC", "Mersin": "TR62", "Muğla": "TR32", "Muş": "TRB",
    "Nevşehir": "TR7", "Niğde": "TR7", "Ordu": "TR9", "Osmaniye": "TR63",
    "Rize": "TR9", "Sakarya": "TR42", "Samsun": "TR8", "Siirt": "TRC",
    "Sinop": "TR8", "Sivas": "TR7", "Şanlıurfa": "TRC", "Şırnak": "TRC",
    "Tekirdağ": "TR21", "Tokat": "TR8", "Trabzon": "TR9", "Tunceli": "TRB",
    "Uşak": "TR33", "Van": "TRB", "Yalova": "TR42", "Yozgat": "TR7",
    "Zonguldak": "TR8"
}

AY_SIRASI = [
    "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"
]
AY_SIRA_MAP = {ay.lower(): i + 1 for i, ay in enumerate(AY_SIRASI)}
AY_NO_TO_AD = {i + 1: ay for i, ay in enumerate(AY_SIRASI)}

TR_MAP_REPLACE = str.maketrans({
    "İ": "i", "I": "i", "ı": "i",
    "Ş": "s", "ş": "s",
    "Ğ": "g", "ğ": "g",
    "Ü": "u", "ü": "u",
    "Ö": "o", "ö": "o",
    "Ç": "c", "ç": "c",
})

def norm_il(name):
    if pd.isna(name):
        return ""
    s = str(name).strip().translate(TR_MAP_REPLACE).lower()
    if s in ("afyonkarahisar", "afyon"):
        return "afyon"
    if s in ("icel", "mersin"):
        return "mersin"
    return s

def normalize_ay_column(df):
    if "Ay" not in df.columns:
        return df

    def to_ay_no(val):
        if pd.isna(val):
            return 99
        s = str(val).strip()
        if s == "" or s.lower() == "nan":
            return 99
        try:
            n = int(float(s.replace(",", ".")))
            if 1 <= n <= 12:
                return n
        except ValueError:
            pass
        sl = s.lower()
        if sl in AY_SIRA_MAP:
            return AY_SIRA_MAP[sl]
        for ad, no in AY_SIRA_MAP.items():
            if ad.startswith(sl[:3]):
                return no
        return 99

    df["AyNo"] = df["Ay"].apply(to_ay_no)
    df["Ay"] = df["AyNo"].map(AY_NO_TO_AD).fillna(df["Ay"].astype(str).str.strip())
    return df

def clean_number(series, zero_as_nan=False):
    def convert(val):
        if pd.isna(val):
            return np.nan
        s = str(val).strip().replace(" ", "").replace("\xa0", "").replace("%", "")
        if s == "" or s.lower() in ("nan", "none", "null", "-", "—", "#n/a", "#yok", "#div/0!"):
            return np.nan
        if "." in s and "," in s:
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        elif "," in s:
            parts = s.split(",")
            if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3):
                s = s.replace(",", "")
            else:
                s = s.replace(",", ".")
        elif "." in s:
            parts = s.split(".")
            if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3):
                s = s.replace(".", "")
        try:
            num = float(s)
            if zero_as_nan and num == 0.0:
                return np.nan
            return num
        except ValueError:
            return np.nan

    return series.apply(convert)

def find_col_by_keywords(columns, include_keywords, exclude_keywords=None):
    exclude_keywords = exclude_keywords or []
    for col in columns:
        cl = col.translate(TR_MAP_REPLACE).lower()
        if all(k in cl for k in include_keywords) and not any(ek in cl for ek in exclude_keywords):
            return col
    return None

def match_col_for_bolge(bolge_kodu, available_cols):
    b_low = bolge_kodu.lower()
    for col in available_cols:
        if col.strip().lower() == b_low:
            return col
    for col in available_cols:
        cl = col.strip().lower()
        if cl.startswith(b_low + " ") or cl.startswith(b_low + "-") or cl.startswith(b_low + "_") or f"({b_low})" in cl:
            return col
    return None

@st.cache_data(ttl=3600)
def load_sheet_data(gid, numeric_cols, is_il=False):
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={gid}"
    df = pd.read_csv(url, dtype=str)
    if "Yıl" in df.columns:
        df["Yıl"] = pd.to_numeric(df["Yıl"], errors="coerce")
        df = df.dropna(subset=["Yıl"])
        df["Yıl"] = df["Yıl"].astype(int)
    df = normalize_ay_column(df)
    if is_il and "İl" in df.columns:
        df["İl"] = df["İl"].astype(str).str.strip()
        haric = {"türkiye", "turkiye", "toplam", "genel toplam", "nan", ""}
        df = df[~df["İl"].str.lower().isin(haric)]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = clean_number(df[col], zero_as_nan=True)
    sort_cols = [c for c in ["Yıl", "AyNo"] if c in df.columns]
    if sort_cols:
        df = df.sort_values(sort_cols).reset_index(drop=True)
    return df

@st.cache_data(ttl=3600)
def load_generic_index_data(gid):
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={gid}"
    df = pd.read_csv(url, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]

    if "Tarih" in df.columns and "Yıl" not in df.columns:
        dt = pd.to_datetime(df["Tarih"], errors="coerce", dayfirst=True)
        df["Yıl"] = dt.dt.year
        df["AyNo"] = dt.dt.month
        df["Ay"] = df["AyNo"].map(AY_NO_TO_AD)

    if "Yıl" in df.columns:
        df["Yıl"] = pd.to_numeric(df["Yıl"], errors="coerce")
        df = df.dropna(subset=["Yıl"])
        df["Yıl"] = df["Yıl"].astype(int)
    if "Ay" in df.columns:
        df = normalize_ay_column(df)

    if "Dönem" not in df.columns and "Yıl" in df.columns and "Ay" in df.columns:
        df["Dönem"] = df["Ay"].astype(str).str[:3] + "-" + df["Yıl"].astype(str).str[-2:]

    meta_cols = {"Dönem", "Tarih", "Yıl", "Ay", "AyNo", "Q", "Çeyrek", "İl", "Bölge"}
    num_cols = []
    for col in df.columns:
        if col not in meta_cols and not col.startswith("Unnamed"):
            converted = clean_number(df[col], zero_as_nan=True)
            if converted.notna().any():
                df[col] = converted
                num_cols.append(col)

    sort_cols = [c for c in ["Yıl", "AyNo"] if c in df.columns]
    if sort_cols:
        df = df.sort_values(sort_cols).reset_index(drop=True)
    return df, num_cols

@st.cache_data(ttl=86400)
def load_turkey_geojson():
    url = "https://raw.githubusercontent.com/cihadturhan/tr-geojson/master/geo/tr-cities-utf8.json"
    with urlopen(url, timeout=15) as resp:
        geo = json.loads(resp.read().decode("utf-8"))
    for feat in geo.get("features", []):
        ad = feat.get("properties", {}).get("name", "")
        feat["properties"]["norm_name"] = norm_il(ad)
    return geo

def fmt(val):
    if val is None or pd.isna(val):
        return "—"
    return f"{val:,.0f}".replace(",", ".")

def safe_sum(df, col):
    if df is None or df.empty or col not in df.columns:
        return 0.0
    val = df[col].sum(min_count=1)
    return float(val) if pd.notna(val) else 0.0

def yoy_delta(curr, prev, label="Geçen Yıla Göre"):
    if prev is None or pd.isna(prev) or prev <= 0 or curr is None or pd.isna(curr):
        return None
    pct = (curr - prev) / prev * 100
    isaret = "+" if pct >= 0 else ""
    return f"{isaret}%{pct:.1f} ({label})"

def get_prev_period_df(df_full, secilen_yil, aktif_aylar):
    if secilen_yil == "Tümü" or "Yıl" not in df_full.columns:
        return pd.DataFrame(), None
    prev_yil = int(secilen_yil) - 1
    df_prev = df_full[df_full["Yıl"] == prev_yil]
    if df_prev.empty:
        return pd.DataFrame(), None
    if aktif_aylar and "Ay" in df_prev.columns:
        df_prev = df_prev[df_prev["Ay"].isin(aktif_aylar)]
    return df_prev, prev_yil

def ay_etiket_olustur(aylar):
    if not aylar:
        return ""
    sirali = sorted(aylar, key=lambda a: AY_SIRA_MAP.get(a.lower(), 99))
    if len(sirali) == 1:
        return sirali[0]
    if len(sirali) == 12:
        return "Tüm Yıl"
    return f"{sirali[0]}–{sirali[-1]}"

def get_filtered_series_tr(df, ipotek_secim, el_secim, prefix=""):
    c_ipo_1 = f"{prefix}İpotekli İlk Satış"
    c_ipo_2 = f"{prefix}İpotekli 2.El Satış"
    c_ips_1 = f"{prefix}İpoteksiz İlk Satış"
    c_ips_2 = f"{prefix}İpoteksiz 2.El Satış"
    cols = []
    if ipotek_secim in ("Tümü", "İpotekli"):
        if el_secim in ("Tümü", "1. El"):
            cols.append(c_ipo_1)
        if el_secim in ("Tümü", "2. El"):
            cols.append(c_ipo_2)
    if ipotek_secim in ("Tümü", "İpoteksiz"):
        if el_secim in ("Tümü", "1. El"):
            cols.append(c_ips_1)
        if el_secim in ("Tümü", "2. El"):
            cols.append(c_ips_2)
    valid_cols = [c for c in cols if c in df.columns]
    if not valid_cols:
        return pd.Series(np.nan, index=df.index)
    return df[valid_cols].sum(axis=1, min_count=1)

def get_filtered_series_il(df, ipotek_secim, el_secim):
    cols = []
    if ipotek_secim in ("Tümü", "İpotekli"):
        if el_secim in ("Tümü", "1. El"):
            cols.append("İpotekli 1.El")
        if el_secim in ("Tümü", "2. El"):
            cols.append("İpotekli 2.El")
    if ipotek_secim in ("Tümü", "İpoteksiz"):
        if el_secim in ("Tümü", "1. El"):
            cols.append("Diğer 1.El")
        if el_secim in ("Tümü", "2. El"):
            cols.append("Diğer 2.El")
    valid_cols = [c for c in cols if c in df.columns]
    if not valid_cols:
        return pd.Series(np.nan, index=df.index)
    return df[valid_cols].sum(axis=1, min_count=1)

def rebase_100(series):
    valid = series.dropna()
    if valid.empty or valid.iloc[0] == 0:
        return series
    return (series / valid.iloc[0]) * 100.0

def plot_time_chart(df_full, df_curr, df_prev, value_col, gorunum_modu, secilen_yil, prev_yil, aktif_aylar, baslik, y_label, color_main="#0284c7", height=380):
    if gorunum_modu == "Yıllık":
        y_df = df_full.groupby("Yıl", as_index=False)[value_col].sum(min_count=1).sort_values("Yıl")
        y_df["Yıl"] = y_df["Yıl"].astype(str)
        fig = px.bar(
            y_df.dropna(subset=[value_col]),
            x="Yıl", y=value_col,
            title=f"{baslik} (Yıllık Toplam)",
            labels={value_col: y_label, "Yıl": "Yıl"},
            color_discrete_sequence=[color_main]
        )
    elif gorunum_modu == "Dönemsel":
        donem_ad = ay_etiket_olustur(aktif_aylar)
        d_df = df_full[df_full["Ay"].isin(aktif_aylar)] if aktif_aylar else df_full.copy()
        d_df = d_df.groupby("Yıl", as_index=False)[value_col].sum(min_count=1).sort_values("Yıl")
        d_df["Yıl"] = d_df["Yıl"].astype(str)
        fig = px.bar(
            d_df.dropna(subset=[value_col]),
            x="Yıl", y=value_col,
            title=f"{baslik} (Dönemsel: {donem_ad})",
            labels={value_col: y_label, "Yıl": f"Yıl ({donem_ad})"},
            color_discrete_sequence=[color_main]
        )
    else:
        if not df_prev.empty and prev_yil is not None:
            c_m = df_curr.groupby(["AyNo", "Ay"], as_index=False)[value_col].sum(min_count=1)
            c_m["Yıl"] = str(secilen_yil)
            p_m = df_prev.groupby(["AyNo", "Ay"], as_index=False)[value_col].sum(min_count=1)
            p_m["Yıl"] = str(prev_yil)
            m_df = pd.concat([p_m, c_m], ignore_index=True).sort_values(["AyNo", "Yıl"])
            fig = px.bar(
                m_df, x="Ay", y=value_col, color="Yıl", barmode="group",
                category_orders={"Ay": AY_SIRASI},
                title=f"{baslik} (Aylık: {prev_yil} vs {secilen_yil})",
                labels={value_col: y_label, "Ay": "Ay"},
                color_discrete_sequence=["#94a3b8", color_main]
            )
        else:
            m_df = df_curr.sort_values(["Yıl", "AyNo"])
            x_col = "Dönem" if (secilen_yil == "Tümü" and "Dönem" in m_df.columns) else "Ay"
            fig = px.bar(
                m_df.dropna(subset=[value_col]), x=x_col, y=value_col,
                category_orders={"Ay": AY_SIRASI} if x_col == "Ay" else None,
                title=f"{baslik} (Aylık)",
                labels={value_col: y_label, x_col: x_col},
                color_discrete_sequence=[color_main]
            )
    fig.update_layout(template="plotly_white", height=height, margin=dict(l=20, r=20, t=40, b=20))
    return fig

def render_index_module(df_idx, num_cols, makro_df, makro_cols, baslik, key_prefix, birim_etiket="Endeks", is_quarterly=False, is_unit_price=False):
    """KFE, Kira Endeksi, Birim Fiyat/Kira ve Ticari Endeks için ortak analiz bileşeni."""
    st.markdown(f"#### {baslik}")
    if df_idx.empty or not num_cols:
        st.info(f"{baslik} sekmesinde gösterilecek sayısal veri bulunamadı.")
        return

    yoy_lag = 4 if is_quarterly else 12
    yoy_idx = yoy_lag + 1
    deg_etiket = "Çeyreklik Değişim" if is_quarterly else "Aylık Değişim"
    yil_etiket = "Yıllık Değişim (4 Çeyrek)" if is_quarterly else "Yıllık Değişim (12 Ay)"

    # Makro serileri KFE tablosundan merge et
    merged = df_idx.copy()
    if is_quarterly:
        def get_q(df_in):
            if "Çeyrek" in df_in.columns:
                return df_in["Çeyrek"].astype(str).str.extract(r"(\d)")[0].astype(float)
            if "Q" in df_in.columns:
                return df_in["Q"].astype(str).str.extract(r"(\d)")[0].astype(float)
            if "AyNo" in df_in.columns:
                return np.ceil(df_in["AyNo"] / 3.0)
            if "Dönem" in df_in.columns:
                return df_in["Dönem"].astype(str).str.extract(r"[QqÇç]\s*(\d)")[0].astype(float)
            return pd.Series(np.nan, index=df_in.index)

        merged["_Q"] = get_q(merged)
        makro_tmp = makro_df.copy()
        makro_tmp["_Q"] = get_q(makro_tmp)
        ek_makro = [c for c in makro_cols if c not in merged.columns]
        if ek_makro and "Yıl" in merged.columns and "Yıl" in makro_tmp.columns:
            m_q = makro_tmp.groupby(["Yıl", "_Q"], as_index=False)[ek_makro].mean()
            merged = pd.merge(merged, m_q, on=["Yıl", "_Q"], how="left")
    elif "Dönem" in merged.columns and "Dönem" in makro_df.columns:
        ek_makro = [c for c in makro_cols if c not in merged.columns]
        if ek_makro:
            merged = pd.merge(merged, makro_df[["Dönem"] + ek_makro].drop_duplicates("Dönem"), on="Dönem", how="left")

    tum_sayisal = list(dict.fromkeys(num_cols + [c for c in makro_cols if c in merged.columns]))

    def_tufe = find_col_by_keywords(tum_sayisal, ["tufe"], ["ito", "kktc", "us", "abd"])
    def_ito = find_col_by_keywords(tum_sayisal, ["ito"])
    def_kktc = (
        find_col_by_keywords(tum_sayisal, ["kktc", "tufe", "2010"])
        or find_col_by_keywords(tum_sayisal, ["kktc", "2010"])
        or find_col_by_keywords(tum_sayisal, ["kktc"])
    )
    def_usd = find_col_by_keywords(tum_sayisal, ["usd"]) or find_col_by_keywords(tum_sayisal, ["dolar"])
    def_us_cpi = find_col_by_keywords(tum_sayisal, ["cpi"]) or find_col_by_keywords(tum_sayisal, ["us", "tufe"])
    def_altin = (
        find_col_by_keywords(tum_sayisal, ["altin", "gr"])
        or find_col_by_keywords(tum_sayisal, ["altin"])
        or find_col_by_keywords(tum_sayisal, ["gold"])
    )

    secenekler_yok = ["Yok"] + tum_sayisal
    def idx_of(name):
        return secenekler_yok.index(name) if (name in secenekler_yok) else 0

    with st.expander("⚙️ Enflasyon, Kur & Altın Sütun Ayarları", expanded=False):
        sc1, sc2, sc3, sc4, sc5, sc6 = st.columns(6)
        col_tufe = sc1.selectbox("TÜFE", secenekler_yok, index=idx_of(def_tufe), key=f"{key_prefix}_tufe")
        col_ito = sc2.selectbox("İTO TÜFE", secenekler_yok, index=idx_of(def_ito), key=f"{key_prefix}_ito")
        col_kktc = sc3.selectbox("KKTC TÜFE", secenekler_yok, index=idx_of(def_kktc), key=f"{key_prefix}_kktc")
        col_usd = sc4.selectbox("USD Kuru", secenekler_yok, index=idx_of(def_usd), key=f"{key_prefix}_usd")
        col_us_cpi = sc5.selectbox("US CPI", secenekler_yok, index=idx_of(def_us_cpi), key=f"{key_prefix}_uscpi")
        col_altin = sc6.selectbox("Altın (Gr)", secenekler_yok, index=idx_of(def_altin), key=f"{key_prefix}_altin")

    makro_set = {c for c in [col_tufe, col_ito, col_kktc, col_usd, col_us_cpi, col_altin] if c != "Yok"}
    seri_adaylari = [c for c in num_cols if c not in makro_set] or num_cols

    if is_unit_price:
        mod_secenekleri = [
            "Nominal (TL / m²)",
            "Reel (TÜFE • Baz=100)",
            "Reel (İTO TÜFE • Baz=100)",
            "Reel (KKTC TÜFE 2010 • Baz=100)",
            "Dolar (USD / m²)",
            "Reel USD (US CPI • Baz=100)",
            "Altın (gr Altın / m²)",
        ]
    else:
        mod_secenekleri = [
            "Nominal (TL)",
            "Reel (TÜFE)",
            "Reel (İTO TÜFE)",
            "Reel (KKTC TÜFE 2010)",
            "Nominal (USD Bazlı)",
            "Reel (USD • US CPI)",
            "Altın (Gram Bazlı)",
        ]

    mod = st.radio(
        "Hesaplama Bazı",
        mod_secenekleri,
        index=0,
        horizontal=True,
        key=f"{key_prefix}_mod"
    )

    # Eksen ve birim etiketi belirle
    if mod in ("Nominal (TL)", "Nominal (TL / m²)"):
        y_birim = birim_etiket
    elif mod == "Dolar (USD / m²)":
        y_birim = "USD / m²"
    elif mod == "Altın (gr Altın / m²)":
        y_birim = "gr Altın / m²"
    else:
        y_birim = "Endeks (Baz = 100)"

    df_calc_full = merged.copy()
    for s_col in seri_adaylari:
        raw_s = merged[s_col].replace(0, np.nan)
        if mod in ("Nominal (TL)", "Nominal (TL / m²)"):
            df_calc_full[s_col] = raw_s
        elif mod.startswith("Reel (TÜFE") and col_tufe != "Yok":
            df_calc_full[s_col] = rebase_100(raw_s / merged[col_tufe].replace(0, np.nan))
        elif mod.startswith("Reel (İTO") and col_ito != "Yok":
            df_calc_full[s_col] = rebase_100(raw_s / merged[col_ito].replace(0, np.nan))
        elif mod.startswith("Reel (KKTC") and col_kktc != "Yok":
            df_calc_full[s_col] = rebase_100(raw_s / merged[col_kktc].replace(0, np.nan))
        elif mod in ("Nominal (USD Bazlı)", "Dolar (USD / m²)") and col_usd != "Yok":
            usd_val = raw_s / merged[col_usd].replace(0, np.nan)
            # Birim fiyat/kira için doğrudan USD/m² göster, endeksler için Baz=100
            df_calc_full[s_col] = usd_val if is_unit_price else rebase_100(usd_val)
        elif mod.startswith("Reel (USD") or mod.startswith("Reel USD"):
            if col_usd != "Yok" and col_us_cpi != "Yok":
                df_calc_full[s_col] = rebase_100((raw_s / merged[col_usd].replace(0, np.nan)) / merged[col_us_cpi].replace(0, np.nan))
            else:
                df_calc_full[s_col] = np.nan
        elif mod in ("Altın (Gram Bazlı)", "Altın (gr Altın / m²)") and col_altin != "Yok":
            altin_val = raw_s / merged[col_altin].replace(0, np.nan)
            # Birim fiyat/kira için doğrudan gr Altın/m² göster, endeksler için Baz=100
            df_calc_full[s_col] = altin_val if is_unit_price else rebase_100(altin_val)
        else:
            df_calc_full[s_col] = np.nan

    if df_calc_full[seri_adaylari].isna().all().all():
        st.warning(f"**{mod}** hesabı için gerekli makro/kur/altın sütunu eşleşmedi. Yukarıdaki ayar bölümünden seçebilirsiniz.")

    x_col = "Dönem" if "Dönem" in df_calc_full.columns else df_calc_full.columns[0]
    donem_listesi = list(dict.fromkeys(df_calc_full[x_col].dropna().astype(str).tolist()))
    if len(donem_listesi) >= 2:
        secilen_aralik = st.select_slider(
            "⏱️ Zaman Aralığı Seçimi (Başlangıç – Bitiş)",
            options=donem_listesi,
            value=(donem_listesi[0], donem_listesi[-1]),
            key=f"{key_prefix}_range"
        )
        b_i = donem_listesi.index(secilen_aralik[0])
        e_i = donem_listesi.index(secilen_aralik[1])
        df_calc = df_calc_full[df_calc_full[x_col].astype(str).isin(donem_listesi[b_i:e_i + 1])].copy()
    else:
        df_calc = df_calc_full.copy()

    secilen_seriler = st.multiselect(
        "Karşılaştırılacak Seriler",
        options=seri_adaylari,
        default=seri_adaylari[:4],
        key=f"{key_prefix}_seriler"
    )

    if secilen_seriler:
        ana_seri = secilen_seriler[0]
        seri_tum = df_calc.dropna(subset=[ana_seri]).copy()
        if not seri_tum.empty:
            son_deger = float(seri_tum[ana_seri].iloc[-1])
            son_donem = seri_tum[x_col].iloc[-1]
            prev_donem = float(seri_tum[ana_seri].iloc[-2]) if len(seri_tum) >= 2 else None
            prev_yil = float(seri_tum[ana_seri].iloc[-yoy_idx]) if len(seri_tum) >= yoy_idx else None

            donem_deg = ((son_deger - prev_donem) / prev_donem * 100) if (prev_donem and prev_donem > 0) else None
            yillik_deg = ((son_deger - prev_yil) / prev_yil * 100) if (prev_yil and prev_yil > 0) else None

            kc1, kc2, kc3 = st.columns(3)
            kc1.metric(
                f"Güncel {ana_seri} — {y_birim} ({son_donem})",
                f"{son_deger:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            )
            kc2.metric(deg_etiket, f"%{(donem_deg or 0):.2f}" if donem_deg is not None else "—", f"{'+' if (donem_deg or 0) >= 0 else ''}%{(donem_deg or 0):.2f}" if donem_deg is not None else None)
            kc3.metric(yil_etiket, f"%{(yillik_deg or 0):.2f}" if yillik_deg is not None else "—", f"{'+' if (yillik_deg or 0) >= 0 else ''}%{(yillik_deg or 0):.2f}" if yillik_deg is not None else None)

        st.markdown("---")
        fig_line = px.line(
            df_calc, x=x_col, y=secilen_seriler,
            title=f"{baslik} — {mod}",
            labels={"value": y_birim, x_col: "Dönem", "variable": "Seri"},
            markers=True
        )
        fig_line.update_traces(connectgaps=False)
        fig_line.update_layout(template="plotly_white", height=400, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_line, use_container_width=True)

        df_yoy = df_calc_full[[x_col, ana_seri]].copy()
        df_yoy["Yıllık Değişim (%)"] = df_yoy[ana_seri].pct_change(periods=yoy_lag) * 100
        df_yoy = df_yoy[df_yoy[x_col].astype(str).isin(df_calc[x_col].astype(str).tolist())].dropna(subset=["Yıllık Değişim (%)"])
        if not df_yoy.empty:
            fig_yoy = px.bar(
                df_yoy, x=x_col, y="Yıllık Değişim (%)",
                title=f"{ana_seri} Yıllık % Değişim — {mod}",
                labels={"Yıllık Değişim (%)": "Yıllık Değişim (%)", x_col: "Dönem"},
                color="Yıllık Değişim (%)",
                color_continuous_scale="RdYlGn"
            )
            fig_yoy.update_layout(template="plotly_white", height=340, margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig_yoy, use_container_width=True)

    # 81 İl / Bölge Birleşik Harita (Hem Yıllık Değişim Hem Birim Fiyat Gösterimi)
    st.markdown("---")
    try:
        tr_geo = load_turkey_geojson()
        geo_norm_set = {f["properties"]["norm_name"] for f in tr_geo.get("features", [])}
        bitis_donem = df_calc[x_col].iloc[-1] if not df_calc.empty else None
        bitis_pos = df_calc_full.index[df_calc_full[x_col].astype(str) == str(bitis_donem)] if bitis_donem is not None else []
        sub_full = df_calc_full.loc[:bitis_pos[-1]] if len(bitis_pos) > 0 else df_calc

        rows_map = []
        eklenen_iller = set()

        def calc_stats(series):
            s_val = series.dropna()
            if s_val.empty:
                return np.nan, np.nan
            guncel = round(float(s_val.iloc[-1]), 2)
            yoy = round(float((s_val.iloc[-1] - s_val.iloc[-yoy_idx]) / s_val.iloc[-yoy_idx] * 100), 1) if (len(s_val) >= yoy_idx and s_val.iloc[-yoy_idx] > 0) else np.nan
            return guncel, yoy

        # 1. Doğrudan İl adı eşleşenleri ekle
        for s_col in seri_adaylari:
            nc = norm_il(s_col)
            if nc in geo_norm_set:
                guncel, yoy = calc_stats(sub_full[s_col])
                if pd.notna(guncel) or pd.notna(yoy):
                    rows_map.append({
                        "İl": s_col,
                        "Bölge/Kaynak": "İl Verisi",
                        "norm_name": nc,
                        f"Güncel Değer ({y_birim})": guncel,
                        "Yıllık Değişim (%)": yoy
                    })
                    eklenen_iller.add(nc)

        # 2. Kalan tüm illeri Bölge Kodu eşleşmesinden doldur
        bolge_stats_map = {}
        for b_kodu in set(IL_TO_BOLGE.values()):
            col_m = match_col_for_bolge(b_kodu, seri_adaylari)
            if col_m is not None:
                guncel, yoy = calc_stats(sub_full[col_m])
                if pd.notna(guncel) or pd.notna(yoy):
                    bolge_stats_map[b_kodu] = (guncel, yoy)

        for il_ad, b_kodu in IL_TO_BOLGE.items():
            nc = norm_il(il_ad)
            if nc not in eklenen_iller and b_kodu in bolge_stats_map:
                guncel, yoy = bolge_stats_map[b_kodu]
                rows_map.append({
                    "İl": il_ad,
                    "Bölge/Kaynak": b_kodu,
                    "norm_name": nc,
                    f"Güncel Değer ({y_birim})": guncel,
                    "Yıllık Değişim (%)": yoy
                })
                eklenen_iller.add(nc)

        if rows_map:
            df_map = pd.DataFrame(rows_map)
            guncel_col_name = f"Güncel Değer ({y_birim})"

            if is_unit_price:
                harita_mod = st.radio(
                    "🗺️ Haritada Gösterilecek Veri",
                    [f"Güncel Birim Değer ({y_birim})", "Yıllık Değişim (%)"],
                    index=0,
                    horizontal=True,
                    key=f"{key_prefix}_map_mod"
                )
                color_col = guncel_col_name if harita_mod.startswith("Güncel") else "Yıllık Değişim (%)"
                cbar_title = y_birim if harita_mod.startswith("Güncel") else "%"
                map_title = f"81 İl {harita_mod} — {mod} ({bitis_donem})"
            else:
                color_col = "Yıllık Değişim (%)"
                cbar_title = "%"
                map_title = f"81 İl Yıllık % Değişim Haritası — {mod} ({bitis_donem})"

            fig_map = px.choropleth(
                df_map, geojson=tr_geo, locations="norm_name", featureidkey="properties.norm_name",
                color=color_col, hover_name="İl",
                hover_data={
                    "norm_name": False,
                    "Bölge/Kaynak": True,
                    guncel_col_name: ":,.2f",
                    "Yıllık Değişim (%)": ":.1f"
                },
                color_continuous_scale="Blues",
                title=map_title
            )
            fig_map.update_geos(fitbounds="locations", visible=False)
            fig_map.update_layout(margin=dict(l=0, r=0, t=40, b=0), height=440, coloraxis_colorbar_title=cbar_title)
            st.plotly_chart(fig_map, use_container_width=True)
    except Exception as e:
        st.warning(f"Harita yüklenemedi: {e}")

    with st.expander(f"📋 {baslik} Tablosunu Görüntüle", expanded=False):
        st.dataframe(df_calc, use_container_width=True)

# --- Verileri Çek ---
try:
    df_tr = load_sheet_data(GID_TR_KONUT, NUMERIC_COLS_TR, is_il=False)
    df_il = load_sheet_data(GID_IL_SATIS, NUMERIC_COLS_IL, is_il=True)
    df_kfe, kfe_num_cols = load_generic_index_data(GID_KFE)
    df_kira_end, kira_end_cols = load_generic_index_data(GID_KIRA_ENDEKS)
    df_birim_fiyat, birim_fiyat_cols = load_generic_index_data(GID_BIRIM_FIYAT)
    df_birim_kira, birim_kira_cols = load_generic_index_data(GID_BIRIM_KIRA)
    df_ticari_end, ticari_end_cols = load_generic_index_data(GID_TICARI_ENDEKS)
except Exception as e:
    st.error("Google E-Tablo okunamadı. Paylaşım ayarını ve bağlantıyı kontrol edin.")
    st.code(str(e))
    st.stop()

# KFE'den makro sütunları tespit et (diğer endekslerle ortak kullanmak için)
kfe_makro_cols = [
    c for c in kfe_num_cols
    if any(k in c.translate(TR_MAP_REPLACE).lower() for k in ["tufe", "ito", "kktc", "usd", "dolar", "cpi", "altin", "gold"])
]

# --- Sol Menü (Sidebar) ---
with st.sidebar:
    st.title("🏢 Piyasa Analitiği")
    st.caption("Canlı Google E-Tablo • Tüm Modüller")
    if st.button("🔄 Verileri Şimdi Güncelle"):
        st.cache_data.clear()
        st.rerun()
    st.markdown("---")

    rapor_grubu = st.radio(
        "📂 Rapor Grubu",
        [
            "📊 Satış İstatistikleri",
            "📈 Fiyat & Kira Endeksleri",
            "🏢 Birim Fiyat, Kira & Amortisman"
        ],
        index=0
    )
    st.markdown("---")

    gorunum_modu = st.radio(
        "Grafik Görünüm Modu",
        ["Aylık", "Yıllık", "Dönemsel"],
        index=0,
        horizontal=True
    )

    yillar = sorted(df_tr["Yıl"].dropna().unique().tolist(), reverse=True)
    secilen_yil = st.selectbox("Yıl Seçimi (Satışlar)", yillar + ["Tümü"], index=0)

    df_tr_yil = df_tr[df_tr["Yıl"] == secilen_yil] if secilen_yil != "Tümü" else df_tr
    df_il_yil = df_il[df_il["Yıl"] == secilen_yil] if secilen_yil != "Tümü" else df_il

    aylar_mevcut = sorted(
        df_tr_yil["Ay"].dropna().unique().tolist(),
        key=lambda a: AY_SIRA_MAP.get(a.lower(), 99)
    )
    secilen_aylar = st.multiselect(
        "Ay Filtresi (Boş = Tümü)",
        options=aylar_mevcut,
        default=[],
        placeholder="Tüm mevcut aylar"
    )

    st.markdown("---")
    st.subheader("Satış Kırılım Filtreleri")
    ipotek_filtre = st.radio("İpotek Durumu", ["Tümü", "İpotekli", "İpoteksiz"], index=0, horizontal=True)
    el_filtre = st.radio("Satış Türü (El)", ["Tümü", "1. El", "2. El"], index=0, horizontal=True)

# --- Satış Filtrelerini Hazırla ---
df_view = df_tr_yil.copy()
df_il_view = df_il_yil.copy()
if secilen_aylar:
    df_view = df_view[df_view["Ay"].isin(secilen_aylar)]
    df_il_view = df_il_view[df_il_view["Ay"].isin(secilen_aylar)]

aktif_aylar = secilen_aylar if secilen_aylar else sorted(df_view["Ay"].dropna().unique().tolist(), key=lambda a: AY_SIRA_MAP.get(a.lower(), 99))
donem_adi = ay_etiket_olustur(aktif_aylar)
df_prev_tr, prev_yil = get_prev_period_df(df_tr, secilen_yil, aktif_aylar)
df_prev_il, _ = get_prev_period_df(df_il, secilen_yil, aktif_aylar)
kiyas_etiket = f"{prev_yil} {donem_adi}" if prev_yil else ""

kirilim_etiketi = []
if ipotek_filtre != "Tümü":
    kirilim_etiketi.append(ipotek_filtre)
if el_filtre != "Tümü":
    kirilim_etiketi.append(el_filtre)
etiket_metin = " • ".join(kirilim_etiketi) if kirilim_etiketi else "Toplam (Tüm Kırılımlar)"
baslik_ek = f"({secilen_yil} {donem_adi})" if secilen_yil != "Tümü" else "(Tüm Yıllar)"

# ==========================================================
# GRUP 1: SATIŞ İSTATİSTİKLERİ
# ==========================================================
if rapor_grubu == "📊 Satış İstatistikleri":
    st.subheader(f"📊 Gayrimenkul & Tapu İstatistikleri {baslik_ek}")
    if prev_yil:
        st.caption(f"📈 Değişim oranları (oklar), **{prev_yil} yılının aynı dönemi ({donem_adi})** ile karşılaştırılarak hesaplanmıştır.")

    tab_genel, tab_konut, tab_isyeri, tab_il = st.tabs([
        "📑 Genel Tapu & GM",
        "🏠 Konut Satışları",
        "🏪 İşyeri Satışları",
        "🗺️ İl Bazlı Satışlar & Haritalar"
    ])

    with tab_genel:
        toplam_gm = safe_sum(df_view, "GM Satışları")
        toplam_harc = safe_sum(df_view, "Tapu Harcı")
        konut_disi = safe_sum(df_view, "Konut Dışı GM Satışları")
        isyeri_top = safe_sum(df_view, "Toplam İşyeri")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Toplam GM Satışı", fmt(toplam_gm), yoy_delta(toplam_gm, safe_sum(df_prev_tr, "GM Satışları"), kiyas_etiket))
        c2.metric("Toplam Tapu Harcı", f"{fmt(toplam_harc)} ₺", yoy_delta(toplam_harc, safe_sum(df_prev_tr, "Tapu Harcı"), kiyas_etiket))
        c3.metric("Konut Dışı GM Satışı", fmt(konut_disi), yoy_delta(konut_disi, safe_sum(df_prev_tr, "Konut Dışı GM Satışları"), kiyas_etiket))
        c4.metric("Toplam İşyeri Satışı", fmt(isyeri_top), yoy_delta(isyeri_top, safe_sum(df_prev_tr, "Toplam İşyeri"), kiyas_etiket))

        st.markdown("---")
        g1, g2 = st.columns([2, 1])
        with g1:
            st.plotly_chart(plot_time_chart(df_tr, df_view, df_prev_tr, "GM Satışları", gorunum_modu, secilen_yil, prev_yil, aktif_aylar, "Toplam GM Satışları", "İşlem Adedi", "#0284c7", 380), use_container_width=True)
        with g2:
            fig_pie = px.pie(values=[max(toplam_gm - konut_disi, 0), konut_disi], names=["Konut", "Konut Dışı"], hole=0.55, title="Konut / Konut Dışı Dağılımı", color_discrete_sequence=["#1e3a8a", "#93c5fd"])
            fig_pie.update_layout(height=380, margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig_pie, use_container_width=True)

    with tab_konut:
        df_tr_k = df_tr.copy(); df_tr_k["Seçili Satış"] = get_filtered_series_tr(df_tr_k, ipotek_filtre, el_filtre, "")
        df_konut = df_view.copy(); df_konut["Seçili Satış"] = get_filtered_series_tr(df_konut, ipotek_filtre, el_filtre, "")
        df_prev_k = df_prev_tr.copy() if not df_prev_tr.empty else pd.DataFrame()
        if not df_prev_k.empty:
            df_prev_k["Seçili Satış"] = get_filtered_series_tr(df_prev_k, ipotek_filtre, el_filtre, "")

        secili_toplam = safe_sum(df_konut, "Seçili Satış")
        genel_konut_toplam = safe_sum(df_konut, "Toplam Konut Satışı")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Seçili Konut Satışı", fmt(secili_toplam), yoy_delta(secili_toplam, safe_sum(df_prev_k, "Seçili Satış"), kiyas_etiket))
        k2.metric("Toplam Konut İçindeki Payı", f"%{(secili_toplam / genel_konut_toplam * 100):.1f}" if genel_konut_toplam > 0 else "—")
        k3.metric("Genel Toplam Konut Satışı", fmt(genel_konut_toplam), yoy_delta(genel_konut_toplam, safe_sum(df_prev_tr, "Toplam Konut Satışı"), kiyas_etiket))
        k4.metric("Yabancıya Satış", fmt(safe_sum(df_konut, "Yabancıya Satışlar")), yoy_delta(safe_sum(df_konut, "Yabancıya Satışlar"), safe_sum(df_prev_tr, "Yabancıya Satışlar"), kiyas_etiket))
        st.markdown("---")
        st.plotly_chart(plot_time_chart(df_tr_k, df_konut, df_prev_k, "Seçili Satış", gorunum_modu, secilen_yil, prev_yil, aktif_aylar, f"Konut Satışları — {etiket_metin}", "Satış Adedi", "#1e3a8a", 380), use_container_width=True)

    with tab_isyeri:
        df_tr_is = df_tr.copy(); df_tr_is["Seçili İşyeri"] = get_filtered_series_tr(df_tr_is, ipotek_filtre, el_filtre, "İşyeri ")
        df_isyeri = df_view.copy(); df_isyeri["Seçili İşyeri"] = get_filtered_series_tr(df_isyeri, ipotek_filtre, el_filtre, "İşyeri ")
        df_prev_is = df_prev_tr.copy() if not df_prev_tr.empty else pd.DataFrame()
        if not df_prev_is.empty:
            df_prev_is["Seçili İşyeri"] = get_filtered_series_tr(df_prev_is, ipotek_filtre, el_filtre, "İşyeri ")

        secili_is = safe_sum(df_isyeri, "Seçili İşyeri")
        genel_is = safe_sum(df_isyeri, "Toplam İşyeri")
        i1, i2, i3 = st.columns(3)
        i1.metric("Seçili İşyeri Satışı", fmt(secili_is), yoy_delta(secili_is, safe_sum(df_prev_is, "Seçili İşyeri"), kiyas_etiket))
        i2.metric("Toplam İşyeri İçindeki Payı", f"%{(secili_is / genel_is * 100):.1f}" if genel_is > 0 else "—")
        i3.metric("Genel Toplam İşyeri Satışı", fmt(genel_is), yoy_delta(genel_is, safe_sum(df_prev_tr, "Toplam İşyeri"), kiyas_etiket))
        st.markdown("---")
        st.plotly_chart(plot_time_chart(df_tr_is, df_isyeri, df_prev_is, "Seçili İşyeri", gorunum_modu, secilen_yil, prev_yil, aktif_aylar, f"İşyeri Satışları — {etiket_metin}", "Satış Adedi", "#ea580c", 380), use_container_width=True)

    with tab_il:
        df_il_all = df_il_view.copy()
        for c in ["GM Satışı", "Konut Satışı", "Toplam İşyeri", "İpotekli", "1.El"]:
            if c not in df_il_all.columns:
                df_il_all[c] = np.nan
        il_map_df = df_il_all.groupby("İl", as_index=False).agg({"GM Satışı": "sum", "Konut Satışı": "sum", "Toplam İşyeri": "sum", "İpotekli": "sum", "1.El": "sum"})
        il_map_df["Arsa-Arazi / Konut Dışı"] = (il_map_df["GM Satışı"] - il_map_df["Konut Satışı"] - il_map_df["Toplam İşyeri"]).clip(lower=0)
        il_map_df["Konut Payı (%)"] = (il_map_df["Konut Satışı"] / il_map_df["GM Satışı"] * 100).where(il_map_df["GM Satışı"] > 0, np.nan).round(1)
        il_map_df["İşyeri Payı (%)"] = (il_map_df["Toplam İşyeri"] / il_map_df["GM Satışı"] * 100).where(il_map_df["GM Satışı"] > 0, np.nan).round(1)
        il_map_df["Arsa-Arazi Payı (%)"] = (il_map_df["Arsa-Arazi / Konut Dışı"] / il_map_df["GM Satışı"] * 100).where(il_map_df["GM Satışı"] > 0, np.nan).round(1)
        il_map_df["İpotekli Konut Payı (%)"] = (il_map_df["İpotekli"] / il_map_df["Konut Satışı"] * 100).where(il_map_df["Konut Satışı"] > 0, np.nan).round(1)
        il_map_df["1. El Konut Payı (%)"] = (il_map_df["1.El"] / il_map_df["Konut Satışı"] * 100).where(il_map_df["Konut Satışı"] > 0, np.nan).round(1)
        il_map_df["norm_name"] = il_map_df["İl"].apply(norm_il)

        harita_secenekleri = {
            "Konut Satışının Payı (%)": ("Konut Payı (%)", "Blues"),
            "İşyeri Payı (%)": ("İşyeri Payı (%)", "Oranges"),
            "Arsa-Arazi (Konut+İşyeri Dışı) Payı (%)": ("Arsa-Arazi Payı (%)", "Greens"),
            "İpotekli Konut Satışı Payı (%)": ("İpotekli Konut Payı (%)", "Purples"),
            "1. El Konut Satışı Payı (%)": ("1. El Konut Payı (%)", "Teal"),
        }
        secilen_harita = st.selectbox("Haritada Gösterilecek Oran", list(harita_secenekleri.keys()), index=0)
        map_col, map_color = harita_secenekleri[secilen_harita]
        try:
            tr_geo = load_turkey_geojson()
            fig_map = px.choropleth(il_map_df, geojson=tr_geo, locations="norm_name", featureidkey="properties.norm_name", color=map_col, hover_name="İl", color_continuous_scale=map_color, title=f"İl Bazında {secilen_harita} {baslik_ek}")
            fig_map.update_geos(fitbounds="locations", visible=False)
            fig_map.update_layout(margin=dict(l=0, r=0, t=40, b=0), height=460, coloraxis_colorbar_title="%")
            st.plotly_chart(fig_map, use_container_width=True)
        except Exception as e:
            st.warning(f"Harita yüklenemedi: {e}")

# ==========================================================
# GRUP 2: FİYAT & KİRA ENDEKSLERİ
# ==========================================================
elif rapor_grubu == "📈 Fiyat & Kira Endeksleri":
    st.subheader("📈 Fiyat & Kira Endeksleri (Nominal • Reel • USD • Altın)")
    t_kfe, t_kira, t_ticari = st.tabs([
        "🏠 Konut Fiyat Endeksi (KFE)",
        "🔑 Konut Kira Endeksi",
        "🏪 Ticari Fiyat Endeksi"
    ])
    with t_kfe:
        render_index_module(df_kfe, kfe_num_cols, df_kfe, kfe_makro_cols, "Konut Fiyat Endeksi (KFE)", "kfe", "Nominal Endeks", is_quarterly=False, is_unit_price=False)
    with t_kira:
        render_index_module(df_kira_end, kira_end_cols, df_kfe, kfe_makro_cols, "Konut Kira Endeksi", "kira_end", "Kira Endeksi", is_quarterly=False, is_unit_price=False)
    with t_ticari:
        render_index_module(df_ticari_end, ticari_end_cols, df_kfe, kfe_makro_cols, "Ticari Gayrimenkul Fiyat Endeksi", "ticari_end", "Ticari Endeks", is_quarterly=True, is_unit_price=False)

# ==========================================================
# GRUP 3: BİRİM FİYAT, KİRA & AMORTİSMAN
# ==========================================================
else:
    st.subheader("🏢 Birim Fiyat (TL/m²), Birim Kira & Amortisman Analizi")
    t_bf, t_bk, t_amort = st.tabs([
        "💵 Birim Fiyat (m²)",
        "🏠 Birim Kira (m²)",
        "⏳ Kira Çarpanı & Amortisman (Yıl)"
    ])
    with t_bf:
        render_index_module(df_birim_fiyat, birim_fiyat_cols, df_kfe, kfe_makro_cols, "Birim Fiyat (m²)", "bf", "TL / m²", is_quarterly=True, is_unit_price=True)
    with t_bk:
        render_index_module(df_birim_kira, birim_kira_cols, df_kfe, kfe_makro_cols, "Birim Kira (m²)", "bk", "TL / m²", is_quarterly=True, is_unit_price=True)
    with t_amort:
        st.markdown("#### ⏳ Amortisman Süresi (Yıl) = Birim Fiyat ÷ (Birim Kira × 12)")
        makro_anahtarlar = ["usd", "dolar", "altin", "gold", "gr/tl", "tufe", "ito", "kktc", "cpi", "euro", "eur", "kur"]
        ortak_iller = [
            c for c in birim_fiyat_cols
            if c in birim_kira_cols
            and c not in kfe_makro_cols
            and not any(k in c.translate(TR_MAP_REPLACE).lower() for k in makro_anahtarlar)
        ]
        if df_birim_fiyat.empty or df_birim_kira.empty or not ortak_iller:
            st.info("Birim Fiyat ve Birim Kira tablolarında ortak dönem/il sütunu bulunduğunda amortisman hesaplanır.")
        else:
            bf_son = df_birim_fiyat[ortak_iller].apply(lambda s: s.dropna().iloc[-1] if s.notna().any() else np.nan)
            bk_son = df_birim_kira[ortak_iller].apply(lambda s: s.dropna().iloc[-1] if s.notna().any() else np.nan)
            amort_df = pd.DataFrame({
                "İl/Bölge": ortak_iller,
                "Birim Fiyat (TL/m²)": bf_son.values,
                "Birim Kira (TL/m²)": bk_son.values,
            })
            amort_df["Amortisman (Yıl)"] = (amort_df["Birim Fiyat (TL/m²)"] / (amort_df["Birim Kira (TL/m²)"] * 12)).replace([np.inf, -np.inf], np.nan).round(1)
            amort_df["Yıllık Brüt Getiri (%)"] = ((amort_df["Birim Kira (TL/m²)"] * 12) / amort_df["Birim Fiyat (TL/m²)"] * 100).replace([np.inf, -np.inf], np.nan).round(2)
            amort_df = amort_df.dropna(subset=["Amortisman (Yıl)"]).sort_values("Amortisman (Yıl)", ascending=True)

            st.dataframe(amort_df, use_container_width=True)
            if not amort_df.empty:
                fig_am = px.bar(
                    amort_df.head(20),
                    x="Amortisman (Yıl)",
                    y="İl/Bölge",
                    orientation="h",
                    title="En Kısa Amortisman Süresine Sahip İlk 20 İl/Bölge (Yıl)",
                    color="Amortisman (Yıl)",
                    color_continuous_scale="Blues"
                )
                fig_am.update_layout(template="plotly_white", height=460, margin=dict(l=20, r=20, t=40, b=20))
                st.plotly_chart(fig_am, use_container_width=True)
