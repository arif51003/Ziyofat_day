# Render.com + Neon (bepul, kartasiz) joylashtirish

- **Neon.tech**: bepul PostgreSQL baza. Muddati tugamaydi.
- **Render.com**: ilova. GitHub'dagi `main` branch'dan `Dockerfile` orqali avtomatik quriladi.

## Bepul tarifning cheklovlari

- 15 daqiqa hech kim kirmasa, server uxlab qoladi. Keyingi birinchi kirish taxminan 1 daqiqa ochiladi.
- Server uxlaganda yoki qayta yuklanganda uning diski tozalanadi:
  - admin paneldan **yuklangan rasmlar yo'qoladi**;
  - demo restoranning taom rasmlari obrazning o'zida turadi, ular yo'qolmaydi;
  - baza (Neon) to'liq saqlanadi.
- Render free'da Shell yo'q. Shuning uchun platforma egasini yaratish kabi skriptlarni o'z kompyuteringizdan, Neon bazasiga ulanib ishga tushirasiz (3-qadam).

---

## 1. Neon'da baza yaratish

1. https://neon.tech saytiga kiring va **Sign up → Continue with GitHub** ni tanlang.
2. **Create project** ni bosing:
   - Postgres versiyasi: 16 yoki 17;
   - Region: *AWS Europe Central (Frankfurt)*. Bu Render'ning Frankfurt regioniga yaqin.
3. **Connect** tugmasini bosing va **Connection pooling** ni o'chiring. Shunda quyidagi ko'rinishda satr chiqadi:

   ```
   postgresql://neondb_owner:npg_XXXXXXXX@ep-cool-name-123456.eu-central-1.aws.neon.tech/neondb?sslmode=require
   ```

   Undan 4 ta qiymat kerak bo'ladi:

   | | Misoldagi qiymat |
   |---|---|
   | `DB_USER` | `neondb_owner` |
   | `DB_PASSWORD` | `npg_XXXXXXXX` (`:` va `@` orasidagi qism) |
   | `DB_HOST` | `ep-cool-name-123456.eu-central-1.aws.neon.tech` |
   | `DB_NAME` | `neondb` |

## 2. Render'da ilovani yaratish

1. https://render.com saytiga kiring va **Get Started → GitHub** orqali ro'yxatdan o'ting.
2. GitHub'ga `arif51003/Ziyofat_day` repozitoriysini ko'rishga ruxsat bering.
3. **New + → Blueprint** ni tanlang, repozitoriyni belgilang va **Connect** ni bosing. Render `render.yaml` faylini o'qiydi.
4. Render bir nechta qiymatni so'raydi:
   - `DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`: 1-qadamdagi jadvaldan oling;
   - `PLATFORM_ADMIN_PATH`: faqat siz biladigan yo'l, masalan `/arif_7f3k9q`.
5. **Apply** ni bosing. Birinchi build 5–10 daqiqa davom etadi. Loglarda `Uvicorn running` yozuvi chiqsa, ilova ishga tushgan.

Saytingiz manzili Render sahifasining tepasida bo'ladi, masalan `https://ziyofat-day.onrender.com`. HTTPS avtomatik yoqilgan.

Baza jadvallari birinchi ishga tushishda avtomatik yaratiladi (`alembic upgrade head`).

## 3. Platforma egasi va demo restoran

Bu buyruqlar **o'z kompyuteringizda**, loyiha papkasida bajariladi. Ular Neon bazasiga ulanadi. `<...>` o'rniga 1-qadamdagi qiymatlarni qo'ying:

```bash
export DB_HOST=<DB_HOST> DB_USER=<DB_USER> DB_PASSWORD=<DB_PASSWORD> DB_NAME=<DB_NAME> DB_PORT=5432 DB_SSLMODE=require
```

```bash
uv run python scripts/create_platform_owner.py <username> <parol>
```

```bash
uv run python scripts/seed_data.py
```

Bu o'zgaruvchilar faqat shu terminal oynasida amal qiladi. Terminalni yopsangiz, loyiha yana mahalliy bazangizga ulanadi.

## Yangilash

Kodni GitHub'dagi `main` branch'ga push qilsangiz, Render o'zi qayta quradi va joylaydi.
