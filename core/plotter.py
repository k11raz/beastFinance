import mplfinance as mpf
import pandas as pd
import os


class ChartGenerator:
    def __init__(self, charts_dir="charts"):
        # Grafikleri kaydedeceğimiz geçici klasör
        self.charts_dir = charts_dir
        if not os.path.exists(self.charts_dir):
            os.makedirs(self.charts_dir)

    def create_chart(self, df, symbol, period="1mo"):
        """
        Verilen dataframe'den mum grafiği oluşturur ve kaydeder.
        DF içinde 'Open', 'High', 'Low', 'Close', 'Volume' ve 'EMA21' olmalıdır.
        """
        try:
            # Sembol adını dosya adı için temizle (örn: THYAO.IS -> THYAO_IS)
            safe_symbol = symbol.replace(".", "_").replace("-", "_")
            filename = os.path.join(self.charts_dir, f"{safe_symbol}_{period}.png")

            # mplfinance için index'inDatetimeIndex olması şart
            if not isinstance(df.index, pd.DatetimeIndex):
                # Eğer 'Date' diye bir sütun varsa onu index yap
                if 'Date' in df.columns:
                    df['Date'] = pd.to_datetime(df['Date'])
                    df.set_index('Date', inplace=True)
                else:
                    # YFinance genellikle zaten DatetimeIndex döner ama garantiye alalım
                    df.index = pd.to_datetime(df.index)

            # --- Ekstra Çizimler (EMA) ---
            # Ana grafiğin üzerine eklenecek göstergeler
            addplots = []
            if 'EMA21' in df.columns:
                # EMA 21'i mavi çizgi olarak ekle
                addplots.append(mpf.make_addplot(df['EMA21'], color='blue', width=1.5))

            # --- Grafik Stili ---
            # 'yahoo' stili: Yükselişler yeşil, düşüşler kırmızı
            mc = mpf.make_marketcolors(up='green', down='red', inherit=True)
            s = mpf.make_mpf_style(base_mpf_style='yahoo', marketcolors=mc, gridstyle=':')

            # --- Çizim ve Kayıt ---
            mpf.plot(
                df,
                type='candle',  # Mum grafiği
                style=s,  # Stil
                title=f"\n{symbol} - Teknik Gorunum",  # Başlık
                ylabel='Fiyat (TL/$)',
                ylabel_lower='Hacim',
                volume=True,  # Hacim barı göster
                addplot=addplots,  # EMA'yı ekle
                savefig=dict(fname=filename, dpi=100, bbox_inches='tight'),  # Kayıt ayarları
                figscale=1.2,
                tight_layout=True
            )
            print(f"🎨 Grafik oluşturuldu: {filename}")
            return filename

        except Exception as e:
            print(f"❌ Grafik çizim hatası ({symbol}): {e}")
            return None

    def cleanup(self, filename):
        """Gönderildikten sonra geçici resim dosyasını siler."""
        try:
            if filename and os.path.exists(filename):
                os.remove(filename)
                print(f"🗑️ Geçici grafik silindi: {filename}")
        except Exception as e:
            print(f"⚠️ Dosya silme hatası: {e}")


# Test için (Doğrudan çalıştırılırsa)
if __name__ == "__main__":
    import yfinance as yf
    import pandas_ta as ta

    symbol = "THYAO.IS"
    df = yf.download(symbol, period="1mo")
    df["EMA21"] = ta.ema(df["Close"], length=21)

    plotter = ChartGenerator()
    chart_path = plotter.create_chart(df, symbol)
    print(f"Test grafiği kaydedildi: {chart_path}")