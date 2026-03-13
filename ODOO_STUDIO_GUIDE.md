# ImmoApp — Tam Kurulum & Odoo Studio Kılavuzu

Belçika gayrimenkul fiyat tahmin sisteminin A'dan Z'ye kurulum rehberi.
**Odoo Studio'yu ilk defa kullananlar için her adım ekran ekran anlatılmıştır.**

---

## Proje Yapısı

```
IMMO-APP/
├── immo_scraper/          # Gelecek: Immoweb veri toplama
│   ├── scraper.py
│   ├── parser.py
│   ├── geo_enricher.py
│   ├── run.py
│   └── requirements.txt
├── notebooks/             # Gelecek: Model eğitimi
│   ├── 01_eda_cleaning.ipynb
│   └── 02_model_training.ipynb
├── data/                  # CSV'ler (git'e eklenmez)
├── immo_api/              # Flask REST API (DEMO HAZIR)
│   ├── app.py
│   ├── predictor.py
│   ├── train_demo_model.py
│   ├── requirements.txt
│   ├── render.yaml
│   └── models/
│       ├── model.pkl           ← Demo model (çalışır durumda)
│       └── model_metadata.json
└── ODOO_STUDIO_GUIDE.md   ← Bu dosya
```

---

# BÖLÜM A — Demo API'yi Yayına Al (Render.com)

## A.1 Kodu GitHub'a Push Et

```bash
# Proje kökünde
cd "C:\Users\group\Desktop\github-IMMO\IMMO-APP"

git add .
git commit -m "demo: working Flask API with GBR model"
git push
```

> Repo zaten `https://github.com/gkridvan/immo-prediction` adresinde.

## A.2 Render.com'da Hesap Aç

1. Tarayıcıda **render.com** adresine git
2. **Get Started for Free** → **Continue with GitHub** tıkla
3. GitHub hesabınla giriş yap

## A.3 Web Service Oluştur

1. Dashboard'da **New +** butonuna tıkla (sağ üst)
2. Listeden **Web Service** seç
3. "Connect a repository" ekranında:
   - **immo-prediction** reposunu bul ve **Connect** tıkla

4. Ayar ekranını şöyle doldur:

| Alan | Değer |
|------|-------|
| **Name** | `immo-price-api` |
| **Region** | Frankfurt (EU) — veya en yakın |
| **Branch** | `main` |
| **Root Directory** | `immo_api` |
| **Runtime** | Python 3 |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `gunicorn app:app --workers 1 --timeout 120` |
| **Instance Type** | Free |

5. Sayfanın altına in → **Create Web Service** tıkla

## A.4 Deploy İzle ve Test Et

- Deploy log ekranı açılır, ~3 dakika sürer
- Son satırda `==> Your service is live` görününce hazır
- Render'ın verdiği URL'yi not al: `https://immo-price-api-XXXX.onrender.com`

Test et:

```
Tarayıcıda şu adresi aç:
https://immo-price-api-XXXX.onrender.com/health
```

Şu yanıtı görmelisin:
```json
{
  "status": "ok",
  "r2": 0.9586,
  "mae": 22396.0
}
```

> **Free tier notu:** Servis 15 dakika hareketsizlikte uyku moduna girer.
> İlk istekte 20–30 saniye bekle. Odoo'dan çağırmadan önce `/health` adresini
> tarayıcıda açarak servisi uyandır.

---

# BÖLÜM B — Odoo Studio'da Uygulama Oluştur

## B.1 Odoo'ya Giriş ve Developer Mode

Odoo'da Studio kullanmak için önce geliştirici modu aktif olmalı.

**Adımlar:**
1. Odoo'ya giriş yap
2. Sağ üst köşedeki **çark (⚙) ikonuna** tıkla → **Settings** seç
3. Settings sayfasında sol menüde **General Settings** üzerinde kal
4. Sayfada `Developer Tools` bölümünü bul (aşağılara kaydır)
5. **Activate the developer mode** linkine tıkla

**Doğrulama:** URL'de `?debug=1` veya `?debug=assets` görünmeli.
Örnek: `https://senin-odoo.odoo.com/web?debug=1#action=...`

---

## B.2 Studio'yu Aç

1. Sol üst köşedeki **⊞ (apps/grid) ikonuna** tıkla — ana uygulama menüsü açılır
2. Arama kutusuna `Studio` yaz
3. **Studio** uygulamasına tıkla
4. Studio dashboard açılır — mevcut uygulamaların listesini görürsün

---

## B.3 Yeni Uygulama Oluştur

1. Studio dashboard'unda **New App** butonuna tıkla (sol alt veya orta)
2. Açılan popup'ta:
   - **App Name (İsim):** `ImmoApp` yaz
   - **Menu Name:** otomatik dolar, değiştirmene gerek yok
   - Bir ikon seç (örn. bina ikonu — `fa-building`)
3. **Confirm** tıkla

Odoo şunları otomatik oluşturur:
- Yeni bir model (teknik adı: `x_immoapp` veya benzer bir şey)
- Boş bir form view
- Bir menü öğesi

Şu an **form editörü** açık olmalı — boş beyaz bir form görürsün.

---

## B.4 Form Alanlarını Ekle

> **Önemli:** Alan eklerken sağ paneldeki ayarları dikkatli doldur.
> Her alanın "Technical Name" (Teknik Ad) kısmına tam olarak yazdığım değeri gir —
> bu adlar Python kodunda kullanılacak.

---

### Grup 1: Zorunlu Bilgiler

Form editörde **+ Add a field** veya **+ New Field** butonuna tıkla.

#### Alan 1 — Oda Sayısı

| Ayar | Değer |
|------|-------|
| Field Type | **Integer** |
| Field Label | `Oda Sayısı` |
| Technical Name | `x_room_count` |
| Required | **Açık** (işaretle) |

**Nasıl eklenir:**
1. `+ New Field` → açılan listeden **Integer** seç
2. Sağ panelde **Field Label** kutusuna `Oda Sayısı` yaz
3. **Field Name** kutusuna `x_room_count` yaz (otomatik dolabilir, kontrol et)
4. **Required** toggle'ı aç

---

#### Alan 2 — Yaşam Alanı (m²)

| Ayar | Değer |
|------|-------|
| Field Type | **Decimal (Float)** |
| Field Label | `Yaşam Alanı (m²)` |
| Technical Name | `x_living_area` |
| Required | **Açık** |

---

#### Alan 3 — Cephe Sayısı

| Ayar | Değer |
|------|-------|
| Field Type | **Integer** |
| Field Label | `Cephe Sayısı` |
| Technical Name | `x_facades` |
| Required | **Açık** |

---

#### Alan 4 — Yatak Odası Sayısı

| Ayar | Değer |
|------|-------|
| Field Type | **Integer** |
| Field Label | `Yatak Odası Sayısı` |
| Technical Name | `x_bedroom_count` |
| Required | **Açık** |

---

### Grup 2: Mülk Detayları

#### Alan 5 — Mülk Tipi

| Ayar | Değer |
|------|-------|
| Field Type | **Selection** |
| Field Label | `Mülk Tipi` |
| Technical Name | `x_type_of_property` |

**Selection seçenekleri ekle:**
Alan eklenince sağ panelde **+ Add a Value** linki çıkar. Şu seçenekleri ekle:

| Value (Teknik) | Label (Görünen) |
|----------------|-----------------|
| `House` | House |
| `Apartment` | Apartment |
| `Villa` | Villa |
| `Studio` | Studio |

---

#### Alan 6 — Bölge

| Ayar | Değer |
|------|-------|
| Field Type | **Selection** |
| Field Label | `Bölge` |
| Technical Name | `x_region` |

Seçenekler:

| Value | Label |
|-------|-------|
| `Flanders` | Flanders |
| `Wallonia` | Wallonia |
| `Brussels` | Brussels |

---

#### Alan 7 — Posta Kodu

| Ayar | Değer |
|------|-------|
| Field Type | **Integer** |
| Field Label | `Posta Kodu` |
| Technical Name | `x_postal_code` |

---

#### Alan 8 — İnşaat Yılı

| Ayar | Değer |
|------|-------|
| Field Type | **Integer** |
| Field Label | `İnşaat Yılı` |
| Technical Name | `x_construction_year` |

---

#### Alan 9 — Bina Durumu

| Ayar | Değer |
|------|-------|
| Field Type | **Selection** |
| Field Label | `Bina Durumu` |
| Technical Name | `x_state_of_building` |

Seçenekler:

| Value | Label |
|-------|-------|
| `New` | Yeni |
| `Good` | İyi |
| `Fair` | Orta |
| `Poor` | Kötü |
| `Needs Renovation` | Tadilat Gerektirir |

---

#### Alan 10 — Enerji Sınıfı (PEB)

| Ayar | Değer |
|------|-------|
| Field Type | **Selection** |
| Field Label | `Enerji Sınıfı (PEB)` |
| Technical Name | `x_peb` |

Seçenekler:

| Value | Label |
|-------|-------|
| `A++` | A++ |
| `A+` | A+ |
| `A` | A |
| `B` | B |
| `C` | C |
| `D` | D |
| `E` | E |
| `F` | F |
| `G` | G |

---

#### Alan 11 — Isıtma Tipi

| Ayar | Değer |
|------|-------|
| Field Type | **Selection** |
| Field Label | `Isıtma Tipi` |
| Technical Name | `x_heating_type` |

Seçenekler:

| Value | Label |
|-------|-------|
| `Gas` | Doğal Gaz |
| `Electric` | Elektrik |
| `Heat pump` | Isı Pompası |
| `FUEL_OIL` | Fuel Oil |
| `PELLET` | Pelet |

---

### Grup 3: Özellikler (Boolean — Evet/Hayır)

Aşağıdaki alanlar için hepsinde **Field Type = Checkbox (Boolean)** seç.

| Field Label | Technical Name |
|-------------|----------------|
| `Garaj` | `x_garage` |
| `Bahçe` | `x_garden` |
| `Yüzme Havuzu` | `x_swimming_pool` |
| `Teras` | `x_terrace` |
| `Şömine` | `x_fireplace` |
| `Asansör` | `x_lift` |
| `Güneş Paneli` | `x_solar_panels` |

#### Bahçe Alanı (m²) — sadece bahçe varken görünsün

| Ayar | Değer |
|------|-------|
| Field Type | **Decimal (Float)** |
| Field Label | `Bahçe Alanı (m²)` |
| Technical Name | `x_garden_area` |

---

### Grup 4: Sonuç

#### Alan — Tahmini Fiyat

| Ayar | Değer |
|------|-------|
| Field Type | **Decimal (Float)** |
| Field Label | `Tahmini Fiyat (€)` |
| Technical Name | `x_predicted_price` |
| Read-only | **Açık** (kullanıcı elle değiştiremesin) |

**Görsel vurgu için:**
1. Alan üzerine tıkla
2. Sağ panelde **Decoration** veya **Style** sekmesini bul
3. `success` (yeşil) seç — fiyat yeşil kutuda görünsün

---

## B.5 Form Düzenini Ayarla

Studio'da alanları sürükle-bırak yapabilirsin.

**Önerilen düzen:**

```
┌─────────────────────────────────────────────────────────────┐
│   Tahmini Fiyat (€):  [ 0.00                              ] │
├────────────────────────────┬────────────────────────────────┤
│  Zorunlu Bilgiler          │  Mülk Detayları                │
│  ─────────────────         │  ────────────────              │
│  Oda Sayısı      [   ]     │  Mülk Tipi    [▼ House      ] │
│  Yaşam Alanı     [   ]     │  Bölge        [▼ Flanders   ] │
│  Cephe Sayısı    [   ]     │  Posta Kodu   [             ] │
│  Yatak Odası     [   ]     │  İnşaat Yılı  [             ] │
│                            │  Bina Durumu  [▼ Good       ] │
│                            │  Enerji (PEB) [▼ C          ] │
│                            │  Isıtma Tipi  [▼ Gas        ] │
├────────────────────────────┴────────────────────────────────┤
│  Özellikler                                                  │
│  ─────────                                                   │
│  ☐ Garaj    ☐ Bahçe    Bahçe Alanı: [    ] m²               │
│  ☐ Yüzme Havuzu   ☐ Teras   ☐ Şömine                        │
│  ☐ Asansör   ☐ Güneş Paneli                                  │
├─────────────────────────────────────────────────────────────┤
│                  [ Fiyat Tahmin Et ]                         │
└─────────────────────────────────────────────────────────────┘
```

**Grup oluşturmak için:**
1. Form editörde boş bir alana sağ tıkla → **Add a group** (veya üst toolbar'da grup ekle)
2. Grubu sürükle istediğin yere bırak
3. Alanları grubun içine sürükle

**Tahmini Fiyat'ı en üste taşı:** Bu alanı yakala, formun en üstüne sürükle.

**Save:** Sağ üstteki **Save** butonuna tıkla (veya Ctrl+S).

---

## B.6 Automated Action Oluştur (Python API Çağrısı)

Bu adım, "Fiyat Tahmin Et" butonuna basıldığında API'yi çağıran Python kodunu tanımlar.

### Adım adım:

1. Sol üst köşedeki Odoo logosu veya grid ikonuna tıkla → ana menüye dön
2. **Settings** uygulamasını aç
3. Sol menüde **Technical** bölümünü bul

> **Technical görmüyor musun?** Developer mode aktif değil demektir.
> URL'ye `?debug=1` ekle ve tekrar Settings'e git.

4. **Technical** → **Automation** → **Automated Actions**
5. Sağ üstteki **New** butonuna tıkla

### Automated Action formu:

**Üst kısım:**

| Alan | Değer |
|------|-------|
| **Action Name** | `ImmoApp - Fiyat Tahmin Et` |
| **Model** | `ImmoApp` (arama kutusuna `immo` yaz, oluşturduğun modeli seç) |
| **Trigger** | `Based on a timed condition` değil — **`Based on a button in the form view`** seç |
| **Before Update Filter** | Boş bırak |

> Model adı listede görünmüyor mu? Teknik adını dene: `x_immoapp` veya
> Settings → Technical → Models → `x_` ile başlayanları ara.

**Action sekmesi:**

1. `Action To Do` dropdown'undan **Execute Python Code** seç
2. Büyük metin kutusuna şu kodu yapıştır:

```python
import json
import urllib.request
import urllib.error

# ============================================================
# BURAYA KENDİ RENDER URL'İNİ YAZ (sonunda / olmadan)
API_URL = "https://immo-price-api-XXXX.onrender.com/predict"
# ============================================================

for rec in records:
    # Form alanlarından veri topla
    payload = {
        "room_count":        rec.x_room_count or 0,
        "living_area":       float(rec.x_living_area or 0),
        "number_of_facades": rec.x_facades or 2,
        "bedroom_count":     rec.x_bedroom_count or 0,
        "peb":               rec.x_peb or "D",
        "state_of_building": rec.x_state_of_building or "Good",
        "type_of_property":  rec.x_type_of_property or "House",
        "region":            rec.x_region or "Flanders",
        "postal_code":       rec.x_postal_code or 1000,
        "construction_year": rec.x_construction_year or 2000,
        "heating_type":      rec.x_heating_type or "Gas",
        "garage":            bool(rec.x_garage),
        "garden":            bool(rec.x_garden),
        "garden_area":       float(rec.x_garden_area or 0),
        "swimming_pool":     bool(rec.x_swimming_pool),
        "terrace":           bool(rec.x_terrace),
        "fireplace":         bool(rec.x_fireplace),
        "lift":              bool(rec.x_lift),
        "has_solar_panels":  bool(rec.x_solar_panels),
    }

    # JSON'a çevir ve gönder
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        API_URL,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode("utf-8"))

        # Tahmini fiyatı kaydet
        rec.x_predicted_price = result.get("predicted_price", 0.0)

    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise UserError("API Hatasi %d: %s" % (e.code, body))

    except urllib.error.URLError as e:
        raise UserError(
            "API'ye ulasilamiyor: %s\n\n"
            "Render.com servisini uyandirmak icin once tarayicida su adresi ac:\n"
            "%s\n\n"
            "Yanit geldikten sonra tekrar deneyin (30 saniye bekleyin)."
            % (str(e.reason), API_URL.replace("/predict", "/health"))
        )
```

3. **Save** tıkla (sağ üst)

---

## B.7 Butonu Forma Ekle ve Action'a Bağla

1. Ana menüden **Studio** uygulamasına geri dön
2. Sol menüden **ImmoApp** uygulamanı seç (eğer kapandıysa)
3. Form editörü tekrar açılır

### Buton ekleme:

**Yöntem A — Header butonu (önerilen):**
1. Formun en üstündeki başlık alanına bak
2. `+ Add a button` veya `Add to header` seçeneğine tıkla
3. Buton formu açılır:

| Alan | Değer |
|------|-------|
| **Button Label** | `Fiyat Tahmin Et` |
| **Button Type** | `Object` |
| **Action** | Dropdown aç → `ImmoApp - Fiyat Tahmin Et` seç |
| **Class / Style** | `btn-success` (yeşil buton) |

4. **Confirm** veya **OK** tıkla

**Yöntem B — Form içi buton:**
1. Alanlar arasında bir yere sağ tıkla → **Add a button**
2. Aynı ayarları yap

### Save:
1. Sağ üstteki **Save** butonuna tıkla
2. Sayfayı yenile (F5)

---

## B.8 İlk Test

1. Sol üst köşedeki grid ikonuna tıkla → ana menüye dön
2. **ImmoApp** uygulamasını aç (listede görünmeli)
3. **New** butonuna tıkla
4. Formu doldur:

```
Oda Sayısı:      5
Yaşam Alanı:     150
Cephe Sayısı:    2
Yatak Odası:     3
Mülk Tipi:       House
Bölge:           Flanders
Posta Kodu:      9000
İnşaat Yılı:     1990
Bina Durumu:     Good
Enerji Sınıfı:   C
Garaj:           ✓ (işaretle)
```

5. **Fiyat Tahmin Et** butonuna tıkla
6. Birkaç saniye sonra **Tahmini Fiyat (€)** alanında değer görünmeli

**Beklenen sonuç:** yaklaşık 280.000 – 350.000 EUR

---

# BÖLÜM C — Sorun Giderme (Odoo Studio)

## C.1 Buton tıklandığında hiçbir şey olmuyor

**Kontrol listesi:**
1. Automated Action'ın doğru modele bağlı olduğunu doğrula
   → Settings → Technical → Automated Actions → action'ı aç → **Model** alanına bak
2. Butona bağlı action doğru mu?
   → Studio → formda butona tıkla → sağ panelde **Action** alanına bak
3. Sayfayı yenile ve tekrar dene

## C.2 `UserError: API'ye ulaşılamıyor`

Render.com servisi uyku modunda.

**Çözüm:**
1. Yeni bir tarayıcı sekmesinde Render URL'nize `/health` ekleyerek aç:
   `https://immo-price-api-XXXX.onrender.com/health`
2. Yanıt gelene kadar bekle (10–30 saniye)
3. `{"status": "ok"}` görününce Odoo'ya dön ve tekrar dene

## C.3 `UserError: API Hatası 400`

Eksik veya yanlış formatlı veri gönderildi.

**Kontrol:** 4 zorunlu alan dolu mu?
- `x_room_count` > 0
- `x_living_area` > 0
- `x_facades` 1-4 arası
- `x_bedroom_count` > 0

## C.4 `x_predicted_price` alanı görünmüyor / güncellenmiyor

**Sebep:** Alan read-only olarak tanımlandıysa API güncellerse bile UI'da göstermeyebilir.

**Çözüm:**
1. Studio → ilgili alana tıkla → **Read Only** toggle'ı **kapat**
2. API güncelledikten sonra alan dolacak — sonra tekrar read-only yap
3. Alternatif: computed field yerine normal Float field kullan

## C.5 Alan adları eşleşmiyor (Python'da `AttributeError`)

Python kodunda `rec.x_room_count` yazıyorsun ama Odoo'da alan adı farklı olabilir.

**Alan adını doğrulama:**
1. Settings → Technical → Fields
2. Model = ImmoApp filtrele
3. Her alanın **Field Name** sütununa bak
4. Python kodunda bu ismi kullan

## C.6 CORS hatası (tarayıcı konsolunda)

Odoo, tarayıcı üzerinden API çağırıyor ve CORS hatası alabilir.

**Çözüm:** `immo_api/app.py` dosyasında `CORS(app)` satırı var mı kontrol et.
Varsa ve hata devam ediyorsa Render'da servisi yeniden deploy et.

---

# BÖLÜM D — Gelecek: Gerçek Veriyle Model Eğitimi

> **Bu bölüm patron onayından sonra yapılacak.**

## D.1 Immoweb Scraper Kurulumu

```bash
cd immo_scraper
pip install -r requirements.txt
playwright install chromium
```

## D.2 Küçük Test (5 Sayfa)

```bash
python run.py --pages 5 --output ../data/raw_listings.csv
```

Yaklaşık 150 listing gelir. CSV'yi aç, veri doğru mu kontrol et.

## D.3 Tam Scrape (~12.000 Listing)

```bash
# Gece başlat, 4-8 saat sürer
python run.py --pages 200 --output ../data/raw_listings.csv
```

## D.4 Sorun Giderme — Scraper

| Sorun | Çözüm |
|-------|-------|
| Tarayıcı açılıp kapanıyor, listing gelmiyor | Site anti-bot sistemini tetikledi. `--no-headless` ekle ve CAPTCHA'yı manuel geç |
| Çok yavaş | Normal — site gecikme ekleniyor. Sabah gidip sonucu al |
| `playwright install` hatası | `pip install playwright` sonra `playwright install --with-deps chromium` |

## D.5 Veri Temizleme (Notebook 01)

```bash
pip install jupyter
cd notebooks
jupyter notebook
```

`01_eda_cleaning.ipynb` dosyasını aç, hücreleri sırayla çalıştır.

**Çıktı:** `data/processed.csv`

## D.6 Model Eğitimi (Notebook 02)

`02_model_training.ipynb` dosyasını aç, hücreleri sırayla çalıştır.

**Hedef metrikler:**
- R² > 0.80
- MAE < 50.000 EUR

**Çıktı:** `models/model.pkl`, `models/model_metadata.json`

## D.7 Yeni Modeli API'ye Koy

```bash
# Windows
copy models\model.pkl immo_api\models\model.pkl
copy models\model_metadata.json immo_api\models\model_metadata.json

git add immo_api/models/
git commit -m "update: retrained model with real Immoweb data"
git push
```

Render.com, GitHub'a push yapınca otomatik olarak yeniden deploy eder (~2 dakika).

---

# BÖLÜM E — Hızlı Başvuru

## Komutlar

```bash
# API yerel test
cd immo_api
python app.py
# Çalışınca: http://localhost:5000/health

# Tahmin test (PowerShell)
Invoke-RestMethod -Uri http://localhost:5000/predict `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"room_count":5,"living_area":150,"number_of_facades":2,"bedroom_count":3,"region":"Flanders","peb":"C","postal_code":9000}'

# Tahmin test (curl)
curl -X POST http://localhost:5000/predict \
  -H "Content-Type: application/json" \
  -d "{\"room_count\":5,\"living_area\":150,\"number_of_facades\":2,\"bedroom_count\":3,\"region\":\"Flanders\",\"peb\":\"C\",\"postal_code\":9000}"
```

## Demo Model Performansı

Şu an kullanılan **demo model** (sentetik verilerle eğitilmiş):
- R² = 0.96
- MAE ≈ 22.000 EUR
- Gerçek Immoweb verisiyle eğitilmediği için tahminler yön olarak doğru ama kesin değil
- Demo için patrona göstermek yeterli — gerçek veriyle R²≥0.80 hedefliyoruz

## API Endpoint Referansı

| Endpoint | Metod | Açıklama |
|----------|-------|----------|
| `/health` | GET | Model durumu + R², MAE |
| `/predict` | POST | Fiyat tahmini |
| `/features` | GET | Feature listesi + kategorik değerler |

## POST /predict — Zorunlu Alanlar

| Alan | Tip | Açıklama |
|------|-----|----------|
| `room_count` | integer | Toplam oda sayısı |
| `living_area` | float | Yaşam alanı (m²) |
| `number_of_facades` | integer | Cephe sayısı (1-4) |
| `bedroom_count` | integer | Yatak odası sayısı |

## POST /predict — Opsiyonel Alanlar

| Alan | Tip | Varsayılan | Kabul Edilen Değerler |
|------|-----|-----------|----------------------|
| `peb` | string | `"D"` | A++ A+ A B C D E F G |
| `state_of_building` | string | `"Good"` | New / Good / Fair / Poor / Needs Renovation |
| `type_of_property` | string | `"House"` | House / Apartment / Villa / Studio |
| `region` | string | `"Flanders"` | Flanders / Wallonia / Brussels |
| `heating_type` | string | `"Gas"` | Gas / Electric / Heat pump |
| `postal_code` | integer | `1000` | Belçika posta kodu |
| `construction_year` | integer | `2000` | 1800–2025 |
| `garage` | boolean | `false` | true / false |
| `garden` | boolean | `false` | true / false |
| `garden_area` | float | `0` | m² |
| `swimming_pool` | boolean | `false` | true / false |
| `terrace` | boolean | `false` | true / false |
| `fireplace` | boolean | `false` | true / false |
| `lift` | boolean | `false` | true / false |
| `has_solar_panels` | boolean | `false` | true / false |
