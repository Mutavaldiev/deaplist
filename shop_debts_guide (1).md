# Долги магазина / Қарзҳои мағоза

Сначала всё на русском, потом всё на таджикском.

---

# Часть 1. На русском

DRF + SimpleJWT, 40 минут. Каждый пользователь — это магазин. При регистрации он указывает название магазина, записывает долги и отмечает оплаченные. Таблиц две: `User` и `Debt`. Имя и телефон клиента пишутся прямо в долге.

## 1. Старт (5 мин)

```bash
python -m venv venv
source venv/bin/activate
pip install django djangorestframework djangorestframework-simplejwt
django-admin startproject server .
python manage.py startapp accounts
python manage.py startapp debts
```

`migrate` пока не запускай: сначала нужен кастомный юзер.

## 2. Таблица User (7 мин)

Скопируй в `accounts/models.py`:

```python
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    shop_name = models.CharField(max_length=100)  # название магазина

    REQUIRED_FIELDS = ["shop_name"]  # createsuperuser спросит название

    def __str__(self):
        return self.shop_name
```

В `server/settings.py` добавь `rest_framework`, `accounts`, `debts` в `INSTALLED_APPS` и эту строку:

```python
AUTH_USER_MODEL = "accounts.User"
```

Потом:

```bash
python manage.py makemigrations
python manage.py migrate
```

**Проверь:** `python manage.py createsuperuser` спрашивает `Shop name`.

## 3. Регистрация и JWT (8 мин)

- В `settings.py` создай словарь `REST_FRAMEWORK`:
  - `DEFAULT_AUTHENTICATION_CLASSES`: `rest_framework_simplejwt.authentication.JWTAuthentication`
  - `DEFAULT_PERMISSION_CLASSES`: `rest_framework.permissions.IsAuthenticated`
- Access-токен по умолчанию живёт 5 минут. Для учёбы увеличь `ACCESS_TOKEN_LIFETIME` в словаре `SIMPLE_JWT` (через `timedelta`).
- `RegisterSerializer` (ModelSerializer): поля `username`, `password` (`write_only`), `shop_name`.
- Переопредели в нём `create` и используй `create_user`, чтобы пароль захэшировался.
- `RegisterView`: `CreateAPIView` с правом `AllowAny`.

| URL | View |
|---|---|
| `api/register/` | твой `RegisterView` |
| `api/token/` | `TokenObtainPairView` (готовый) |
| `api/token/refresh/` | `TokenRefreshView` (готовый) |

Готовые view импортируются из `rest_framework_simplejwt.views`.

**Проверь:** регистрация проходит, `api/token/` возвращает `access` и `refresh`.

## 4. Таблица Debt (5 мин)

Скопируй в `debts/models.py`:

```python
from django.conf import settings
from django.db import models


class Debt(models.Model):
    STATUS_CHOICES = [
        ("unpaid", "Не оплачен"),
        ("paid", "Оплачен"),
    ]

    shop = models.ForeignKey(  # какой магазин
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="debts",
    )
    customer_name = models.CharField(max_length=100)  # кто должен
    phone = models.CharField(max_length=20, blank=True)  # телефон
    amount = models.DecimalField(max_digits=10, decimal_places=2)  # сколько
    note = models.CharField(max_length=255, blank=True)  # что взял
    created_at = models.DateTimeField(auto_now_add=True)  # когда
    due_date = models.DateField()  # срок
    status = models.CharField(
        max_length=10, choices=STATUS_CHOICES, default="unpaid"
    )
    paid_at = models.DateTimeField(null=True, blank=True)  # когда оплатил

    class Meta:
        ordering = ["-created_at"]  # новые долги сверху

    def __str__(self):
        return f"{self.customer_name} - {self.amount}"
```

Потом:

```bash
python manage.py makemigrations
python manage.py migrate
```

«Просрочен» не делай статусом: иначе придётся каждый день его обновлять. Вычисляй на лету.

## 5. Сериализатор и ViewSet (10 мин)

Сериализатор:

- `DebtSerializer`: в `exclude` поле `shop`.
- `status` и `paid_at` только для чтения.
- `validate_amount`: сумма больше 0.
- `is_overdue` через `SerializerMethodField`: долг не оплачен и `due_date` раньше `timezone.localdate()`.
- В `settings.py` поставь `TIME_ZONE = "Asia/Dushanbe"`.

ViewSet:

- `DebtViewSet` (ModelViewSet).
- `get_queryset` возвращает **только долги `request.user`**.
- `perform_create` передаёт `shop` в `save`.
- `@action(detail=True, methods=["post"])` с именем `pay`:
  1. возьми долг через `self.get_object()`;
  2. если он уже оплачен, верни 400;
  3. иначе смени `status`, запиши `paid_at`, сохрани и верни данные.
- В роутере (`DefaultRouter`) укажи `basename="debt"`: без него будет ошибка, так как нет `queryset`.
- Подключи `router.urls` под `api/`.

**Проверь:** без токена `GET /api/debts/` даёт 401, с токеном — пустой список.

## 6. Проверка (5 мин)

1. `POST /api/register/`
   ```json
   {"username": "ali", "password": "Pass12345!", "shop_name": "Магазин Али"}
   ```
2. `POST /api/token/` с логином и паролем, скопируй `access`.
3. Дальше в заголовке: `Authorization: Bearer <access>`.
4. `POST /api/debts/`
   ```json
   {"customer_name": "Рустам", "amount": "150.00", "note": "мука и масло", "due_date": "2027-01-10"}
   ```
5. `GET /api/debts/`
6. `POST /api/debts/1/pay/` (слэш в конце обязателен). Если id другой, подставь свой.
7. Повтори `pay`: должно быть 400.
8. Зайди вторым магазином: `GET /api/debts/1/` должен дать **404**.

## Частые ошибки

| Ошибка | Причина и решение |
|---|---|
| `InconsistentMigrationHistory` | юзер задан после `migrate`: удали `db.sqlite3` и файлы миграций (кроме `__init__.py`) |
| `No active account` | проверь логин и пароль; возможно, пароль сохранён без хэша |
| 401 с токеном | нет слова `Bearer` или `access` истёк |
| `shop: This field is required` | `shop` остался в полях сериализатора |
| `basename argument not specified` | добавь `basename` в роутер |

## Бонус (если осталось время)

- Фильтр `?status=unpaid`: в `get_queryset` читай `self.request.query_params`.
- Поиск по имени: `?search=Рустам` через `customer_name__icontains`.
- `GET /api/debts/summary/`: `@action(detail=False)` и `aggregate(Sum("amount"))` по неоплаченным. Если долгов нет, вернётся `None`, замени на 0.

## Чек-лист

- [ ] Проект и два приложения
- [ ] Кастомный юзер с `shop_name`
- [ ] Регистрация и JWT
- [ ] Модель `Debt`
- [ ] CRUD долгов
- [ ] Оплата через `pay`
- [ ] Чужие долги не видны

---

# Қисми 2. Ба забони тоҷикӣ

DRF + SimpleJWT, 40 дақиқа. Ҳар корбар як мағоза аст. Ҳангоми бақайдгирӣ номи мағозаро менависад, қарзҳоро сабт мекунад ва пардохтшудаҳоро қайд мекунад. Ҷадвалҳо дутоанд: `User` ва `Debt`. Ном ва телефони муштарӣ рост дар худи қарз навишта мешаванд.

## 1. Оғоз (5 дақиқа)

```bash
python -m venv venv
source venv/bin/activate
pip install django djangorestframework djangorestframework-simplejwt
django-admin startproject server .
python manage.py startapp accounts
python manage.py startapp debts
```

Ҳоло `migrate` накун: аввал кастом юзер лозим аст.

## 2. Ҷадвали User (7 дақиқа)

Кодро як бор нусха бардор: аз қисми русӣ ё аз ин ҷо. Фарқ танҳо дар забони шарҳҳост.

Ба `accounts/models.py`:

```python
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    shop_name = models.CharField(max_length=100)  # номи мағоза

    REQUIRED_FIELDS = ["shop_name"]  # createsuperuser номро мепурсад

    def __str__(self):
        return self.shop_name
```

Дар `server/settings.py` `rest_framework`, `accounts`, `debts`-ро ба `INSTALLED_APPS` ва ин сатрро илова кун:

```python
AUTH_USER_MODEL = "accounts.User"
```

Баъд:

```bash
python manage.py makemigrations
python manage.py migrate
```

**Санҷ:** `python manage.py createsuperuser` бояд `Shop name`-ро пурсад.

## 3. Бақайдгирӣ ва JWT (8 дақиқа)

- Дар `settings.py` луғати `REST_FRAMEWORK` соз:
  - `DEFAULT_AUTHENTICATION_CLASSES`: `rest_framework_simplejwt.authentication.JWTAuthentication`
  - `DEFAULT_PERMISSION_CLASSES`: `rest_framework.permissions.IsAuthenticated`
- Access-токен ба таври пешфарз 5 дақиқа амал мекунад. Барои омӯзиш `ACCESS_TOKEN_LIFETIME`-ро дар луғати `SIMPLE_JWT` зиёд кун (бо `timedelta`).
- `RegisterSerializer` (ModelSerializer): майдонҳои `username`, `password` (`write_only`), `shop_name`.
- Дар он методи `create`-ро аз нав навис ва `create_user`-ро истифода бар, то парол пӯшида (hash) нигоҳ дошта шавад.
- `RegisterView`: `CreateAPIView` бо иҷозати `AllowAny`.

| URL | View |
|---|---|
| `api/register/` | `RegisterView`-и худат |
| `api/token/` | `TokenObtainPairView` (тайёр) |
| `api/token/refresh/` | `TokenRefreshView` (тайёр) |

View-ҳои тайёр аз `rest_framework_simplejwt.views` ворид карда мешаванд.

**Санҷ:** бақайдгирӣ кор мекунад, `api/token/` `access` ва `refresh` бармегардонад.

## 4. Ҷадвали Debt (5 дақиқа)

Ба `debts/models.py`:

```python
from django.conf import settings
from django.db import models


class Debt(models.Model):
    STATUS_CHOICES = [
        ("unpaid", "Пардохт нашудааст"),
        ("paid", "Пардохт шудааст"),
    ]

    shop = models.ForeignKey(  # кадом мағоза
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="debts",
    )
    customer_name = models.CharField(max_length=100)  # кӣ қарздор аст
    phone = models.CharField(max_length=20, blank=True)  # телефон
    amount = models.DecimalField(max_digits=10, decimal_places=2)  # чӣ қадар
    note = models.CharField(max_length=255, blank=True)  # чӣ гирифт
    created_at = models.DateTimeField(auto_now_add=True)  # кай
    due_date = models.DateField()  # мӯҳлат
    status = models.CharField(
        max_length=10, choices=STATUS_CHOICES, default="unpaid"
    )
    paid_at = models.DateTimeField(null=True, blank=True)  # кай пардохт кард

    class Meta:
        ordering = ["-created_at"]  # қарзҳои нав дар боло

    def __str__(self):
        return f"{self.customer_name} - {self.amount}"
```

Баъд:

```bash
python manage.py makemigrations
python manage.py migrate
```

«Мӯҳлат гузашт»-ро ҳамчун ҳолат нигоҳ надор, вагарна ҳар рӯз онро нав кардан лозим мешавад. Онро ҳангоми дархост ҳисоб кун.

## 5. Сериализатор ва ViewSet (10 дақиқа)

Сериализатор:

- `DebtSerializer`: майдони `shop`-ро ба `exclude` гузор.
- `status` ва `paid_at` танҳо барои хондан.
- `validate_amount`: маблағ бояд аз 0 зиёд бошад.
- `is_overdue` тавассути `SerializerMethodField`: қарз пардохт нашудааст ва `due_date` аз `timezone.localdate()` пештар аст.
- Дар `settings.py` `TIME_ZONE = "Asia/Dushanbe"` гузор.

ViewSet:

- `DebtViewSet` (ModelViewSet).
- `get_queryset` **танҳо қарзҳои `request.user`**-ро бармегардонад.
- `perform_create` `shop`-ро ба `save` медиҳад.
- `@action(detail=True, methods=["post"])` бо номи `pay`:
  1. қарзро бо `self.get_object()` гир;
  2. агар аллакай пардохт шуда бошад, 400 баргардон;
  3. вагарна `status`-ро иваз кун, `paid_at`-ро навис, захира кун ва маълумотро баргардон.
- Дар router (`DefaultRouter`) `basename="debt"` навис: бе он хато мешавад, чунки `queryset` нест.
- `router.urls`-ро зери `api/` пайваст кун.

**Санҷ:** бе токен `GET /api/debts/` 401 медиҳад, бо токен — рӯйхати холӣ.

## 6. Санҷиш (5 дақиқа)

1. `POST /api/register/`
   ```json
   {"username": "ali", "password": "Pass12345!", "shop_name": "Мағозаи Алӣ"}
   ```
2. `POST /api/token/` бо логин ва парол, `access`-ро нусха бардор.
3. Минбаъд дар header: `Authorization: Bearer <access>`.
4. `POST /api/debts/`
   ```json
   {"customer_name": "Рустам", "amount": "150.00", "note": "орд ва равған", "due_date": "2027-01-10"}
   ```
5. `GET /api/debts/`
6. `POST /api/debts/1/pay/` (аломати `/` дар охир ҳатмист). Агар id дигар бошад, id-и худро гузор.
7. `pay`-ро такрор кун: бояд 400 шавад.
8. Бо мағозаи дуюм ворид шав: `GET /api/debts/1/` бояд **404** диҳад.

## Хатогиҳои маъмул

| Хато | Сабаб ва ҳал |
|---|---|
| `InconsistentMigrationHistory` | юзер баъди `migrate` таъин шудааст: `db.sqlite3` ва файлҳои миграцияро нест кун (ғайр аз `__init__.py`) |
| `No active account` | логин ва паролро санҷ; шояд парол бе hash захира шудааст |
| 401 бо токен | калимаи `Bearer` нест ё мӯҳлати `access` гузаштааст |
| `shop: This field is required` | `shop` дар майдонҳои сериализатор мондааст |
| `basename argument not specified` | ба router `basename` илова кун |

## Бонус (агар вақт монад)

- Филтри `?status=unpaid`: дар `get_queryset` `self.request.query_params`-ро хон.
- Ҷустуҷӯ аз рӯи ном: `?search=Рустам` бо `customer_name__icontains`.
- `GET /api/debts/summary/`: `@action(detail=False)` ва `aggregate(Sum("amount"))` барои қарзҳои пардохтнашуда. Агар қарз набошад, `None` бармегардад, онро ба 0 иваз кун.

## Рӯйхати санҷиш

- [ ] Лоиҳа ва ду барнома
- [ ] Кастом юзер бо `shop_name`
- [ ] Бақайдгирӣ ва JWT
- [ ] Модели `Debt`
- [ ] CRUD-и қарзҳо
- [ ] Пардохт тавассути `pay`
- [ ] Қарзҳои дигарон намоён нестанд
