import streamlit as st
import pandas as pd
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

def clean_number(series):
    def convert(val):
        if pd.isna(val):
            return 0.0
        s = str(val).strip().replace(" ", "").replace("\xa0", "").replace("%", "")
        if s == "" or s.lower() == "nan" or s == "-":
            return 0.0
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
            return float(s)
        except ValueError:
            return 0.0

    return series.apply(convert)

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
            df[col] = clean_number(df[col])
    sort_cols = [c for c in ["Yıl", "AyNo"] if c in df.columns]
    if sort_cols:
        df = df.sort_values(sort_cols).reset_index(drop=True)
    return df

@st.cache_data(ttl=3600)
def load_kfe_data():
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={GID_KFE}"
    df = pd.read_csv(url, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]

    # Tarih sütunu varsa Yıl / Ay çıkar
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

    # Dönem sütunu yoksa oluştur
    if "Dönem" not in df.columns and "Yıl" in df.columns and "Ay" in df.columns:
        df["Dönem"] = df["Ay"].astype(str).str[:3] + "-" + df["Yıl"].astype(str).str[-2:]

    # Sayısal olabilecek tüm metrik sütunlarını dönüştür
    meta_cols = {"Dönem", "Tarih", "Yıl", "Ay", "AyNo", "Q", "Çeyrek", "İl", "Bölge"}
    kfe_num_cols = []
    for col in df.columns:
        if col not in meta_cols and not col.startswith("Unnamed"):
            converted = clean_number(df[col])
            if converted.abs().sum() > 0:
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
    return f"{val:,.0f}".replace(",", ".")

def safe_sum(df, col):
    return float(df[col].sum()) if (df is not None and not df.empty and col in df.columns) else 0.0

def yoy_delta(curr, prev, label="Geçen Yıla Göre"):
    if prev is None or prev <= 0:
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
        return pd.Series(0.0, index=df.index)
    return df[valid_cols].sum(axis=1)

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
        return pd.Series(0.0, index=df.index)
    return df[valid_cols].sum(axis=1)

def plot_time_chart(df_full, df_curr, df_prev, value_col, gorunum_modu, secilen_yil, prev_yil, aktif_aylar, baslik, y_label, color_main="#0284c7", height=380):
    if gorunum_modu == "Yıllık":
        y_df = df_full.groupby("Yıl", as_index=False)[value_col].sum().sort_values("Yıl")
        y_df["Yıl"] = y_df["Yıl"].astype(str)
        fig = px.bar(
            y_df[y_df[value_col] > 0],
            x="Yıl",
            y=value_col,
            title=f"{baslik} (Yıllık Toplam)",
            labels={value_col: y_label, "Yıl": "Yıl"},
            color_discrete_sequence=[color_main]
        )
    elif gorunum_modu == "Dönemsel":
        donem_ad = ay_etiket_olustur(aktif_aylar)
        d_df = df_full[df_full["Ay"].isin(aktif_aylar)] if aktif_aylar else df_full.copy()
        d_df = d_df.groupby("Yıl", as_index=False)[value_col].sum().sort_values("Yıl")
        d_df["Yıl"] = d_df["Yıl"].astype(str)
        fig = px.bar(
            d_df[d_df[value_col] > 0],
            x="Yıl",
            y=value_col,
            title=f"{baslik} (Dönemsel: {donem_ad})",
            labels={value_col: y_label, "Yıl": f"Yıl ({donem_ad})"},
            color_discrete_sequence=[color_main]
        )
    else:  # Aylık
        if not df_prev.empty and prev_yil is not None:
            c_m = df_curr.groupby(["AyNo", "Ay"], as_index=False)[value_col].sum()
            c_m["Yıl"] = str(secilen_yil)
            p_m = df_prev.groupby(["AyNo", "Ay"], as_index=False)[value_col].sum()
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
                m_df[m_df[value_col] > 0],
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

# --- Ortak Filtreleri ve Önceki Yıl Karşılaştırmasını Uygula ---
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

    secili_toplam = df_konut["Seçili Satış"].sum()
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

    secili_isyeri_top = df_isyeri["Seçili İşyeri"].sum()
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
            df_il_all[c] = 0.0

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
    il_map_df["Konut Dışı GM"] = (il_map_df["GM Satışı"] - il_map_df["Konut Satışı"]).clip(lower=0)

    il_map_df["Konut Payı (%)"] = (
        il_map_df["Konut Satışı"] / il_map_df["GM Satışı"] * 100
    ).where(il_map_df["GM Satışı"] > 0, 0).round(1)
    il_map_df["İşyeri Payı (%)"] = (
        il_map_df["Toplam İşyeri"] / il_map_df["GM Satışı"] * 100
    ).where(il_map_df["GM Satışı"] > 0, 0).round(1)
    il_map_df["Arsa-Arazi Payı (%)"] = (
        il_map_df["Arsa-Arazi / Konut Dışı"] / il_map_df["GM Satışı"] * 100
    ).where(il_map_df["GM Satışı"] > 0, 0).round(1)
    il_map_df["İpotekli Konut Payı (%)"] = (
        il_map_df["İpotekli"] / il_map_df["Konut Satışı"] * 100
    ).where(il_map_df["Konut Satışı"] > 0, 0).round(1)
    il_map_df["1. El Konut Payı (%)"] = (
        il_map_df["1.El"] / il_map_df["Konut Satışı"] * 100
    ).where(il_map_df["Konut Satışı"] > 0, 0).round(1)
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
                df_il_prev_f[c] = 0.0
        df_il_prev_f["Seçili Satış"] = get_filtered_series_il(df_il_prev_f, ipotek_filtre, el_filtre)
        df_il_prev_f["Arsa-Arazi / Diğer"] = (
            df_il_prev_f["GM Satışı"] - df_il_prev_f["Konut Satışı"] - df_il_prev_f["Toplam İşyeri"]
        ).clip(lower=0)

    if secilen_iller:
        df_il_f = df_il_f[df_il_f["İl"].isin(secilen_iller)]
        if not df_il_prev_f.empty:
            df_il_prev_f = df_il_prev_f[df_il_prev_f["İl"].isin(secilen_iller)]

    il_secili_konut = df_il_f["Seçili Satış"].sum()
    il_genel_konut = safe_sum(df_il_f, "Konut Satışı")
    il_isyeri = safe_sum(df_il_f, "Toplam İşyeri")
    il_arsa = df_il_f["Arsa-Arazi / Diğer"].sum()
    il_ruhsat = safe_sum(df_il_f, "Ruhsat")
    il_iskan = safe_sum(df_il_f, "İskân")

    prev_il_secili = safe_sum(df_il_prev_f, "Seçili Satış")
    prev_il_isyeri = safe_sum(df_il_prev_f, "Toplam İşyeri")
    prev_il_arsa = safe_sum(df_il_prev_f, "Arsa-Arazi / Diğer")
    prev_il_ruhsat = safe_sum(df_il_prev_f, "Ruhsat")
    prev_il_iskan = safe_sum(df_il_prev_f, "İskân")

    st.caption(f"Aktif Kırılım: **{etiket_metin}**" + (f" • Seçili İl: {', '.join(secilen_iller)}" if secilen_iller else " • Tüm İller"))
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Seçili Konut Satışı", fmt(il_secili_konut), yoy_delta(il_secili_konut, prev_il_secili, kiyas_etiket))
    m2.metric("Toplam İşyeri Satışı", fmt(il_isyeri), yoy_delta(il_isyeri, prev_il_isyeri, kiyas_etiket))
    m3.metric("Arsa-Arazi / Diğer GM", fmt(il_arsa), yoy_delta(il_arsa, prev_il_arsa, kiyas_etiket))
    m4.metric("Yapı Ruhsatı", fmt(il_ruhsat), yoy_delta(il_ruhsat, prev_il_ruhsat, kiyas_etiket))
    m5.metric("İskân", fmt(il_iskan), yoy_delta(il_iskan, prev_il_iskan, kiyas_etiket))

    st.markdown("---")

    il_ozet = (
        df_il_f.groupby("İl", as_index=False)["Seçili Satış"]
        .sum()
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
            ].sum().sort_values("AyNo")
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

    il_ipo = safe_sum(df_il_f, "İpotekli")
    il_ips = safe_sum(df_il_f, "İpoteksiz")
    il_1el = safe_sum(df_il_f, "1.El")
    il_2el = safe_sum(df_il_f, "2.El")

    dp1, dp2 = st.columns(2)
    with dp1:
        fig_il_ipo = px.pie(
            values=[il_ipo, il_ips],
            names=["İpotekli", "İpoteksiz"],
            hole=0.55,
            title="Seçili İl/İller: İpotekli / İpoteksiz",
            color_discrete_sequence=["#2563eb", "#cbd5e1"]
        )
        fig_il_ipo.update_layout(height=320, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_il_ipo, use_container_width=True)
    with dp2:
        fig_il_el = px.pie(
            values=[il_1el, il_2el],
            names=["1. El", "2. El"],
            hole=0.55,
            title="Seçili İl/İller: 1. El / 2. El",
            color_discrete_sequence=["#0d9488", "#99f6e4"]
        )
        fig_il_el.update_layout(height=320, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_il_el, use_container_width=True)

    with st.expander("📋 Filtrelenmiş İl Bazlı Veri Tablosunu Görüntüle", expanded=False):
        st.dataframe(il_map_df.drop(columns=["norm_name"]), use_container_width=True)

# ==========================================================
# SEKME 5: KONUT FİYAT ENDEKSİ (KFE)
# ==========================================================
with tab_kfe:
    st.markdown("#### 📈 Konut Fiyat Endeksi (KFE) Analizi")
    if df_kfe.empty or not kfe_num_cols:
        st.info("Konut Fiyat Endeksi sekmesinde gösterilecek sayısal veri bulunamadı.")
    else:
        # Karşılaştırılacak endeks / seri seçimi
        varsayilan_seriler = kfe_num_cols[:4]
        secilen_kfe_seriler = st.multiselect(
            "Karşılaştırılacak Endeks / Bölge Serileri",
            options=kfe_num_cols,
            default=varsayilan_seriler,
            placeholder="Seri seçin (ör. Türkiye, İstanbul, Ankara, İzmir)"
        )

        # Yıl / Ay filtresini KFE'ye de uygula
        df_kfe_view = df_kfe.copy()
        if secilen_yil != "Tümü" and "Yıl" in df_kfe_view.columns:
            df_kfe_view = df_kfe_view[df_kfe_view["Yıl"] == secilen_yil]
        if secilen_aylar and "Ay" in df_kfe_view.columns:
            df_kfe_view = df_kfe_view[df_kfe_view["Ay"].isin(secilen_aylar)]

        # KPI Kartları (İlk seçilen seri üzerinden)
        if secilen_kfe_seriler:
            ana_seri = secilen_kfe_seriler[0]
            seri_tum = df_kfe[df_kfe[ana_seri] > 0].copy()

            if not seri_tum.empty:
                son_deger = float(seri_tum[ana_seri].iloc[-1])
                son_donem = seri_tum["Dönem"].iloc[-1] if "Dönem" in seri_tum.columns else ""
                onceki_ay_deger = float(seri_tum[ana_seri].iloc[-2]) if len(seri_tum) >= 2 else None
                onceki_yil_deger = float(seri_tum[ana_seri].iloc[-13]) if len(seri_tum) >= 13 else None

                aylik_deg = ((son_deger - onceki_ay_deger) / onceki_ay_deger * 100) if onceki_ay_deger else None
                yillik_deg = ((son_deger - onceki_yil_deger) / onceki_yil_deger * 100) if onceki_yil_deger else None

                kc1, kc2, kc3 = st.columns(3)
                kc1.metric(
                    f"Güncel {ana_seri} ({son_donem})",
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

            # Çizgi Grafiği (Tüm zamanlar veya seçili dönem)
            kfe_x = "Dönem" if "Dönem" in df_kfe.columns else (df_kfe.columns[0])
            fig_kfe = px.line(
                df_kfe_view if not df_kfe_view.empty else df_kfe,
                x=kfe_x,
                y=secilen_kfe_seriler,
                title=f"Konut Fiyat Endeksi Trendi {baslik_ek}",
                labels={"value": "Endeks / Değer", kfe_x: "Dönem", "variable": "Seri"},
                markers=True
            )
            fig_kfe.update_layout(template="plotly_white", height=420, margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig_kfe, use_container_width=True)

            # Tüm Yıllar Karşılaştırma Grafiği
            fig_kfe_all = px.line(
                df_kfe,
                x=kfe_x,
                y=secilen_kfe_seriler,
                title="Uzun Vadeli Konut Fiyat Endeksi Seyri (Tüm Yıllar)",
                labels={"value": "Endeks / Değer", kfe_x: "Dönem", "variable": "Seri"}
            )
            fig_kfe_all.update_layout(template="plotly_white", height=360, margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig_kfe_all, use_container_width=True)

        with st.expander("📋 Konut Fiyat Endeksi Ham Veri Tablosunu Görüntüle", expanded=False):
            st.dataframe(df_kfe_view if not df_kfe_view.empty else df_kfe, use_container_width=True)

# --- TR Ham Veri Önizleme Tablosu ---
with st.expander("📋 Filtrelenmiş Türkiye Geneli (TR_Konut) Tablosunu Görüntüle", expanded=False):
    st.dataframe(df_view, use_container_width=True)
