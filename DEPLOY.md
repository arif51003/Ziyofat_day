# Oracle Cloud (bepul) serverga joylashtirish

Natijada serverda 3 ta konteyner ishlaydi:

- **app**: FastAPI va frontend;
- **db**: PostgreSQL 16, ma'lumotlar `pgdata` volume'da saqlanadi;
- **caddy**: 80/443 portlarni qabul qiladi, domen bo'lsa HTTPS'ni o'zi yoqadi.

Yuklangan rasmlar `media` volume'da turadi: qayta ishga tushirishda yoki yangilashda yo'qolmaydi.

---

## 1. Oracle Cloud hisobi

1. https://www.oracle.com/cloud/free/ sahifasida **Start for free** tugmasini bosing.
2. **Home region**ni tanlang. Keyin uni o'zgartirib bo'lmaydi, shuning uchun yaqin joyni oling, masalan *Germany Central (Frankfurt)*.
3. Bank kartasi so'raladi. Bu faqat tekshiruv uchun: Always Free resurslardan pul yechilmaydi.

## 2. Server (VM) yaratish

**Compute → Instances → Create instance**:

| Maydon | Qiymat |
|---|---|
| Image | **Canonical Ubuntu 24.04** (yoki 22.04) |
| Shape | **Ampere → VM.Standard.A1.Flex**, 2 OCPU / 12 GB (*Always Free-eligible* yozuvi bo'lishi shart) |
| Networking | *Assign a public IPv4 address*: **Yes** |
| SSH keys | **Generate a key pair** → *Save private key* (`.key` faylini yo'qotmang!) |

> "Out of capacity" xatosi chiqsa, boshqa *Availability domain*ni tanlang, keyinroq urinib ko'ring yoki **VM.Standard.E2.1.Micro** (AMD, 1 GB RAM, u ham bepul) ni oling.

Server yaratilgach, uning **Public IP address**ini yozib oling.

## 3. 80 va 443 portlarni ochish (Oracle tomonida)

Instance sahifasi → **Subnet** havolasi → **Security Lists** → *Default Security List* → **Add Ingress Rules**:

- Source CIDR: `0.0.0.0/0`, IP Protocol: TCP, Destination port: `80`
- Source CIDR: `0.0.0.0/0`, IP Protocol: TCP, Destination port: `443`

## 4. Serverga ulanish

O'z kompyuteringizda (kalit fayli turgan papkada):

```bash
chmod 600 ssh-key-*.key
ssh -i ssh-key-*.key ubuntu@<PUBLIC_IP>
```

## 5. Loyihani yuklab olish va serverni tayyorlash

Server ichida:

```bash
git clone https://github.com/arif51003/Ziyofat_day.git
cd Ziyofat_day
bash deploy/setup-server.sh
exit
```

> Repozitoriy **private** bo'lsa, `git clone` parol so'raydi. Parol o'rniga GitHub'da yaratilgan
> *Personal access token* (Settings → Developer settings → Fine-grained tokens, faqat shu repo uchun *Contents: Read*) kiriting.

`setup-server.sh` Docker'ni o'rnatadi, Ubuntu ichidagi firewall'da 80/443 portlarni ochadi va 2 GB swap qo'shadi. Skript tugagach, serverdan chiqing (`exit`) va qayta ulaning (4-qadam). Shundagina `docker` buyrug'i `sudo`siz ishlaydi.

## 6. `.env` faylini yaratish

```bash
cd Ziyofat_day
cp .env.exam .env
openssl rand -hex 32      # chiqqan uzun satrni SECRET_KEY ga qo'yasiz
nano .env
```

Namuna:

```env
PROJECT_NAME=Ziyofat Day
DEBUG=false

DB_USER=ziyofat
DB_PASSWORD=<kuchli-parol-o'ylab-toping>
DB_HOST=db
DB_PORT=5432
DB_NAME=ziyofat

SECRET_KEY=<openssl chiqargan satr>
ALLOW_PUBLIC_REGISTRATION=false
PLATFORM_ADMIN_PATH=/<faqat-siz-biladigan-yo'l>

SITE_ADDRESS=
```

Saqlash: `Ctrl+O`, `Enter`, `Ctrl+X`.

## 7. Ishga tushirish

```bash
docker compose up -d --build
docker compose logs -f app     # chiqish: Ctrl+C
```

Birinchi build bir necha daqiqa davom etadi. Loglarda `Uvicorn running on http://0.0.0.0:8000` yozuvi chiqsa, ilova tayyor.

Platforma egasini yaratish va (xohlasangiz) demo restoranni qo'shish:

```bash
docker compose exec app python scripts/create_platform_owner.py <username> <parol>
docker compose exec app python scripts/seed_data.py
```

Endi brauzerda oching: **http://<PUBLIC_IP>**

## 8. Domen va HTTPS (tavsiya etiladi)

HTTPS bo'lmasa, parollar tarmoq orqali ochiq holda boradi. Shuning uchun haqiqiy ishlatishdan oldin domen ulang:

1. Domen oling. Bepul variant: https://www.duckdns.org da `ziyofat.duckdns.org` kabi nom oling va unga server IP'sini yozing. O'z domeningiz bo'lsa, DNS'da **A record** → `<PUBLIC_IP>`.
2. `.env` ga `SITE_ADDRESS=ziyofat.duckdns.org` (yoki o'z domeningizni) yozing.
3. `docker compose up -d` buyrug'ini bering. Caddy Let's Encrypt sertifikatini o'zi oladi va saytingiz **https://** orqali ochiladi.

## Kundalik ishlar

Kodni yangilash (GitHub'ga push qilgandan keyin):

```bash
cd ~/Ziyofat_day
git pull
docker compose up -d --build
```

Migratsiyalar konteyner ishga tushganda avtomatik bajariladi.

Bazani zaxiralash:

```bash
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > backup-$(date +%F).sql
```

Holatni ko'rish va qayta ishga tushirish:

```bash
docker compose ps
docker compose restart app
```

> Eslatma: Oracle 7 kun davomida deyarli ishlatilmagan Always Free serverlarni o'chirib qo'yishi mumkin.
> Sayt doimiy ishlatilib tursa, bu muammo bo'lmaydi.
