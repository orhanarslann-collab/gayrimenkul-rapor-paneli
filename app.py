import streamlit as st
import pandas as pd
import plotly.express as px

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

def clean_number(series):
    def convert(val):
        if pd.isna(val):
            return 0.0
        s = str(val).strip().replace(" ", "").replace("\xa0", "")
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
def load_sheet_data(gid, numeric_cols):
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={gid}"
    df = pd.read_csv(url, dtype=str)
    if "Yıl" in df.columns:
        df["Yıl"] = pd.to_numeric(df["Yıl"], errors="coerce")
        df = df.dropna(subset=["Yıl"])
        df["Yıl"] = df["Yıl"].astype(int)
    if "Ay" in df.columns:
        df["Ay"] = df["Ay"].astype(str).str.strip()
    for col in numeric_cols:
        if col in df.columns:
            df[col] = clean_number(df[col])
    return df

def fmt(val):
    return f"{val:,.0f}".replace(",", ".")

def safe_sum(df, col):
    return float(df[col].sum()) if col in df.columns else 0.0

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

# --- Verileri Çek ---
try:
    df_tr = load_sheet_data(GID_TR_KONUT, NUMERIC_COLS_TR)
    df_il = load_sheet_data(GID_IL_SATIS, NUMERIC_COLS_IL)
except Exception as e:
    st.error("Google E-Tablo okunamadı. Paylaşım ayarını ve bağlantıyı kontrol edin.")
    st.code(str(e))
    st.stop()

# --- Sol Menü (Sidebar) ---
with st.sidebar:
    st.title("🏢 Piyasa Analitiği")
    st.caption("Canlı Google E-Tablo • TR & İl Bazlı")
    if st.button("🔄 Verileri Şimdi Güncelle"):
        st.cache_data.clear()
        st.rerun()
    st.markdown("---")

    # Yıl Filtresi
    yillar = sorted(df_tr["Yıl"].dropna().unique().tolist(), reverse=True)
    secilen_yil = st.selectbox("Yıl Seçimi", ["Tümü"] + yillar, index=0)

    # Ay Filtresi
    df_tr_yil = df_tr[df_tr["Yıl"] == secilen_yil] if secilen_yil != "Tümü" else df_tr
    df_il_yil = df_il[df_il["Yıl"] == secilen_yil] if secilen_yil != "Tümü" else df_il

    aylar = df_tr_yil["Ay"].dropna().unique().tolist()
    secilen_aylar = st.multiselect(
        "Ay Filtresi (Boş = Tümü)",
        options=aylar,
        default=[],
        placeholder="Tüm aylar seçili"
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

kirilim_etiketi = []
if ipotek_filtre != "Tümü":
    kirilim_etiketi.append(ipotek_filtre)
if el_filtre != "Tümü":
    kirilim_etiketi.append(el_filtre)
etiket_metin = " • ".join(kirilim_etiketi) if kirilim_etiketi else "Toplam (Tüm Kırılımlar)"

baslik_ek = (
    f"({secilen_yil}" + (f" • {len(secilen_aylar)} Ay)" if secilen_aylar else ")")
    if secilen_yil != "Tümü"
    else "(Tüm Yıllar)"
)

# --- Ana Başlık & Sekmeler ---
st.subheader(f"📊 Gayrimenkul & Tapu İstatistikleri {baslik_ek}")

tab_genel, tab_konut, tab_isyeri, tab_il = st.tabs([
    "📑 Genel Tapu & GM",
    "🏠 Konut Satışları",
    "🏪 İşyeri Satışları",
    "🗺️ İl Bazlı Satışlar"
])

# ==========================================================
# SEKME 1: GENEL TAPU & GM
# ==========================================================
with tab_genel:
    toplam_gm = safe_sum(df_view, "GM Satışları")
    toplam_harc = safe_sum(df_view, "Tapu Harcı")
    konut_disi = safe_sum(df_view, "Konut Dışı GM Satışları")
    isyeri_top = safe_sum(df_view, "Toplam İşyeri")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Toplam GM Satışı", fmt(toplam_gm))
    c2.metric("Toplam Tapu Harcı", f"{fmt(toplam_harc)} ₺")
    c3.metric(
        "Konut Dışı GM Satışı",
        fmt(konut_disi),
        f"%{(konut_disi / toplam_gm * 100):.1f} Pay" if toplam_gm > 0 else None
    )
    c4.metric("Toplam İşyeri Satışı", fmt(isyeri_top))

    st.markdown("---")
    if "Dönem" in df_view.columns and "GM Satışları" in df_view.columns:
        g1, g2 = st.columns([2, 1])
        with g1:
            fig_line = px.line(
                df_view[df_view["GM Satışları"] > 0],
                x="Dönem",
                y="GM Satışları",
                title="Dönemsel Toplam GM Satış Trendi",
                labels={"GM Satışları": "İşlem Adedi", "Dönem": "Dönem"},
                line_shape="spline",
                markers=True
            )
            fig_line.update_traces(line_color="#0284c7")
            fig_line.update_layout(template="plotly_white", height=380, margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig_line, use_container_width=True)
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
    df_konut = df_view.copy()
    df_konut["Seçili Satış"] = get_filtered_series_tr(df_konut, ipotek_filtre, el_filtre, prefix="")

    secili_toplam = df_konut["Seçili Satış"].sum()
    genel_konut_toplam = safe_sum(df_konut, "Toplam Konut Satışı")
    pay_oran = (secili_toplam / genel_konut_toplam * 100) if genel_konut_toplam > 0 else 0
    yabanci = safe_sum(df_konut, "Yabancıya Satışlar")

    ipotekli = safe_sum(df_konut, "İpotekli Konut Satışı")
    ipoteksiz = safe_sum(df_konut, "İpoteksiz Konut Satışı")
    el_1 = safe_sum(df_konut, "1.El Satışlar")
    el_2 = safe_sum(df_konut, "2.El Satışlar")

    st.caption(f"Aktif Filtre: **{etiket_metin}**")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Seçili Konut Satışı", fmt(secili_toplam))
    k2.metric("Toplam Konut İçindeki Payı", f"%{pay_oran:.1f}")
    k3.metric("Genel Toplam Konut Satışı", fmt(genel_konut_toplam))
    k4.metric("Yabancıya Satış (Genel)", fmt(yabanci))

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

    if "Dönem" in df_konut.columns:
        fig_k_bar = px.bar(
            df_konut[df_konut["Seçili Satış"] > 0],
            x="Dönem",
            y="Seçili Satış",
            title=f"Dönemsel Konut Satışları — {etiket_metin}",
            labels={"Seçili Satış": "Satış Adedi", "Dönem": "Dönem"},
            color_discrete_sequence=["#1e3a8a"]
        )
        fig_k_bar.update_layout(template="plotly_white", height=380, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_k_bar, use_container_width=True)

# ==========================================================
# SEKME 3: İŞYERİ SATIŞLARI
# ==========================================================
with tab_isyeri:
    df_isyeri = df_view.copy()
    df_isyeri["Seçili İşyeri"] = get_filtered_series_tr(df_isyeri, ipotek_filtre, el_filtre, prefix="İşyeri ")

    secili_isyeri_top = df_isyeri["Seçili İşyeri"].sum()
    genel_isyeri_top = safe_sum(df_isyeri, "Toplam İşyeri")
    is_pay_oran = (secili_isyeri_top / genel_isyeri_top * 100) if genel_isyeri_top > 0 else 0

    is_ipo_1 = safe_sum(df_isyeri, "İşyeri İpotekli İlk Satış")
    is_ipo_2 = safe_sum(df_isyeri, "İşyeri İpotekli 2.El Satış")
    is_ips_1 = safe_sum(df_isyeri, "İşyeri İpoteksiz İlk Satış")
    is_ips_2 = safe_sum(df_isyeri, "İşyeri İpoteksiz 2.El Satış")

    st.caption(f"Aktif Filtre: **{etiket_metin}**")
    i1, i2, i3 = st.columns(3)
    i1.metric("Seçili İşyeri Satışı", fmt(secili_isyeri_top))
    i2.metric("Toplam İşyeri İçindeki Payı", f"%{is_pay_oran:.1f}")
    i3.metric("Genel Toplam İşyeri Satışı", fmt(genel_isyeri_top))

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

    if "Dönem" in df_isyeri.columns:
        fig_is_bar = px.bar(
            df_isyeri[df_isyeri["Seçili İşyeri"] > 0],
            x="Dönem",
            y="Seçili İşyeri",
            title=f"Dönemsel İşyeri Satışları — {etiket_metin}",
            labels={"Seçili İşyeri": "Satış Adedi", "Dönem": "Dönem"},
            color_discrete_sequence=["#0284c7"]
        )
        fig_is_bar.update_layout(template="plotly_white", height=380, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_is_bar, use_container_width=True)

# ==========================================================
# SEKME 4: İL BAZLI SATIŞLAR
# ==========================================================
with tab_il:
    if "İl" in df_il_view.columns:
        tum_iller = sorted(df_il_view["İl"].dropna().unique().tolist())
        secilen_iller = st.multiselect(
            "İl Seçimi (Boş = Tüm İller)",
            options=tum_iller,
            default=[],
            placeholder="Karşılaştırmak istediğiniz illeri seçin (ör. İstanbul, Ankara, İzmir)"
        )
    else:
        secilen_iller = []

    df_il_f = df_il_view.copy()
    df_il_f["Seçili Satış"] = get_filtered_series_il(df_il_f, ipotek_filtre, el_filtre)
    if secilen_iller:
        df_il_f = df_il_f[df_il_f["İl"].isin(secilen_iller)]

    il_secili_konut = df_il_f["Seçili Satış"].sum()
    il_genel_konut = safe_sum(df_il_f, "Konut Satışı")
    il_isyeri = safe_sum(df_il_f, "Toplam İşyeri")
    il_ruhsat = safe_sum(df_il_f, "Ruhsat")
    il_iskan = safe_sum(df_il_f, "İskân")

    st.caption(f"Aktif Kırılım: **{etiket_metin}**" + (f" • Seçili İl: {', '.join(secilen_iller)}" if secilen_iller else " • Tüm Türkiye"))
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Seçili Konut Satışı", fmt(il_secili_konut), f"%{(il_secili_konut / il_genel_konut * 100):.1f} Pay" if il_genel_konut > 0 else None)
    m2.metric("Toplam İşyeri Satışı", fmt(il_isyeri))
    m3.metric("Yapı Ruhsatı (Daire)", fmt(il_ruhsat))
    m4.metric("Yapı Kullanım / İskân", fmt(il_iskan))

    st.markdown("---")

    # En Çok Satış Yapılan İlk 15 İl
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

    # Dağılım Grafikleri (Seçili İl / İller)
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

    # Dönemsel İl Trendi
    if "Dönem" in df_il_f.columns:
        il_trend = df_il_f.groupby("Dönem", as_index=False)["Seçili Satış"].sum()
        fig_il_trend = px.bar(
            il_trend[il_trend["Seçili Satış"] > 0],
            x="Dönem",
            y="Seçili Satış",
            title=f"Dönemsel Konut Satış Trendi — {etiket_metin}",
            labels={"Seçili Satış": "Satış Adedi", "Dönem": "Dönem"},
            color_discrete_sequence=["#0284c7"]
        )
        fig_il_trend.update_layout(template="plotly_white", height=360, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_il_trend, use_container_width=True)

    with st.expander("📋 Filtrelenmiş İl Bazlı Veri Tablosunu Görüntüle", expanded=False):
        st.dataframe(df_il_f, use_container_width=True)

# --- TR Ham Veri Önizleme Tablosu ---
with st.expander("📋 Filtrelenmiş Türkiye Geneli (TR_Konut) Tablosunu Görüntüle", expanded=False):
    st.dataframe(df_view, use_container_width=True)
