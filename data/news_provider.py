import feedparser
import ssl
from urllib.parse import quote


class NewsProvider:
    def __init__(self):
        # SSL Hatası almamak için
        if hasattr(ssl, '_create_unverified_context'):
            ssl._create_default_https_context = ssl._create_unverified_context

    def get_news(self, keyword):
        """
        Borsa veya Kripto ayrımı yaparak haber getirir.
        """
        try:
            # 1. TİP BELİRLEME
            is_crypto = False
            if any(x in keyword.upper() for x in ['BTC', 'ETH', 'SOL', 'AVAX', 'DOGE', 'SHIB', 'PEPE', 'USDT', 'USD']):
                is_crypto = True

            # 2. RSS URL OLUŞTURMA (Google News)
            if is_crypto:
                # Kripto için İngilizce/Global haberler daha iyidir ama TR kaynak bakalım
                search_query = quote(f"{keyword} crypto coin news")
                rss_url = f"https://news.google.com/rss/search?q={search_query}&hl=en-US&gl=US&ceid=US:en"
            else:
                # Borsa için Türkçe haberler
                search_query = quote(f"{keyword} hisse borsa yorum")
                rss_url = f"https://news.google.com/rss/search?q={search_query}&hl=tr&gl=TR&ceid=TR:tr"

            # 3. HABERLERİ ÇEK
            feed = feedparser.parse(rss_url)
            haberler = []

            for entry in feed.entries[:5]:  # Son 5 haber
                title = entry.title
                # Gereksiz kaynak isimlerini temizle (Örn: - Investing.com)
                clean_title = title.split(' - ')[0]
                haberler.append(f"- {clean_title}")

            return "\n".join(haberler) if haberler else "İlgili güncel haber bulunamadı."

        except Exception as e:
            print(f"Haber Hatası: {e}")
            return "Haber kaynağına ulaşılamadı."