import yfinance as yf


class FundamentalAnalyzer:
    def get_fundamentals(self, symbol):
        """
        Şirketin Temel Analiz verilerini (F/K, PD/DD, Piyasa Değeri) çeker.
        """
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info

            # Verileri güvenli şekilde çek (yoksa 'Bilinmiyor' dönsün)
            data = {
                "fk_orani": info.get("trailingPE", "Yok"),  # Fiyat/Kazanç
                "pd_dd": info.get("priceToBook", "Yok"),  # Piyasa/Defter Değeri
                "piyasa_degeri": info.get("marketCap", 0),  # Market Cap
                "temettu_verimi": info.get("dividendYield", 0),  # Temettü
                "sektor": info.get("sector", "Bilinmiyor"),
                "ozet": info.get("longBusinessSummary", "")[:200] + "..."  # Şirket ne iş yapar?
            }

            # Okunabilir formata çevirelim
            if isinstance(data["piyasa_degeri"], (int, float)) and data["piyasa_degeri"] > 0:
                data["piyasa_degeri"] = f"{data['piyasa_degeri'] / 1_000_000_000:.2f} Milyar"

            if isinstance(data["temettu_verimi"], (int, float)):
                data["temettu_verimi"] = f"%{data['temettu_verimi'] * 100:.2f}"

            return data
        except Exception as e:
            print(f"❌ [FUNDAMENTAL] Hata ({symbol}): {e}")
            return None