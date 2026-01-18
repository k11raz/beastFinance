import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
from sqlalchemy import create_engine, text
import time
import yfinance as yf
import pandas_ta as ta
import google.generativeai as genai
import requests
import plotly.graph_objects as go  # <-- Görselleştirme için yeni kütüphane

# --- AYARLAR & API ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") # <-- .env'den okuyor
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-2.5-flash-lite')

# --- SAYFA AYARLARI ---
st.set_page_config(
    page_title="Beast Finance Terminal",
    layout="wide",
    page_icon="🦁",
    initial_sidebar_state="expanded"
)

# --- STİL (CSS) ---
st.markdown("""
<style>
    .stMetric { background-color: #131722; border: 1px solid #2a2e39; padding: 10px; border-radius: 5px; }
    .gem-card { background-color: #1e1e1e; padding: 15px; border-radius: 10px; border: 1px solid #333; margin-bottom: 10px; }
</style>
""", unsafe_allow_html=True)

# --- VERİTABANI BAĞLANTISI ---
db_user = os.getenv("POSTGRES_USER", "postgres")
db_pass = os.getenv("POSTGRES_PASSWORD")
db_host = os.getenv("POSTGRES_HOST", "db")
db_name = os.getenv("POSTGRES_DB", "borsa_db")
db_port = os.getenv("POSTGRES_PORT", "5432")

DB_URL = f"postgresql+psycopg2://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}"
engine = create_engine(DB_URL)

# --- TARAMA LİSTELERİ ---
BIST_ASSETS = [
    "THYAO.IS", "GARAN.IS", "AKBNK.IS", "ISCTR.IS", "SAHOL.IS", "KCHOL.IS",
    "SISE.IS", "TUPRS.IS", "ASELS.IS", "EREGL.IS", "BIMAS.IS", "FROTO.IS",
    "TOASO.IS", "TCELL.IS", "PETKM.IS", "HEKTS.IS", "SASA.IS", "KOZAL.IS",
    "PGSUS.IS", "ENKAI.IS", "ALARK.IS", "ODAS.IS", "GUBRF.IS", "EKGYO.IS",
    "ASTOR.IS", "REEDR.IS", "MIATK.IS", "KONTR.IS", "GESAN.IS", "EUPWR.IS"
]

CRYPTO_ASSETS = [
    "BTC-USD", "ETH-USD", "BNB-USD", "SOL-USD", "XRP-USD", "ADA-USD",
    "AVAX-USD", "DOGE-USD", "SHIB-USD", "PEPE-USD", "BONK-USD", "FLOKI-USD",
    "WIF-USD", "FET-USD", "RNDR-USD", "NEAR-USD", "ARB-USD", "OP-USD",
    "SUI-USD", "APT-USD", "LINK-USD", "DOT-USD", "MATIC-USD"
]


# --- FONKSİYONLAR ---
def init_db():
    with engine.connect() as conn:
        conn.execute(text("""
                          CREATE TABLE IF NOT EXISTS kullanici_portfoy
                          (
                              symbol
                              VARCHAR
                          (
                              20
                          ) PRIMARY KEY,
                              maliyet FLOAT,
                              adet FLOAT,
                              ekleme_tarihi TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                              );
                          """))
        conn.commit()


init_db()


def portfoy_getir():
    try:
        return pd.read_sql("SELECT * FROM kullanici_portfoy", engine)
    except:
        return pd.DataFrame()


def hisse_ekle(symbol, maliyet, adet):
    symbol = symbol.upper()
    if ".IS" not in symbol and "USD" not in symbol: symbol += ".IS"
    with engine.connect() as conn:
        conn.execute(text("""
                          INSERT INTO kullanici_portfoy (symbol, maliyet, adet)
                          VALUES (:s, :m, :a) ON CONFLICT (symbol) DO
                          UPDATE SET maliyet = :m, adet = :a
                          """), {"s": symbol, "m": maliyet, "a": adet})
        conn.commit()


def hisse_sil(symbol):
    with engine.connect() as conn:
        conn.execute(text("DELETE FROM kullanici_portfoy WHERE symbol = :s"), {"s": symbol})
        conn.commit()


# --- TERMOMETRE FONKSİYONLARI (YENİ) ---
def get_crypto_fng():
    """Alternative.me API'den Kripto Korku Endeksi Çeker"""
    try:
        r = requests.get("https://api.alternative.me/fng/?limit=1")
        data = r.json()['data'][0]
        return int(data['value']), data['value_classification']
    except:
        return 50, "Nötr"


def get_bist_sentiment():
    """BIST 100'ün en büyük 10 hissesinin RSI ortalamasını alır"""
    devler = ["THYAO.IS", "KCHOL.IS", "ISCTR.IS", "AKBNK.IS", "TUPRS.IS", "SISE.IS", "BIMAS.IS", "EREGL.IS", "SAHOL.IS",
              "ASELS.IS"]
    rsi_total = 0
    count = 0
    for sembol in devler:
        try:
            df = yf.Ticker(sembol).history(period="1mo")
            if not df.empty:
                rsi = ta.rsi(df['Close'], length=14).iloc[-1]
                rsi_total += rsi
                count += 1
        except:
            pass

    if count == 0: return 50, "Veri Yok"

    avg_rsi = rsi_total / count
    durum = "Nötr"
    if avg_rsi < 30:
        durum = "Aşırı Korku (AL)"
    elif avg_rsi < 45:
        durum = "Korku"
    elif avg_rsi > 70:
        durum = "Aşırı Açgözlülük (SAT)"
    elif avg_rsi > 55:
        durum = "Açgözlülük"

    return avg_rsi, durum


def create_gauge(value, title):
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=value,
        title={'text': title},
        gauge={
            'axis': {'range': [0, 100]},
            'bar': {'color': "white"},
            'steps': [
                {'range': [0, 25], 'color': "#ff2b2b"},  # Kırmızı (Korku)
                {'range': [25, 45], 'color': "#ff9f1c"},  # Turuncu
                {'range': [45, 55], 'color': "#ffd700"},  # Sarı (Nötr)
                {'range': [55, 75], 'color': "#90be6d"},  # Açık Yeşil
                {'range': [75, 100], 'color': "#00ff00"}],  # Yeşil (Açgözlülük)
            'threshold': {
                'line': {'color': "red", 'width': 4},
                'thickness': 0.75,
                'value': value}
        }
    ))
    fig.update_layout(height=250, margin=dict(l=20, r=20, t=30, b=20), paper_bgcolor="rgba(0,0,0,0)",
                      font={'color': "white"})
    return fig


# --- GEM & AI FONKSİYONLARI ---
def gem_avla():
    queries = ["pump", "solana", "meme"]
    headers = {"User-Agent": "Mozilla/5.0"}
    all_gems = []
    for q in queries:
        try:
            url = f"https://api.dexscreener.com/latest/dex/search?q={q}"
            response = requests.get(url, headers=headers, timeout=5)
            if response.status_code != 200: continue
            pairs = response.json().get('pairs', [])
            for pair in pairs:
                if pair.get('chainId') != 'solana': continue
                quote = pair.get('quoteToken', {}).get('symbol', '')
                if quote not in ['SOL', 'USDC']: continue
                fdv = pair.get('fdv', 0)
                liquidity = pair.get('liquidity', {}).get('usd', 0)
                vol24 = pair.get('volume', {}).get('h24', 0)
                if fdv < 5000 or fdv > 5000000: continue
                if liquidity < 1000: continue
                if vol24 < 5000: continue
                if any(g['Sembol'] == pair['baseToken']['symbol'] for g in all_gems): continue
                all_gems.append({
                    "Ad": pair['baseToken']['name'], "Sembol": pair['baseToken']['symbol'],
                    "Fiyat": f"${float(pair['priceUsd']):.8f}", "MarketCap": fdv,
                    "Likidite": liquidity, "Degisim24s": pair.get('priceChange', {}).get('h24', 0),
                    "Url": pair['url'], "Adres": pair['baseToken']['address']
                })
        except:
            continue
    return sorted(all_gems, key=lambda x: x['MarketCap'])[:30]


def ai_gem_analizi(gem_data):
    prompt = f"Coin: {gem_data['Ad']} ({gem_data['Sembol']}) | FDV: ${gem_data['MarketCap']:,.0f} | Liq: ${gem_data['Likidite']:,.0f}. Bu coine 15$ atılır mı? Risk nedir? Tek cümle."
    try:
        return model.generate_content(prompt).text
    except:
        return "AI Hatası"


def ai_yorum_getir(row_data):
    prompt = f"Varlık: {row_data['Sembol']} | RSI: {row_data['RSI']} | Trend: {row_data['Trend']}. Kısa yatırım tavsiyesi yaz."
    try:
        return model.generate_content(prompt).text
    except:
        return "AI Hatası"


# --- SIDEBAR ---
st.sidebar.title("🦁 Beast Kontrol")
with st.sidebar.form("ekle_form", clear_on_submit=True):
    hisse_kodu = st.text_input("Kod (Örn: THYAO)")
    alis_fiyati = st.number_input("Maliyet", min_value=0.0)
    alis_adeti = st.number_input("Adet", min_value=1)
    if st.form_submit_button("💾 Kaydet"):
        if hisse_kodu:
            hisse_ekle(hisse_kodu, alis_fiyati, alis_adeti)
            st.success("Eklendi!")
            st.rerun()

# --- ÜST PANEL: PİYASA TERMOMETRESİ ---
st.markdown("### 🌡️ PİYASA TERMOMETRESİ (Psikoloji Analizi)")
k1, k2 = st.columns(2)

# Verileri Çek
with st.spinner("Piyasa nabzı ölçülüyor..."):
    # 1. Kripto Fear & Greed
    crypto_val, crypto_text = get_crypto_fng()
    # 2. BIST 30 Ortalama RSI (Custom Index)
    bist_val, bist_text = get_bist_sentiment()

with k1:
    st.plotly_chart(create_gauge(crypto_val, f"Kripto: {crypto_text}"), use_container_width=True)

with k2:
    st.plotly_chart(create_gauge(bist_val, f"BIST Genel: {bist_text}"), use_container_width=True)

st.divider()

# --- ANA SEKMELER ---
tab1, tab2, tab3, tab4 = st.tabs(["🌍 Piyasa", "💼 Portföyüm", "🕵️ BIST/BTC Tarayıcı", "💎 GEM AVCISI"])

# === SEKME 1: PİYASA ===
with tab1:
    col1, col2 = st.columns([3, 1])
    with col1:
        components.html("""
        <div class="tradingview-widget-container">
          <div id="tradingview_chart"></div>
          <script type="text/javascript" src="https://s3.tradingview.com/tv.js"></script>
          <script type="text/javascript">
          new TradingView.widget(
          { "width": "100%", "height": 500, "symbol": "BINANCE:BTCUSDT", "interval": "D", "timezone": "Etc/UTC", "theme": "dark", "style": "1", "locale": "tr", "toolbar_bg": "#f1f3f6", "enable_publishing": false, "allow_symbol_change": true, "container_id": "tradingview_chart" }
          );
          </script>
        </div>
        """, height=510)
    with col2:
        try:
            df_analiz = pd.read_sql("SELECT * FROM analiz_gecmisi ORDER BY tarih DESC LIMIT 5", engine)
            for _, row in df_analiz.iterrows():
                st.markdown(f"**{row['hisse_kodu']}**")
                st.caption(f"{row['oneri']} | {row['fiyat']}")
                st.divider()
        except:
            st.info("Veri yok.")

# === SEKME 2: PORTFÖY ===
with tab2:
    df_portfoy = portfoy_getir()
    if not df_portfoy.empty:
        st.dataframe(df_portfoy, use_container_width=True)
        sil = st.selectbox("Sil:", df_portfoy['symbol'].unique())
        if st.button("🗑️ Sil"):
            hisse_sil(sil)
            st.rerun()
    else:
        st.warning("Portföy boş.")

# === SEKME 3: TARAYICI ===
with tab3:
    st.header("🕵️ Standart Tarayıcı")
    secim = st.radio("Seç:", ["BIST", "CRYPTO"])
    if st.button("🚀 Taramayı Başlat"):
        liste = BIST_ASSETS if secim == "BIST" else CRYPTO_ASSETS
        sonuclar = []
        bar = st.progress(0)
        for i, sym in enumerate(liste):
            try:
                t = yf.Ticker(sym).history(period="3mo")
                if t.empty: continue
                last = t['Close'].iloc[-1]
                rsi = ta.rsi(t['Close'], length=14).iloc[-1]
                adx = ta.adx(t['High'], t['Low'], t['Close'], length=14)["ADX_14"].iloc[-1]
                signal = "NÖTR"
                if rsi < 35:
                    signal = "AL 🟢"
                elif rsi > 70:
                    signal = "SAT 🔴"
                sonuclar.append(
                    {"Sembol": sym, "Fiyat": f"{last:.2f}", "RSI": int(rsi), "Trend (ADX)": int(adx), "Sinyal": signal})
            except:
                pass
            bar.progress((i + 1) / len(liste))
        bar.empty()
        df_res = pd.DataFrame(sonuclar)
        st.dataframe(
            df_res.style.map(lambda x: 'color: green' if 'AL' in str(x) else 'color: red' if 'SAT' in str(x) else '',
                             subset=['Sinyal']), use_container_width=True)

        # AI Analizi Ekle
        if not df_res.empty:
            secilen = st.selectbox("AI Analizi İçin Seç:", df_res['Sembol'].tolist())
            if st.button("🧠 Yorumla"):
                row = df_res[df_res['Sembol'] == secilen].iloc[0]
                st.info(ai_yorum_getir(row))

# === SEKME 4: GEM AVCISI ===
with tab4:
    st.header("💎 GEM AVCISI (Solana)")
    if 'gem_listesi' not in st.session_state: st.session_state['gem_listesi'] = []
    if st.button("🐕 TARA (DexScreener)"):
        with st.spinner("Taranıyor..."):
            bulunanlar = gem_avla()
            st.session_state['gem_listesi'] = bulunanlar
            if not bulunanlar:
                st.error("Bulunamadı.")
            else:
                st.success(f"{len(bulunanlar)} Gem!")

    if st.session_state['gem_listesi']:
        for i, gem in enumerate(st.session_state['gem_listesi']):
            with st.container():
                c1, c2, c3, c4 = st.columns([2, 1, 1, 2])
                c1.markdown(f"### {gem['Ad']}")
                c1.caption(f"{gem['Sembol']} | {gem['Fiyat']}")
                c1.markdown(f"[Link]({gem['Url']})")
                c2.metric("MCap", f"${gem['MarketCap']:,.0f}")
                c3.metric("24h", f"%{gem['Degisim24s']:.1f}",
                          delta_color="normal" if gem['Degisim24s'] > 0 else "inverse")
                if c4.button(f"🤖 Analiz", key=f"btn_{i}"):
                    c4.info(ai_gem_analizi(gem))
                st.divider()