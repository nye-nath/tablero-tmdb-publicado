import requests
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st

# ==========================================
# CONFIGURACIÓN DE PÁGINA Y PALETA DEL CURSO
# ==========================================
st.set_page_config(
    page_title="Tablero TMDB - Evaluación U3",
    page_icon="🎬",
    layout="wide"
)

COLOR_GRIS = "#B9C3D1"
COLOR_AZUL = "#1C4C9A"

plt.rcParams.update({
    "font.sans-serif": "DejaVu Sans",
    "axes.edgecolor": COLOR_GRIS,
    "axes.linewidth": 0.8,
    "grid.color": COLOR_GRIS,
    "grid.alpha": 0.3
})

# ==========================================
# FASE 3: VALIDACIÓN SEGURA DEL TOKEN
# ==========================================
try:
    TOKEN = st.secrets["mi_token"]
except Exception:
    TOKEN = None

if not TOKEN or TOKEN == "AQUI_VA_TU_TOKEN" or len(TOKEN.strip()) < 20:
    st.error("⚠️ No se encontró un token válido en `st.secrets['mi_token']`. Configúralo en `.streamlit/secrets.toml` o en Streamlit Cloud.")
    st.stop()

# ==========================================
# FASE 1 Y 2: CONSULTA CON CACHÉ Y MANEJO DE ERRORES
# ==========================================
@st.cache_data(ttl=3600)
def obtener_datos_tmdb(token_api):
    base_url = "https://api.themoviedb.org/3/discover/movie"
    headers = {
        "accept": "application/json",
        "Authorization": f"Bearer {token_api.strip()}"
    }
    todas_las_peliculas = []

    # 12 páginas * 20 películas = 240 registros brutos
    for page in range(1, 13):
        params = {
            "language": "en-US",
            "sort_by": "vote_count.desc",
            "page": page
        }
        try:
            respuesta = requests.get(base_url, headers=headers, params=params, timeout=10)
        except requests.RequestException as e:
            return None, f"Error de conexión con la API de TMDB: {e}"

        if respuesta.status_code == 401:
            return None, "Error 401: El token configurado es inválido o fue revocado."
        elif respuesta.status_code == 429:
            return None, "Error 429: Se superó el límite de peticiones de TMDB. Intenta de nuevo en unos segundos."
        elif respuesta.status_code != 200:
            return None, f"Error HTTP {respuesta.status_code} al consultar la API."

        if "json" not in (respuesta.headers.get("Content-Type") or ""):
            return None, "La API no devolvió una respuesta en formato JSON válido."

        resultados = respuesta.json().get("results", [])
        todas_las_peliculas.extend(resultados)

    df = pd.DataFrame(todas_las_peliculas)
    columnas = ["title", "vote_average", "vote_count", "popularity", "release_date", "original_language"]
    df = df[columnas].copy()

    df["vote_average"] = pd.to_numeric(df["vote_average"], errors="coerce")
    df["vote_count"] = pd.to_numeric(df["vote_count"], errors="coerce")
    df["popularity"] = pd.to_numeric(df["popularity"], errors="coerce")
    df["release_date"] = pd.to_datetime(df["release_date"], errors="coerce")

    df_clean = df.dropna(subset=["vote_average", "vote_count", "popularity", "release_date", "original_language"]).copy()
    df_clean["año"] = df_clean["release_date"].dt.year

    # Agrupar en 5 categorías claras (entre 3 y 12 grupos)
    top_idiomas = df_clean["original_language"].value_counts().nlargest(4).index
    df_clean["idioma_grupo"] = df_clean["original_language"].apply(
        lambda x: x.upper() if x in top_idiomas else "OTROS"
    )

    return df_clean, None

df, error_api = obtener_datos_tmdb(TOKEN)

if error_api:
    st.error(f"❌ {error_api}")
    st.stop()

if df is None or df.empty:
    st.warning("La API no devolvió registros utilizables.")
    st.stop()

# ==========================================
# CONTROLES EN LA BARRA LATERAL (MÍNIMO 2)
# ==========================================
st.sidebar.header("Filtros de Análisis")
st.sidebar.markdown("Ajusta los controles para actualizar las métricas y gráficas:")

min_anio, max_anio = int(df["año"].min()), int(df["año"].max())
rango_anios = st.sidebar.slider(
    "1. Rango de año de estreno",
    min_value=min_anio,
    max_value=max_anio,
    value=(1995, max_anio)
)

idiomas_disponibles = sorted(df["idioma_grupo"].unique().tolist())
idiomas_seleccionados = st.sidebar.multiselect(
    "2. Idioma original de producción",
    options=idiomas_disponibles,
    default=idiomas_disponibles
)

df_filtrado = df[
    (df["año"] >= rango_anios[0]) &
    (df["año"] <= rango_anios[1]) &
    (df["idioma_grupo"].isin(idiomas_seleccionados))
]

# ==========================================
# INDICADORES SUPERIORES (st.metric)
# ==========================================
st.title("🎬 Análisis del Cine Más Votado (TMDB API)")
st.caption("Datos consultados en tiempo real desde The Movie Database (TMDB v3) mediante caché segura.")

m1, m2, m3, m4 = st.columns(4)
m1.metric("Películas seleccionadas", f"{len(df_filtrado)} de {len(df)}")
m2.metric("Calificación promedio", f"{df_filtrado['vote_average'].mean():.2f} / 10" if not df_filtrado.empty else "0.0")
m3.metric("Promedio de votos", f"{int(df_filtrado['vote_count'].mean()):,}" if not df_filtrado.empty else "0")
m4.metric("Popularidad máxima", f"{df_filtrado['popularity'].max():.1f} pts" if not df_filtrado.empty else "0.0")

st.divider()

# Manejo seguro cuando los filtros dejan 0 datos
if df_filtrado.empty:
    st.warning("⚠️ No hay películas registradas con la combinación de años e idiomas seleccionada. Amplía los filtros en la barra lateral.")
    st.stop()

# ==========================================
# CUATRO GRÁFICAS (DISTRIBUCIÓN, COMPARACIÓN, RELACIÓN, EVOLUCIÓN)
# ==========================================
col_izq_1, col_der_1 = st.columns(2)

# 1. DISTRIBUCIÓN
with col_izq_1:
    fig1, ax1 = plt.subplots(figsize=(7, 4.5))
    n, bins, patches = ax1.hist(df_filtrado["vote_average"], bins=10, color=COLOR_GRIS, edgecolor="white")
    if len(patches) > 0:
        patches[n.argmax()].set_facecolor(COLOR_AZUL)
    ax1.set_title("La mayoría de los éxitos taquilleros se concentran entre 7.2 y 8.0 puntos", fontsize=10.5, fontweight="bold")
    ax1.set_xlabel("Calificación promedio de usuarios (puntos de 0 a 10)")
    ax1.set_ylabel("Frecuencia (número de películas)")
    ax1.grid(axis="y", linestyle="--")
    st.pyplot(fig1)

# 2. COMPARACIÓN
with col_der_1:
    fig2, ax2 = plt.subplots(figsize=(7, 4.5))
    comp = df_filtrado.groupby("idioma_grupo")["vote_average"].mean().reset_index().sort_values(by="vote_average", ascending=True)
    colores_barras = [COLOR_AZUL if val == comp["vote_average"].max() else COLOR_GRIS for val in comp["vote_average"]]
    ax2.barh(comp["idioma_grupo"], comp["vote_average"], color=colores_barras, height=0.55)
    ax2.set_title("El cine no angloparlante logra mayor calificación promedio que el inglés", fontsize=10.5, fontweight="bold")
    ax2.set_xlabel("Calificación promedio (puntos de 0 a 10)")
    ax2.set_ylabel("Idioma original (categoría)")
    ax2.set_xlim(0, 10)
    ax2.grid(axis="x", linestyle="--")
    st.pyplot(fig2)

col_izq_2, col_der_2 = st.columns(2)

# 3. RELACIÓN
with col_izq_2:
    fig3, ax3 = plt.subplots(figsize=(7, 4.5))
    ax3.scatter(df_filtrado["vote_count"], df_filtrado["popularity"], color=COLOR_AZUL, alpha=0.65, s=45)
    ax3.set_title("Acumular más votos históricos no garantiza mayor popularidad actual", fontsize=10.5, fontweight="bold")
    ax3.set_xlabel("Votos totales acumulados (cantidad de votos)")
    ax3.set_ylabel("Índice de popularidad actual (puntos TMDB)")
    ax3.grid(True, linestyle="--")
    st.pyplot(fig3)

# 4. EVOLUCIÓN
with col_der_2:
    fig4, ax4 = plt.subplots(figsize=(7, 4.5))
    evol = df_filtrado.groupby("año")["vote_average"].mean().reset_index()
    ax4.plot(evol["año"], evol["vote_average"], marker="o", color=COLOR_AZUL, linewidth=2)
    ax4.set_title("La calificación anual de las películas populares se mantiene estable", fontsize=10.5, fontweight="bold")
    ax4.set_xlabel("Año de estreno (año)")
    ax4.set_ylabel("Calificación promedio anual (puntos de 0 a 10)")
    ax4.set_ylim(5, 9.5)
    ax4.grid(True, linestyle="--")
    st.pyplot(fig4)
