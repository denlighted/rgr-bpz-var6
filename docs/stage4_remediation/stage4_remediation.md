# Етап 4. Усунення вразливостей, регресійне тестування та повторний аналіз

**Дисципліна:** Безпека програмного забезпечення  
**Вид роботи:** Розрахунково-графічна робота (РГР)  
**Варіант:** 6  
**Об’єкт аудиту:** `django.nV` (порівняння базового тегу `baseline-vulnerable` та виправленої версії)  
**Профіль аудиту:** Контроль доступу (*Broken Access Control*)

---

## 1. Перелік внесених виправлень у коді та конфігурації

Для системного усунення всіх шести підтверджених вразливостей контролю доступу (`V-01`–`V-06`), суміжних IDOR у задачах і нотатках (`T-07`), а також критичних дефектів SAST/Secrets, виявлених на Етапі 2 (`T-08`, `T-09`, `T-12`, `T-13`, `F-14`), реалізовано **єдиний шар авторизації** в `app/taskManager/views.py` та посилено конфігурацію безпеки в `forms.py`, `misc.py`, `settings.py` і шаблонах (табл. 4.1).

*Таблиця 4.1 – Зведення внесених змін для усунення вразливостей*

| Вразливість / знахідка | Змінені файли | Суть виправлення |
|---|---|---|
| **V-01** (`T-01`, `CWE-862`) — підвищення привілеїв у `manage_groups` | `app/taskManager/views.py` | Додано `@login_required`; перевірку `_is_admin(user) or user.has_perm('can_change_group')` перенесено **до** гілки `POST/GET`, при відмові повертається `403 Forbidden`. |
| **V-02** (`T-02`, `CWE-915`) — Mass Assignment у `register` | `app/taskManager/forms.py`, `views.py` | У `UserForm.Meta` замінено `exclude` на білий список `fields = ['username', 'first_name', 'last_name', 'email', 'password']`; у `register` примусово задається `is_staff = False`, `is_superuser = False` та група `team_member`. |
| **V-03** (`T-03`, `CWE-639/862/352`) — IDOR та CSRF у `profile_by_id` | `app/taskManager/views.py`, `templates/.../profile.html` | Вилучено `@csrf_exempt`, додано `@login_required` та перевірку `request.user.id == int(user_id) or _is_admin(request.user)` (`403 Forbidden`), використано виключно `form.cleaned_data`, прибрано зміну пароля/логіна; у форму додано `{% csrf_token %}`. |
| **V-04** (`T-04`, `CWE-639/862`) — IDOR у `project_edit` / `project_delete` | `app/taskManager/views.py` | Додано `@login_required` і перевірку `_can_manage_project(request.user, proj)` (`403 Forbidden`); для `project_delete` додано `@require_POST` (GET повертає `405 Method Not Allowed`). |
| **V-05** (`T-05`, `CWE-639/862`) — IDOR у `download` | `app/taskManager/views.py` | Додано `@login_required`, перевірку `_can_access_project(request.user, file.project)` (`403 Forbidden`), канонізацію шляху `os.path.realpath` у межах `uploads/` та контекстний менеджер `with open(...)`. |
| **V-06** (`T-06`, `CWE-862/200`) — відкритий `tm_settings` | `app/taskManager/views.py` | Додано `@login_required` та перевірку `request.user.is_superuser` (`403 Forbidden`); із `request.META` відфільтровано ключі, що містять `SECRET`, `KEY`, `PASS`, `TOKEN`, `COOKIE`, `AUTH`. |
| **T-07** (`CWE-639`) — IDOR у `task_*`, `note_*`, `project_create` | `app/taskManager/views.py` | Додано `@login_required`, `get_object_or_404` та `_can_access_project` для `task_create`, `task_details`, `task_edit`, `task_delete`, `task_complete`, `note_create`, `note_edit`, `note_delete`; `@require_POST` для видалень. |
| **T-08** (`CWE-78/89`) — OS Command Injection + SQLi в `upload` | `app/taskManager/misc.py`, `views.py` | Замінено `os.system("mv ...")` на потоковий запис `uploaded_file.chunks()` із UUID-іменем файлу; замінено сирий SQL на `File.objects.create(...)`; додано `@login_required` і `_can_access_project`. |
| **T-09, T-10, T-12** (`CWE-798/502/916/1004`) — секрет, сесії, хешування | `app/taskManager/settings.py`, `docker-compose.yml` | `SECRET_KEY` винесено в `DJANGO_SECRET_KEY` (ENV); `SESSION_ENGINE` переведено на `db` із `JSONSerializer` і `SESSION_COOKIE_HTTPONLY = True`; `MD5PasswordHasher` замінено на `PBKDF2PasswordHasher`. |
| **T-13, F-14** (`CWE-352/601`) — CSRF та Open Redirect | `app/taskManager/views.py`, 3 HTML-шаблони | Прибрано `@csrf_exempt` із `change_password`, `reset_password`, `forgot_password`, додано `{% csrf_token %}` у шаблони; у `logout_view` додано перевірку `is_safe_url`. |

---

## 2. Ключові фрагменти змін коду (diff)

### 2.1. Централізований шар авторизації та виправлення `V-01` (`manage_groups`)

```diff
--- a/app/taskManager/views.py
+++ b/app/taskManager/views.py
+def _is_admin(user):
+    return user.is_authenticated() and (
+        user.is_superuser or user.groups.filter(name='admin_g').exists()
+    )
+
+def _can_access_project(user, project):
+    if not user.is_authenticated():
+        return False
+    return _is_admin(user) or project.users_assigned.filter(pk=user.pk).exists()
+
+@login_required
 def manage_groups(request):
     user = request.user
-    if user.is_authenticated():
-        if request.method == 'POST':
-            ... # відсутня перевірка прав у POST
-        else:
-            if user.has_perm('can_change_group'):
-                ...
+    if not (_is_admin(user) or user.has_perm('can_change_group')):
+        return HttpResponseForbidden('Insufficient permissions to manage groups')
+    if request.method == 'POST':
+        ...
```

### 2.2. Виправлення `V-02` (Mass Assignment у `UserForm` та `register`)

```diff
--- a/app/taskManager/forms.py
+++ b/app/taskManager/forms.py
 class UserForm(forms.ModelForm):
     class Meta:
         model = User
-        exclude = ['groups', 'user_permissions', 'last_login', 'date_joined', 'is_active']
+        fields = ['username', 'first_name', 'last_name', 'email', 'password']
```

```diff
--- a/app/taskManager/views.py
+++ b/app/taskManager/views.py
         if user_form.is_valid():
-            user = user_form.save()
-            user.set_password(user.password)
+            user = user_form.save(commit=False)
+            user.is_staff = False
+            user.is_superuser = False
+            user.set_password(user_form.cleaned_data['password'])
+            user.save()
+            grp, _ = Group.objects.get_or_create(name='team_member')
+            user.groups.add(grp)
```

### 2.3. Виправлення `V-03`, `V-04`, `V-05`, `V-06` (`profile_by_id`, `project_delete`, `download`, `tm_settings`)

```diff
--- a/app/taskManager/views.py
+++ b/app/taskManager/views.py
-@csrf_exempt
+@login_required
 def profile_by_id(request, user_id):
-    user = User.objects.get(pk=user_id)
+    if request.user.id != int(user_id) and not _is_admin(request.user):
+        return HttpResponseForbidden('Not authorized to access another user profile')
+    user = get_object_or_404(User, pk=user_id)
...
+@login_required
+@require_POST
 def project_delete(request, project_id):
-    project = Project.objects.get(pk=project_id)
+    project = get_object_or_404(Project, pk=project_id)
+    if not _can_manage_project(request.user, project):
+        return HttpResponseForbidden('Not authorized to delete this project')
     project.delete()
...
+@login_required
 def tm_settings(request):
-    settings_list = request.META
-    return render(request, 'taskManager/settings.html', {'settings': settings_list})
+    if not request.user.is_superuser:
+        return HttpResponseForbidden('Superuser access required')
+    sensitive_tokens = ('SECRET', 'KEY', 'PASS', 'TOKEN', 'COOKIE', 'AUTH')
+    safe_settings = {k: v for k, v in request.META.items()
+                     if not any(tok in k.upper() for tok in sensitive_tokens)}
+    return render(request, 'taskManager/settings.html', {'settings': safe_settings})
```

---

## 3. Автоматизовані регресійні тести безпеки (до та після виправлень)

Написано набір із **9 автоматизованих тестів** на базі `django.test.TestCase` у файлі [`app/taskManager/tests.py`](../../app/taskManager/tests.py) (`AccessControlRegressionTests`), що охоплюють усі шість вразливостей `V-01`–`V-06`, IDOR у задачах/нотатках (`T-07`), налаштування безпеки (`T-09`/`T-12`), а також перевіряють збереження легітимної функціональності для авторизованих користувачів (позитивні сценарії).

Тести запускалися всередині Docker-контейнера командою `python /app/manage.py test taskManager --verbosity=2` у двох станах:
- **До виправлень** (`baseline-vulnerable`, повний лог: [`reports/before/regression_tests_before.txt`](../../reports/before/regression_tests_before.txt));
- **Після виправлень** (перезібраний контейнер, повний лог: [`reports/after/regression_tests_after.txt`](../../reports/after/regression_tests_after.txt)).

*Таблиця 4.2 – Результати виконання регресійних тестів «до» та «після» виправлень*

| Назва тесту (`AccessControlRegressionTests`) | Перевірювана вразливість | До виправлень | Після виправлень |
|---|---|---|---|
| `test_v01_manage_groups_blocks_regular_user_post` | V-01 (`manage_groups` POST без прав) | **FAIL** (`200 != 403`) | **OK** (`403 Forbidden`) |
| `test_v01_manage_groups_allows_admin_post` | Позитивний тест (адмін змінює групу) | **OK** | **OK** |
| `test_v02_register_ignores_privileged_fields` | V-02 (Mass Assignment `is_superuser`) | **FAIL** (`True is not false`) | **OK** (`is_superuser=False`, `team_member`) |
| `test_v03_profile_by_id_requires_auth_and_owner` | V-03 (`profile_by_id` auth + IDOR + власний доступ) | **FAIL** (`200 != 302`) | **OK** (`302` аноніму, `403` сторонньому, `200` власнику) |
| `test_v04_project_delete_and_edit_enforce_access_and_post` | V-04 (`project_delete` / `edit` + GET-видалення) | **FAIL** (проєкт видалено анонімом) | **OK** (`302`/`403`/`405`) |
| `test_v05_download_requires_auth_and_project_membership` | V-05 (`download` IDOR + доступ учасника) | **FAIL** (`200 != 302`) | **OK** (`302`/`403`, `200` учаснику) |
| `test_v06_tm_settings_restricted_to_superuser` | V-06 (`tm_settings` лише для суперкористувача) | **FAIL** (`200 != 302`) | **OK** (`302`/`403`, `200` адміну без `SECRET_KEY`) |
| `test_t07_task_and_note_idor_blocked` | T-07 (IDOR у `task_details`, `task_delete`, `note_delete`) | **FAIL** (`200 != 403`) | **OK** (`403 Forbidden`) |
| `test_t09_t12_security_settings_hardened` | T-09/T-12 (`SECRET_KEY`, `JSONSerializer`, `HttpOnly`, `PBKDF2`) | **FAIL** (захардкоджений ключ) | **OK** |
| **Разом** | **9 тестів** | **1 OK / 8 FAIL** | **9 OK / 0 FAIL** |

Фрагмент виводу після виправлень (`reports/after/regression_tests_after.txt`):

```text
test_t07_task_and_note_idor_blocked (taskManager.tests.AccessControlRegressionTests) ... ok
test_t09_t12_security_settings_hardened (taskManager.tests.AccessControlRegressionTests) ... ok
test_v01_manage_groups_allows_admin_post (taskManager.tests.AccessControlRegressionTests) ... ok
test_v01_manage_groups_blocks_regular_user_post (taskManager.tests.AccessControlRegressionTests) ... ok
test_v02_register_ignores_privileged_fields (taskManager.tests.AccessControlRegressionTests) ... ok
test_v03_profile_by_id_requires_auth_and_owner (taskManager.tests.AccessControlRegressionTests) ... ok
test_v04_project_delete_and_edit_enforce_access_and_post (taskManager.tests.AccessControlRegressionTests) ... ok
test_v05_download_requires_auth_and_project_membership (taskManager.tests.AccessControlRegressionTests) ... ok
test_v06_tm_settings_restricted_to_superuser (taskManager.tests.AccessControlRegressionTests) ... ok
----------------------------------------------------------------------
Ran 9 tests in 0.715s
OK
```

Додаткова перевірка працездатності перезібраного контейнера на `http://127.0.0.1:8000/` підтвердила коректну відповідь `HTTP 200` для головної сторінки, а також блокування несанкціонованого доступу в браузері (рис. 4.1–4.3):
- анонімне звернення до `/taskManager/settings/` та `/taskManager/profile/1` повертає **`302 Found`** із перенаправленням на `/taskManager/login/?next=...`;
- звернення звичайного автентифікованого користувача (`team_member`, із активною `sessionid` cookie) до `/taskManager/settings/` повертає **`403 Forbidden`** (`Superuser access required`).

![Блокування анонімного доступу до /taskManager/settings/ (302 Found)](../stage3_manual_verification/screenshots/after_302-1.png)
*Рисунок 4.1 – Після виправлення: анонімний запит на `/taskManager/settings/` перенаправляється на вхід (`302 Found`)*

![Блокування анонімного доступу до /taskManager/profile/1 (302 Found)](../stage3_manual_verification/screenshots/after_302-2.png)
*Рисунок 4.2 – Після виправлення: анонімний запит на `/taskManager/profile/1` перенаправляється на вхід (`302 Found`)*

![Блокування доступу непривілейованого користувача до /taskManager/settings/ (403 Forbidden)](../stage3_manual_verification/screenshots/after_403.png)
*Рисунок 4.3 – Після виправлення: звичайний автентифікований користувач отримує `403 Forbidden` на `/taskManager/settings/`*

---

## 4. Повторний запуск інструментів автоматизованого аналізу («до» та «після»)

Після внесення виправлень усі п’ять інструментів із Етапу 2 запущено повторно з ідентичними версіями та правилами (`reports/after/`). Порівняння результатів наведено в табл. 4.3.

*Таблиця 4.3 – Порівняння результатів автоматизованого аналізу «до» та «після» виправлень*

| Інструмент | До виправлень (Усього / TP / FP / Дубл.) | Після виправлень (Усього / TP / FP / Дубл.) | Зміна за підтвердженими TP |
|---|---|---|---|
| `Bandit 1.7.10` | 5 (3 TP / 2 FP / 0) | 5 (**0 TP** / 5 FP* / 0) | **−3 TP (−100%)** — усунуто `B605`, `B608`, `B105 (SECRET_KEY)` |
| `Semgrep 1.86.0` (`p/django` + 7 власних правил) | 51 (43 TP / 6 FP / 2 дубл.) | 8 (**0 TP** / 8 FP** / 0 дубл.) | **−43 TP (−100%)** — усі 4 Error та 39 Warning TP усунуто |
| `Gitleaks` (`security/gitleaks.toml`) | 1 (1 TP / 0 FP) | 0 (**0 TP** / 0 FP) | **−1 TP (−100%)** — `SECRET_KEY` вилучено з коду |
| `pip-audit 2.7.3` + `CycloneDX 1.5` | 29 CVE (14 TP / 15 FP) | 29 CVE (14 TP / 15 FP) | **Без змін (залишковий ризик)** — `Django==1.8.3` (EOL) |
| **Регресійні тести (`manage.py test`)** | **1 OK / 8 FAIL** | **9 OK / 0 FAIL** | **+8 тестів перейшли у статус OK** |

*Примітки щодо залишкових FP після виправлень:*
- \* У `Bandit` залишилися виключно хибні спрацювання рівня `LOW`: 2 попередніх `B105` на очищенні `userprofile.reset_token = ''` (`views.py:714, 730`) і 3 `B106` на синтетичних тестових паролях у новому файлі `tests.py`.
- \*\* У `Semgrep` залишилися 4 попередніх FP власного правила на вже захищених обробниках (`manage_tasks`, `manage_projects`, `project_details`) та 4 FP стандартного правила `django-no-csrf-token` на шаблонах, які фактично містять тег `{% csrf_token %}`. Жодного `ERROR` і жодного підтвердженого `TP` не залишилося.

---

## 5. Висновки за етапом 4

1. Усі **6 верифікованих вразливостей контролю доступу (`V-01`–`V-06`)** та суміжні дефекти коду/конфігурації (`T-07`, `T-08`, `T-09`, `T-10`, `T-12`, `T-13`, `F-14`) успішно усунуто в кодовій базі `django.nV` без порушення штатної роботи застосунку.
2. Автоматизований набір регресійних тестів (`app/taskManager/tests.py`) документально підтвердив перехід із **8 провалених тестів безпеки до виправлень** на **9 із 9 пройдених тестів (`OK`) після виправлень**.
3. Повторний прогон SAST та пошуку секретів (`Bandit`, `Semgrep`, `Gitleaks`) зафіксував **100% зменшення підтверджених TP-знахідок** у коді й конфігурації (з 47 TP до 0 TP).
4. Єдиним суттєвим залишковим ризиком залишається залежність **`Django==1.8.3`** (14 застосовних CVE за `pip-audit`) та організаційно-архітектурні заходи (журнал аудиту `T-14`, обмеження розміру файлів `T-15`, TLS для SMTP `T-16` у промисловому середовищі) — план їх усунення буде сформульовано на **Етапі 5**.
