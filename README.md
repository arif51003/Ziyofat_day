# Ziyofat Day

Kichik va o'rta restoran/kafelar uchun **bulutga asoslangan boshqaruv tizimi (Restaurant POS)**.
Stol, buyurtma, oshxona ish jarayoni, kassa va ombor nazoratini bitta tizimda birlashtiradi.

Backend: **FastAPI + PostgreSQL + SQLAlchemy 2.0**
Frontend: **Vanilla JS SPA** (build vositasisiz, to'g'ridan-to'g'ri brauzerda ishlaydi)
Admin panel: **Starlette-Admin** (`/admin`)

---

## Mundarija

- [Muammo va yechim](#muammo-va-yechim)
- [Asosiy imkoniyatlar](#asosiy-imkoniyatlar)
- [Arxitektura](#arxitektura)
- [Foydalanuvchi rollari](#foydalanuvchi-rollari)
- [Loyihani ishga tushirish](#loyihani-ishga-tushirish)
- [Muhit o'zgaruvchilari (.env)](#muhit-ozgaruvchilari-env)
- [Ma'lumotlar bazasi va migratsiyalar](#malumotlar-bazasi-va-migratsiyalar)
- [Demo ma'lumotlar bilan to'ldirish (seed)](#demo-malumotlar-bilan-toldirish-seed)
- [Restoran qo'shish (faqat platforma egasi)](#restoran-qoshish-faqat-platforma-egasi)
- [Qurilmalar va kirish xavfsizligi](#qurilmalar-va-kirish-xavfsizligi)
- [API endpointlar](#api-endpointlar)
- [Buyurtma workflow](#buyurtma-workflow)
- [Loyiha tuzilishi](#loyiha-tuzilishi)
- [Ishlab chiqish (dev) buyruqlari](#ishlab-chiqish-dev-buyruqlari)
- [Xavfsizlik eslatmalari](#xavfsizlik-eslatmalari)

---

## Muammo va yechim

O'zbekistondagi ko'plab restoran va kafelarda buyurtmalar qog'ozda yoki og'zaki uzatiladi. Bu quyidagilarga olib keladi:

- Buyurtma chalkashuvi va yo'qolishi
- Kassada nazorat yo'qligi, hisob-kitobdagi xatolar
- Ombordagi mahsulot sarfini kuzatib bo'lmasligi
- Kim nima qilganini bilib bo'lmasligi (audit yo'qligi)

**Ziyofat Day** — ofitsiant stolni ochishidan, oshxona tayyorlashidan, kassa to'lovni yopishigacha bo'lgan butun jarayonni raqamlashtiradi va har bir harakatni tizimda qayd etadi.

## Asosiy imkoniyatlar

- 🍽️ **Stol boshqaruvi** — bo'sh / band / rezerv holatlari
- 🧾 **Buyurtma qabul qilish** — menyu, variantlar (o'lcham/tur), izohlar
- 👨‍🍳 **Oshxona workflow** — yangi → tayyorlanmoqda → tayyor → mijozga berildi
- 📦 **Ombor nazorati** — retsept asosida ingredientlar avtomatik ayiriladi, yetarli bo'lmasa buyurtma yuborilmaydi
- 💳 **Kassa va to'lov** — qisman to'lov, aralash to'lov usuli, chek chiqarish
- 🔐 **Rolga asoslangan kirish** — JWT token, har bir rol faqat o'ziga tegishli amallarni bajaradi
- 🖥️ **Admin panel** — menyu, xodimlar, stollar, hisobotlarni boshqarish (Starlette-Admin)
- 📊 **To'liq kuzatuv** — har bir order-item bosqichi vaqti bilan saqlanadi (`sent_at`, `ready_at`, `served_at`)

## Arxitektura

```
┌─────────────┐      HTTP/JSON       ┌───────────────────┐
│  Frontend   │ ───────────────────▶ │   FastAPI backend  │
│  (SPA, JS)  │ ◀─────────────────── │   app/             │
└─────────────┘     JWT Bearer        └─────────┬──────────┘
                                                 │
                                     ┌───────────┼────────────┐
                                     ▼           ▼            ▼
                               PostgreSQL   Starlette-Admin  media_uploads/
                               (SQLAlchemy)   (/admin)        (rasm fayllar)
```

- **Autentifikatsiya**: `POST /auth/login/` orqali `access_token` va `refresh_token` (JWT) olinadi. Har bir so'rov `Authorization: Bearer <token>` headeri bilan yuboriladi.
- **Ro'yxatdan o'tkazish**: yangi xodim faqat admin tomonidan (`/auth/user-create`, admin tokeni bilan) yaratiladi — mijozlar ro'yxatdan o'tmaydi.
- **Frontend** backenddan mustaqil, `frontend/js/api.js` ichidagi `API_BASE` orqali backend manziliga ulanadi.

## Foydalanuvchi rollari

Rollar ierarxiyasi: **platforma egasi → restoran egasi → admin (menejer) → xodimlar**. Har kim faqat o'zidan **pastdagi** rollarni yaratadi, ko'radi va boshqaradi; o'z rolini o'zgartira yoki o'zini bloklay olmaydi (rol mantig'i: `app/roles.py`).

| Rol | Kim yaratadi | Imkoniyatlari |
|---|---|---|
| **Platforma egasi** | `scripts/create_platform_owner.py` | Restoranlar va obuna; restoran **egalarini** yaratish, parolini tiklash, bloklash. Restoranning ichki ma'lumotlarini ko'rmaydi |
| **Restoran egasi** (`owner`) | Platforma egasi (restoran bilan birga). Har restoranda **bitta** | Restorandagi hamma narsa: **daromad/foyda hisoboti**, kirishlar jurnali, **adminlarni** qo'shish/o'zgartirish/bloklash, xodimlar, menyu, ombor, qurilmalar |
| **Admin / menejer** (`admin`) | Restoran egasi | Menyu, stol, ombor, qurilmalar; faqat **ofitsiant, oshxona, kassir**larni boshqaradi. Foyda hisobotini, jurnalni, egani va boshqa adminlarni ko'rmaydi |
| **Ofitsiant (waiter)** | Ega yoki admin | Stol ochish, buyurtma yozish va oshxonaga yuborish, tayyor taomni mijozga berish, o'z buyurtmalarini ko'rish va qidirish |
| **Oshxona (kitchen)** | Ega yoki admin | Oshxona navbatini ko'radi, tayyorlashni boshlaydi va tayyor deb belgilaydi |
| **Kassir (cashier)** | Ega yoki admin | To'lanmagan/to'langan buyurtmalar, to'lov qabul qilish, buyurtmani yopish, chek chiqarish |

Ega va admin istalgan joydan kiradi; ofitsiant, oshxona va kassir faqat faollashtirilgan qurilmadan. Kimningdir roli yoki paroli o'zgarsa, uning eski sessiyalari darhol yopiladi.

## Loyihani ishga tushirish

### Talablar

- Python **3.12+**
- PostgreSQL (mahalliy yoki masofaviy server)
- [uv](https://docs.astral.sh/uv/) paket menejeri (tavsiya etiladi) yoki `pip`

### 1. Repositoryni klonlash va bog'liqliklarni o'rnatish

```bash
git clone <repo-url> ziyofat-day
cd ziyofat-day
uv sync
```

`uv` yo'q bo'lsa, oddiy `venv` + `pip` bilan ham o'rnatish mumkin:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e .
```

### 2. `.env` faylini sozlash

```bash
cp .env.exam .env
```

`.env` faylini o'zingizning ma'lumotlaringiz bilan to'ldiring (pastdagi bo'limga qarang).

### 3. Ma'lumotlar bazasini tayyorlash

```bash
# PostgreSQLda bo'sh baza yarating (agar mavjud bo'lmasa)
createdb ziyofat_day

# Migratsiyalarni qo'llash
uv run alembic upgrade head
```

### 4. Serverni ishga tushirish

```bash
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Yoki backend va frontendni birgalikda ishga tushirish uchun:

```bash
./run.sh
```

Bu skript backendni `http://127.0.0.1:8000` da, frontendni esa (static server orqali) `http://127.0.0.1:3000` da ko'taradi.

> **Eslatma:** Agar frontend va backend bir xil portda (`8000`) ishlatilsa, `app/main.py` allaqachon `frontend/` papkasini SPA sifatida serve qilishga sozlangan — alohida frontend serverga ehtiyoj qolmaydi.

Ishga tushgach:
- API hujjatlari: `http://127.0.0.1:8000/docs`
- Restoran admin paneli: `http://127.0.0.1:8000/admin`
- Platforma paneli: `http://127.0.0.1:8000<PLATFORM_ADMIN_PATH>` (`.env` dagi maxfiy manzil)

## Muhit o'zgaruvchilari (.env)

| O'zgaruvchi | Tavsif | Misol |
|---|---|---|
| `PROJECT_NAME` | Loyiha nomi | `Ziyofat Day` |
| `DEBUG` | Debug rejimi | `true` / `false` |
| `SECRET_KEY` | JWT imzolash uchun maxfiy kalit (production'da uzun, tasodifiy qiymat bo'lishi shart) | `openssl rand -hex 32` bilan generatsiya qiling |
| `DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT` / `DB_NAME` | PostgreSQL ulanish ma'lumotlari | `postgres` / `***` / `localhost` / `5432` / `ziyofat_day` |
| `PLATFORM_ADMIN_PATH` | Platforma egasining admin paneli manzili. Hech qayerda ko'rsatilmaydi — o'zingiz tanlagan, taxmin qilib bo'lmaydigan yo'l qo'ying (parolning o'rnini bosmaydi) | `/arif_7f3k9q` (standart: `/platform`) |
| `ALLOW_PUBLIC_REGISTRATION` | Har kim `/register` orqali restoran ocha oladimi (ixtiyoriy) | `false` (standart) |

`app/config.py` da qo'shimcha standart qiymatlar mavjud: `ACCESS_TOKEN_EXPIRE_MINUTES=30`, `REFRESH_TOKEN_EXPIRE_DAYS=7`, `ALGORITHM=HS256`.

**Muhim:** `.env` fayli hech qachon repositoryga qo'shilmasin (`.gitignore` da allaqachon istisno qilingan).

## Ma'lumotlar bazasi va migratsiyalar

Loyiha **Alembic** orqali migratsiyalarni boshqaradi.

```bash
# Joriy holatga yangilash
uv run alembic upgrade head

# Model o'zgarishidan keyin yangi migratsiya yaratish
uv run alembic revision --autogenerate -m "tavsif"

# Bir qadam orqaga qaytarish
uv run alembic downgrade -1
```

Asosiy jadvallar: `users`, `dining_table`, `menu_category`, `menu_item`, `menu_item_variant`, `orders`, `order_item`, `payment`, `audit_log`, `ingredients`, `menu_ingredient`, `ingredient_stock`, `stock_movements`, `media`.

## Demo ma'lumotlar bilan to'ldirish (seed)

`scripts/seed_data.py` bir nechta to'liq to'ldirilgan test restoranini qo'shadi:

```bash
uv run python scripts/seed_data.py          # yangi restoranlarni qo'shadi, mavjudlariga tegmaydi
uv run python scripts/seed_data.py --wipe   # DIQQAT: barcha restoranlarni o'chirib, qaytadan yaratadi
```

Odatiy rejimda kodi bazada bor restoran o'tkazib yuboriladi, shuning uchun skriptni qayta ishga tushirish xavfsiz. `--wipe` platforma egasi hisob(lar)idan boshqa hamma narsani (restoranlar, xodimlar, qurilmalar, buyurtmalar) o'chiradi va tasdiq so'raydi (`--yes` bilan so'ramaydi). Production bazada `--wipe` ni hech qachon ishlatmang.

| Kod | Restoran | Obuna | Menyu | Xodimlar (ofitsiant / oshxona / kassir) |
|---|---|---|---|---|
| `ziyofat` | Ziyofat Milliy Taomlar | faol, 1 yil | 24 taom, 6 kategoriya | aziz, malika, javlon / botir, dilnoza / shahnoza, otabek |
| `lazzat` | Lazzat Fast-Food | trial, 10 kun | 14 taom (fast-food, salat, ichimlik, shirinlik) | sherzod, madina / rustam / gulnora |
| `bahor` | Bahor Choyxonasi | faol, 3 oy | 17 taom (sho'rva, issiq taom, salat, ichimlik) | farrux, sevara / ulug'bek, lola / anvar |
| `oqsaroy` | Oqsaroy Restorani | **muddati tugagan** — kirish rad etilishini sinash uchun | 24 taom | akmal / hasan / dilshod |

Har restoranda:

- `admin` — restoran egasi, `menejer` — admin. Login restoran ichida yagona, shuning uchun har restoranda ular bor; kirishda restoran kodi beriladi. Parol: `<login>123` (masalan `admin` / `admin123`).
- Stollar (biri rezerv), retseptli menyu va variantlar, ombor (kirim va kunlik sarf harakatlari; `Pishloq` va `Limon` minimal qoldiqdan past).
- Oxirgi 12–45 kunlik yopilgan va to'langan buyurtmalar (ba'zilari aralash to'lov bilan) — daromad/foyda hisoboti uchun.
- Hozir faol buyurtmalar: oshxonada (yangi, pishmoqda, tayyor ichimlik), qisman to'langan, oshxonaga hali yuborilmagan ochiq buyurtma.
- Uzoq vaqt kirmagan bitta ofitsiant ("Xodimlar faolligi" hisobotida sariq) va kirishlar jurnali.

Ma'lumotlar har safar bir xil chiqadi (tasodifiy generator restoran kodi bilan boshlanadi).

## Restoran qo'shish (faqat platforma egasi)

Yangi restoranlarni **faqat platforma egasi** qo'shadi — istalgan odam o'zi restoran ochib olmasligi uchun ochiq ro'yxatdan o'tish standart holatda o'chiq (`ALLOW_PUBLIC_REGISTRATION=false`).

1. Platforma egasi hisobini bir marta yarating:

   ```bash
   uv run python scripts/create_platform_owner.py <login> <parol>
   ```

2. Platforma paneliga (`.env` dagi `PLATFORM_ADMIN_PATH`, masalan `/arif_7f3k9q`) shu login bilan kiring → **Restaurant** → **New**. Formada restoran nomi, kodi (`coffee-lux` kabi), obuna holati va **restoran egasi** (login, parol, ism) kiritiladi. Saqlanganda restoran va egasining hisobi birga yaratiladi; `trial` uchun tugash sanasi berilmasa 14 kun qo'yiladi.
3. Restoran kodi, login va parolni restoran egasiga bering. U o'z planshet/kassasida **"Qurilmani faollashtirish"** qiladi, so'ng `/admin` da menejer(admin)lar, xodimlar, stollar, menyu va omborni kiritadi.
4. Obunani shu bo'limda boshqarasiz: `trial` → `active` (to'lovdan keyin), `expired`, `suspended`, tugash sanalari, `is_active`. Obuna tugasa restoranning barcha xodimlari tizimdan chiqariladi.

Platforma panelida faqat ikki bo'lim bor (platforma egasi `/admin` ga kira olmaydi, restoran egalari esa platforma paneliga):

- **Restaurant** — restoranlar, obuna holati va muddatlari;
- **Users** — faqat **restoran egalari** (yangi ega qo'shish — restoranni tanlash shart, parolini tiklash, bloklash; har restoranda bitta ega bo'ladi, almashtirish uchun eskisini "o'chirilgan" deb belgilang).

Restoranning ichki ma'lumotlari — buyurtmalar, to'lovlar, menyu, ombor, ofitsiant/oshxona/kassirlar, qurilmalar, kirishlar jurnali — platforma egasiga umuman ko'rinmaydi va uni faqat o'sha restoran admini boshqaradi.

Restoran egasi va admin `/admin` login formasida **restoran kodi**, login va parolni kiritadi. SPA orqali kirganlar o'z paneliga qayta login qilmasdan o'tadi (platforma egasi — platforma paneliga, restoran egasi/admini — `/admin` ga). Kim nimani boshqarishi — [Foydalanuvchi rollari](#foydalanuvchi-rollari) bo'limida.

**Demo:** seed skriptidan keyin "Qurilmani faollashtirish" (restoran kodi `ziyofat`, `admin` / `admin123`), so'ng xodimlar faqat login va parol bilan kiradi.

> Ochiq ro'yxatdan o'tish kerak bo'lsa (masalan, SaaS sifatida), `.env` ga `ALLOW_PUBLIC_REGISTRATION=true` yozing — login sahifasida "Ro'yxatdan o'ting" havolasi paydo bo'ladi.

## Qurilmalar va kirish xavfsizligi

Xodim restoran kodini yozmaydi — restoran **qurilmaga** bog'langan:

1. Restoran admini planshet yoki kassa kompyuterida **bir marta** "Qurilmani faollashtirish" qiladi (restoran kodi + admin login/parol + qurilma nomi). Qurilma maxfiy token oladi (`localStorage`, serverda faqat SHA-256 xeshi saqlanadi) va har so'rovda `X-Device-Token` header'ida yuboradi.
2. Shundan keyin login ekranida restoran nomi ko'rinadi, xodimlar faqat **login va parol** kiritadi.
3. **Ofitsiant, oshxona va kassir faqat faollashtirilgan qurilmadan kira oladi.** Ishdan ketgan xodim restoran kodini bilsa ham, uydan yoki boshqa restoran qurilmasidan eski joyiga kira olmaydi.
4. **Admin va platforma egasi** istalgan joydan (telefon, uy) restoran kodi bilan kira oladi.

Sessiyalar darhol bekor bo'ladigan holatlar:

| Holat | Natija |
|---|---|
| Admin xodimni **faol emas** yoki **o'chirilgan** qiladi | Xodimning barcha sessiyalari keyingi so'rovdayoq yopiladi |
| Parol o'zgartiriladi (xodimning o'zi yoki admin) | `token_version` oshadi, boshqa barcha qurilmalardagi sessiyalar yopiladi |
| Admin qurilmani `/admin` → **Qurilmalar** bo'limida o'chiradi | Shu qurilmadagi xodim sessiyalari yopiladi, qurilma qayta faollashtirilishi kerak |

Nazorat:

- Admin bosh sahifasida **"Xodimlar va qurilmalar"** jadvali: har xodimning oxirgi kirishi (`last_login_at`); 30 kundan beri kirmagan faol xodimlar sariq rangda ko'rsatiladi.
- Har bir kirish, muvaffaqiyatsiz urinish, parol o'zgarishi va qurilma faollashtirilishi `audit_log` ga yoziladi (IP va qurilma bilan). Jurnalni `/admin` → Audit Log'da ko'rish mumkin, uni o'zgartirib yoki o'chirib bo'lmaydi.
- Har bir xodim o'z parolini sahifa tepasidagi **"Parol"** tugmasi orqali almashtira oladi.

## API endpointlar

Barcha endpointlar `/docs` (Swagger UI) orqali interaktiv ko'rinadi. Qisqacha xarita:

### Auth — `/auth`
| Metod | Yo'l | Tavsif | Ruxsat |
|---|---|---|---|
| POST | `/auth/login/` | Login: qurilmadan (`X-Device-Token`) login+parol; yoki admin restoran kodi bilan | Ochiq |
| POST | `/auth/refresh/` | Access tokenni yangilash | Refresh token |
| POST | `/auth/register-restaurant` | Yangi restoran + birinchi admin (trial) + shu qurilmani faollashtirish | Faqat `ALLOW_PUBLIC_REGISTRATION=true` bo'lsa |
| GET | `/auth/public-config` | Ochiq sozlamalar (ro'yxatdan o'tish yoqilganmi) | Ochiq |
| POST | `/auth/device/activate` | Qurilmani restoranga faollashtirish, `device_token` qaytaradi | Restoran admini login/paroli |
| GET | `/auth/device/info` | Qurilma va restoran nomi (`X-Device-Token`) | Qurilma |
| POST | `/auth/logout` | Chiqish: access va (body'da berilsa) refresh token bekor qilinadi | Login qilingan |
| POST | `/auth/user-create` | Yangi foydalanuvchi: ega — admin va xodim, admin — faqat xodim | Ega yoki admin |

### User — `/user`
| Metod | Yo'l | Tavsif |
|---|---|---|
| GET | `/user/profile/` | O'z profilini ko'rish |
| PATCH | `/user/profile/update` | Profilni (ism, avatar) tahrirlash |
| POST | `/user/change-password` | O'z parolini almashtirish (boshqa sessiyalar yopiladi) |

### Waiter — `/waiter`
| Metod | Yo'l | Tavsif |
|---|---|---|
| GET | `/waiter/menu` | To'liq menyuni olish |
| GET | `/waiter/tables/free` | Bo'sh stollar ro'yxati |
| POST | `/waiter/orders/open` | Stol uchun yangi buyurtma ochish |
| GET | `/waiter/orders/my-active` | O'zining aktiv buyurtmalari |
| GET | `/waiter/orders/search?q=` | Buyurtmalarni ID, stol raqami yoki taom nomi bo'yicha qidirish |
| GET | `/waiter/orders/{id}` | Buyurtma tafsiloti |
| POST | `/waiter/orders/{id}/items` | Buyurtmaga item qo'shish |
| PATCH | `/waiter/orders/{id}/items/{item_id}` | Item miqdori/izohini o'zgartirish |
| DELETE | `/waiter/orders/{id}/items/{item_id}` | Itemni o'chirish |
| POST | `/waiter/orders/{id}/submit` | Buyurtmani oshxonaga yuborish (ombordan ayiriladi) |
| POST | `/waiter/orders/{id}/items/{item_id}/serve` | Tayyor taomni mijozga berilgan deb belgilash |
| POST | `/waiter/orders/{id}/cancel` | Hali yuborilmagan (open) buyurtmani bekor qilish, stolni bo'shatish |

### Kitchen — `/kitchen`
| Metod | Yo'l | Tavsif |
|---|---|---|
| GET | `/kitchen/order-items/queue` | Tayyorlanishi kerak bo'lgan itemlar navbati |
| GET | `/kitchen/orders/{id}` | Buyurtma bo'yicha oshxona ko'rinishi |
| POST | `/kitchen/order-items/{id}/start` | Tayyorlashni boshlash |
| POST | `/kitchen/order-items/{id}/ready` | Tayyor deb belgilash |

### Cashier — `/cashier`
| Metod | Yo'l | Tavsif |
|---|---|---|
| GET | `/cashier/orders/unpaid` | To'lanmagan buyurtmalar |
| GET | `/cashier/orders/paid` | To'langan (yopilgan) buyurtmalar |
| GET | `/cashier/orders/{id}/summary` | Buyurtma bo'yicha to'liq hisob |
| POST | `/cashier/orders/{id}/pay` | To'lov qabul qilish (qisman/to'liq) |
| POST | `/cashier/orders/{id}/close` | Buyurtmani yopish (to'liq to'langanda) |

### Reports — `/reports` (restoran egasi / admin)
| Metod | Yo'l | Tavsif |
|---|---|---|
| GET | `/reports/revenue?period=daily\|monthly&days=30` | Daromad, tannarx va foyda — **faqat restoran egasi** |
| GET | `/reports/staff-activity?days=30` | Xodimlarning oxirgi kirishi va qurilmalar (admin faqat xodimlarni ko'radi) |

## Buyurtma workflow

```
Stol bo'sh ──▶ Ofitsiant stol ochadi (open) ──▶ Itemlar qo'shiladi (new)
                                                          │
                                                 Oshxonaga yuboriladi (submit)
                                                 → ombordan ingredient ayiriladi
                                                          │
                                                          ▼
                                          Order: submitted  |  Item: sent
                                                          │
                                        Oshxona: tayyorlashni boshlaydi (preparing)
                                                          │
                                        Oshxona: tayyor deb belgilaydi (ready)
                                                          │
                                     Ofitsiant: mijozga beradi (served)
                                                          │
                                     Kassir: to'lovni qabul qiladi (pay)
                                                          │
                                     Kassir: buyurtmani yopadi (close)
                                                          │
                                                          ▼
                                                  Stol yana bo'sh bo'ladi
```

Bitta buyurtmaga bir nechta marta item qo'shish mumkin — har safar `submit` chaqirilganda faqat `new` holatdagi itemlar oshxonaga yuboriladi, avval yuborilganlari qayta yuborilmaydi.

Qo'shimcha qoidalar:

- **Ichimliklar** va **Shirinliklar** stansiyasidagi taomlar oshxonadan o'tmaydi: `submit` paytida ular darhol `ready` bo'ladi va ofitsiant ularni to'g'ridan-to'g'ri mijozga beradi (`app/constants.py` → `NON_KITCHEN_STATIONS`).
- Kassa faqat oshxonaga **yuborilgan** itemlar uchun hisob qiladi. Buyurtmada yuborilmagan (`new`) item bo'lsa, uni yopib bo'lmaydi.
- Har bir itemning tannarxi oshxonaga yuborilgan paytda `order_item.unit_cost` ga yozib qo'yiladi. Keyin ingredient narxi o'zgarsa ham o'tgan davr hisobotidagi tannarx va foyda o'zgarmaydi.
- Oshxonaga hech narsa yuborilmagan (`open`) buyurtmani ofitsiant bekor qila oladi (`cancelled`), stol bo'shaydi.
- Stol ochish, ombordan ayirish va to'lov qatorlari bloklanadi (`SELECT ... FOR UPDATE`), shuning uchun parallel so'rovlar ombordan ortiqcha ayira olmaydi, ortiqcha to'lov ham o'tmaydi.

## Loyiha tuzilishi

```
app/
├── admin/            # Starlette-Admin panel (auth provider, view'lar)
├── middleware/        # Qo'shimcha middleware'lar
├── routers/           # API endpointlar (auth, user, waiter, kitchen, cashier)
├── schemas/           # Pydantic request/response modellari
├── config.py           # Muhit sozlamalari (pydantic-settings)
├── database.py         # SQLAlchemy engine, session, Base
├── dependencies.py    # JWT auth va rolga asoslangan dependency'lar
├── models.py            # SQLAlchemy ORM modellari
├── main.py               # FastAPI app, routerlar, statik fayllar
└── utils.py               # Parol hash, JWT generatsiya/dekod

frontend/
├── css/                 # Dizayn tizimi (index.css, panels.css)
├── js/
│   ├── api.js            # Backend bilan so'rov qatlami
│   ├── app.js            # SPA router va rolga qarab dashboard tanlash
│   ├── store.js          # localStorage asosidagi holat va toast xabarlar
│   └── pages/            # login, waiter, kitchen, cashier sahifalari
└── index.html

migrations/             # Alembic migratsiyalari
media_uploads/          # Yuklangan rasm fayllar (avatar, menyu rasmlari)
```

## Ishlab chiqish (dev) buyruqlari

```bash
# Linter
uv run ruff check .

# Avtomatik tuzatish
uv run ruff check --fix .

# Migratsiya yaratish (model o'zgargandan keyin)
uv run alembic revision --autogenerate -m "tavsif"

# Serverni qayta yuklash rejimida ishga tushirish
uv run uvicorn app.main:app --reload
```

## Xavfsizlik eslatmalari

- `SECRET_KEY` va `.env` fayli hech qachon versiya nazoratiga qo'shilmasligi kerak.
- Admin panel cookie orqali ishlaydi; so'rov HTTPS orqali kelsa cookie `Secure` bo'ladi. Production'da albatta **HTTPS** ishlating (reverse proxy ortida bo'lsa uvicorn'ni `--proxy-headers` bilan ishga tushiring).
- Login xatosida foydalanuvchi bor-yo'qligi oshkor qilinmaydi; logout qilingan tokenlar (SHA-256 xeshi) qora ro'yxatda saqlanadi.
- Frontend serverdan kelgan har qanday matnni `escapeHtml` orqali chiqaradi (XSS himoyasi).
- Har bir yangi xodim faqat admin tomonidan, admin JWT tokeni bilan yaratiladi (`/auth/user-create`).

---

## Litsenziya

Ushbu loyiha [MIT License](LICENSE) asosida tarqatiladi.
