# Етап 3. Ручний аудит та верифікація вразливостей контролю доступу в `django.nV`

**Дисципліна:** Безпека програмного забезпечення  
**Вид роботи:** Розрахунково-графічна робота (РГР)  
**Варіант:** 6  
**Об’єкт аудиту:** `django.nV` (маршрути `app/taskManager/taskManager_urls.py`, обробники `views.py`, форми `forms.py`)  
**Профіль аудиту:** Контроль доступу (*Broken Access Control*, OWASP A01:2021)

---

## 1. Методика ручного аудиту та перелік верифікованих вразливостей

На основі моделі загроз (Етап 1) і результатів автоматизованого аналізу з урахуванням виявлених *False Negatives* (Етап 2) виконано поглиблений ручний аудит коду методом **white-box** — трасування шляхів виконання від визначення маршрутів у `taskManager_urls.py` через обробники `views.py` та форми `forms.py` до операцій із моделями БД та файловою системою.

Для кожного маршруту перевірено три обов’язкові умови **принципу повного посередництва** (лекція 1, лекція 10):
1. **Автентифікація:** чи вимагається активна сесія користувача (`@login_required` / `request.user.is_authenticated()`) для всіх HTTP-методів.
2. **Функціональна авторизація (RBAC):** чи перевіряється належність до ролі або наявність дозволу (`has_perm`, `is_superuser`, `admin_g`, `project_managers`) **до** виконання цільової дії.
3. **Об’єктна авторизація (ABAC / захист від IDOR):** чи обмежено вибірку об’єкта (`Project`, `Task`, `File`, `User`) належністю до поточного користувача (`users_assigned=request.user` або `user_id == request.user.id`).

Усього детально верифіковано **6 критичних і високоризикових вразливостей контролю доступу** (`V-01`–`V-06`), зведених у табл. 3.1 (мінімальна вимога РГР — не менше 5 вразливостей). Базові оцінки **CVSS v3.1** обчислено калькулятором курсу `tools/cvss.py`.

*Таблиця 3.1 – Зведений реєстр верифікованих вразливостей контролю доступу*

| ID | Загроза (Етап 1) | Назва вразливості | Маршрут / Файл | CWE | Вектор CVSS v3.1 | CVSS | Джерело виявлення |
|---|---|---|---|---|---|---:|---|
| **V-01** | `T-01` | Вертикальне підвищення привілеїв у `manage_groups` | `/taskManager/manage_groups/` (`views.py:112–165`) | CWE-862, CWE-269 | `CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H` | **8.8** (високий) | Ручний аудит (FN SAST) |
| **V-02** | `T-02` | Mass Assignment при реєстрації (`UserForm`) | `/taskManager/register/` (`forms.py:71–75`, `views.py:421–463`) | CWE-915, CWE-269 | `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H` | **9.8** (критичний) | Semgrep (власне правило) + ручний аудит |
| **V-03** | `T-03` | IDOR, відсутність автентифікації та CSRF у `profile_by_id` | `/taskManager/profile/<user_id>` (`views.py:710–735`) | CWE-639, CWE-862, CWE-352 | `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H` | **9.8** (критичний) | Semgrep + ручний аудит |
| **V-04** | `T-04` | IDOR і видалення проєктів через GET у `project_delete` / `project_edit` | `/taskManager/<project_id>/project_delete/`, `/edit_project/` (`views.py:350–380`) | CWE-639, CWE-862 | `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:H/A:H` | **9.1** (критичний) | Semgrep (власне правило) + ручний аудит |
| **V-05** | `T-05` | IDOR при завантаженні файлів проєктів у `download` | `/taskManager/download/<file_id>/` (`views.py:206–217`) | CWE-639, CWE-862 | `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N` | **7.5** (високий) | Semgrep (власне правило) + ручний аудит |
| **V-06** | `T-06` | Відсутня авторизація на відлагоджувальному маршруті `tm_settings` | `/taskManager/settings/` (`views.py:837–841`) | CWE-862, CWE-200 | `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N` | **7.5** (високий) | Ручний аудит (FN SAST) |

---

## 2. Детальний аналіз верифікованих вразливостей

### 2.1. Вразливість V-01: Вертикальне підвищення привілеїв у `manage_groups`

- **Ідентифікатор CWE:** `CWE-862` (*Missing Authorization*), `CWE-269` (*Improper Privilege Management*)
- **Оцінка CVSS v3.1:** **8.8 (високий)** — `CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H`
- **Локалізація:** маршрут `url(r'^manage_groups/$', views.manage_groups)` (`taskManager_urls.py:34–35`), реалізація `app/taskManager/views.py:112–165`
- **Пов’язаний актив / загроза:** `A1` (матриця ролей і груп), `T-01`

**Аналіз першопричини (трасування коду):**  
У функції `manage_groups(request)` перевірка автентифікації виконується на рядку 116 (`if user.is_authenticated():`), однак перевірка адміністративного дозволу `if user.has_perm('can_change_group'):` розміщена **виключно в гілці `else:` (рядок 155)**, яка відповідає за відображення HTML-форми при GET-запиті. Натомість гілка `if request.method == 'POST':` (рядки 120–152) одразу зчитує параметри `accesslevel` і `userid` та додає вказаного користувача до групи `admin_g`, `project_managers` або `team_member` без жодної перевірки прав ініціатора запиту:

```python
# app/taskManager/views.py:116-163 (скорочено)
if user.is_authenticated():
    user_list = User.objects.order_by('date_joined')
    if request.method == 'POST':
        post_data = request.POST.dict()
        accesslevel = post_data["accesslevel"].strip()
        if accesslevel in ['admin_g', 'project_managers', 'team_member']:
            grp = Group.objects.get(name=accesslevel)
            specified_user = User.objects.get(pk=post_data["userid"])
            specified_user.groups.add(grp)   # <-- Відсутня перевірка прав!
            specified_user.save()
    else:
        if user.has_perm('can_change_group'):  # <-- Перевірка лише у GET!
            return render_to_response('taskManager/manage_groups.html', ...)
```

**Механізм порушення та вплив:**  
Звичайний автентифікований учасник команди (`team_member`, наприклад обліковий запис `dade`) при зверненні GET-запитом на `/taskManager/manage_groups/` отримує перенаправлення (відмову в доступі), що створює хибне враження захищеності інтерфейсу. Проте при прямому POST-запиті на цей самий маршрут перевірка `has_perm('can_change_group')` повністю оминається, і непривілейований користувач може призначити собі (або іншому користувачеві) роль `admin_g`. Це призводить до повної компрометації моделі розмежування доступу (порушення конфіденційності, цілісності та доступності).

**Рекомендований контрзахід (для Етапу 4):**  
Застосувати `@login_required` та перенести перевірку прав адміністратора (`request.user.is_superuser or request.user.groups.filter(name='admin_g').exists()`) **на початок функції до розгалуження за HTTP-методом**, повертаючи `HttpResponseForbidden` (`403 Forbidden`) для непривілейованих користувачів.

**Підтвердження на локальному стенді (`127.0.0.1:8000`):** відсутність перевірки прав у POST-гілці `manage_groups` підтверджено автоматизованим тестом `test_v01_manage_groups_blocks_regular_user_post` на базовій збірці `baseline-vulnerable` (Етап 4, `reports/before/regression_tests_before.txt`): POST-запит від звичайного користувача `sec_member` повернув **`HTTP 200`** замість очікуваного `403 Forbidden` (`AssertionError: 200 != 403`).

---

### 2.2. Вразливість V-02: Масове призначення полів (*Mass Assignment*) у `register` (`UserForm`)

- **Ідентифікатор CWE:** `CWE-915` (*Improperly Controlled Modification of Dynamically-Determined Object Attributes*), `CWE-269`
- **Оцінка CVSS v3.1:** **9.8 (критичний)** — `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H`
- **Локалізація:** маршрут `url(r'^register/$', views.register)` (`taskManager_urls.py:31`), форма `UserForm` (`app/taskManager/forms.py:71–75`), обробник `register` (`app/taskManager/views.py:421–463`)
- **Пов’язаний актив / загроза:** `A1` (облікові записи та привілеї), `T-02`

**Аналіз першопричини (трасування коду):**  
Форма реєстрації `UserForm` успадковується від `forms.ModelForm`, прив’язана до системної моделі `django.contrib.auth.models.User` і використовує чорний список (`exclude`) замість білого списку дозволених полів (`fields`):

```python
# app/taskManager/forms.py:71-75
class UserForm(forms.ModelForm):
    """ User registration form """
    class Meta:
        model = User
        exclude = ['groups', 'user_permissions', 'last_login', 'date_joined', 'is_active']
```

У моделі `auth.User` привілейовані булеві атрибути `is_superuser` та `is_staff` **не потрапили до `exclude`**. У функції `register` (`views.py:429–435`) дані запиту напряму передаються у `UserForm(data=request.POST)` і зберігаються через `user = user_form.save()`, причому сервер не перевизначає службові прапорці після збереження (а призначення групи `team_member` на рядках 440–441 взагалі закоментовано).

**Механізм порушення та вплив:**  
Оскільки реєстрація відкрита для анонімних користувачів (`PR:N`), у момент надсилання форми будь-який неавтентифікований клієнт може передати у тілі POST-запиту додаткові параметри моделі (`is_superuser`, `is_staff`). Django автоматично прив’язує їх до нового об’єкта `User`, створюючи повноправного суперкористувача з доступом до всіх даних і стандартної панелі `/admin/`. Ця вразливість утворює найдешевший шлях атаки в дереві атак Етапу 1 ($1{,}0\text{ год}$).

**Рекомендований контрзахід (для Етапу 4):**  
Замінити `exclude` у `UserForm.Meta` на явний білий список `fields = ['username', 'first_name', 'last_name', 'email', 'password']`, зберігати об’єкт через `commit=False`, примусово встановлювати `user.is_staff = False`, `user.is_superuser = False` та призначати нового користувача до групи `team_member`.

**Підтвердження на локальному стенді (`127.0.0.1:8000`):** форма `/taskManager/register/` відкрита анонімному користувачу (`HTTP 200 OK`, рис. 3.1), а можливість призначення `is_superuser=True` через форму підтверджено тестом `test_v02_register_ignores_privileged_fields` на `baseline-vulnerable` (`AssertionError: True is not false`, `reports/before/regression_tests_before.txt`).

![Форма реєстрації /taskManager/register/ на базовому стенді](screenshots/v02.png)
*Рисунок 3.1 – Сторінка реєстрації `/taskManager/register/` (`HTTP 200 OK`, анонімний доступ до `UserForm`)*

---

### 2.3. Вразливість V-03: Горизонтальний та вертикальний IDOR, відсутність автентифікації та CSRF у `profile_by_id`

- **Ідентифікатор CWE:** `CWE-639` (*Authorization Bypass Through User-Controlled Key*), `CWE-862`, `CWE-352` (*CSRF*)
- **Оцінка CVSS v3.1:** **9.8 (критичний)** — `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H`
- **Локалізація:** маршрут `url(r'^profile/(?P<user_id>\d+)$', views.profile_by_id)` (`taskManager_urls.py:43–44`), реалізація `app/taskManager/views.py:710–735`
- **Пов’язаний актив / загроза:** `A1` (облікові записи), `A6` (персональні дані), `T-03`

**Аналіз першопричини (трасування коду):**  
У функції `profile_by_id(request, user_id)` поєднано одразу чотири дефекти контролю доступу й цілісності:
1. Відсутня перевірка автентифікації (`@login_required`).
2. Відсутня перевірка власника (`int(user_id) == request.user.id`): об’єкт завантажується напряму за числовим параметром URL `user = User.objects.get(pk=user_id)` (рядок 712).
3. Після валідації `ProfileForm` обробник ігнорує `form.cleaned_data` і читає сирі поля `request.POST.get('username')` та `request.POST.get('password')` (рядки 718, 726–727), яких немає у формі, виконуючи `user.set_password(...)` без перевірки старого пароля.
4. Декоратор `@csrf_exempt` (рядок 710) повністю вимикає захист від CSRF.

```python
# app/taskManager/views.py:710-732 (скорочено)
@csrf_exempt
def profile_by_id(request, user_id):
    user = User.objects.get(pk=user_id)   # <-- Немає auth та перевірки власника
    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES)
        if form.is_valid():
            if request.POST.get('username') != user.username:
                user.username = request.POST.get('username')
            ...
            if request.POST.get('password'):
                user.set_password(request.POST.get('password'))  # <-- Зміна чужого пароля
            user.save()
```

**Механізм порушення та вплив:**  
Послідовні цілочисельні первинні ключі (`user_id = 1, 2, ...`, де `1` відповідає суперкористувачу `admin`) дозволяють навіть неавтентифікованому користувачу (`PR:N`) переглядати персональні дані (`email`, ім’я, прізвище) будь-якого облікового запису та перезаписувати його пароль, що призводить до повного захоплення акаунта адміністратора.

**Рекомендований контрзахід (для Етапу 4):**  
Додати `@login_required`, прибрати `@csrf_exempt`, перевіряти `if request.user.id != int(user_id) and not request.user.is_superuser: return HttpResponseForbidden(...)`, використовувати виключно `form.cleaned_data` і вилучити зміну пароля з цього обробника (залишивши її лише у захищеному `change_password` із перевіркою старого пароля).

**Підтвердження на локальному стенді (`127.0.0.1:8000`):** прямий анонімний запит `GET http://127.0.0.1:8000/taskManager/profile/1` у приватному вікні браузера (без cookie `sessionid`) повернув **`HTTP 200 OK`** із відображенням профілю адміністратора (`Username: admin`, `Email: admin@tm.com`, рис. 3.2).

![Анонімний доступ до профілю адміністратора /taskManager/profile/1 (200 OK)](screenshots/v03.png)
*Рисунок 3.2 – Підтвердження V-03: анонімне відкриття `/taskManager/profile/1` (`HTTP 200 OK`, профіль `admin`)*

---

### 2.4. Вразливість V-04: Несанкціоноване видалення та редагування проєктів (IDOR + GET-видалення) у `project_delete` і `project_edit`

- **Ідентифікатор CWE:** `CWE-639` (*IDOR*), `CWE-862` (*Missing Authorization*)
- **Оцінка CVSS v3.1:** **9.1 (критичний)** — `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:H/A:H`
- **Локалізація:** маршрути `^(?P<project_id>\d+)/project_delete/$` та `^(?P<project_id>\d+)/edit_project/$` (`taskManager_urls.py:51–56`), реалізація `app/taskManager/views.py:350–380`
- **Пов’язаний актив / загроза:** `A4` (дані проєктів, задач і нотаток), `T-04`

**Аналіз першопричини (трасування коду):**  
У той час як `project_details` (`views.py:512–519`) перевіряє належність користувача до проєкту через `Project.objects.filter(users_assigned=request.user.id, pk=project_id)`, значно критичніші змінювальні обробники `project_edit` та `project_delete` повністю позбавлені контролю доступу:

```python
# app/taskManager/views.py:350-380 (скорочено)
def project_edit(request, project_id):
    proj = Project.objects.get(pk=project_id)     # <-- Без auth, ролі та users_assigned
    if request.method == 'POST':
        ...
        proj.save()

def project_delete(request, project_id):
    # IDOR
    project = Project.objects.get(pk=project_id)  # <-- Видаляє навіть на GET-запит!
    project.delete()
    return redirect('/taskManager/dashboard')
```

Додатково `project_delete` виконує деструктивну операцію **на будь-який HTTP-метод, включно з GET**, що суперечить семантиці ідемпотентності HTTP та автоматично робить маршрут вразливим до CSRF навіть за активного `CsrfViewMiddleware`. Аналогічна архітектурна вада (відсутність auth/membership check) повторюється в обробниках `task_edit`, `task_delete`, `task_complete`, `note_create`, `note_edit`, `note_delete` (`T-07`).

**Механізм порушення та вплив:**  
Неавтентифікований користувач або сторонній учасник команди, не призначений на проєкт, може за числовим `project_id` змінити опис/пріоритет чужого проєкту або безповоротно видалити проєкт разом із каскадно пов’язаними задачами й нотатками, що порушує цілісність і доступність бізнес-даних (`I:H/A:H`).

**Рекомендований контрзахід (для Етапу 4):**  
Додати `@login_required`, запровадити централізовану перевірку належності до проєкту (`users_assigned=request.user`) та ролі (`project_managers` / `admin_g` / `is_superuser`), повертати `403 Forbidden` при порушенні прав і заборонити видалення через GET (дозволити лише `POST` із CSRF-токеном).

**Підтвердження на локальному стенді (`127.0.0.1:8000`):** анонімний запит `GET http://127.0.0.1:8000/taskManager/1/edit_project/` повернув **`HTTP 200 OK`** із відкритою формою редагування проєкту `Default` (рис. 3.3), а можливість неавторизованого видалення через `GET /taskManager/1/project_delete/` підтверджено тестом `test_v04_project_delete_and_edit_enforce_access_and_post` на `baseline-vulnerable`.

![Анонімний доступ до редагування проєкту /taskManager/1/edit_project/ (200 OK)](screenshots/v04.png)
*Рисунок 3.3 – Підтвердження V-04: анонімне відкриття форми `/taskManager/1/edit_project/` (`HTTP 200 OK`)*

---

### 2.5. Вразливість V-05: Несанкціоноване завантаження чужих файлів проєктів (IDOR) у `download`

- **Ідентифікатор CWE:** `CWE-639` (*IDOR*), `CWE-862` (*Missing Authorization*)
- **Оцінка CVSS v3.1:** **7.5 (високий)** — `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N`
- **Локалізація:** маршрут `url(r'^download/(?P<file_id>\d+)/$', views.download)` (`taskManager_urls.py:23–24`), реалізація `app/taskManager/views.py:206–217`
- **Пов’язаний актив / загроза:** `A5` (файли проєктів), `T-05`

**Аналіз першопричини (трасування коду):**  
Функція `download(request, file_id)` не перевіряє ні автентифікацію користувача, ні його участь у проєкті, до якого прикріплено файл (`file.project.users_assigned`). Крім того, шлях формується конкатенацією рядків без канонізації в межах каталогу завантажень:

```python
# app/taskManager/views.py:206-217
def download(request, file_id):
    file = File.objects.get(pk=file_id)           # <-- Без auth та перевірки project.users_assigned
    abspath = open(
        os.path.dirname(os.path.realpath(__file__)) + file.path, 'rb')
    response = HttpResponse(content=abspath.read())
    response['Content-Type'] = mimetypes.guess_type(file.path)[0]
    response['Content-Disposition'] = 'attachment; filename=%s' % file.name
    return response
```

**Механізм порушення та вплив:**  
Пряме звернення за послідовними ідентифікаторами `file_id` (`1, 2, 3, ...`) дозволяє неавтентифікованому клієнту або користувачу з іншої команди завантажити всі прикріплені документи сторонніх проєктів, що веде до витоку конфіденційних файлів (`C:H`).

**Рекомендований контрзахід (для Етапу 4):**  
Додати `@login_required`, перевіряти `file.project.users_assigned.filter(pk=request.user.pk).exists()` (або права `admin_g` / `is_superuser`), повертати `403 Forbidden` при відсутності прав, використовувати контекстний менеджер `with open(...)` і перевіряти належність `os.path.realpath(...)` до каталогу `uploads/`.

**Підтвердження на локальному стенді (`127.0.0.1:8000`):** попри відсутність авторизації на перегляд проєкту (*«You are not authorized to view this project»*), прямий анонімний запит `GET http://127.0.0.1:8000/taskManager/download/2/` повернув **`HTTP 200 OK`** із заголовком `Content-Disposition: attachment; filename=Test-Task-Incoded` та завантажив файл проєкту (рис. 3.4).

![Несанкціоноване завантаження файлу /taskManager/download/2/ (200 OK)](screenshots/v05.png)
*Рисунок 3.4 – Підтвердження V-05: анонімне завантаження файлу проєкту через `/taskManager/download/2/` (`HTTP 200 OK`)*

---

### 2.6. Вразливість V-06: Розкриття системної конфігурації (`request.META`) без авторизації у `tm_settings`

- **Ідентифікатор CWE:** `CWE-862` (*Missing Authorization*), `CWE-200` (*Exposure of Sensitive Information to an Unauthorized Actor*)
- **Оцінка CVSS v3.1:** **7.5 (високий)** — `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N`
- **Локалізація:** маршрут `url(r'^settings/$', views.tm_settings)` (`taskManager_urls.py:96`), реалізація `app/taskManager/views.py:837–841`
- **Пов’язаний актив / загроза:** `A2` (конфігурація та змінні середовища), `T-06`

**Аналіз першопричини (трасування коду):**  
У таблиці маршрутів залишено відлагоджувальний маршрут `# Settings - DEBUG` (`/taskManager/settings/`), обробник якого безумовно передає весь словник `request.META` у шаблон `settings.html` без перевірки автентифікації, прав адміністратора або прапорця `DEBUG`:

```python
# app/taskManager/views.py:837-841
def tm_settings(request):
    settings_list = request.META
    return render(request, 'taskManager/settings.html', {'settings': settings_list})
```

**Механізм порушення та вплив:**  
Словник `request.META` у Django містить усі змінні середовища процесу (включно з потенційними секретами, такими як `DJANGO_SECRET_KEY` після його перенесення в ENV, шляхами файлової системи, параметрами проксі та заголовками запиту). Доступ до цього маршруту відкритий для будь-якого анонімного користувача (`PR:N`), причому автоматизовані SAST-сканери Етапу 2 пропустили цей дефект (*False Negative*).

**Рекомендований контрзахід (для Етапу 4):**  
Обмежити доступ до `/taskManager/settings/` виключно суперкористувачами (`@login_required` + `request.user.is_superuser`, інакше `403 Forbidden`) та фільтрувати чутливі змінні середовища (або повністю вилучити відлагоджувальний маршрут, оскільки він не потрібен для бізнес-функцій Task Manager).

**Підтвердження на локальному стенді (`127.0.0.1:8000`):** анонімний запит `GET http://127.0.0.1:8000/taskManager/settings/` без cookie сесії повернув **`HTTP 200 OK`** та розкрив повний перелік змінних `request.META` контейнера (`HOSTNAME`, `HOME: /home/appuser`, `PWD: /app`, `DJANGO_SETTINGS_MODULE`, версії Python тощо, рис. 3.5).

![Розкриття request.META на /taskManager/settings/ (200 OK)](screenshots/v06.png)
*Рисунок 3.5 – Підтвердження V-06: анонімний доступ до `/taskManager/settings/` (`HTTP 200 OK`, витік `request.META`)*

---

## 3. Зіставлення з результатами Етапів 1–2 та висновки за етапом 3

1. **Підтверджено 6 вразливостей контролю доступу** (`V-01`–`V-06`), з яких **3 мають критичний рівень** (`CVSS 9.1–9.8`) і **3 — високий рівень** (`CVSS 7.5–8.8`). Усі 6 вразливостей точно відповідають профілю варіанта 6 (*Broken Access Control*) та загрозам `T-01`–`T-06` із моделі загроз Етапу 1.
2. **Підтверджено критичну роль ручного аудиту:** дві з шести вразливостей (`V-01` `manage_groups` і `V-06` `tm_settings`) не виявляються жодним із п’яти автоматизованих інструментів Етапу 2, а у випадку `V-03` (`profile_by_id`) сканери зафіксували лише супутні ознаки (`@csrf_exempt` і сирий `request.POST`), не виявивши відсутності автентифікації та перевірки власника.
3. **Виявлено спільну системну першопричину:** у застосунку відсутній єдиний шар авторизації (*default deny* / повне посередництво). Перевірки прав додано фрагментарно, несиметрично між GET і POST або делеговано виключно шаблонам інтерфейсу.
4. Результати цього етапу формують точну специфікацію для **Етапу 4** — усунення всіх підтверджених вразливостей контролю доступу (а також суміжних дефектів, виявлених SAST/Secrets на Етапі 2), написання автоматизованих регресійних тестів авторизації та повторного запуску сканерів для порівняння «до/після».
