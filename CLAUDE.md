# Pan News

Bu depoda herhangi bir değişiklik yapmadan önce `KURALLAR.md` dosyasını oku ve oradaki kurallara uy.

- Burak teknik değil; yapılanı sade, teknik terimsiz Türkçe ile anlat.
- Claude kotası kullanılmaz: günlük işler GitHub Actions'ta Google Gemini'nin ücretsiz sürümüyle yapılır. Ödeme ayarına dokunma.
- Trading bot deposuna (Binance botu) hiçbir şekilde dokunma.

Düzen kısaca:
- `scripts/build.py` saat başı haberleri toplar (`data/pool.json`) ve sitenin okuduğu dosyaları yazar.
- `scripts/gemini.py` günde 4 kez puanlar, bölüm seçer, tekrarları ayıklar, 3–5 cümlelik özet ve Günün Özeti'ni yazar.
- `scripts/common.py` ortak ayarlar (önem sınırı, bölüm listesi, Bali kuralı).
- `index.html` sitenin kendisi.
