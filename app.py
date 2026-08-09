import streamlit as st
import requests
import json
from datetime import datetime
import google.generativeai as genai

st.set_page_config(
    page_title="Ads Intelligence Dashboard",
    page_icon="🎯",
    layout="wide"
)

META_TOKEN = st.secrets["META_ACCESS_TOKEN"]
genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
gemini = genai.GenerativeModel("gemini-1.5-flash")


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
    r = requests.get(url, params=params)
    return r.json()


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
    txt = resp.text.strip()
    start = txt.find("{")
    end = txt.rfind("}") + 1
    try:
        return json.loads(txt[start:end])
    except Exception:
        return {"analise": txt, "nota": 0, "gancho": "N/A", "tom": "N/A", "publico": "N/A", "cta": "N/A"}


def ai_analyze_bulk(ads_list):
    resumos = "\n\n".join(
        f"[{i+1}] {a['page']} ({a['days']} dias): {a['text'][:200]}"
        for i, a in enumerate(ads_list)
    )
    prompt = f"""
Analise este conjunto de anúncios do Meta como especialista em marketing e identifique padrões do mercado.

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
    txt = resp.text.strip()
    start = txt.find("{")
    end = txt.rfind("}") + 1
    try:
        return json.loads(txt[start:end])
    except Exception:
        return {"recomendacao": txt}


# ── UI ──────────────────────────────────────────────────────────────────────

st.title("🎯 Ads Intelligence Dashboard")
st.caption("Inteligência competitiva com IA para Meta Ads")

with st.sidebar:
    st.header("🔍 Busca")
    keyword = st.text_input("Palavra-chave", placeholder="Ex: bolo no pote")
    country = st.selectbox("País", ["BR", "US", "PT", "AR"], index=0)
    limit = st.slider("Nº de anúncios", 10, 50, 25)
    min_days = st.slider("Mínimo de dias rodando", 0, 60, 0)
    search_btn = st.button("Buscar", type="primary", use_container_width=True)
    st.divider()
    st.caption("🏆 Dourado = 30+ dias ativos (provável sucesso)")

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
        days = longevity(
            ad.get("ad_delivery_start_time"),
            ad.get("ad_delivery_stop_time"),
        )
        if days < min_days:
            continue
        text = " ".join(ad.get("ad_creative_bodies") or [])
        titles = " | ".join(ad.get("ad_creative_link_titles") or [])
        processed.append({
            "id": ad.get("id"),
            "page": ad.get("page_name", "—"),
            "text": text,
            "titles": titles,
            "days": days,
            "active": not ad.get("ad_delivery_stop_time"),
            "spend_max": (ad.get("spend") or {}).get("upper_bound", "N/A"),
            "impressions_max": (ad.get("impressions") or {}).get("upper_bound", "N/A"),
        })

    processed.sort(key=lambda x: x["days"], reverse=True)

    col1, col2, col3 = st.columns(3)
    col1.metric("Anúncios encontrados", len(processed))
    col2.metric("Ativos agora", sum(1 for a in processed if a["active"]))
    col3.metric("Com 30+ dias", sum(1 for a in processed if a["days"] >= 30))

    st.divider()

    tab_list, tab_bulk = st.tabs(["📋 Anúncios individuais", "🧠 Análise de mercado (IA)"])

    with tab_list:
        for i, ad in enumerate(processed):
            medal = "🏆" if ad["days"] >= 30 else ("📢" if ad["active"] else "⏸️")
            status = "🟢 Ativo" if ad["active"] else "🔴 Pausado"
            label = f"{medal} **{ad['page']}** — {ad['days']} dias | {status}"

            with st.expander(label):
                c1, c2 = st.columns([3, 1])
                with c1:
                    if ad["titles"]:
                        st.markdown(f"**Título:** {ad['titles']}")
                    st.write(ad["text"] or "*(sem texto disponível)*")
                with c2:
                    st.metric("Dias rodando", ad["days"])
                    if ad["spend_max"] != "N/A":
                        st.metric("Invest. máx.", f"R$ {ad['spend_max']}")
                    if ad["impressions_max"] != "N/A":
                        st.metric("Impressões máx.", f"{ad['impressions_max']}")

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

    with tab_bulk:
        st.subheader("Análise geral do nicho")
        st.caption("A IA lê todos os anúncios encontrados e identifica padrões do mercado.")

        if st.button("🧠 Gerar análise de mercado", type="primary"):
            sample = processed[:15]
            with st.spinner("Analisando padrões do nicho..."):
                bulk = ai_analyze_bulk(sample)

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

            st.subheader("📝 Recomendação para você")
            st.success(bulk.get("recomendacao", ""))
