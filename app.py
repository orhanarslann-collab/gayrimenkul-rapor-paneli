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

# --- 81 İl -> KFE Bölge Kodu Eşleşmesi ---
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
def load_kfe_data():
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={GID_KFE}"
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
    kfe_num_cols = []
    for col in df.columns:
        if col not in meta_cols and not col.startswith("Unnamed"):
            converted = clean_number(df[col], zero_as_nan=True)
            if converted.notna().any():
                df[col] = converted
                kfe_num_cols.append(col)

    sort_cols = [c for c in ["Yıl", "AyNo"] if c in df.columns]
    if sort_cols:
        df = df.sort_values(sort_cols).reset_index(drop=True)
    return df, kfe_num_cols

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
            x="Yıl",
            y=value_col,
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
            x="Yıl",
            y=value_col,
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
                m_df,
                x="Ay",
                y=value_col,
                color="Yıl",
                barmode="group",
                category_orders={"Ay": AY_SIRASI},
                title=f"{baslik} (Aylık: {prev_yil} vs {secilen_yil})",
                labels={value_col: y_label, "Ay": "Ay"},
                color_discrete_sequence=["#94a3b8", color_main]
            )
        else:
            m_df = df_curr.sort_values(["Yıl", "AyNo"])
            x_col = "Dönem" if (secilen_yil == "Tümü" and "Dönem" in m_df.columns) else "Ay"
            fig = px.bar(
                m_df.dropna(subset=[value_col]),
                x=x_col,
                y=value_col,
                category_orders={"Ay": AY_SIRASI} if x_col == "Ay" else None,
                title=f"{baslik} (Aylık)",
                labels={value_col: y_label, x_col: x_col},
                color_discrete_sequence=[color_main]
            )
    fig.update_layout(template="plotly_white", height=height, margin=dict(l=20, r=20, t=40, b=20))
    return fig

# --- Verileri Çek ---
try:
    df_tr = load_sheet_data(GID_TR_KONUT, NUMERIC_COLS_TR, is_il=False)
    df_il = load_sheet_data(GID_IL_SATIS, NUMERIC_COLS_IL, is_il=True)
    df_kfe, kfe_num_cols = load_kfe_data()
except Exception as e:
    st.error("Google E-Tablo okunamadı. Paylaşım ayarını ve bağlantıyı kontrol edin.")
    st.code(str(e))
    st.stop()

# --- Sol Menü (Sidebar) ---
with st.sidebar:
    st.title("🏢 Piyasa Analitiği")
    st.caption("Canlı Google E-Tablo • TR, İl & KFE")
    if st.button("🔄 Verileri Şimdi Güncelle"):
        st.cache_data.clear()
        st.rerun()
    st.markdown("---")

    gorunum_modu = st.radio(
        "📊 Grafik Görünüm Modu",
        ["Aylık", "Yıllık", "Dönemsel"],
        index=0,
        horizontal=True
    )

    yillar = sorted(df_tr["Yıl"].dropna().unique().tolist(), reverse=True)
    secilen_yil = st.selectbox("Yıl Seçimi", yillar + ["Tümü"], index=0)

    df_tr_yil = df_tr[df_tr["Yıl"] == secilen_yil] if secilen_yil != "Tümü" else df_tr
    df_il_yil = df_il[df_il["Yıl"] == secilen_yil] if secilen_yil != "Tümü" else df_il

    aylar_mevcut = sorted(
        df_tr_yil["Ay"].dropna().unique().tolist(),
        key=lambda a: AY_SIRA_MAP.get(a.lower(), 99)
    )
    secilen_aylar = st.multiselect(
        "Ay Filtresi (Boş = Mevcut Tüm Aylar)",
        options=aylar_mevcut,
        default=[],
        placeholder="Tüm mevcut aylar (ör. Ocak–Kasım)"
    )

    st.markdown("---")
    st.subheader("Satış Kırılım Filtreleri")
    ipotek_filtre = st.radio(
        "İpotek Durumu",
        ["Tümü", "İpotekli", "İpoteksiz"],
        index=0,
        horizontal=True
    )
    el_filtre = st.radio(
        "Satış Türü (El)",
        ["Tümü", "1. El", "2. El"],
        index=0,
        horizontal=True
    )

# --- Ortak Filtreleri Uygula ---
df_view = df_tr_yil.copy()
df_il_view = df_il_yil.copy()
if secilen_aylar:
    df_view = df_view[df_view["Ay"].isin(secilen_aylar)]
    df_il_view = df_il_view[df_il_view["Ay"].isin(secilen_aylar)]

aktif_aylar = secilen_aylar if secilen_aylar else sorted(
    df_view["Ay"].dropna().unique().tolist(),
    key=lambda a: AY_SIRA_MAP.get(a.lower(), 99)
)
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

# --- Ana Başlık & Sekmeler ---
st.subheader(f"📊 Gayrimenkul & Tapu İstatistikleri {baslik_ek}")
if prev_yil:
    st.caption(f"📈 Değişim oranları (oklar), **{prev_yil} yılının aynı dönemi ({donem_adi})** ile karşılaştırılarak hesaplanmıştır. • Görünüm: **{gorunum_modu}**")
else:
    st.caption(f"📈 Grafik Görünüm Modu: **{gorunum_modu}**")

tab_genel, tab_konut, tab_isyeri, tab_il, tab_kfe = st.tabs([
    "📑 Genel Tapu & GM",
    "🏠 Konut Satışları",
    "🏪 İşyeri Satışları",
    "🗺️ İl Bazlı Satışlar & Haritalar",
    "📈 Konut Fiyat Endeksi (KFE)"
])

# ==========================================================
# SEKME 1: GENEL TAPU & GM
# ==========================================================
with tab_genel:
    toplam_gm = safe_sum(df_view, "GM Satışları")
    toplam_harc = safe_sum(df_view, "Tapu Harcı")
    konut_disi = safe_sum(df_view, "Konut Dışı GM Satışları")
    isyeri_top = safe_sum(df_view, "Toplam İşyeri")

    prev_gm = safe_sum(df_prev_tr, "GM Satışları")
    prev_harc = safe_sum(df_prev_tr, "Tapu Harcı")
    prev_konut_disi = safe_sum(df_prev_tr, "Konut Dışı GM Satışları")
    prev_isyeri_top = safe_sum(df_prev_tr, "Toplam İşyeri")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Toplam GM Satışı", fmt(toplam_gm), yoy_delta(toplam_gm, prev_gm, kiyas_etiket))
    c2.metric("Toplam Tapu Harcı", f"{fmt(toplam_harc)} ₺", yoy_delta(toplam_harc, prev_harc, kiyas_etiket))
    c3.metric("Konut Dışı GM Satışı", fmt(konut_disi), yoy_delta(konut_disi, prev_konut_disi, kiyas_etiket))
    c4.metric("Toplam İşyeri Satışı", fmt(isyeri_top), yoy_delta(isyeri_top, prev_isyeri_top, kiyas_etiket))

    st.markdown("---")
    g1, g2 = st.columns([2, 1])
    with g1:
        fig_gm = plot_time_chart(
            df_tr, df_view, df_prev_tr,
            value_col="GM Satışları",
            gorunum_modu=gorunum_modu,
            secilen_yil=secilen_yil,
            prev_yil=prev_yil,
            aktif_aylar=aktif_aylar,
            baslik="Toplam GM Satışları",
            y_label="İşlem Adedi",
            color_main="#0284c7",
            height=380
        )
        st.plotly_chart(fig_gm, use_container_width=True)
    with g2:
        konut_ici = max(toplam_gm - konut_disi, 0)
        fig_pie = px.pie(
            values=[konut_ici, konut_disi],
            names=["Konut", "Konut Dışı"],
            hole=0.55,
            title="Konut / Konut Dışı Dağılımı",
            color_discrete_sequence=["#1e3a8a", "#93c5fd"]
        )
        fig_pie.update_layout(height=380, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_pie, use_container_width=True)

# ==========================================================
# SEKME 2: KONUT SATIŞLARI
# ==========================================================
with tab_konut:
    df_tr_k = df_tr.copy()
    df_tr_k["Seçili Satış"] = get_filtered_series_tr(df_tr_k, ipotek_filtre, el_filtre, prefix="")

    df_konut = df_view.copy()
    df_konut["Seçili Satış"] = get_filtered_series_tr(df_konut, ipotek_filtre, el_filtre, prefix="")

    df_prev_k = df_prev_tr.copy() if not df_prev_tr.empty else pd.DataFrame()
    if not df_prev_k.empty:
        df_prev_k["Seçili Satış"] = get_filtered_series_tr(df_prev_k, ipotek_filtre, el_filtre, prefix="")

    secili_toplam = safe_sum(df_konut, "Seçili Satış")
    genel_konut_toplam = safe_sum(df_konut, "Toplam Konut Satışı")
    pay_oran = (secili_toplam / genel_konut_toplam * 100) if genel_konut_toplam > 0 else 0
    yabanci = safe_sum(df_konut, "Yabancıya Satışlar")

    prev_secili_toplam = safe_sum(df_prev_k, "Seçili Satış")
    prev_genel_konut = safe_sum(df_prev_tr, "Toplam Konut Satışı")
    prev_yabanci = safe_sum(df_prev_tr, "Yabancıya Satışlar")

    ipotekli = safe_sum(df_konut, "İpotekli Konut Satışı")
    ipoteksiz = safe_sum(df_konut, "İpoteksiz Konut Satışı")
    el_1 = safe_sum(df_konut, "1.El Satışlar")
    el_2 = safe_sum(df_konut, "2.El Satışlar")

    st.caption(f"Aktif Filtre: **{etiket_metin}**")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Seçili Konut Satışı", fmt(secili_toplam), yoy_delta(secili_toplam, prev_secili_toplam, kiyas_etiket))
    k2.metric("Toplam Konut İçindeki Payı", f"%{pay_oran:.1f}")
    k3.metric("Genel Toplam Konut Satışı", fmt(genel_konut_toplam), yoy_delta(genel_konut_toplam, prev_genel_konut, kiyas_etiket))
    k4.metric("Yabancıya Satış (Genel)", fmt(yabanci), yoy_delta(yabanci, prev_yabanci, kiyas_etiket))

    st.markdown("---")
    p1, p2 = st.columns(2)
    with p1:
        fig_ipo = px.pie(
            values=[ipotekli, ipoteksiz],
            names=["İpotekli", "İpoteksiz (Diğer)"],
            hole=0.55,
            title="İpotekli / İpoteksiz Dağılımı",
            color_discrete_sequence=["#2563eb", "#cbd5e1"]
        )
        fig_ipo.update_layout(height=320, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_ipo, use_container_width=True)
    with p2:
        fig_el = px.pie(
            values=[el_1, el_2],
            names=["1. El (İlk Satış)", "2. El"],
            hole=0.55,
            title="1. El / 2. El Dağılımı",
            color_discrete_sequence=["#0d9488", "#99f6e4"]
        )
        fig_el.update_layout(height=320, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_el, use_container_width=True)

    fig_k_bar = plot_time_chart(
        df_tr_k, df_konut, df_prev_k,
        value_col="Seçili Satış",
        gorunum_modu=gorunum_modu,
        secilen_yil=secilen_yil,
        prev_yil=prev_yil,
        aktif_aylar=aktif_aylar,
        baslik=f"Konut Satışları — {etiket_metin}",
        y_label="Satış Adedi",
        color_main="#1e3a8a",
        height=380
    )
    st.plotly_chart(fig_k_bar, use_container_width=True)

# ==========================================================
# SEKME 3: İŞYERİ SATIŞLARI
# ==========================================================
with tab_isyeri:
    df_tr_is = df_tr.copy()
    df_tr_is["Seçili İşyeri"] = get_filtered_series_tr(df_tr_is, ipotek_filtre, el_filtre, prefix="İşyeri ")

    df_isyeri = df_view.copy()
    df_isyeri["Seçili İşyeri"] = get_filtered_series_tr(df_isyeri, ipotek_filtre, el_filtre, prefix="İşyeri ")

    df_prev_is = df_prev_tr.copy() if not df_prev_tr.empty else pd.DataFrame()
    if not df_prev_is.empty:
        df_prev_is["Seçili İşyeri"] = get_filtered_series_tr(df_prev_is, ipotek_filtre, el_filtre, prefix="İşyeri ")

    secili_isyeri_top = safe_sum(df_isyeri, "Seçili İşyeri")
    genel_isyeri_top = safe_sum(df_isyeri, "Toplam İşyeri")
    is_pay_oran = (secili_isyeri_top / genel_isyeri_top * 100) if genel_isyeri_top > 0 else 0

    prev_secili_isyeri = safe_sum(df_prev_is, "Seçili İşyeri")
    prev_genel_isyeri = safe_sum(df_prev_tr, "Toplam İşyeri")

    is_ipo_1 = safe_sum(df_isyeri, "İşyeri İpotekli İlk Satış")
    is_ipo_2 = safe_sum(df_isyeri, "İşyeri İpotekli 2.El Satış")
    is_ips_1 = safe_sum(df_isyeri, "İşyeri İpoteksiz İlk Satış")
    is_ips_2 = safe_sum(df_isyeri, "İşyeri İpoteksiz 2.El Satış")

    st.caption(f"Aktif Filtre: **{etiket_metin}**")
    i1, i2, i3 = st.columns(3)
    i1.metric("Seçili İşyeri Satışı", fmt(secili_isyeri_top), yoy_delta(secili_isyeri_top, prev_secili_isyeri, kiyas_etiket))
    i2.metric("Toplam İşyeri İçindeki Payı", f"%{is_pay_oran:.1f}")
    i3.metric("Genel Toplam İşyeri Satışı", fmt(genel_isyeri_top), yoy_delta(genel_isyeri_top, prev_genel_isyeri, kiyas_etiket))

    st.markdown("---")
    ip1, ip2 = st.columns(2)
    with ip1:
        fig_is_ipo = px.pie(
            values=[is_ipo_1 + is_ipo_2, is_ips_1 + is_ips_2],
            names=["İpotekli", "İpoteksiz"],
            hole=0.55,
            title="İşyeri: İpotekli / İpoteksiz Dağılımı",
            color_discrete_sequence=["#ea580c", "#fed7aa"]
        )
        fig_is_ipo.update_layout(height=320, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_is_ipo, use_container_width=True)
    with ip2:
        fig_is_el = px.pie(
            values=[is_ipo_1 + is_ips_1, is_ipo_2 + is_ips_2],
            names=["1. El (İlk Satış)", "2. El"],
            hole=0.55,
            title="İşyeri: 1. El / 2. El Dağılımı",
            color_discrete_sequence=["#0284c7", "#bae6fd"]
        )
        fig_is_el.update_layout(height=320, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_is_el, use_container_width=True)

    fig_is_bar = plot_time_chart(
        df_tr_is, df_isyeri, df_prev_is,
        value_col="Seçili İşyeri",
        gorunum_modu=gorunum_modu,
        secilen_yil=secilen_yil,
        prev_yil=prev_yil,
        aktif_aylar=aktif_aylar,
        baslik=f"İşyeri Satışları — {etiket_metin}",
        y_label="Satış Adedi",
        color_main="#ea580c",
        height=380
    )
    st.plotly_chart(fig_is_bar, use_container_width=True)

# ==========================================================
# SEKME 4: İL BAZLI SATIŞLAR, HARİTALAR & ARSA-ARAZİ
# ==========================================================
with tab_il:
    df_il_all = df_il_view.copy()
    for c in ["GM Satışı", "Konut Satışı", "Toplam İşyeri", "İpotekli", "1.El", "İpoteksiz", "2.El"]:
        if c not in df_il_all.columns:
            df_il_all[c] = np.nan

    il_map_df = df_il_all.groupby("İl", as_index=False).agg({
        "GM Satışı": "sum",
        "Konut Satışı": "sum",
        "Toplam İşyeri": "sum",
        "İpotekli": "sum",
        "1.El": "sum",
    })
    il_map_df["Arsa-Arazi / Konut Dışı"] = (
        il_map_df["GM Satışı"] - il_map_df["Konut Satışı"] - il_map_df["Toplam İşyeri"]
    ).clip(lower=0)
    il_map_df["Konut Payı (%)"] = (
        il_map_df["Konut Satışı"] / il_map_df["GM Satışı"] * 100
    ).where(il_map_df["GM Satışı"] > 0, np.nan).round(1)
    il_map_df["İşyeri Payı (%)"] = (
        il_map_df["Toplam İşyeri"] / il_map_df["GM Satışı"] * 100
    ).where(il_map_df["GM Satışı"] > 0, np.nan).round(1)
    il_map_df["Arsa-Arazi Payı (%)"] = (
        il_map_df["Arsa-Arazi / Konut Dışı"] / il_map_df["GM Satışı"] * 100
    ).where(il_map_df["GM Satışı"] > 0, np.nan).round(1)
    il_map_df["İpotekli Konut Payı (%)"] = (
        il_map_df["İpotekli"] / il_map_df["Konut Satışı"] * 100
    ).where(il_map_df["Konut Satışı"] > 0, np.nan).round(1)
    il_map_df["1. El Konut Payı (%)"] = (
        il_map_df["1.El"] / il_map_df["Konut Satışı"] * 100
    ).where(il_map_df["Konut Satışı"] > 0, np.nan).round(1)
    il_map_df["norm_name"] = il_map_df["İl"].apply(norm_il)

    st.markdown("#### 🗺️ İller Bazında Pay Haritaları")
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
        fig_map = px.choropleth(
            il_map_df,
            geojson=tr_geo,
            locations="norm_name",
            featureidkey="properties.norm_name",
            color=map_col,
            hover_name="İl",
            hover_data={
                "norm_name": False,
                "GM Satışı": ":,.0f",
                "Konut Satışı": ":,.0f",
                "Toplam İşyeri": ":,.0f",
                "Arsa-Arazi / Konut Dışı": ":,.0f",
                map_col: ":.1f"
            },
            color_continuous_scale=map_color,
            title=f"Türkiye İl Bazında {secilen_harita} {baslik_ek}"
        )
        fig_map.update_geos(fitbounds="locations", visible=False)
        fig_map.update_layout(margin=dict(l=0, r=0, t=40, b=0), height=480, coloraxis_colorbar_title="%")
        st.plotly_chart(fig_map, use_container_width=True)
    except Exception as e:
        st.warning(f"Harita sınır dosyası yüklenemedi: {e}")

    st.markdown("---")

    tum_iller = sorted(df_il_view["İl"].dropna().unique().tolist()) if "İl" in df_il_view.columns else []
    secilen_iller = st.multiselect(
        "İl Seçimi (Boş = Tüm İller)",
        options=tum_iller,
        default=[],
        placeholder="Karşılaştırmak istediğiniz illeri seçin (ör. İstanbul, Ankara, İzmir)"
    )

    df_il_f = df_il_all.copy()
    df_il_f["Seçili Satış"] = get_filtered_series_il(df_il_f, ipotek_filtre, el_filtre)
    df_il_f["Arsa-Arazi / Diğer"] = (
        df_il_f["GM Satışı"] - df_il_f["Konut Satışı"] - df_il_f["Toplam İşyeri"]
    ).clip(lower=0)

    df_il_prev_f = df_prev_il.copy() if not df_prev_il.empty else pd.DataFrame()
    if not df_il_prev_f.empty:
        for c in ["GM Satışı", "Konut Satışı", "Toplam İşyeri", "Ruhsat", "İskân"]:
            if c not in df_il_prev_f.columns:
                df_il_prev_f[c] = np.nan
        df_il_prev_f["Seçili Satış"] = get_filtered_series_il(df_il_prev_f, ipotek_filtre, el_filtre)
        df_il_prev_f["Arsa-Arazi / Diğer"] = (
            df_il_prev_f["GM Satışı"] - df_il_prev_f["Konut Satışı"] - df_il_prev_f["Toplam İşyeri"]
        ).clip(lower=0)

    if secilen_iller:
        df_il_f = df_il_f[df_il_f["İl"].isin(secilen_iller)]
        if not df_il_prev_f.empty:
            df_il_prev_f = df_il_prev_f[df_il_prev_f["İl"].isin(secilen_iller)]

    il_secili_konut = safe_sum(df_il_f, "Seçili Satış")
    il_genel_konut = safe_sum(df_il_f, "Konut Satışı")
    il_isyeri = safe_sum(df_il_f, "Toplam İşyeri")
    il_arsa = safe_sum(df_il_f, "Arsa-Arazi / Diğer")
    il_ruhsat = safe_sum(df_il_f, "Ruhsat")
    il_iskan = safe_sum(df_il_f, "İskân")

    st.caption(f"Aktif Kırılım: **{etiket_metin}**" + (f" • Seçili İl: {', '.join(secilen_iller)}" if secilen_iller else " • Tüm İller"))
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Seçili Konut Satışı", fmt(il_secili_konut), yoy_delta(il_secili_konut, safe_sum(df_il_prev_f, "Seçili Satış"), kiyas_etiket))
    m2.metric("Toplam İşyeri Satışı", fmt(il_isyeri), yoy_delta(il_isyeri, safe_sum(df_il_prev_f, "Toplam İşyeri"), kiyas_etiket))
    m3.metric("Arsa-Arazi / Diğer GM", fmt(il_arsa), yoy_delta(il_arsa, safe_sum(df_il_prev_f, "Arsa-Arazi / Diğer"), kiyas_etiket))
    m4.metric("Yapı Ruhsatı", fmt(il_ruhsat), yoy_delta(il_ruhsat, safe_sum(df_il_prev_f, "Ruhsat"), kiyas_etiket))
    m5.metric("İskân", fmt(il_iskan), yoy_delta(il_iskan, safe_sum(df_il_prev_f, "İskân"), kiyas_etiket))

    st.markdown("---")
    il_ozet = (
        df_il_f.groupby("İl", as_index=False)["Seçili Satış"]
        .sum(min_count=1)
        .dropna(subset=["Seçili Satış"])
        .sort_values("Seçili Satış", ascending=False)
        .head(15)
    )
    if not il_ozet.empty:
        fig_top_il = px.bar(
            il_ozet.sort_values("Seçili Satış", ascending=True),
            x="Seçili Satış",
            y="İl",
            orientation="h",
            title=f"En Çok Konut Satılan İlk {len(il_ozet)} İl — {etiket_metin}",
            labels={"Seçili Satış": "Satış Adedi", "İl": "İl"},
            color_discrete_sequence=["#1e3a8a"]
        )
        fig_top_il.update_layout(template="plotly_white", height=420, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_top_il, use_container_width=True)

    st.markdown("#### 🏭 İşyeri, Arsa-Arazi ve Konut Dışı GM Analizi")
    gm1, gm2 = st.columns([1, 2])
    with gm1:
        fig_gm_pie = px.pie(
            values=[il_genel_konut, il_isyeri, il_arsa],
            names=["Konut", "İşyeri", "Arsa-Arazi / Diğer"],
            hole=0.55,
            title="GM Satış Dağılımı (Seçili İl/İller)",
            color_discrete_sequence=["#1e3a8a", "#ea580c", "#16a34a"]
        )
        fig_gm_pie.update_layout(height=350, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_gm_pie, use_container_width=True)
    with gm2:
        if "Ay" in df_il_f.columns:
            gm_trend = df_il_f.groupby(["AyNo", "Ay"], as_index=False)[
                ["Toplam İşyeri", "Arsa-Arazi / Diğer"]
            ].sum(min_count=1).sort_values("AyNo")
            fig_gm_trend = px.bar(
                gm_trend,
                x="Ay",
                y=["Toplam İşyeri", "Arsa-Arazi / Diğer"],
                category_orders={"Ay": AY_SIRASI},
                title="Aylık İşyeri & Arsa-Arazi (Konut Dışı) Satışları",
                labels={"value": "İşlem Adedi", "Ay": "Ay", "variable": "Kategori"},
                barmode="group",
                color_discrete_sequence=["#ea580c", "#16a34a"]
            )
            fig_gm_trend.update_layout(template="plotly_white", height=350, margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig_gm_trend, use_container_width=True)

# ==========================================================
# SEKME 5: KONUT FİYAT ENDEKSİ (KFE — NOMİNAL, REEL & USD)
# ==========================================================
with tab_kfe:
    st.markdown("#### 📈 Konut Fiyat Endeksi (KFE) — Nominal, Reel & USD Analizi")

    if df_kfe.empty or not kfe_num_cols:
        st.info("Konut Fiyat Endeksi sekmesinde gösterilecek sayısal veri bulunamadı.")
    else:
        def_tufe = find_col_by_keywords(kfe_num_cols, ["tufe"], ["ito", "kktc", "us", "abd"])
        def_ito = find_col_by_keywords(kfe_num_cols, ["ito"])
        def_kktc = (
            find_col_by_keywords(kfe_num_cols, ["kktc", "tufe", "2010"])
            or find_col_by_keywords(kfe_num_cols, ["kktc", "2010"])
            or find_col_by_keywords(kfe_num_cols, ["kktc"])
        )
        def_usd = find_col_by_keywords(kfe_num_cols, ["usd"]) or find_col_by_keywords(kfe_num_cols, ["dolar"])
        def_us_cpi = find_col_by_keywords(kfe_num_cols, ["cpi"]) or find_col_by_keywords(kfe_num_cols, ["us", "tufe"])

        secenekler_yok = ["Yok"] + kfe_num_cols
        def idx_of(name):
            return secenekler_yok.index(name) if (name in secenekler_yok) else 0

        with st.expander("⚙️ Enflasyon & Kur Sütun Ayarları (Otomatik Algılandı)", expanded=False):
            sc1, sc2, sc3, sc4, sc5 = st.columns(5)
            col_tufe = sc1.selectbox("TÜFE Sütunu", secenekler_yok, index=idx_of(def_tufe))
            col_ito = sc2.selectbox("İTO TÜFE Sütunu", secenekler_yok, index=idx_of(def_ito))
            col_kktc = sc3.selectbox("KKTC TÜFE Sütunu", secenekler_yok, index=idx_of(def_kktc))
            col_usd = sc4.selectbox("USD Kuru Sütunu", secenekler_yok, index=idx_of(def_usd))
            col_us_cpi = sc5.selectbox("US CPI Sütunu", secenekler_yok, index=idx_of(def_us_cpi))

        makro_set = {c for c in [col_tufe, col_ito, col_kktc, col_usd, col_us_cpi] if c != "Yok"}
        kfe_seri_adaylari = [c for c in kfe_num_cols if c not in makro_set] or kfe_num_cols

        kfe_mod = st.radio(
            "Endeks Hesaplama Bazı",
            [
                "Nominal (TL)",
                "Reel (TÜFE)",
                "Reel (İTO TÜFE)",
                "Reel (KKTC TÜFE 2010)",
                "Nominal (USD Bazlı)",
                "Reel (USD Bazlı • US CPI)",
            ],
            index=0,
            horizontal=True
        )

        df_calc_full = df_kfe.copy()
        mod_aciklama = kfe_mod
        for s_col in kfe_seri_adaylari:
            raw_s = df_kfe[s_col].replace(0, np.nan)
            if kfe_mod == "Nominal (TL)":
                df_calc_full[s_col] = raw_s
            elif kfe_mod == "Reel (TÜFE)" and col_tufe != "Yok":
                df_calc_full[s_col] = rebase_100(raw_s / df_kfe[col_tufe].replace(0, np.nan))
            elif kfe_mod == "Reel (İTO TÜFE)" and col_ito != "Yok":
                df_calc_full[s_col] = rebase_100(raw_s / df_kfe[col_ito].replace(0, np.nan))
            elif kfe_mod == "Reel (KKTC TÜFE 2010)" and col_kktc != "Yok":
                df_calc_full[s_col] = rebase_100(raw_s / df_kfe[col_kktc].replace(0, np.nan))
            elif kfe_mod == "Nominal (USD Bazlı)" and col_usd != "Yok":
                df_calc_full[s_col] = rebase_100(raw_s / df_kfe[col_usd].replace(0, np.nan))
            elif kfe_mod == "Reel (USD Bazlı • US CPI)" and col_usd != "Yok" and col_us_cpi != "Yok":
                usd_s = raw_s / df_kfe[col_usd].replace(0, np.nan)
                df_calc_full[s_col] = rebase_100(usd_s / df_kfe[col_us_cpi].replace(0, np.nan))
            else:
                df_calc_full[s_col] = np.nan

        if df_calc_full[kfe_seri_adaylari].isna().all().all():
            st.warning(f"**{kfe_mod}** hesabı için gerekli enflasyon/kur sütunu eşleşmedi. Yukarıdaki **⚙️ Enflasyon & Kur Sütun Ayarları** bölümünden ilgili sütunu seçebilirsiniz.")

        # --- Zaman Aralığı Seçici ---
        kfe_x = "Dönem" if "Dönem" in df_calc_full.columns else df_calc_full.columns[0]
        donem_listesi = df_calc_full[kfe_x].dropna().astype(str).tolist()
        # Benzersiz sıralı dönem listesi
        donem_listesi = list(dict.fromkeys(donem_listesi))

        if len(donem_listesi) >= 2:
            secilen_aralik = st.select_slider(
                "⏱️ Zaman Aralığı Seçimi (Başlangıç – Bitiş)",
                options=donem_listesi,
                value=(donem_listesi[0], donem_listesi[-1])
            )
            bas_idx = donem_listesi.index(secilen_aralik[0])
            bit_idx = donem_listesi.index(secilen_aralik[1])
            secili_donemler = donem_listesi[bas_idx:bit_idx + 1]
            df_calc = df_calc_full[df_calc_full[kfe_x].astype(str).isin(secili_donemler)].copy()
        else:
            df_calc = df_calc_full.copy()

        secilen_kfe_seriler = st.multiselect(
            "Karşılaştırılacak Endeks / Bölge / İl Serileri",
            options=kfe_seri_adaylari,
            default=kfe_seri_adaylari[:4],
            placeholder="Seri seçin (ör. Türkiye, TR10, TR51, TR31)"
        )

        if secilen_kfe_seriler:
            ana_seri = secilen_kfe_seriler[0]
            seri_tum = df_calc.dropna(subset=[ana_seri]).copy()

            if not seri_tum.empty:
                son_deger = float(seri_tum[ana_seri].iloc[-1])
                son_donem = seri_tum[kfe_x].iloc[-1]
                onceki_ay_deger = float(seri_tum[ana_seri].iloc[-2]) if len(seri_tum) >= 2 else None
                onceki_yil_deger = float(seri_tum[ana_seri].iloc[-13]) if len(seri_tum) >= 13 else None

                aylik_deg = ((son_deger - onceki_ay_deger) / onceki_ay_deger * 100) if (onceki_ay_deger and onceki_ay_deger > 0) else None
                yillik_deg = ((son_deger - onceki_yil_deger) / onceki_yil_deger * 100) if (onceki_yil_deger and onceki_yil_deger > 0) else None

                kc1, kc2, kc3 = st.columns(3)
                kc1.metric(
                    f"Güncel {ana_seri} — {mod_aciklama} ({son_donem})",
                    f"{son_deger:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                )
                kc2.metric(
                    "Aylık Değişim (Son Ay)",
                    f"%{(aylik_deg or 0):.2f}" if aylik_deg is not None else "—",
                    f"{'+' if (aylik_deg or 0) >= 0 else ''}%{(aylik_deg or 0):.2f}" if aylik_deg is not None else None
                )
                kc3.metric(
                    "Yıllık Değişim (Son 12 Ay)",
                    f"%{(yillik_deg or 0):.2f}" if yillik_deg is not None else "—",
                    f"{'+' if (yillik_deg or 0) >= 0 else ''}%{(yillik_deg or 0):.2f}" if yillik_deg is not None else None
                )

            st.markdown("---")

            fig_kfe_all = px.line(
                df_calc,
                x=kfe_x,
                y=secilen_kfe_seriler,
                title=f"Konut Fiyat Endeksi Seyri — {mod_aciklama} ({df_calc[kfe_x].iloc[0]} – {df_calc[kfe_x].iloc[-1]})",
                labels={"value": "Endeks (Baz = 100)" if kfe_mod != "Nominal (TL)" else "Nominal Endeks", kfe_x: "Dönem", "variable": "Seri"},
                markers=True
            )
            fig_kfe_all.update_traces(connectgaps=False)
            fig_kfe_all.update_layout(template="plotly_white", height=420, margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig_kfe_all, use_container_width=True)

            # Yıllık % Değişim Çubuk Grafiği (Tek Renk: Açıktan Koyuya Blues)
            df_yoy = df_calc_full[[kfe_x, ana_seri]].copy()
            df_yoy["Yıllık Değişim (%)"] = df_yoy[ana_seri].pct_change(periods=12) * 100
            df_yoy = df_yoy[df_yoy[kfe_x].astype(str).isin(df_calc[kfe_x].astype(str).tolist())]
            df_yoy = df_yoy.dropna(subset=["Yıllık Değişim (%)"])
            if not df_yoy.empty:
                fig_kfe_yoy = px.bar(
                    df_yoy,
                    x=kfe_x,
                    y="Yıllık Değişim (%)",
                    title=f"{ana_seri} Yıllık % Değişim — {mod_aciklama}",
                    labels={"Yıllık Değişim (%)": "Yıllık Değişim (%)", kfe_x: "Dönem"},
                    color="Yıllık Değişim (%)",
                    color_continuous_scale="RdYlGn"
                )
                fig_kfe_yoy.update_layout(template="plotly_white", height=350, margin=dict(l=20, r=20, t=40, b=20))
                st.plotly_chart(fig_kfe_yoy, use_container_width=True)

        # --- Bölge Kodu (81 İl) Haritası: Tek Renk Açıktan Koyuya (Blues) ---
        st.markdown("---")
        st.markdown("#### 🗺️ Bölge / İl Bazlı Yıllık Değişim Haritası (81 İl)")
        try:
            tr_geo = load_turkey_geojson()
            bolge_yoy_map = {}
            for b_kodu in set(IL_TO_BOLGE.values()):
                col_match = match_col_for_bolge(b_kodu, kfe_seri_adaylari)
                if col_match is not None:
                    # Seçili bitiş dönemine kadar olan seriden yıllık değişimi hesapla
                    bitis_donem = df_calc[kfe_x].iloc[-1] if not df_calc.empty else None
                    if bitis_donem is not None:
                        bitis_pos = df_calc_full.index[df_calc_full[kfe_x].astype(str) == str(bitis_donem)]
                        if len(bitis_pos) > 0:
                            s_valid = df_calc_full.loc[:bitis_pos[-1], col_match].dropna()
                        else:
                            s_valid = df_calc[col_match].dropna()
                    else:
                        s_valid = df_calc[col_match].dropna()

                    if len(s_valid) >= 13 and s_valid.iloc[-13] > 0:
                        bolge_yoy_map[b_kodu] = round(
                            float((s_valid.iloc[-1] - s_valid.iloc[-13]) / s_valid.iloc[-13] * 100), 1
                        )

            rows_map = []
            for il_ad, b_kodu in IL_TO_BOLGE.items():
                val = bolge_yoy_map.get(b_kodu, np.nan)
                if pd.notna(val):
                    rows_map.append({
                        "İl": il_ad,
                        "Bölge Kodu": b_kodu,
                        "norm_name": norm_il(il_ad),
                        "Yıllık Değişim (%)": val
                    })

            if rows_map:
                df_kfe_map = pd.DataFrame(rows_map)
                harita_donem = df_calc[kfe_x].iloc[-1] if not df_calc.empty else ""
                fig_kfe_map = px.choropleth(
                    df_kfe_map,
                    geojson=tr_geo,
                    locations="norm_name",
                    featureidkey="properties.norm_name",
                    color="Yıllık Değişim (%)",
                    hover_name="İl",
                    hover_data={"norm_name": False, "Bölge Kodu": True, "Yıllık Değişim (%)": ":.1f"},
                    color_continuous_scale="Blues",
                    title=f"81 İl (Bölge Kodu Bazlı) Yıllık % Değişim — {mod_aciklama} ({harita_donem})"
                )
                fig_kfe_map.update_geos(fitbounds="locations", visible=False)
                fig_kfe_map.update_layout(margin=dict(l=0, r=0, t=40, b=0), height=460, coloraxis_colorbar_title="%")
                st.plotly_chart(fig_kfe_map, use_container_width=True)
            else:
                st.info("KFE tablonuzdaki bölge kodu sütunları (TR10, TR21, TR31, TR51, TR62, TR7 vb.) eşleştiğinde 81 ilin yıllık değişim haritası burada otomatik çizilir.")
        except Exception as e:
            st.warning(f"KFE bölge haritası yüklenemedi: {e}")

        with st.expander("📋 Hesaplanmış KFE Veri Tablosunu Görüntüle", expanded=False):
            st.dataframe(df_calc, use_container_width=True)

# --- TR Ham Veri Önizleme Tablosu ---
with st.expander("📋 Filtrelenmiş Türkiye Geneli (TR_Konut) Tablosunu Görüntüle", expanded=False):
    st.dataframe(df_view, use_container_width=True)
