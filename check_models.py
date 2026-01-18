import google.generativeai as genai

# Senin API anahtarın
API_KEY = "AIzaSyBrtwVZPCWJKpZgxQuZ8YqKxUxzhJ23qyI"
genai.configure(api_key=API_KEY)

print("🔍 SENİN HESABINDA KULLANILABİLİR MODELLER:\n")

try:
    for m in genai.list_models():
        # Sadece metin üretebilen (generateContent destekleyen) modelleri listele
        if 'generateContent' in m.supported_generation_methods:
            print(f"👉 İsmi: {m.name}")
            print(f"   Açıklama: {m.description[:50]}...")
            print("-" * 30)
except Exception as e:
    print(f"❌ Hata oluştu: {e}")