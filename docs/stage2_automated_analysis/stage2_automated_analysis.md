# Етап 2. Автоматизований аналіз безпеки вебзастосунку `django.nV`

**Дисципліна:** Безпека програмного забезпечення  
**Вид роботи:** Розрахунково-графічна робота (РГР)  
**Варіант:** 6  
**Об’єкт аудиту:** `django.nV` (вихідний код у `app/`, базовий стан до виправлень, коміт `455eaa2`)  
**Профіль аудиту:** Контроль доступу (*Broken Access Control*)

---

## 1. Набір інструментів та конфігурація сканування

Відповідно до методики ЛР №6 (лекція 14) для комплексного автоматизованого аналізу кодової бази `app/` використано п’ять інструментів із трьох класів: статичний аналіз (SAST), аналіз композиції залежностей та генерація SBOM (SCA), пошук захардкоджених секретів. Для відтворюваності результатів «до» та «після» виправлень усі Python-сканери зібрано в окремому Docker-образі `rgr-scanners:latest` (`Dockerfile.scanners`) із фіксованими версіями з офіційного репозиторію курсу (`tools/cicd_requirements.txt`), а пошук секретів виконано офіційним образом `zricethezav/gitleaks:latest` (табл. 2.1).

*Таблиця 2.1 – Перелік інструментів автоматизованого аналізу безпеки*

| Клас | Інструмент і версія | Конфігурація запуску | Артефакт звіту (`reports/before/`) |
|---|---|---|---|
| **SAST** | `Bandit 1.7.10` | `bandit -r /work/app -f json` | `bandit.json` |
| **SAST** | `Semgrep 1.86.0` | `semgrep scan --config p/django --config /work/security/semgrep_rules.yml --json /work/app` (28 стандартних + 7 власних правил) | `semgrep.json` |
| **SCA** | `pip-audit 2.7.3` | `pip-audit -r /work/app/requirements.txt --no-deps --disable-pip --format json` | `pip-audit.json` |
| **SBOM** | `cyclonedx-bom 4.6.1` | `cyclonedx-py requirements /work/app/requirements.txt --of JSON` (CycloneDX 1.5) | `sbom.json` |
| **Secrets** | `Gitleaks` (`zricethezav/gitleaks:latest`) | 1) базовий набір правил (`--no-git`); 2) розширений `security/gitleaks.toml` (правило `django-secret-key`) | `gitleaks.json`, `gitleaks_custom.json` |

---

## 2. Власні правила аналізу під профіль варіанта 6

Стандартні правила `Bandit` і `Semgrep (p/django)` переважно виявляють синтаксичні патерни ін’єкцій, слабкої криптографії та пропущених CSRF-токенів, але майже не покривають специфічні для Django дефекти **контролю доступу** (Mass Assignment у формах `ModelForm`, невідфільтровані вибірки за первинним ключем IDOR). Тому розроблено набір власних правил Semgrep [`security/semgrep_rules.yml`](../../security/semgrep_rules.yml) (7 правил), зокрема:

- `rgr-django-user-modelform-exclude` (`ERROR`, `CWE-915`) — виявляє використання `exclude = [...]` замість явного білого списку `fields` у `ModelForm` для моделі `User` (масове призначення `is_superuser`/`is_staff`);
- `rgr-django-idor-unscoped-get` (`WARNING`, `CWE-639`) — виявляє прямі вибірки `Project/Task/File/Notes.objects.get(pk=$ID)` без обмеження за `users_assigned=request.user`;
- `rgr-django-csrf-exempt` (`WARNING`, `CWE-352`) — фіксує вимкнення CSRF-захисту декоратором `@csrf_exempt`;
- додаткові правила під архітектуру `django.nV`: `rgr-django-os-system` (`CWE-78`), `rgr-django-raw-sql-interpolation` (`CWE-89`), `rgr-django-insecure-session-pickle` (`CWE-502`), `rgr-django-md5-password-hasher` (`CWE-916`).

Приклад ключового правила для профілю контролю доступу (`security/semgrep_rules.yml`):

```yaml
- id: rgr-django-user-modelform-exclude
  languages: [python]
  severity: ERROR
  message: >-
    Використання exclude замість явного білого списку fields у ModelForm для моделі User
    призводить до Mass Assignment (is_superuser, is_staff) (CWE-915).
  patterns:
    - pattern: |
        class $FORM(...):
            class Meta:
                model = User
                exclude = [...]
```

Також після виявлення хибнонегативного результату базового `Gitleaks` додано файл [`security/gitleaks.toml`](../../security/gitleaks.toml), що розширює стандартні правила (`[extend] useDefault = true`) правилом `django-secret-key` для пошуку жорстко закодованого `SECRET_KEY`.

---

## 3. Зведена статистика результатів сканування (базовий стан)

У табл. 2.2 наведено кількісний підсумок автоматизованого сканування базової версії `django.nV` після ручної верифікації кожного спрацювання (тріажу).

*Таблиця 2.2 – Зведена статистика спрацювань інструментів (до виправлень)*

| Інструмент | Усього спрацювань | True Positive (TP) | False Positive (FP) | Дублікати / перетин | Коментар |
|---|---:|---:|---:|---:|---|
| `Bandit` | 5 | 3 | 2 | 0 | 1 High (`B605`), 1 Medium (`B608`), 3 Low (`B105`, із них 2 FP) |
| `Semgrep` (`p/django` + власні) | 51 | 43 | 6 | 2 | 4 Error, 47 Warning по 11 правилах (101 файл проскановано) |
| `pip-audit` (SCA) | 29 | 14 | 15* | 0 | Усі 29 CVE стосуються `Django==1.8.3` (*15 недосяжних у цьому стеку) |
| `Gitleaks` (базовий) | 0 | 0 | 0 | 0 | **False Negative:** пропущено `SECRET_KEY` у `settings.py:24` |
| `Gitleaks` (з `gitleaks.toml`) | 1 | 1 | 0 | 0 | Виявлено `SECRET_KEY` у `settings.py:24` (ентропія 5.18) |
| **Разом (SAST + Secrets)** | **57** | **47** | **8** | **2** | Після дедуплікації та групування — **11 унікальних класів підтверджених дефектів коду/конфігурації** |

### Результати SBOM (`CycloneDX 1.5`) та SCA (`pip-audit`)

Згенерований файл `reports/before/sbom.json` у форматі **CycloneDX 1.5** зафіксував єдину пряму Python-залежність застосунку:

- **`Django 1.8.3`** (`pkg:pypi/django@1.8.3`) — підтримку гілки 1.8 LTS припинено ще у квітні 2018 року (*End-of-Life*).

Інструмент `pip-audit` повідомив про **29 відомих вразливостей** у `Django==1.8.3`. Ручний аналіз застосовності показав:
- **14 вразливостей є реальними (TP) для `Django 1.8.3`**, серед найкритичніших:
  - `CVE-2019-19844` (виправлено в 1.11.27 / 2.2.9) — захоплення облікового запису через колізію Unicode у формі скидання пароля `django.contrib.auth`;
  - `CVE-2015-8213` (виправлено в 1.8.7) — розкриття секретів із `settings.py` через шаблонний фільтр `date`;
  - `CVE-2016-6186` (виправлено в 1.8.14) — XSS в адміністративній панелі `/admin/` (`dismissChangeRelatedObjectPopup`), яка увімкнена у `INSTALLED_APPS`;
  - `CVE-2016-7401` (виправлено в 1.8.15), `CVE-2017-7233` / `CVE-2017-7234` (1.8.18) — обхід CSRF та Open Redirect у `is_safe_url`;
  - `CVE-2018-7536`, `CVE-2018-7537`, `CVE-2015-5963`, `CVE-2016-2512`, `CVE-2016-2513`, `CVE-2016-9013`, `CVE-2016-9014`, `CVE-2021-33203` — DoS, перебір паролів, path traversal в `admindocs`.
- **15 вразливостей класифіковано як недосяжні (FP за контекстом)** — база OSV позначає їх як `< 3.2.15` / `< 4.2.x` / `< 5.2.x` без нижньої межі, хоча вразливі компоненти відсутні або не використовуються у нашій конфігурації (наприклад, `CVE-2020-7471` — PostgreSQL `StringAgg`, тоді як стенд працює на SQLite; `CVE-2022-36359` — клас `FileResponse`, якого немає в `django.nV`).

---

## 4. Консолідована таблиця тріажу (True Positive / False Positive)

У табл. 2.3 усі 57 спрацювань SAST/Secrets та результати SCA зведено в єдиний реєстр із групуванням однотипних знахідок, прив’язкою до загроз моделі Етапу 1 (`T-01`–`T-16`) та кодовим обґрунтуванням вердикту.

*Таблиця 2.3 – Зведений тріаж результатів автоматизованого аналізу*

| ID | Інструмент / правило | Файл і рядки (`app/taskManager/...`) | К-сть | CWE / Загроза | Вердикт | Обґрунтування тріажу |
|---|---|---|---:|---|---|---|
| F-01 | Semgrep `rgr-django-user-modelform-exclude` | `forms.py:71–75` | 1 | CWE-915 (`T-02`) | **TP** | `UserForm.Meta.exclude` не виключає `is_superuser` та `is_staff`, що дозволяє анонімно зареєструвати суперкористувача. |
| F-02 | Semgrep `rgr-django-idor-unscoped-get` | `views.py:174, 208, 244, 275–276, 300–301, 312–313, 352, 378, 533, 556–558, 582–584, 595` | 19 | CWE-639 (`T-04`, `T-05`, `T-07`) | **TP** | Обробники `upload`, `download`, `task_*`, `project_edit`, `project_delete`, `note_*`, `task_details` виконують `.objects.get(pk=...)` без перевірки автентифікації та належності до `users_assigned` (у `task_details` прапорець `assigned_to` обчислюється, але ігнорується в шаблоні). |
| F-03 | Semgrep `rgr-django-idor-unscoped-get` | `views.py:42, 54, 89, 521` | 4 | CWE-639 | **FP** | У `project_details` (L521) перед вибіркою вже виконано перевірку `Project.objects.filter(users_assigned=request.user.id, pk=project_id)` (L512–519). У `manage_tasks` (L42, L54) та `manage_projects` (L89) операції захищено `is_authenticated()` та `has_perm(...)`. |
| F-04 | Semgrep `django-using-request-post-after-is-valid` | `views.py:718–727`, `views.py:178` | 11 | CWE-20 / CWE-639 (`T-03`, `T-08`) | **TP** | У `profile_by_id` (L718–727) після `ProfileForm.is_valid()` читаються сирі поля `request.POST.get('username')` і `password`, яких немає у формі — це дає змогу перезаписати чужий пароль; в `upload` (L178) сирий `name` передається далі в `os.system` та SQL. |
| F-05 | Semgrep `rgr-django-csrf-exempt` | `views.py:710, 739, 779, 813` | 4 | CWE-352 (`T-03`, `T-13`) | **TP** | Критичні обробники `profile_by_id`, `reset_password`, `forgot_password`, `change_password` свідомо вимкнено від CSRF-перевірки. |
| F-06 | Semgrep `django-no-csrf-token` | `templates/.../change_password.html:15`, `forgot_password.html:19`, `reset_password.html:15` | 3 | CWE-352 (`T-13`) | **TP** | У перелічених POST-формах справді відсутній тег `{% csrf_token %}`. |
| F-07 | Semgrep `django-no-csrf-token` | `templates/.../manage_groups.html:11`, `task_edit.html:18` | 2 | CWE-352 | **FP** | **Хибне спрацювання правила `p/django`:** ручна перевірка обох шаблонів підтвердила наявність `{% csrf_token %}` безпосередньо в наступному рядку (`L12` та `L19` відповідно). |
| F-08 | Bandit `B605` + Semgrep `rgr-django-os-system` | `misc.py:33` | 2 (1+1) | CWE-78 (`T-08`) | **TP** | `os.system("mv " + ... + uploaded_file_path)` виконує команду в оболонці з недовіреним ім’ям файлу `name` — пряма ін’єкція команд ОС. |
| F-09 | Bandit `B608` + Semgrep `rgr-django-raw-sql-interpolation` + `sql-injection-db-cursor-execute` | `views.py:178, 183–185` | 3 (1+1+1 дубл.) | CWE-89 (`T-08`) | **TP** *(1 дубл. у Semgrep)* | Сирий запит `curs.execute("insert into taskManager_file ... values ('%s','%s',%s)" % (name, upload_path, project_id))` вразливий до SQL-ін’єкції. Два правила Semgrep спрацювали на один і той самий дефект. |
| F-10 | Bandit `B105` + Gitleaks `django-secret-key` | `settings.py:24` | 2 (1+1) | CWE-798 (`T-09`) | **TP** | Жорстко закодований `SECRET_KEY` (ентропія 5.18) у системі контролю версій дозволяє підробляти `signed_cookies`. |
| F-11 | Bandit `B105` | `views.py:751, 767` | 2 | CWE-259 | **FP** | **Хибне спрацювання:** рядки `userprofile.reset_token = ''` очищують прострочений або вже використаний токен скидання пароля, а не зберігають захардкоджений секрет. |
| F-12 | Semgrep `rgr-django-insecure-session-pickle` | `settings.py:109` | 1 | CWE-502 (`T-09`) | **TP** | `PickleSerializer` у парі з `signed_cookies` та відомим `SECRET_KEY` веде до виконання довільного коду (RCE). |
| F-13 | Semgrep `rgr-django-md5-password-hasher` | `settings.py:101` | 1 | CWE-916 (`T-12`) | **TP** | Єдиний хешер паролів — `MD5PasswordHasher` без адаптивного сповільнення. |
| F-14 | Semgrep `open-redirect` | `views.py:387` | 2 (1+1 дубл.) | CWE-601 | **TP** *(1 дубл.)* | `logout_view` виконує `redirect(request.GET.get('redirect', '/taskManager/'))` без перевірки домену (`is_safe_url`), дозволяючи фішингові переадресації. |
| F-15 | `pip-audit` + CycloneDX SBOM | `requirements.txt:1` (`Django==1.8.3`) | 29 (14 TP / 15 FP) | Низка CVE (2015–2021) | **TP (критично)** | Використання фреймворку, підтримка якого завершилася 2018 року, містить 14 застосовних відомих вразливостей; 15 інших CVE недосяжні в конфігурації SQLite / Django 1.8. |

---

## 5. Межі автоматизованого аналізу (виявлені False Negatives)

Зіставлення результатів табл. 2.3 із моделлю загроз Етапу 1 виявило принципове обмеження автоматизованих сканерів для профілю **контролю доступу** — три критичні загрози не були виявлені жодним інструментом:

1. **`manage_groups` (`views.py`, загроза `T-01`, CVSS 8.8 — False Negative SAST):** перевірка прав `user.has_perm('can_change_group')` присутня в коді, але розміщена помилково лише у гілці `else` (GET), тоді як POST-гілка виконується без авторизації. Статичні аналізатори не здатні моделювати семантику бізнес-логіки розмежування ролей.
2. **`tm_settings` (`views.py:837–841`, загроза `T-06`, CVSS 7.5 — False Negative SAST):** обробник повертає `request.META` без жодної перевірки прав адміністратора; синтаксично це коректний виклик `render(...)`.
3. **Базовий `Gitleaks` (`settings.py:24`, загроза `T-09` — False Negative стандартного набору правил):** без додаткового правила `django-secret-key` сканер секретів пропустив `SECRET_KEY`, оскільки ключ Django не має фіксованого вендорного префікса на кшталт `ghp_` або `AKIA`.

---

## 6. Висновки за етапом 2

1. Автоматизований аналіз базового коду `django.nV` п’ятьма інструментами (`Bandit`, `Semgrep` із власними правилами, `pip-audit`, `CycloneDX`, `Gitleaks`) зафіксував **57 спрацювань SAST/Secrets** та **29 CVE у `Django==1.8.3`**.
2. Обов’язковий ручний тріаж дозволив відфільтрувати **8 хибних спрацювань SAST** (`Bandit B105` на очищенні `reset_token`, `Semgrep django-no-csrf-token` на шаблонах із наявним `{% csrf_token %}`, та 4 захищені вибірки `.objects.get()`) і **15 недосяжних CVE**, залишивши **11 унікальних класів підтверджених дефектів коду/конфігурації** та критичний ризик застарілого фреймворку.
3. Показано практичну цінність кастомних правил (7 правил Semgrep виявили 28 із 43 TP-знахідок, зокрема Mass Assignment у `UserForm` і масові IDOR; кастомне правило `gitleaks.toml` усунуло пропуск `SECRET_KEY`).
4. Виявлені **False Negatives** (`manage_groups`, `tm_settings`, відсутність автентифікації в `profile_by_id`) прямо обґрунтовують необхідність **Етапу 3** — ручної верифікації вразливостей контролю доступу на працюючому ізольованому стенді `127.0.0.1:8000`.
