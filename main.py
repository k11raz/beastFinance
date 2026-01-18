import logging
import time
import asyncio
import re
import os
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler

# --- MODÜLLER ---
from data.db_handler import DatabaseHandler
from data.news_provider import NewsProvider
from core.analyzer import MarketAnalyzer
from core.ai_engine import AIEngine
from core.fundamental import FundamentalAnalyzer
from core.plotter import ChartGenerator
from core.scanner import MarketScanner

# --- AYARLAR ---
TTELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

DB_CONFIG = {
    "host": os.getenv("POSTGRES_HOST", "db"),
    "port": os.getenv("POSTGRES_PORT", "5432"),
    "user": os.getenv("POSTGRES_USER", "postgres"),
    "password": os.getenv("POSTGRES_PASSWORD"),
    "database": os.getenv("POSTGRES_DB", "borsa_db")
}

# --- BAĞIMLILIKLARI BAŞLAT ---
db = DatabaseHandler(DB_CONFIG)
news_service = NewsProvider()
analyzer = MarketAnalyzer()
fundamental = FundamentalAnalyzer()
ai_engine = AIEngine(GEMINI_API_KEY)
plotter = ChartGenerator()
scanner = MarketScanner()

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)


# --- YARDIMCI: SEMBOL DÜZELTİCİ (YENİ EKLENDİ) ---
def sembol_duzelt(ham_sembol):
    """
    Kullanıcı 'btc' yazarsa 'BTC-USD', 'thy' yazarsa 'THYAO.IS' formatına çevirir.
    """
    ham_sembol = ham_sembol.upper().strip()

    # Zaten uzantısı varsa dokunma (Örn: THYAO.IS veya BTC-USD)
    if ".IS" in ham_sembol or "-USD" in ham_sembol or "=" in ham_sembol:
        return ham_sembol

    # Bilinen Kripto Varlıklar Listesi
    kripto_listesi = [
        "BTC", "ETH", "SOL", "AVAX", "XRP", "DOGE", "SHIB", "PEPE",
        "ADA", "BNB", "LINK", "LTC", "MATIC", "BONK", "FLOKI"
    ]

    if ham_sembol in kripto_listesi:
        return f"{ham_sembol}-USD"

    # Kripto değilse varsayılan olarak BIST hissesi kabul et
    return f"{ham_sembol}.IS"


# --- YARDIMCI: MESAJ GÖNDERME ---
async def akilli_mesaj_gonder(update_or_context, chat_id, text):
    max_len = 4000
    if len(text) <= max_len:
        if hasattr(update_or_context, 'message'):
            await update_or_context.message.reply_text(text, parse_mode='Markdown')
        else:
            await update_or_context.bot.send_message(chat_id, text, parse_mode='Markdown')
        return
    parts = [text[i:i + max_len] for i in range(0, len(text), max_len)]
    for part in parts:
        if hasattr(update_or_context, 'message'):
            await update_or_context.message.reply_text(part, parse_mode='Markdown')
        else:
            await update_or_context.bot.send_message(chat_id, part, parse_mode='Markdown')
        await asyncio.sleep(1)


async def grafik_gonder(update_or_context, chat_id, chart_path):
    if chart_path and os.path.exists(chart_path):
        try:
            with open(chart_path, 'rb') as photo_file:
                if hasattr(update_or_context, 'message'):
                    await update_or_context.message.reply_photo(photo=photo_file)
                else:
                    await update_or_context.bot.send_photo(chat_id=chat_id, photo=photo_file)
        except Exception as e:
            print(f"⚠️ Grafik hatası: {e}")
        finally:
            plotter.cleanup(chart_path)


# --- ANALİZ MANTIĞI ---
async def analiz_yap(hisse_kodu):
    # 1. Teknik & Grafik
    teknik_veri = analyzer.analyze_stock(hisse_kodu)
    if not teknik_veri: return False, f"❌ {hisse_kodu} verisi alınamadı.", None
    chart_path = plotter.create_chart(teknik_veri['raw_df'], hisse_kodu)

    # 2. Diğer Veriler
    makro_veri = analyzer.get_macro_data()
    temel_veri = fundamental.get_fundamentals(hisse_kodu)
    # Haber servisine sembolü gönderirken uzantıya dikkat et
    # BTC-USD -> BTC (Haberlerde BTC diye geçer)
    # THYAO.IS -> THYAO (Haberlerde THYAO diye geçer)
    haber_sembol = hisse_kodu.split('.')[0].split('-')[0]
    haberler = news_service.get_news(haber_sembol)

    # 3. AI Yorumu
    try:
        ai_cevabi = ai_engine.yorumla(hisse_kodu, teknik_veri, temel_veri, haberler, makro_veri)
    except Exception as e:
        ai_cevabi = f"AI Hatası: {str(e)}"

    # Puan ve Sinyal
    match = re.search(r"Duygu Puanı:\s*(\d+)", ai_cevabi)
    duygu_puani_str = "Nötr" if not match else f"{match.group(1)}/100"

    sinyal = "BEKLE"
    if "KARAR: AL" in ai_cevabi:
        sinyal = "AL"
    elif "KARAR: SAT" in ai_cevabi:
        sinyal = "SAT"

    # Temizlik
    temiz_yorum = re.sub(r"🧠 Güven Skoru:.*\n", "", ai_cevabi)
    temiz_yorum = re.sub(r"KARAR:.*", "", temiz_yorum).strip()

    # 4. Kayıt
    db.kaydet({
        "hisse": hisse_kodu,
        "fiyat": teknik_veri['fiyat'],
        "rsi": teknik_veri['rsi'],
        "oneri": sinyal,
        "yorum": temiz_yorum,
        "formasyon": teknik_veri['formasyon']
    })

    # 5. Rapor Oluşturma
    pivots = teknik_veri['pivots']
    rapor = (
        f"🦁 *{hisse_kodu} MASTER ANALİZ*\n"
        f"🌍 BIST: {makro_veri.get('bist100')} | USD: {makro_veri.get('dolar')}\n"
        f"🧠 Skor: {duygu_puani_str}\n\n"
        f"💸 *PARA AKIŞI:* {teknik_veri.get('para_durumu', 'Nötr')}\n"
        f"📊 *Teknik Röntgen*\n"
        f"RSI: {teknik_veri['rsi']:.1f} | MFI: {teknik_veri.get('mfi', 0)}\n"
        f"MACD: {teknik_veri.get('macd', '0')} | Trend: {teknik_veri.get('adx', '0')}\n"
        f"Bantlar: {teknik_veri.get('bollinger', 'Normal')}\n\n"
        f"🎯 *Seviyeler*\n"
        f"🛑 R1: {pivots.get('r1', 0):.2f} | R2: {pivots.get('r2', 0):.2f}\n"
        f"⚖️ Pivot: {pivots.get('pivot', 0):.2f}\n"
        f"🤝 S1: {pivots.get('s1', 0):.2f} | S2: {pivots.get('s2', 0):.2f}\n\n"
        f"🤖 *BEAST AI RAPORU:*\n{temiz_yorum}\n"
        f"📢 *Nihai Karar:* {sinyal}"
    )
    return True, rapor, chart_path


# --- KOMUTLAR ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "🦁 **Beast Finance Bot**\n\n"
        "🔍 **Analiz:**\n"
        "`/analiz THYAO` - Hisse Analizi\n"
        "`/analiz BTC` - Kripto Analizi\n"
        "`/kesfet` - Piyasa Fırsat Tarayıcı"
    )
    await update.message.reply_text(help_text, parse_mode='Markdown')


async def analiz_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args: return await update.message.reply_text("⚠️ Örn: `/analiz THYAO` veya `/analiz BTC`")

    ham_girdi = context.args[0]
    # YENİ: Sembolü otomatik düzelt (BTC -> BTC-USD)
    hisse = sembol_duzelt(ham_girdi)

    msg = await update.message.reply_text(f"🕵️‍♂️ {hisse} inceleniyor...")
    basari, rapor, chart_path = await analiz_yap(hisse)

    try:
        await context.bot.delete_message(chat_id=update.effective_chat.id, message_id=msg.message_id)
    except:
        pass

    if basari:
        await grafik_gonder(update, update.effective_chat.id, chart_path)
        await akilli_mesaj_gonder(update, update.effective_chat.id, rapor)
    else:
        await update.message.reply_text(rapor)


async def kesfet_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🕵️‍♂️ **Piyasa Taranıyor...**\n_RSI Dip ve MACD Kesişimleri aranıyor..._",
                                    parse_mode='Markdown')
    firsatlar = scanner.tarama_yap()
    if not firsatlar:
        await update.message.reply_text("🤷‍♂️ Şu an teknik 'AL' sinyali üreten varlık bulunamadı.")
        return

    ozet = "🚀 **RADARA TAKILANLAR:**\n\n"
    for f in firsatlar:
        ozet += f"• **{f['hisse']}**: {f['sebep']} (Fiyat: {f['fiyat']:.2f})\n"
    await update.message.reply_text(ozet, parse_mode='Markdown')

    if firsatlar:
        hisse = firsatlar[0]['hisse']
        await update.message.reply_text(f"🔬 En iyi fırsat: **{hisse}** için detaylı analiz başlatılıyor...",
                                        parse_mode='Markdown')
        basari, rapor, chart_path = await analiz_yap(hisse)
        if basari:
            await grafik_gonder(update, update.effective_chat.id, chart_path)
            await akilli_mesaj_gonder(update, update.effective_chat.id, rapor)


async def otomatik_gorev(context: ContextTypes.DEFAULT_TYPE):
    chat_id = "BURAYA_CHAT_ID_YAZ"
    if chat_id == "BURAYA_CHAT_ID_YAZ": return
    await context.bot.send_message(chat_id, "🔄 Otomatik Tarama Başladı...")
    firsatlar = scanner.tarama_yap()
    if firsatlar:
        for firsat in firsatlar[:3]:
            basari, rapor, chart_path = await analiz_yap(firsat['hisse'])
            if basari:
                await grafik_gonder(context, chat_id, chart_path)
                await akilli_mesaj_gonder(context, chat_id, rapor)


if __name__ == '__main__':
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("analiz", analiz_command))
    app.add_handler(CommandHandler("kesfet", kesfet_command))
    print("🚀 Bot (Hybrid: Borsa + Kripto) Başlatılıyor...")
    app.run_polling()