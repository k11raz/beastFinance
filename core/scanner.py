import yfinance as yf
import pandas_ta as ta
import pandas as pd
import time


class MarketScanner:  # <-- BU SINIF ADI ÖNEMLİ
    def __init__(self):
        # Taranacak Hisseler
        self.semboller = [
            "THYAO.IS", "GARAN.IS", "AKBNK.IS", "ISCTR.IS", "SAHOL.IS",
            "KCHOL.IS", "SISE.IS", "TUPRS.IS", "ASELS.IS", "EREGL.IS",
            "BIMAS.IS", "FROTO.IS", "TOASO.IS", "TTKOM.IS", "TCELL.IS",
            "PETKM.IS", "HEKTS.IS", "SASA.IS", "KOZAL.IS", "EKGYO.IS",
            "PGSUS.IS", "ENKAI.IS", "ALARK.IS", "ODAS.IS", "GUBRF.IS"
        ]

    def tarama_yap(self):
        """
        Listeyi tarar ve teknik olarak 'AL' potansiyeli olanları döndürür.
        """
        firsatlar = []
        print("🕵️‍♂️ Piyasa Taraması Başladı...")

        for sembol in self.semboller:
            try:
                # Sadece son 3 aylık veri yeterli
                hisse = yf.Ticker(sembol)
                df = hisse.history(period="3mo")
                if df.empty: continue

                # İndikatörler
                rsi = ta.rsi(df["Close"], length=14).iloc[-1]

                # MACD
                macd = df.ta.macd(fast=12, slow=26, signal=9)
                macd_val = macd["MACD_12_26_9"].iloc[-1]
                macd_sig = macd["MACDs_12_26_9"].iloc[-1]

                # Fırsat Kriterleri
                sebep = []

                # 1. RSI Dip (Ucuzluk)
                if rsi < 35:
                    sebep.append(f"RSI Dipte ({rsi:.1f})")

                # 2. MACD Kesişimi (Yükseliş Başlangıcı)
                if macd_val > macd_sig and macd_val < 0:
                    sebep.append("MACD Dip Dönüşü")

                # Eğer sebep varsa ekle
                if sebep:
                    firsat = {
                        "hisse": sembol,
                        "fiyat": df["Close"].iloc[-1],
                        "sebep": ", ".join(sebep)
                    }
                    firsatlar.append(firsat)
                    print(f"✅ {sembol}: {sebep}")

            except Exception as e:
                print(f"Hata ({sembol}): {e}")
                continue

        return firsatlar