import time

import google.generativeai as genai


class AIEngine:
    def __init__(self, api_key):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-2.5-flash-lite')

    def yorumla(self, sembol, teknik_veri, temel_veri, haberler, makro_veri):

        # --- 1. VARLIK TİPİ TESPİTİ (YENİ) ---
        # Eğer sembolde "-USD" veya "USDT" varsa Kriptodur, yoksa BIST hissesidir.
        is_crypto = "USD" in sembol.upper()

        if is_crypto:
            varlik_tipi = "KRİPTO PARA (COIN)"
            para_birimi = "USD ($)"
            # Kripto için F/K yoktur, BIST verisi önemsizdir.
            temel_analiz_satiri = "Temel Veri: Global Piyasa & On-Chain"
            makro_satir = f"USD/TRY: {makro_veri.get('dolar', 'Yok')}"
            odak_noktasi = "Bitcoin Dominansı, Fed Faiz Kararları, Balina Hareketleri, Global Haberler"
        else:
            varlik_tipi = "BIST HİSSE SENEDİ"
            para_birimi = "TL (₺)"
            # Hisse için F/K ve BIST önemlidir.
            fk = temel_veri.get('fk_orani', 'Yok') if temel_veri else 'Yok'
            temel_analiz_satiri = f"F/K Oranı: {fk}"
            makro_satir = f"BIST: {makro_veri.get('bist100', 'Yok')} | USD: {makro_veri.get('dolar', 'Yok')}"
            odak_noktasi = "Şirket Bilançosu, Kap Haberleri, Sektörel Durum, BIST Trendi"

        pivots = teknik_veri.get('pivots', {})

        # --- PROMPT GÜNCELLENDİ: DİNAMİK YAPI ---
        prompt = f"""
        Rolün: Profesyonel Finans Analisti.
        Analiz Edilen Varlık: {sembol} ({varlik_tipi})

        🌍 PİYASA ORTAMI:
        {makro_satir}

        💸 **PARA AKIŞI VERİLERİ (Balina Takibi):**
        - Para Sinyali: {teknik_veri.get('para_durumu')}
        - MFI (Money Flow): {teknik_veri.get('mfi')} (80 üstü aşırı giriş, 20 altı çıkış)

        📊 TEKNİK GÖSTERGELER:
        - Fiyat: {teknik_veri['fiyat']:.2f} {para_birimi}
        - RSI: {teknik_veri['rsi']:.2f}
        - Trend Gücü (ADX): {teknik_veri['adx']}
        - MACD: {teknik_veri['macd']}
        - Bollinger: {teknik_veri['bollinger']}

        🚧 KRİTİK SEVİYELER:
        - Pivot: {pivots.get('pivot', 0):.2f}
        - Dirençler: {pivots.get('r1', 0):.2f} | {pivots.get('r2', 0):.2f}
        - Destekler: {pivots.get('s1', 0):.2f} | {pivots.get('s2', 0):.2f}

        📊 TEMEL & MAKRO: 
        - {temel_analiz_satiri}

        📰 **SON HABERLER:**
        {haberler[:500]}... (Bu haberleri analize dahil et!)

        GÖREVİN:
        Bu bir {varlik_tipi}. Analizini buna göre yap.
        Odaklanman gereken konular: {odak_noktasi}.
        Teknik verileri, Para Girişini ve Haberleri birleştir.
        Haberlerde olumsuz bir durum varsa teknik AL verse bile uyar.

        ÇIKTI FORMATIN (BUNU KESİNLİKLE BOZMA):

        🧠 Güven Skoru: [0-100] / 100

        💸 **PARA AKIŞI YORUMU:**
        [Buraya MFI ve OBV durumuna göre kısa bir yorum.]

        🔮 **FİYAT PROJEKSİYONU:**
        🗓️ **1 Ay:** [Fiyat] {para_birimi} (Sebep)
        🗓️ **3 Ay:** [Fiyat] {para_birimi} (Sebep)
        🗓️ **1 Yıl:** [Fiyat] {para_birimi} (Sebep)

        📝 **MASTER STRATEJİ:**
        [Buraya teknik, temel ve HABERLERİ harmanlayan ana paragraf.]

        KARAR: [AL, SAT veya BEKLE]
        """

        max_deneme = 3
        for i in range(max_deneme):
            try:
                return self.model.generate_content(prompt).text
            except Exception as e:
                time.sleep(2)
                continue
        return "AI Yorumu alınamadı."

    def sinyal_cikar(self, metin):
        # AI Metninden AL/SAT/BEKLE çıkarımı
        if "AL" in metin.split()[-5:]:
            return "AL"
        elif "SAT" in metin.split()[-5:]:
            return "SAT"
        return "BEKLE"