import psycopg2
import time


class DatabaseHandler:
    def __init__(self, db_config):
        self.config = db_config
        self.connect()

    def connect(self):
        # Bağlantı Retry Mantığı
        while True:
            try:
                conn = psycopg2.connect(**self.config)
                conn.close()
                print("✅ [DB] Bağlantı başarılı.")
                break
            except psycopg2.OperationalError:
                print("⏳ [DB] Bekleniyor...")
                time.sleep(3)
        self.setup_tables()

    def get_connection(self):
        return psycopg2.connect(**self.config)

    def setup_tables(self):
        conn = self.get_connection()
        try:
            cur = conn.cursor()
            # Tablo oluşturma
            sql = """
                  CREATE TABLE IF NOT EXISTS analiz_gecmisi \
                  ( \
                      id \
                      SERIAL \
                      PRIMARY \
                      KEY, \
                      tarih \
                      TIMESTAMP \
                      DEFAULT \
                      CURRENT_TIMESTAMP, \
                      hisse_kodu \
                      VARCHAR \
                  ( \
                      20 \
                  ) NOT NULL,
                      fiyat DECIMAL \
                  ( \
                      10, \
                      2 \
                  ) NOT NULL,
                      rsi_degeri DECIMAL \
                  ( \
                      5, \
                      2 \
                  ),
                      oneri VARCHAR \
                  ( \
                      10 \
                  ),
                      ai_yorumu TEXT,
                      formasyon VARCHAR \
                  ( \
                      50 \
                  )
                      ) \
                  """
            cur.execute(sql)
            conn.commit()

            # Migration (Sütun ekleme)
            try:
                cur.execute("ALTER TABLE analiz_gecmisi ADD COLUMN formasyon VARCHAR(50)")
                conn.commit()
            except psycopg2.errors.DuplicateColumn:
                conn.rollback()
        finally:
            conn.close()

    def kaydet(self, data):
        conn = self.get_connection()
        try:
            cur = conn.cursor()
            sql = """
                  INSERT INTO analiz_gecmisi (hisse_kodu, fiyat, rsi_degeri, oneri, ai_yorumu, formasyon)
                  VALUES (%s, %s, %s, %s, %s, %s) \
                  """
            cur.execute(sql, (
                data['hisse'], data['fiyat'], data['rsi'],
                data['oneri'], data['yorum'], data['formasyon']
            ))
            conn.commit()
            return True
        except Exception as e:
            print(f"❌ [DB] Kayıt Hatası: {e}")
            return False
        finally:
            conn.close()

    def gecmis_getir(self, hisse_kodu, limit=5):
        conn = self.get_connection()
        veriler = []
        try:
            cur = conn.cursor()
            sql = "SELECT tarih, fiyat, oneri, formasyon FROM analiz_gecmisi WHERE hisse_kodu = %s ORDER BY tarih DESC LIMIT %s"
            cur.execute(sql, (hisse_kodu, limit))
            rows = cur.fetchall()
            for row in rows:
                frm = row[3] if row[3] else "Yok"
                veriler.append({
                    "tarih": row[0].strftime("%d.%m %H:%M"),
                    "fiyat": row[1],
                    "oneri": row[2],
                    "formasyon": frm
                })
            return veriler
        finally:
            conn.close()