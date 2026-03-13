# ImmoApp — Tam Kılavuz

Belçika gayrimenkul fiyat tahmin sisteminin **A'dan Z'ye** kurulum, eğitim ve Odoo entegrasyon rehberi.

---

## Proje Yapısı

```
IMMO-APP/
├── immo_scraper/          # Adım 1: Immoweb veri toplama
│   ├── scraper.py         # Playwright async scraper
│   ├── parser.py          # window.classified JSON parser
│   ├── geo_enricher.py    # Coğrafi özellik hesaplama
│   ├── run.py             # CLI giriş noktası
│   └── requirements.txt
├── notebooks/             # Adım 2-3: Veri temizleme ve model eğitimi
│   ├── 01_eda_cleaning.ipynb
│   └── 02_model_training.ipynb
├── data/                  # Ham ve işlenmiş CSV'ler (git'e eklenmez)
├── models/                # Eğitilmiş model dosyaları
│   ├── model.pkl          # Eğitimden sonra burada oluşur
│   └── model_metadata.json
├── immo_api/              # Adım 4-5: Flask REST API
│   ├── app.py
│   ├── predictor.py
│   ├── requirements.txt
│   └── render.yaml
└── ODOO_STUDIO_GUIDE.md   # Bu dosya
```

---

# ADIM 1 — Veri Toplama (Immoweb Scraper)

## 1.1 Kurulum

Python 3.11+ gereklidir.

```bash
cd immo_scraper
pip install -r requirements.txt
playwright install chromium
```

## 1.2 Scraper'ı Test Et (küçük ölçek)

```bash
# 5 sayfa = yaklaşık 150 listing
python run.py --pages 5 --output ../data/raw_listings.csv
```

Çalıştıktan sonra `data/raw_listings.csv` dosyasının oluştuğunu doğrulayın:
```bash
# Windows PowerShell
(Get-Content ..\data\raw_listings.csv | Measure-Object -Line).Lines
```

## 1.3 Tam Scrape (8.000–15.000 listing)

```bash
# 200 sayfa × 2 tip (house + apartment) ≈ 12.000 listing
# Tahmini süre: 4–8 saat (anti-bot gecikmeleri nedeniyle)
python run.py --pages 200 --output ../data/raw_listings.csv
```

> **İpucu:** Gece çalıştırın. Scraper her 100 kayıtta bir otomatik kaydeder, yarıda kalsa bile veri kaybolmaz.

## 1.4 Scrape Sonrası Coğrafi Zenginleştirme

Scraper tamamlandığında otomatik olarak `geo_enricher` çalışır ve şu özellikleri ekler:
- `Region` (Flanders / Wallonia / Brussels)
- `DistanceToBrussels` (km)
- `HouseAge` (2025 - ConstructionYear)
- `MunicipalityAvgPricePerM2` (posta kodu bazlı medyan fiyat/m²)

Çıktı: `data/raw_listings_enriched.csv`

Sadece zenginleştirmeyi tekrar çalıştırmak için:
```bash
python run.py --enrich-only --output ../data/raw_listings.csv
```

## 1.5 Scraper Sorun Giderme

| Sorun | Çözüm |
|-------|-------|
| `playwright install` hatası | `pip install playwright` sonra tekrar dene |
| Sayfalar boş geliyor | Immoweb IP engellemesi olabilir — VPN dene veya `--no-headless` ile manuel çöz |
| Çok yavaş | `--concurrency` değerini düşür (varsayılan 3): `--concurrency 2` |
| CAPTCHA | `--no-headless` ile tarayıcı penceresini açık bırak ve manuel geç |

---

# ADIM 2 — Veri Temizleme (Notebook 01)

## 2.1 Jupyter Kurulumu

```bash
pip install jupyter notebook
cd notebooks
jupyter notebook
```

## 2.2 `01_eda_cleaning.ipynb` Adımları

Notebook'u açın ve hücreleri sırayla çalıştırın. Şunları yapar:

1. **Eksik değer analizi** — %50'den fazla eksik sütunları kaldırır
2. **Fiyat outlier temizliği** — 30.000€ altı ve 3.000.000€ üstünü çıkarır
3. **Yaşam alanı filtresi** — 15–2.000 m² dışını çıkarır
4. **Feature engineering:**
   - `HouseAge` = 2025 - ConstructionYear
   - `RenovationRecency` = son renovasyondan bu yana geçen yıl
   - `BedroomRatio` = BedroomCount / RoomCount
5. **Kategorik encoding:**
   - PEB, StateOfBuilding, TypeOfProperty, Region, HeatingType → sayısal
   - FloodingZone, TypeOfSale → one-hot encoding
6. **Boolean sütunlar** → 0/1 integer
7. **Feature listesi kaydetme** → `data/feature_list.json`

**Çıktı:** `data/processed.csv` (temizlenmiş ve encode edilmiş)

---

# ADIM 3 — Model Eğitimi (Notebook 02)

## 3.1 Ek Kütüphaneler

```bash
pip install scikit-learn xgboost lightgbm joblib
```

## 3.2 `02_model_training.ipynb` Adımları

1. **Train/Test split** — %80 / %20
2. **3 model karşılaştırması:**
   - Random Forest (baseline, eski modelle karşılaştırma)
   - XGBoost (genellikle en iyi R²)
   - LightGBM (en hızlı, büyük veride tercih edilir)
3. **En iyi modeli hyperparameter tuning** (RandomizedSearchCV, 20 iterasyon)
4. **5-fold cross-validation**
5. **Feature importance grafiği** — hangi özellikler fiyatı en çok etkiliyor?
6. **Eski model karşılaştırması** — `model.pkl` (eski) vs yeni model

**Hedef metrikler:**
- R² > 0.80 (modelin açıkladığı varyans)
- MAE < 50.000€ (ortalama tahmin hatası)

**Çıktılar:**
```
models/model.pkl            ← Eğitilmiş en iyi model
models/model_metadata.json  ← R², MAE, feature listesi, eğitim tarihi
```

## 3.3 Örnek iyi model sonuçları

```
Random Forest:  R²=0.74  MAE=€58.200
XGBoost:        R²=0.83  MAE=€41.500  ← seçildi
LightGBM:       R²=0.82  MAE=€42.800
```

> `Region` ve `MunicipalityAvgPricePerM2` genellikle en etkili iki feature'dır.

---

# ADIM 4 — Flask API Kurulumu

## 4.1 Model dosyasını API klasörüne kopyala

Notebook eğitim tamamlandıktan sonra:
```bash
# Windows
copy models\model.pkl immo_api\models\model.pkl
copy models\model_metadata.json immo_api\models\model_metadata.json
```

## 4.2 Bağımlılıkları Kur ve Yerel Test

```bash
cd immo_api
pip install -r requirements.txt
python app.py
```

Sunucu `http://localhost:5000` adresinde başlar.

## 4.3 API'yi Test Et

```bash
# Health check
curl http://localhost:5000/health

# Fiyat tahmini
curl -X POST http://localhost:5000/predict \
  -H "Content-Type: application/json" \
  -d "{\"room_count\":5,\"living_area\":150,\"number_of_facades\":2,\"bedroom_count\":3,\"region\":\"Flanders\",\"peb\":\"C\",\"postal_code\":9000}"
```

**Beklenen yanıt:**
```json
{"predicted_price": 342500.0, "currency": "EUR"}
```

## 4.4 API Endpoint Referansı

### `GET /health`
Model durumu ve metrikleri döner.
```json
{
  "status": "ok",
  "model_name": "XGBoost",
  "version": "2.0",
  "r2": 0.83,
  "mae": 41500.0,
  "trained_at": "2025-03-13T..."
}
```

### `POST /predict`
Fiyat tahmini döner.

**Zorunlu alanlar:**
| Alan | Tip | Açıklama |
|------|-----|----------|
| `room_count` | int | Toplam oda sayısı (1–50) |
| `living_area` | float | Yaşam alanı m² (10–5000) |
| `number_of_facades` | int | Cephe sayısı (1–4) |
| `bedroom_count` | int | Yatak odası sayısı |

**Opsiyonel alanlar (varsayılan değerleri var):**
| Alan | Tip | Varsayılan | Kabul edilen değerler |
|------|-----|-----------|----------------------|
| `peb` | string | `"D"` | A++ A+ A B C D E F G |
| `state_of_building` | string | `"Good"` | New / Good / Fair / Poor / Needs Renovation |
| `type_of_property` | string | `"House"` | House / Apartment / Villa / Studio |
| `region` | string | `"Flanders"` | Flanders / Wallonia / Brussels |
| `heating_type` | string | `"Gas"` | Gas / Electric / Heat pump |
| `flooding_zone` | string | `"NON_FLOOD_ZONE"` | NON_FLOOD_ZONE / POSSIBLE_FLOOD_ZONE / ... |
| `type_of_sale` | string | `"residential_sale"` | residential_sale / residential_monthly_rent / ... |
| `postal_code` | int | `1000` | Belçika posta kodu |
| `construction_year` | int | `2000` | 1800–2025 |
| `garage` | bool | `false` | |
| `garden` | bool | `false` | |
| `garden_area` | float | `0` | m² |
| `swimming_pool` | bool | `false` | |
| `terrace` | bool | `false` | |
| `fireplace` | bool | `false` | |
| `lift` | bool | `false` | |
| `has_solar_panels` | bool | `false` | |

### `GET /features`
Model feature listesi ve kategorik değerler döner (Odoo form alanlarını güncel tutmak için).

---

# ADIM 5 — Render.com Deploy

## 5.1 GitHub'a Push

```bash
cd IMMO-APP  # proje kökü

# Yeni git reposu başlat (eski remote kaldırıldı)
git init
git add .
git commit -m "Initial commit: ImmoApp price prediction API"

# GitHub'da yeni repo oluştur (github.com → New repository)
# Sonra remote ekle:
git remote add origin https://github.com/KULLANICI_ADIN/REPO_ADI.git
git push -u origin main
```

## 5.2 Render.com'da Servis Oluşturma

1. [render.com](https://render.com) → Sign up (GitHub ile)
2. **New +** → **Web Service**
3. GitHub reponuzu seçin
4. Ayarlar:
   - **Name:** `immo-price-api`
   - **Root Directory:** `immo_api`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --workers 1 --timeout 120`
   - **Plan:** Free
5. **Create Web Service** → Deploy başlar (~3 dakika)

## 5.3 Deploy Sonrası Test

Render'ın verdiği URL ile test edin:
```bash
curl https://immo-price-api.onrender.com/health
```

> **Free tier notu:** Servis 15 dakika hareketsizlik sonrası uyku moduna girer. İlk istekte 20–30 saniye cold start yaşanır. Render'ın ücretli planına geçerek bunu engelleyebilirsiniz.

---

# ADIM 6 — Odoo Online Studio Entegrasyonu

## 6.1 Ön Koşullar

- Odoo Online Enterprise veya başlangıç planı (Studio dahil)
- Deploy edilmiş API URL (5. adımdan)
- Odoo'da developer mode aktif

## 6.2 Developer Mode'u Aktifleştir

1. **Settings** → **General Settings** → **Developer Tools**
2. **Activate the developer mode** linkine tıklayın
3. URL'de `?debug=1` görünmeli

## 6.3 Yeni Uygulama Oluştur (Studio)

1. Ana menüden **Studio** ikonuna tıklayın
2. Sol altta **New App** → Ad: `ImmoApp Tahmin` → **Confirm**

Odoo custom model adını otomatik oluşturur (örn. `x_immoapp_tahmin`).

## 6.4 Form Alanlarını Ekle

Studio form editörde **+ Add a field** ile şu alanları ekleyin:

### Zorunlu Bilgiler Grubu
| Label | Teknik Ad | Tip | Notlar |
|-------|-----------|-----|--------|
| Oda Sayısı | x_room_count | Integer | Required ✓ |
| Yaşam Alanı (m²) | x_living_area | Float | Required ✓ |
| Cephe Sayısı | x_facades | Integer | Required ✓, Min:1 Max:4 |
| Yatak Odası | x_bedroom_count | Integer | Required ✓ |

### Mülk Detayları Grubu
| Label | Teknik Ad | Tip | Seçenekler |
|-------|-----------|-----|-----------|
| Mülk Tipi | x_type_of_property | Selection | House / Apartment / Villa / Studio |
| Bölge | x_region | Selection | Flanders / Wallonia / Brussels |
| Posta Kodu | x_postal_code | Integer | |
| İnşaat Yılı | x_construction_year | Integer | |
| Bina Durumu | x_state_of_building | Selection | New / Good / Fair / Poor / Needs Renovation |
| Enerji Sınıfı (PEB) | x_peb | Selection | A++ / A+ / A / B / C / D / E / F / G |
| Isıtma Tipi | x_heating_type | Selection | Gas / Electric / Heat pump |

### Özellikler Grubu (Boolean)
| Label | Teknik Ad |
|-------|-----------|
| Garaj | x_garage |
| Bahçe | x_garden |
| Bahçe Alanı (m²) | x_garden_area (Float) |
| Yüzme Havuzu | x_swimming_pool |
| Teras | x_terrace |
| Şömine | x_fireplace |
| Mutfak | x_kitchen |
| Asansör | x_lift |
| Güneş Paneli | x_solar_panels |

### Sonuç Alanı
| Label | Teknik Ad | Tip | Notlar |
|-------|-----------|-----|--------|
| Tahmini Fiyat (€) | x_predicted_price | Float | **Read-only** ✓ |

## 6.5 Form Düzeni

Studio'da sürükle-bırak ile şu düzeni oluşturun:

```
┌─────────────────────────────────────────────────────┐
│  💰 Tahmini Fiyat: [_____________________ €]        │
├──────────────────────┬──────────────────────────────┤
│  Zorunlu Bilgiler    │  Mülk Detayları              │
│  • Oda Sayısı        │  • Mülk Tipi                 │
│  • Yaşam Alanı       │  • Bölge                     │
│  • Cephe Sayısı      │  • Posta Kodu                │
│  • Yatak Odası       │  • İnşaat Yılı               │
│                      │  • Bina Durumu               │
│                      │  • Enerji Sınıfı (PEB)       │
│                      │  • Isıtma Tipi               │
├──────────────────────┴──────────────────────────────┤
│  Özellikler                                         │
│  ☐ Garaj    ☐ Bahçe  [___ m²]  ☐ Yüzme Havuzu     │
│  ☐ Teras    ☐ Şömine ☐ Mutfak  ☐ Asansör           │
│  ☐ Güneş Paneli                                     │
├─────────────────────────────────────────────────────┤
│            [ 🔮 Fiyat Tahmin Et ]                   │
└─────────────────────────────────────────────────────┘
```

**x_predicted_price alanını öne çıkarmak için:**
- Alana tıklayın → sağ panel → **Decoration** → `success` (yeşil) seçin

## 6.6 Automated Action Oluştur (API Çağrısı)

1. **Settings** → **Technical** → **Automation** → **Automated Actions** → **New**

| Alan | Değer |
|------|-------|
| Action Name | `ImmoApp Fiyat Tahmin Et` |
| Model | `ImmoApp Tahmin` (az önce oluşturduğunuz) |
| Trigger | `Based on a button in the form view` |

2. **Action** sekmesi → **Execute Python Code** seç → şu kodu yapıştır:

```python
import json
import urllib.request
import urllib.error

# ⚠️ Kendi Render URL'nizi buraya yazın
API_URL = "https://immo-price-api.onrender.com/predict"

for rec in records:
    payload = {
        "room_count":         rec.x_room_count or 0,
        "living_area":        rec.x_living_area or 0.0,
        "number_of_facades":  rec.x_facades or 2,
        "bedroom_count":      rec.x_bedroom_count or 0,
        "peb":                rec.x_peb or "D",
        "state_of_building":  rec.x_state_of_building or "Good",
        "type_of_property":   rec.x_type_of_property or "House",
        "region":             rec.x_region or "Flanders",
        "postal_code":        rec.x_postal_code or 1000,
        "construction_year":  rec.x_construction_year or 2000,
        "heating_type":       rec.x_heating_type or "Gas",
        "garage":             bool(rec.x_garage),
        "garden":             bool(rec.x_garden),
        "garden_area":        rec.x_garden_area or 0.0,
        "swimming_pool":      bool(rec.x_swimming_pool),
        "terrace":            bool(rec.x_terrace),
        "fireplace":          bool(rec.x_fireplace),
        "kitchen":            bool(rec.x_kitchen),
        "lift":               bool(rec.x_lift),
        "has_solar_panels":   bool(rec.x_solar_panels),
    }

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        API_URL,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            result = json.loads(resp.read().decode("utf-8"))
        rec.x_predicted_price = result.get("predicted_price", 0.0)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise UserError(f"API Hatası {e.code}: {body}")
    except urllib.error.URLError as e:
        raise UserError(
            f"API'ye ulaşılamıyor: {e.reason}\n\n"
            "Render.com free tier servisi uyku modunda olabilir.\n"
            "Tarayıcıda https://immo-price-api.onrender.com/health adresini açın,\n"
            "yanıt gelince tekrar deneyin (~30 saniye)."
        )
```

3. **Save**

> **Alan adı notu:** `x_room_count` gibi adlar Studio'nun teknik adlarıdır.
> Eğer farklıysa: Settings → Technical → Fields → modelinizi filtreleyin.

## 6.7 Butonu Bağla

1. Studio → ImmoApp Tahmin formuna geri dön
2. **+ Add a button** → Ayarlar:
   - **Label:** `Fiyat Tahmin Et`
   - **Type:** `Object`
   - **Action:** `Execute Server Action` → `ImmoApp Fiyat Tahmin Et`
   - **Class:** `btn-success`
3. **Save** (sağ üst)

## 6.8 Test

1. Studio'dan çık → Ana menüde `ImmoApp Tahmin` görünmeli
2. **New** → Alanları doldur:
   - Oda Sayısı: 5, Yaşam Alanı: 150, Cephe: 2, Yatak: 3
   - Bölge: Flanders, Posta Kodu: 9000, PEB: C
3. **Fiyat Tahmin Et** → `Tahmini Fiyat` alanında EUR değer görünmeli ✅

---

# ADIM 7 — GitHub'a Yükleme

```bash
# Proje kökünde
cd IMMO-APP

# .gitignore oluştur (veri ve model dosyalarını hariç tut)
echo "data/
*.csv
__pycache__/
*.pyc
.env
" > .gitignore

# Git repo başlat
git init
git add .
git commit -m "feat: ImmoApp price prediction API + Odoo Studio integration"

# GitHub'da yeni repo oluştur (github.com → + → New repository)
# Repo adı örn: immo-price-prediction

git remote add origin https://github.com/KULLANICI_ADIN/immo-price-prediction.git
git branch -M main
git push -u origin main
```

> **models/model.pkl git'e ekleniyor mu?**
> `model.pkl` küçük (186KB) olduğu için eklenebilir. Eğitimden sonra 50MB+ olursa
> `.gitignore`'a `models/*.pkl` ekleyin ve Render'da manuel upload kullanın.

---

# Sorun Giderme

## Scraper

| Sorun | Çözüm |
|-------|-------|
| Boş veri geliyor | `--no-headless` ile tarayıcıyı görünür yap, CAPTCHA varsa manuel geç |
| Rate limit / IP ban | `--concurrency 1` ile yavaşlat, VPN kullan |
| `playwright install` başarısız | `playwright install --with-deps chromium` dene |

## Model Eğitimi

| Sorun | Çözüm |
|-------|-------|
| R² < 0.70 | Veri miktarını artır (daha fazla sayfa scrape et) |
| R² < 0.70 | `Region` ve `PostalCode` sütunlarının dolu olduğunu kontrol et |
| XGBoost kurulum hatası | `pip install xgboost --no-cache-dir` |
| Bellek hatası | `n_estimators` değerini düşür veya `n_jobs=1` kullan |

## Flask API

| Sorun | Çözüm |
|-------|-------|
| `model.pkl not found` | `immo_api/models/` klasörüne kopyalandığından emin ol |
| 500 hatası tahmin sırasında | `python -c "import joblib; joblib.load('models/model.pkl')"` ile model test et |
| scikit-learn uyumsuzluğu | `pip install scikit-learn==1.5.0` (modeli eğitenle aynı versiyon) |

## Render.com

| Sorun | Çözüm |
|-------|-------|
| Build başarısız | Render loglarını kontrol et, `requirements.txt` yolunun doğru olduğunu doğrula |
| Cold start 30+ saniye | Ücretli plana geç veya `/health`'i düzenli ping et |
| 503 hatası | Servisin root directory'nin `immo_api/` olduğunu kontrol et |

## Odoo Studio

| Sorun | Çözüm |
|-------|-------|
| API'ye ulaşılamıyor | Tarayıcıda `/health` aç, API uyanık mı kontrol et |
| `UserError: Missing required fields` | Python kodundaki `rec.x_...` alan adlarını teknik adlarla karşılaştır |
| Tahmin alanı güncellenmiyor | `x_predicted_price` alanının readonly olmadığını kontrol et (sadece UI'da readonly olmalı) |
| CORS hatası (console'da) | API'nin `flask-cors` ile deploy edildiğini doğrula |

---

# Hızlı Başvuru

## Komut Özeti

```bash
# 1. Scrape (küçük test)
cd immo_scraper && python run.py --pages 5

# 2. Scrape (tam)
python run.py --pages 200

# 3. Notebooks çalıştır
cd notebooks && jupyter notebook

# 4. Model dosyasını API'ye kopyala
copy ..\models\model.pkl ..\immo_api\models\model.pkl

# 5. API yerel test
cd immo_api && python app.py

# 6. GitHub push
git add . && git commit -m "..." && git push

# 7. Render deploy (otomatik, GitHub push ile tetiklenir)
```

## Beklenen Metrikler

| Metrik | Kabul edilebilir | İyi | Mükemmel |
|--------|-----------------|-----|---------|
| R² | > 0.70 | > 0.80 | > 0.88 |
| MAE | < 80.000€ | < 50.000€ | < 30.000€ |
| API yanıt süresi | < 500ms | < 200ms | < 100ms |
