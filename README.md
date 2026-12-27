# Campus Events

سامانه ثبت‌نام رویدادهای دانشگاه، با Flask و SQLAlchemy و پایگاه داده SQLite (محلی) یا PostgreSQL (استقرار).

## نصب و اجرا

نیاز: Python 3.10 یا جدیدتر.

ویندوز (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
.venv\Scripts\flask --app wsgi init-db
.venv\Scripts\flask --app wsgi seed
.venv\Scripts\flask --app wsgi run
```

لینوکس و مک:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env
.venv/bin/flask --app wsgi init-db
.venv/bin/flask --app wsgi seed
.venv/bin/flask --app wsgi run
```

سپس http://127.0.0.1:5000 را باز کنید.

## حساب‌های آزمایشی

گذرواژه همه: `Demo12345!`

| نقش | ایمیل |
|---|---|
| مدیر | admin@example.com |
| برگزارکننده | organizer@example.com ، organizer2@example.com |
| دانشجو | student@example.com ، student2@example.com ، student3@example.com |

در داده نمونه، «کارگاه Git و GitHub» ظرفیت ۲ دارد و student3 نفر اول فهرست انتظار است. برای دیدن ارتقای خودکار، با student وارد شوید و ثبت‌نام را لغو کنید.

## اجرای تست‌ها

```
.venv\Scripts\python -m pytest          (Windows)
.venv/bin/python -m pytest              (Linux/macOS)
```

پیش‌فرض SQLite است. برای PostgreSQL متغیر `TEST_DATABASE_URL` را روی یک پایگاه داده **خالی و دورریختنی** تنظیم کنید (تست‌ها جدول‌ها را پاک می‌کنند). GitHub Actions با هر Push هر دو حالت را اجرا می‌کند.

## متغیرهای محیطی

| نام | توضیح |
|---|---|
| `SECRET_KEY` | کلید امضای نشست؛ در production الزامی |
| `DATABASE_URL` | آدرس PostgreSQL؛ خالی یعنی SQLite در پوشه `instance` |
| `APP_TIMEZONE` | پیش‌فرض `Asia/Tehran` |
| `APP_ENV` | مقدار `production` کوکی امن و الزام کلید را فعال می‌کند |

فایل `.env` در `.gitignore` است و نباید Commit شود.

## استقرار در لیارا

1. در console.liara.ir یک برنامه Flask بسازید.
2. در بخش دیسک‌ها، دیسکی با نام `database` بسازید (پایگاه داده SQLite روی آن می‌ماند).
3. متغیرهای `APP_ENV=production` و `SECRET_KEY` (رشته تصادفی بلند) را تنظیم کنید.
4. فایل zip محتوای پروژه (همراه `liara.json`) را در بخش استقرار بارگذاری کنید.
5. در خط فرمان برنامه: `flask --app wsgi init-db && flask --app wsgi seed`

## استقرار جایگزین (Render و Neon)

1. در Neon یک پروژه بسازید و connection string را کپی کنید.
2. مخزن را به GitHub بفرستید.
3. در Render گزینه New و سپس Blueprint را بزنید و مخزن را انتخاب کنید (`render.yaml` خوانده می‌شود).
4. مقدار `DATABASE_URL` را وارد کنید.

هنگام اجرا، جدول‌ها و داده نمونه خودکار ساخته می‌شوند. سرویس رایگان پس از مدتی بی‌استفاده‌بودن می‌خوابد و اولین درخواست کند است.

## معماری

MVC به همراه لایه سرویس (جزئیات در `AGENTS.md`).

- کنترلرها فقط درخواست و نقش را بررسی می‌کنند و سرویس را صدا می‌زنند.
- قواعد R1 تا R7 در `app/services/` هستند.
- **هم‌زمانی:** هر عملیات حساس ابتدا با یک `UPDATE` روی ردیف کاربر و رویداد قفل می‌گیرد (قفل ردیف در PostgreSQL و قفل نوشتن در SQLite)، سپس ظرفیت را می‌شمارد. قید یکتای `(event_id, student_id)` هم از ثبت‌نام تکراری جلوگیری می‌کند.

## تصمیم‌های طراحی

- لغو ثبت‌نام، ردیف را حذف می‌کند؛ ثبت‌نام دوباره به انتهای صف می‌رود.
- افزایش ظرفیت، افراد فهرست انتظار را به‌ترتیب ارتقا می‌دهد.
- رویداد آغازشده قابل ویرایش و لغو نیست (تا R5 دور زده نشود).
- غیرفعال‌کردن یا تغییر نقش دانشجو، ثبت‌نام‌های آینده او را آزاد می‌کند.
- برگزارکننده دارای رویداد فعال را نمی‌توان تغییر نقش داد.
- زمان‌ها به وقت محلی دانشگاه و تاریخ‌ها میلادی هستند.
- جدول‌ها با `init-db` ساخته می‌شوند و ابزار migration ندارد؛ تغییر ساختار مدل به ساخت دوباره پایگاه داده نیاز دارد.

## استفاده از هوش مصنوعی

کد، تست‌ها و مستندات اولیه با Claude (Anthropic) تولید شده‌اند؛ دستورها و روش بررسی در `PROMPTS.md` ثبت شده است.
