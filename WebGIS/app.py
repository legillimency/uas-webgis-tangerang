import streamlit as st
import folium
from folium import GeoJson, GeoJsonTooltip, GeoJsonPopup, LayerControl
from streamlit_folium import folium_static
import json
import os

st.set_page_config(page_title="Aksesibilitas Taman Bermain & Kerentanan Anak Banten", layout="wide")

# Custom CSS untuk responsive mobile layout
st.markdown("""
<style>
/* Mobile-specific styles */
@media (max-width: 768px) {
    .stRadio > div {
        flex-direction: column !important;
    }
    .stRadio > div > label {
        margin-bottom: 0.5rem !important;
    }
    .stSelectbox > div > div > div {
        min-height: 3rem !important;
    }
    .stMetric {
        padding: 0.5rem !important;
    }
    .stMetric > div > div > div > div {
        font-size: 1.5rem !important;
    }
    .stMetric > div > div > div > div > div {
        font-size: 0.8rem !important;
    }
    /* Fix map width for mobile */
    .element-container {
        max-width: 100% !important;
    }
    iframe {
        width: 100% !important;
        height: 400px !important;
        max-width: 100% !important;
    }
}
</style>
""", unsafe_allow_html=True)

# -----------------------------
# Load semua file GeoJSON
# -----------------------------
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "geojson_export")

def load_geojson(filename):
    with open(f"{DATA_DIR}/{filename}", encoding="utf-8") as f:
        return json.load(f)

taman = load_geojson("taman.geojson")
buffer_ = load_geojson("buffer.geojson")
industri = load_geojson("industri.geojson")
desa = load_geojson("desa.geojson")
kecamatan = load_geojson("kecamatan.geojson")
jalan = load_geojson("jalan.geojson")

def polygon_centroid(geometry):
    """Hitung titik tengah sederhana (rata-rata koordinat ring terluar) untuk penempatan label."""
    if geometry["type"] == "Polygon":
        ring = geometry["coordinates"][0]
    elif geometry["type"] == "MultiPolygon":
        ring = max(geometry["coordinates"], key=lambda poly: len(poly[0]))[0]
    else:
        return None
    lons = [c[0] for c in ring]
    lats = [c[1] for c in ring]
    return sum(lats) / len(lats), sum(lons) / len(lons)

# -----------------------------
# Judul & Ringkasan Eksekutif
# -----------------------------
st.title("Peta Aksesibilitas Taman Bermain & Kerentanan Kesehatan Anak Banten")
st.subheader("Studi Kasus: Kabupaten Tangerang")

st.markdown(
    "Ditemukan **256 dari 274 desa/kelurahan** (sekitar 93%) di "
    "Kabupaten Tangerang merupakan blank spot taman bermain, tanpa akses fasilitas bermain "
    "anak dalam radius 500 meter berjalan kaki. Klasifikasi kerentanan stunting menunjukkan "
    "sebaran balita stunting bervariasi antar kecamatan, dengan beberapa kecamatan mencatat "
    "lebih dari 380 kasus."
)
st.caption(
    "Sumber: analisis spasial QGIS atas data OpenStreetMap (taman bermain, kawasan industri, "
    "jaringan jalan), GADM (batas administrasi), dan data stunting balita per kecamatan "
    "Kabupaten Tangerang tahun 2024."
)

# -----------------------------
# Summary Statistics Cards
# -----------------------------
st.markdown("### Statistik Utama")

# Hitung statistik dari data
jumlah_taman = len(taman["features"])
jumlah_desa = len(desa["features"])
jumlah_blank_spot = sum(1 for f in desa["features"] if f["properties"].get("status") == "Blank Spot")
persentase_blank_spot = round((jumlah_blank_spot / jumlah_desa) * 100, 1)

total_stunting = sum(f["properties"].get("Jumlah Balita Stunting", 0) for f in kecamatan["features"])
kecamatan_tertinggi = max(kecamatan["features"], key=lambda f: f["properties"].get("Jumlah Balita Stunting", 0))
nama_kecamatan_tertinggi = kecamatan_tertinggi["properties"].get("Kecamatan", "-")
kasus_tertinggi = kecamatan_tertinggi["properties"].get("Jumlah Balita Stunting", 0)

# Tampilkan dalam 4 kolom
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        label="🎡 Jumlah Taman Bermain",
        value=f"{jumlah_taman}",
        delta="Fasilitas tersedia"
    )

with col2:
    st.metric(
        label="🔴 Blank Spot Taman",
        value=f"{persentase_blank_spot}%",
        delta=f"{jumlah_blank_spot} dari {jumlah_desa} desa",
        delta_color="inverse"
    )

with col3:
    st.metric(
        label="👶 Total Kasus Stunting",
        value=f"{total_stunting:,}",
        delta="Balita rentan"
    )

with col4:
    st.metric(
        label="⚠️ Kecamatan Tertinggi",
        value=nama_kecamatan_tertinggi,
        delta=f"{kasus_tertinggi} kasus",
        delta_color="inverse"
    )

# -----------------------------
# Pilihan Layer Analisis (di atas peta)
# -----------------------------
st.markdown("### Pilih Layer Analisis")
analisis_choice = st.radio(
    "Pilih satu layer analisis untuk ditampilkan:",
    ["Tidak ada", "Zona Paparan Polusi Industri", "Blank Spot Taman Bermain", "Populasi Anak Rentan (Stunting)"],
    index=0,
    horizontal=True,
)

# -----------------------------
# Search Lokasi/Desa
# -----------------------------
st.markdown("### Cari Lokasi")

# Buat list desa untuk search
list_desa = [f["properties"].get("NAME_4", "") for f in desa["features"]]
list_desa.sort()

# Buat list kecamatan untuk search
list_kecamatan = [f["properties"].get("Kecamatan", "") for f in kecamatan["features"]]
list_kecamatan = sorted(list(set(list_kecamatan)))  # Remove duplicates

# Initialize session state for search mode
if "search_mode" not in st.session_state:
    st.session_state.search_mode = "none"

# Pilih mode pencarian
search_mode = st.radio(
    "Mode Pencarian:",
    ["Cari Desa/Kelurahan", "Cari Kecamatan"],
    index=0,
    horizontal=True
)

# Update session state
st.session_state.search_mode = search_mode

# Tampilkan dropdown berdasarkan mode
search_desa = "-- Semua Desa --"
search_kecamatan = "-- Semua Kecamatan --"

if search_mode == "Cari Desa/Kelurahan":
    search_desa = st.selectbox(
        "Pilih Desa/Kelurahan:",
        ["-- Semua Desa --"] + list_desa,
        index=0,
        key="search_desa_select"
    )
elif search_mode == "Cari Kecamatan":
    search_kecamatan = st.selectbox(
        "Pilih Kecamatan:",
        ["-- Semua Kecamatan --"] + list_kecamatan,
        index=0,
        key="search_kecamatan_select"
    )

# -----------------------------
# Bangun Peta Folium
# -----------------------------
# Tentukan center map berdasarkan search
map_center = [-6.15, 106.45]
map_zoom = 11

# Cari koordinat desa jika dipilih (prioritas tertinggi)
if search_desa != "-- Semua Desa --":
    for feature in desa["features"]:
        if feature["properties"].get("NAME_4") == search_desa:
            centroid = polygon_centroid(feature["geometry"])
            if centroid:
                map_center = [centroid[0], centroid[1]]
                map_zoom = 14
                break

# Cari koordinat kecamatan jika dipilih (hanya jika desa tidak dipilih)
elif search_kecamatan != "-- Semua Kecamatan --":
    for feature in kecamatan["features"]:
        if feature["properties"].get("Kecamatan") == search_kecamatan:
            centroid = polygon_centroid(feature["geometry"])
            if centroid:
                map_center = [centroid[0], centroid[1]]
                map_zoom = 12
                break

m = folium.Map(location=map_center, zoom_start=map_zoom, tiles="CartoDB positron")

# Highlight wilayah yang dipilih
if search_desa != "-- Semua Desa --":
    for feature in desa["features"]:
        if feature["properties"].get("NAME_4") == search_desa:
            GeoJson(
                feature,
                style_function=lambda x: {
                    "fillColor": "#FF0000",
                    "color": "#FF0000",
                    "weight": 3,
                    "fillOpacity": 0.3
                },
                tooltip=f"Desa: {search_desa}",
                name="Highlight Wilayah"
            ).add_to(m)
            break

elif search_kecamatan != "-- Semua Kecamatan --":
    for feature in kecamatan["features"]:
        if feature["properties"].get("Kecamatan") == search_kecamatan:
            GeoJson(
                feature,
                style_function=lambda x: {
                    "fillColor": "#0000FF",
                    "color": "#0000FF",
                    "weight": 3,
                    "fillOpacity": 0.2
                },
                tooltip=f"Kecamatan: {search_kecamatan}",
                name="Highlight Wilayah"
            ).add_to(m)
            break

# Zona Paparan Polusi Industri (layer analisis, layer bawah)
def industri_style(feature):
    return {"fillColor": "#FFA500", "color": "#CC8400", "weight": 1, "fillOpacity": 0.4}

# Blank Spot Taman Bermain (layer analisis, layer bawah)
def desa_style(feature):
    status = feature["properties"].get("status", "")
    color = "#E31A1C" if status == "Blank Spot" else "#1A9850"
    return {"fillColor": color, "color": "#444444", "weight": 0.5, "fillOpacity": 0.5}

# Populasi Anak Rentan (Stunting) - digabung dengan label (layer analisis, layer bawah)
def stunting_style(feature):
    val = feature["properties"].get("Jumlah Balita Stunting", 0)
    if val <= 58:
        color = "#FFFFB2"
    elif val <= 156:
        color = "#FECC5C"
    elif val <= 285:
        color = "#FD8D3C"
    elif val <= 387:
        color = "#F03B20"
    else:
        color = "#BD0026"
    return {"fillColor": color, "color": "#555555", "weight": 1, "fillOpacity": 0.7}

# Tambahkan layer analisis yang dipilih (layer bawah - ditambahkan dulu)
if analisis_choice == "Zona Paparan Polusi Industri":
    GeoJson(
        industri,
        name="Zona Paparan Polusi Industri",
        style_function=industri_style,
        tooltip="Zona Kawasan Industri",
    ).add_to(m)
elif analisis_choice == "Blank Spot Taman Bermain":
    GeoJson(
        desa,
        name="Blank Spot Taman Bermain",
        style_function=desa_style,
        tooltip=GeoJsonTooltip(fields=["NAME_4", "status"], aliases=["Desa:", "Status:"]),
        popup=GeoJsonPopup(
            fields=["NAME_4", "NAME_3", "status"],
            aliases=["Nama Desa:", "Kecamatan:", "Status Wilayah:"],
        ),
    ).add_to(m)
elif analisis_choice == "Populasi Anak Rentan (Stunting)":
    stunting_layer = folium.FeatureGroup(name="Populasi Anak Rentan (Stunting)")
    GeoJson(
        kecamatan,
        style_function=stunting_style,
        tooltip=GeoJsonTooltip(fields=["Kecamatan"], aliases=["Kecamatan:"]),
        popup=GeoJsonPopup(
            fields=["Kecamatan", "Jumlah Balita Stunting", "Prevalensi"],
            aliases=["Kecamatan:", "Jumlah Kasus Stunting:", "Prevalensi (%):"],
        ),
    ).add_to(stunting_layer)
    
    # Label permanen (jumlah kasus + persentase) di tengah tiap kecamatan
    for feature in kecamatan["features"]:
        props = feature["properties"]
        centroid = polygon_centroid(feature["geometry"])
        if centroid is None:
            continue
        jumlah = props.get("Jumlah Balita Stunting", "-")
        persen = props.get("Prevalensi", "-")
        label_html = (
            f'<div style="font-size:10px;font-weight:bold;color:#1a1a1a;'
            f'text-shadow:1px 1px 2px white,-1px -1px 2px white;'
            f'white-space:nowrap;text-align:center;">{jumlah} ({persen}%)</div>'
        )
        folium.Marker(
            location=centroid,
            icon=folium.DivIcon(html=label_html),
            pane="markerPane",
        ).add_to(stunting_layer)
    stunting_layer.add_to(m)

# Zona Aman Anak Berjalan Kaki (buffer 500m) (selalu aktif, layer tengah)
GeoJson(
    buffer_,
    name="Zona Aman Anak Berjalan Kaki (500m)",
    style_function=lambda f: {"fillColor": "#90EE90", "color": "#4CAF50", "weight": 1, "fillOpacity": 0.35},
    tooltip="Radius 500m dari taman bermain",
).add_to(m)

# Jalan Utama (selalu aktif, layer tengah)
GeoJson(
    jalan,
    name="Jalan Utama",
    style_function=lambda f: {"color": "#666666", "weight": 1.5},
).add_to(m)

# Taman Bermain Layak Anak (selalu aktif, layer paling atas - ditambahkan terakhir)
taman_layer = folium.FeatureGroup(name="Taman Bermain Layak Anak", show=True)
for feature in taman["features"]:
    props = feature["properties"]
    coords = feature["geometry"]["coordinates"]
    popup_html = (
        f"<b>Nama Taman:</b> {props.get('nama_taman', '-')}<br>"
        f"<b>Ramah Anak:</b> {props.get('ramah_anak', '-')}<br>"
        f"<b>Kapasitas Maksimum:</b> {props.get('kapasitas', '-')} anak"
    )
    # Gunakan custom icon dengan emoji untuk taman bermain
    folium.Marker(
        location=[coords[1], coords[0]],
        icon=folium.Icon(
            icon="child",  
            prefix="fa",
            color="green",
            icon_color="white"
        ),
        popup=folium.Popup(popup_html, max_width=250),
        tooltip=props.get("nama_taman", "Taman Bermain"),
    ).add_to(taman_layer)
taman_layer.add_to(m)

# Layer Control (checkbox show/hide)
LayerControl(collapsed=False).add_to(m)

folium_static(m, width=1300, height=650)

# -----------------------------
# Legenda manual (Folium tidak punya legenda built-in yang rapi)
# -----------------------------
st.markdown("### Legenda")
leg1, leg2, leg3, leg4 = st.columns(4)
with leg1:
    st.markdown("📍 **Taman Bermain** — Aman/Tersedia")
    st.markdown("🟢 **Buffer 500m** — Zona Aman Jalan Kaki")
with leg2:
    st.markdown("🟠 **Zona Industri** — Paparan Polusi")
with leg3:
    st.markdown("🔴 **Blank Spot** — Tanpa Taman Bermain")
    st.markdown("🟩 **Terlayani** — Ada Taman Bermain")
with leg4:
    st.markdown("🟨→🟥 **Gradasi** — Jumlah Balita Stunting (rendah → tinggi)")