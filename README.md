# Telegram QR Bot

Aiogram 3, async SQLAlchemy va SQLite asosida yozilgan zamonaviy Telegram QR bot.

## Imkoniyatlar

- Matn yoki URL dan QR kod yaratadi.
- QR ni PNG ko‘rinishda yuboradi va ma'lumotni SQLite bazaga saqlaydi.
- Redis cache orqali bir xil matn uchun QR ni qayta generatsiya qilmaydi.
- Bir xil mazmundan PNG, JPG, SVG va PDF formatlarda fayl beradi.
- 1x, 4x, 9x, 16x variantlarda A4 stiker varaqasini yaratadi.
- Menyu asosidagi qulay Telegram interfeysiga ega.

## Loyiha Tuzilmasi

```text
project/
├── bot.py
├── app/
│   ├── bot.py
│   ├── config.py
│   ├── database/
│   │   ├── crud.py
│   │   ├── db.py
│   │   └── models.py
│   ├── handlers/
│   │   ├── export.py
│   │   ├── my_qrcodes.py
│   │   ├── qr_generate.py
│   │   └── start.py
│   ├── services/
│   │   ├── cache.py
│   │   ├── pdf_service.py
│   │   ├── qr_generation_service.py
│   │   └── qr_service.py
│   └── utils/
│       ├── keyboards.py
│       └── text.py
```

## Muhit O‘zgaruvchilari

Loyiha ildizida `.env` fayl yarating:

```env
BOT_TOKEN=123456:ABCDEF_your_telegram_token
DATABASE_URL=sqlite+aiosqlite:///./data/qrbot.db
MAX_QR_CONTENT_LENGTH=500
# Redis ixtiyoriy. Bo'sh qoldirilsa cache o'chiriladi.
REDIS_URL=
# Redis ishlatmoqchi bo'lsangiz, masalan:
# REDIS_URL=redis://localhost:6379/0
QR_PNG_CACHE_TTL_SECONDS=3600
QR_RECORD_CACHE_TTL_SECONDS=86400
QR_GENERATION_LOCK_TTL_SECONDS=10
# qisqa link bazasi (ixtiyoriy)
SHORT_LINK_BASE_URL=https://example.com/r
# Adminlar ro'yxati (vergul bilan): faqat shu IDlar /broadcast ishlatadi
ADMIN_TELEGRAM_IDS=123456789
# ixtiyoriy: tarmoq cheklovi bo'lsa HTTP(S) proxy
# TELEGRAM_PROXY=http://user:pass@host:port
```

## O‘rnatish

1. Virtual muhit yarating va faollashtiring.
2. Kerakli kutubxonalarni o‘rnating:

```bash
pip install -r requirements.txt
```

PythonAnywhere uchun tavsiya:

```bash
pip install --no-cache-dir -r requirements.txt
```

3. Bot ishga tushganda SQLite fayli avtomatik yaratiladi.

## Ishga Tushirish

```bash
python bot.py
```

yoki

```bash
python app/bot.py
```

## Admin Xabar Yuborish

- Admin Telegram akkauntidan quyidagi buyruqni yuboring:

```text
/broadcast <xabar matni>
```

- Bot xabarni avval `/start` bosgan barcha foydalanuvchilarga yuboradi.
- Buyruq faqat `.env` dagi `ADMIN_TELEGRAM_IDS` ro'yxatiga kirgan adminlar uchun ishlaydi.

## PythonAnywhere (nohup bilan doimiy ishga tushirish)

1. Bash konsolda loyiha papkasiga kiring:

```bash
cd ~/qrtelebot/qr-telegram-bot
```

2. Virtual muhit yarating (agar hali bo'lmasa) va kutubxonalarni o'rnating:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

3. `.env` faylni to'ldiring (`BOT_TOKEN` majburiy).

4. Botni fon rejimida ishga tushiring:

```bash
nohup .venv/bin/python bot.py >> bot.log 2>&1 &
```

Yoki tayyor skriptlar bilan:

```bash
chmod +x scripts/start_bot.sh scripts/stop_bot.sh
./scripts/start_bot.sh
```

5. Jarayon ishlayotganini tekshiring:

```bash
ps -ef | grep "python bot.py" | grep -v grep
tail -f bot.log
```

6. To'xtatish:

```bash
pkill -f "python bot.py"
```

Yoki:

```bash
./scripts/stop_bot.sh
```

Muhim:
- `nohup` faqat jarayonni fon rejimida qoldiradi, server restart bo'lsa jarayon qayta turmaydi.
- PythonAnywhere'da haqiqiy 24/7 uchun eng yaxshi variant: "Always-on task" (pullik akkauntda).
- Agar free akkaunt ishlatsangiz, Scheduled task orqali botni periodik tekshirib qayta ishga tushirish tavsiya qilinadi.

## Eslatma

- Bot ishga tushganda kerakli jadvallar avtomatik yaratiladi.
- Vaqtinchalik export fayllari diskka yozilmaydi, xotirada ishlanadi.
- QR uchun matn uzunligi `MAX_QR_CONTENT_LENGTH` orqali cheklanadi (standart: 500 belgi).
- Redis ishlamasa bot avtomatik ravishda cache-siz rejimda ishlashda davom etadi.
- Agar `Cannot connect to host api.telegram.org:443` xatosi qolsa, `.env` ichida `TELEGRAM_PROXY` belgilang yoki hosting tarmoq cheklovlarini tekshiring.

