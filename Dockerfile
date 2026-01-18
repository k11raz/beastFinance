# Hafif Python sürümü
FROM python:3.12-slim

# Çalışma klasörü oluştur
WORKDIR /app

# 1. ADIM: Sadece requirements.txt'yi kopyala
COPY requirements.txt .

# 2. ADIM: Kütüphaneleri yükle
RUN pip install --no-cache-dir -r requirements.txt

# 3. ADIM: TÜM PROJE DOSYALARINI KOPYALA
# (main.py, dashboard.py, core/, data/ hepsi gelir)
COPY . .

# Botu başlat
CMD ["python", "main.py"]