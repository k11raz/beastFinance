import yfinance as yf
import pandas_ta as ta
import pandas as pd
import numpy as np


class MarketAnalyzer:
    def analyze_stock(self, symbol):
        """
        Teknik + Para Giriş/Çıkış Analizi (OBV, MFI)
        """
        try:
            hisse = yf.Ticker(symbol)
            df = hisse.history(period="1y")

            if df.empty: return None

            # --- 1. TEMEL İNDİKATÖRLER ---
            df["RSI"] = ta.rsi(df["Close"], length=14)
            df["EMA21"] = ta.ema(df["Close"], length=21)
            df["EMA50"] = ta.ema(df["Close"], length=50)
            df["EMA200"] = ta.ema(df["Close"], length=200)

            # --- 2. PARA GİRİŞ/ÇIKIŞ İNDİKATÖRLERİ (YENİ) ---

            # MFI (Money Flow Index): 100 üzerinden para girişi puanı
            mfi = df.ta.mfi(length=14)
            if mfi is not None: df = pd.concat([df, mfi], axis=1)

            # OBV (On Balance Volume): Balina ayak izi
            obv = df.ta.obv()
            if obv is not None: df = pd.concat([df, obv], axis=1)

            # --- 3. DİĞERLERİ (MACD, Bollinger, ADX) ---
            macd = df.ta.macd(fast=12, slow=26, signal=9)
            if macd is not None: df = pd.concat([df, macd], axis=1)

            bbands = df.ta.bbands(length=20, std=2)
            if bbands is not None: df = pd.concat([df, bbands], axis=1)

            adx = df.ta.adx(length=14)
            if adx is not None: df = pd.concat([df, adx], axis=1)

            # --- VERİLERİ AL ---
            last = df.iloc[-1]
            prev = df.iloc[-2]  # Bir önceki gün (Karşılaştırma için)

            # Güvenli Veri Çekme
            def get_val(row, key, default=0.0):
                try:
                    val = row.get(key, default)
                    return float(val) if not (pd.isna(val) or val is None) else default
                except:
                    return default

            # Para Girişi Yorumu (MFI & OBV)
            mfi_val = get_val(last, "MFI_14")
            obv_now = get_val(last, "OBV")
            obv_prev = get_val(prev, "OBV")

            para_durumu = "Nötr"
            if mfi_val > 60 and obv_now > obv_prev:
                para_durumu = "💰 GÜÇLÜ PARA GİRİŞİ (Balinalar Alıyor)"
            elif mfi_val < 40 and obv_now < obv_prev:
                para_durumu = "💸 PARA ÇIKIŞI (Satış Baskısı)"
            elif mfi_val > 80:
                para_durumu = "🔥 AŞIRI PARA GİRİŞİ (Dikkat)"

            # Diğer Değerler
            rsi = get_val(last, "RSI")
            ema50 = get_val(last, "EMA50")
            ema200 = get_val(last, "EMA200")

            macd_val = get_val(last, "MACD_12_26_9")
            macd_signal = get_val(last, "MACDs_12_26_9")
            macd_durum = "Pozitif" if macd_val > macd_signal else "Negatif"

            ust_bant = get_val(last, "BBU_5_2.0")
            alt_bant = get_val(last, "BBL_5_2.0")
            close = get_val(last, "Close")

            bb_durum = "Normal"
            if close > ust_bant:
                bb_durum = "Şişmiş"
            elif close < alt_bant:
                bb_durum = "Ucuz"

            adx_val = get_val(last, "ADX_14")
            trend = "Güçlü" if adx_val > 25 else "Zayıf"

            formasyon = self._detect_patterns(df)
            pivots = self._calculate_pivots(df)

            return {
                "fiyat": close,
                "rsi": rsi,
                "ema50": ema50,
                "ema200": ema200,

                # Yeni Metrikler
                "mfi": f"{mfi_val:.1f}",
                "para_durumu": para_durumu,  # <-- Yapay Zeka bunu kullanacak

                "macd": f"{macd_val:.2f} ({macd_durum})",
                "adx": f"{adx_val:.1f} ({trend})",
                "bollinger": bb_durum,
                "formasyon": formasyon,
                "pivots": pivots,
                "raw_df": df
            }
        except Exception as e:
            print(f"❌ [ANALYZER] Hata ({symbol}): {e}")
            return None

    # --- MAKRO, PIVOT ve PATTERN (Eski kodlar aynen kalacak) ---
    def get_macro_data(self):
        # ... (Önceki kodun aynısı) ...
        try:
            tickers = ['TRY=X', 'GC=F', 'XU100.IS']
            data = yf.download(tickers, period="2d", progress=False)
            if 'Close' in data.columns:
                df = data['Close']
            else:
                df = data
            makro = {}
            try:
                makro['dolar'] = f"{df['TRY=X'].iloc[-1]:.2f}"
            except:
                makro['dolar'] = "Yok"
            try:
                makro['bist100'] = f"{df['XU100.IS'].iloc[-1]:.0f}"
            except:
                makro['bist100'] = "Yok"
            return makro
        except:
            return {"dolar": "Yok", "bist100": "Yok"}

    def _calculate_pivots(self, df):
        try:
            d = df.iloc[-2]
            p = (d["High"] + d["Low"] + d["Close"]) / 3
            return {"pivot": p, "r1": 2 * p - d["Low"], "r2": p + (d["High"] - d["Low"]), "s1": 2 * p - d["High"],
                    "s2": p - (d["High"] - d["Low"])}
        except:
            return {}

    def _detect_patterns(self, df):
        try:
            l = []
            df.ta.cdl_pattern(name="doji", append=True)
            if df["CDL_DOJI_10_0.1"].iloc[-1] != 0: l.append("DOJI")
            return ", ".join(l) if l else "Yok"
        except:
            return "Yok"