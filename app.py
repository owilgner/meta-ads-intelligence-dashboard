import streamlit as st
import requests
import json
import base64
from datetime import datetime
import google.generativeai as genai

# ── Favicon ──────────────────────────────────────────────────────────────────
try:
    from PIL import Image
    _favicon = Image.open("assets/allon-agency--blue-favicon.webp")
except Exception:
    _favicon = "🎯"

st.set_page_config(
    page_title="Allon · Meta ADS Intelligence",
    page_icon=_favicon,
    layout="wide",
)

# ── Logos (base64 para funcionar no cloud) ───────────────────────────────────
def _b64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()

try:
    _logo_light = _b64("assets/allon-agency-blue-logo.webp")
    _logo_dark  = _b64("assets/allon-agency-white-logo.webp")
    _has_logo   = True
except Exception:
    _has_logo = False

# ── CSS global ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* Logo: alterna entre claro e escuro automaticamente */
.allon-logo-light { display: block !important; }
.allon-logo-dark  { display: none  !important; }
[data-theme="dark"] .allon-logo-light { display: none  !important; }
[data-theme="dark"] .allon-logo-dark  { display: block !important; }
@media (prefers-color-scheme: dark) {
    .allon-logo-light { display: none  !important; }
    .allon-logo-dark  { display: block !important; }
}

/* Barra lateral */
section[data-testid="stSidebar"] > div:first-child {
    border-right: 2px solid #005278;
}

/* Métricas com accent */
[data-testid="stMetric"] {
    border-top: 3px solid #005278;
    border-radius: 8px;
    padding: 10px 14px !important;
}

/* Título principal */
.allon-header {
    border-left: 5px solid #005278;
    padding-left: 14px;
    margin-bottom: 4px;
}
.allon-header h1 {
    margin: 0;
    font-size: 1.8rem;
    font-weight: 700;
    line-height: 1.2;
}
.allon-header p {
    margin: 4px 0 0;
    opacity: 0.6;
    font-size: 0.85rem;
    letter-spacing: 0.04em;
    text-transform: uppercase;
}

/* Rodapé da sidebar */
.allon-sidebar-footer {
    font-size: 0.72rem;
    opacity: 0.45;
    margin-top: 32px;
    text-align: center;
}
</style>
""", unsafe_allow_html=True)

# ── APIs ─────────────────────────────────────────────────────────────────────
META_TOKEN = st.secrets["META_ACCESS_TOKEN"]
genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
gemini = genai.GenerativeModel("gemini-1.5-flash")


# ── Funções principais ────────────────────────────────────────────────────────
def search_ads(keyword, country="BR", limit=20):
    url = "https://graph.facebook.com/v20.0/ads_archive"
    params = {
        "access_token": META_TOKEN,
        "ad_reached_countries": country,
        "search_terms": keyword,
        "ad_type": "ALL",
        "limit": limit,
        "fields": (
            "id,page_name,ad_creative_bodies,ad_creative_link_titles,"
            "ad_delivery_start_time,ad_delivery_stop_time,"
            "impressions,spend"
        ),
    }
    return requests.get(url, params=params).json()


def longevity(start, stop=None):
    if not start:
        return 0
    fmt = "%Y-%m-%dT%H:%M:%S%z"
    s = datetime.strptime(start, fmt)
    e = datetime.strptime(stop, fmt) if stop else datetime.now(s.tzinfo)
    return max(0, (e - s).days)


def ai_analyze(text, page, days):
    prompt = f"""
Analise este anúncio do Meta como especialista em marketing digital.

Empresa: {page}
Texto: {text}
Dias rodando: {days}

Responda APENAS com JSON válido, sem texto extra:
{{
  "gancho": "tipo de gancho (curiosidade/urgência/prova_social/medo/desejo)",
  "tom": "tom do copy (emocional/racional/provocativo/direto)",
  "publico": "B2C ou B2B com breve descrição",
  "cta": "call to action identificado",
  "pontos_fortes": ["ponto1", "ponto2"],
  "nota": 7,
  "analise": "análise em 2-3 frases"
}}
"""
    resp = gemini.generate_content(prompt)
    txt  = resp.text.strip()
    try:
        return json.loads(txt[txt.find("{"):txt.rfind("}")+1])
    except Exception:
        return {"analise": txt, "nota": 0, "gancho": "N/A", "tom": "N/A",
                "publico": "N/A", "cta": "N/A", "pontos_fortes": []}


def ai_analyze_bulk(ads_list):
    resumos = "\n\n".join(
        f"[{i+1}] {a['page']} ({a['days']} dias): {a['text'][:200]}"
        for i, a in enumerate(ads_list)
    )
    prompt = f"""
Analise este conjunto de anúncios do Meta e identifique padrões do mercado.

{resumos}

Responda em JSON válido:
{{
  "padroes_dominantes": ["padrão1", "padrão2", "padrão3"],
  "emocoes_predominantes": ["emoção1", "emoção2"],
  "tipo_publico_majoritario": "B2C ou B2B",
  "oportunidades_nao_exploradas": ["oportunidade1", "oportunidade2"],
  "recomendacao": "recomendação em 3-4 frases para quem quer anunciar neste nicho"
}}
"""
    resp = gemini.generate_content(prompt)
    txt  = resp.text.strip()
    try:
        return json.loads(txt[txt.find("{"):txt.rfind("}")+1])
    except Exception:
        return {"recomendacao": txt}


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    if _has_logo:
        st.markdown(
            f'<img class="allon-logo-light" src="data:image/webp;base64,{_logo_light}" '
            f'width="170" style="margin-bottom:4px">'
            f'<img class="allon-logo-dark" src="data:image/webp;base64,{_logo_dark}" '
            f'width="170" style="margin-bottom:4px">',
            unsafe_allow_html=True,
        )

    st.divider()
    st.markdown("### 🔍 Busca")

    keyword  = st.text_input("Palavra-chave", placeholder="Ex: bolo no pote")
    country  = st.selectbox("País", ["BR", "US", "PT", "AR"], index=0)
    limit    = st.slider("Nº de anúncios", 10, 50, 25)
    min_days = st.slider("Mínimo de dias rodando", 0, 60, 0)
    search_btn = st.button("Buscar", type="primary", use_container_width=True)

    st.divider()
    st.caption("🏆 Dourado = 30+ dias ativos")
    st.markdown(
        '<div class="allon-sidebar-footer">Allon · Meta ADS Intelligence</div>',
        unsafe_allow_html=True,
    )


# ── Header principal ──────────────────────────────────────────────────────────
st.markdown("""
<div class="allon-header">
    <h1>Meta ADS Intelligence</h1>
    <p>Allon · Inteligência competitiva com IA</p>
</div>
""", unsafe_allow_html=True)

st.write("")

# ── Busca e resultados ────────────────────────────────────────────────────────
if search_btn and keyword:
    with st.spinner(f"Buscando '{keyword}'..."):
        raw = search_ads(keyword, country, limit)

    if "error" in raw:
        st.error("Erro na API do Meta. Verifique o token de acesso.")
        st.json(raw["error"])
        st.stop()

    ads = raw.get("data", [])
    if not ads:
        st.warning("Nenhum anúncio encontrado para esta busca.")
        st.stop()

    processed = []
    for ad in ads:
        days = longevity(ad.get("ad_delivery_start_time"), ad.get("ad_delivery_stop_time"))
        if days < min_days:
            continue
        text   = " ".join(ad.get("ad_creative_bodies") or [])
        titles = " | ".join(ad.get("ad_creative_link_titles") or [])
        processed.append({
            "id":              ad.get("id"),
            "page":            ad.get("page_name", "—"),
            "text":            text,
            "titles":          titles,
            "days":            days,
            "active":          not ad.get("ad_delivery_stop_time"),
            "spend_max":       (ad.get("spend") or {}).get("upper_bound", "N/A"),
            "impressions_max": (ad.get("impressions") or {}).get("upper_bound", "N/A"),
        })

    processed.sort(key=lambda x: x["days"], reverse=True)

    # Métricas resumo
    c1, c2, c3 = st.columns(3)
    c1.metric("Anúncios encontrados", len(processed))
    c2.metric("Ativos agora",         sum(1 for a in processed if a["active"]))
    c3.metric("Com 30+ dias",         sum(1 for a in processed if a["days"] >= 30))

    st.divider()

    tab_list, tab_bulk = st.tabs(["📋 Anúncios individuais", "🧠 Análise de mercado (IA)"])

    # ── Aba individual ────────────────────────────────────────────────────────
    with tab_list:
        for i, ad in enumerate(processed):
            medal  = "🏆" if ad["days"] >= 30 else ("📢" if ad["active"] else "⏸️")
            status = "🟢 Ativo" if ad["active"] else "🔴 Pausado"
            label  = f"{medal} **{ad['page']}** — {ad['days']} dias | {status}"

            with st.expander(label):
                col1, col2 = st.columns([3, 1])
                with col1:
                    if ad["titles"]:
                        st.markdown(f"**Título:** {ad['titles']}")
                    st.write(ad["text"] or "*(sem texto disponível)*")
                with col2:
                    st.metric("Dias rodando", ad["days"])
                    if ad["spend_max"] != "N/A":
                        st.metric("Invest. máx.", f"R$ {ad['spend_max']}")
                    if ad["impressions_max"] != "N/A":
                        st.metric("Impressões máx.", ad["impressions_max"])

                if st.button("🤖 Analisar com IA", key=f"btn_{i}"):
                    with st.spinner("Analisando..."):
                        r = ai_analyze(ad["text"], ad["page"], ad["days"])
                    ca, cb = st.columns(2)
                    with ca:
                        st.info(
                            f"**Gancho:** {r.get('gancho','N/A')}  \n"
                            f"**Tom:** {r.get('tom','N/A')}  \n"
                            f"**Público:** {r.get('publico','N/A')}  \n"
                            f"**CTA:** {r.get('cta','N/A')}"
                        )
                        pontos = r.get("pontos_fortes", [])
                        if pontos:
                            st.success("**Pontos fortes:**\n" + "\n".join(f"• {p}" for p in pontos))
                    with cb:
                        st.metric("Nota IA", f"{r.get('nota', 0)}/10")
                        st.write(r.get("analise", ""))

    # ── Aba mercado ───────────────────────────────────────────────────────────
    with tab_bulk:
        st.subheader("Análise geral do nicho")
        st.caption("A IA lê todos os anúncios encontrados e identifica padrões do mercado.")

        if st.button("🧠 Gerar análise de mercado", type="primary"):
            with st.spinner("Analisando padrões do nicho..."):
                bulk = ai_analyze_bulk(processed[:15])

            st.subheader("📊 Padrões dominantes")
            for p in bulk.get("padroes_dominantes", []):
                st.markdown(f"• {p}")

            st.subheader("❤️ Emoções mais usadas")
            for e in bulk.get("emocoes_predominantes", []):
                st.markdown(f"• {e}")

            st.subheader("🎯 Público majoritário")
            st.info(bulk.get("tipo_publico_majoritario", "N/A"))

            st.subheader("💡 Oportunidades não exploradas")
            for o in bulk.get("oportunidades_nao_exploradas", []):
                st.markdown(f"• {o}")

            st.subheader("📝 Recomendação")
            st.success(bulk.get("recomendacao", ""))

elif not keyword and search_btn:
    st.warning("Digite uma palavra-chave para buscar.")
