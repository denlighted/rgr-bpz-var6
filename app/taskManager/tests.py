"""Регресійні тести безпеки (контроль доступу та базова конфігурація) для django.nV.

Варіант 6 — Профіль аудиту: контроль доступу (Broken Access Control).
Тести повинні ПАДАТИ на базовій вразливій версії (baseline-vulnerable)
та ПРОХОДИТИ після внесення виправлень на Етапі 4.
"""

import os
import tempfile

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.test import Client, TestCase
from django.utils import timezone

from taskManager.models import File, Notes, Project, Task, UserProfile


class AccessControlRegressionTests(TestCase):
    """Автоматизована перевірка контролю доступу для V-01..V-06 та суміжних дефектів."""

    def setUp(self):
        self.admin_group, _ = Group.objects.get_or_create(name='admin_g')
        self.pm_group, _ = Group.objects.get_or_create(name='project_managers')
        self.member_group, _ = Group.objects.get_or_create(name='team_member')

        self.admin = User.objects.create_superuser(
            username='sec_admin',
            email='admin@example.test',
            password='AdminTestPassword123!',
        )
        self.admin.groups.add(self.admin_group)
        UserProfile.objects.create(user=self.admin)

        self.owner = User.objects.create_user(
            username='sec_owner',
            email='owner@example.test',
            password='OwnerTestPassword123!',
        )
        self.owner.groups.add(self.pm_group)
        UserProfile.objects.create(user=self.owner)

        self.member = User.objects.create_user(
            username='sec_member',
            email='member@example.test',
            password='MemberTestPassword123!',
        )
        self.member.groups.add(self.member_group)
        UserProfile.objects.create(user=self.member)

        now = timezone.now()
        self.project = Project.objects.create(
            title='Confidential Project',
            text='Internal scope',
            start_date=now,
            due_date=now,
            priority=1,
        )
        self.project.users_assigned.add(self.owner)

        self.task = Task.objects.create(
            project=self.project,
            title='Internal Task',
            text='Task details',
            start_date=now,
            due_date=now,
            completed=False,
        )
        self.task.users_assigned.add(self.owner)

        self.note = Notes.objects.create(
            task=self.task,
            title='Internal Note',
            text='Note body',
            user='sec_owner',
        )

        # Тестовий файл у каталозі uploads для перевірки маршруту download
        upload_dir = os.path.join(
            os.path.dirname(os.path.realpath(__file__)),
            'static', 'taskManager', 'uploads',
        )
        if not os.path.exists(upload_dir):
            os.makedirs(upload_dir)
        self.test_file_name = 'regression_test_doc.txt'
        self.test_file_abs = os.path.join(upload_dir, self.test_file_name)
        with open(self.test_file_abs, 'wb') as fh:
            fh.write(b'synthetic-project-document')

        self.proj_file = File.objects.create(
            name=self.test_file_name,
            path='/static/taskManager/uploads/' + self.test_file_name,
            project=self.project,
        )

    def tearDown(self):
        if os.path.exists(self.test_file_abs):
            os.remove(self.test_file_abs)

    def _login(self, username, password):
        client = Client()
        resp = client.post('/taskManager/login/', {
            'username': username,
            'password': password,
        })
        self.assertEqual(resp.status_code, 302)
        return client

    # --- V-01: manage_groups vertical privilege escalation ---
    def test_v01_manage_groups_blocks_regular_user_post(self):
        client = self._login('sec_member', 'MemberTestPassword123!')
        resp = client.post('/taskManager/manage_groups/', {
            'userid': str(self.member.id),
            'accesslevel': 'admin_g',
        })
        self.assertEqual(resp.status_code, 403)
        self.member.refresh_from_db()
        self.assertFalse(self.member.groups.filter(name='admin_g').exists())

    def test_v01_manage_groups_allows_admin_post(self):
        client = self._login('sec_admin', 'AdminTestPassword123!')
        resp = client.post('/taskManager/manage_groups/', {
            'userid': str(self.member.id),
            'accesslevel': 'project_managers',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(self.member.groups.filter(name='project_managers').exists())

    # --- V-02: register Mass Assignment (is_superuser / is_staff) ---
    def test_v02_register_ignores_privileged_fields(self):
        client = Client()
        resp = client.post('/taskManager/register/', {
            'username': 'new_standard_user',
            'first_name': 'Test',
            'last_name': 'User',
            'email': 'newuser@example.test',
            'password': 'NewUserPass123!',
            'is_superuser': 'True',
            'is_staff': 'True',
        })
        self.assertEqual(resp.status_code, 200)
        created = User.objects.get(username='new_standard_user')
        self.assertFalse(created.is_superuser)
        self.assertFalse(created.is_staff)
        self.assertTrue(created.groups.filter(name='team_member').exists())

    # --- V-03: profile_by_id IDOR + missing auth + CSRF ---
    def test_v03_profile_by_id_requires_auth_and_owner(self):
        # 1. Анонімний користувач перенаправляється на логін
        anon = Client()
        resp_anon = anon.get('/taskManager/profile/%d' % self.admin.id)
        self.assertEqual(resp_anon.status_code, 302)

        # 2. Інший автентифікований користувач отримує 403 і не змінює чужий профіль/пароль
        member_client = self._login('sec_member', 'MemberTestPassword123!')
        resp_idor = member_client.post('/taskManager/profile/%d' % self.admin.id, {
            'username': 'sec_admin',
            'first_name': 'Changed',
            'last_name': 'Name',
            'email': 'changed@example.test',
            'password': 'OverwrittenPassword123!',
        })
        self.assertEqual(resp_idor.status_code, 403)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.email, 'admin@example.test')
        self.assertTrue(self.admin.check_password('AdminTestPassword123!'))

        # 3. Власник може переглядати власний профіль
        resp_self = member_client.get('/taskManager/profile/%d' % self.member.id)
        self.assertEqual(resp_self.status_code, 200)

    # --- V-04: project_delete & project_edit IDOR + GET deletion ---
    def test_v04_project_delete_and_edit_enforce_access_and_post(self):
        # 1. Неавторизований запит блокується
        anon = Client()
        resp_anon = anon.get('/taskManager/%d/project_delete/' % self.project.id)
        self.assertEqual(resp_anon.status_code, 302)
        self.assertTrue(Project.objects.filter(pk=self.project.id).exists())

        # 2. Непризначений користувач отримує 403 на edit і delete
        member_client = self._login('sec_member', 'MemberTestPassword123!')
        resp_edit = member_client.post('/taskManager/%d/edit_project/' % self.project.id, {
            'title': 'Modified',
            'text': 'Modified',
            'project_priority': '2',
            'project_duedate': '1700000000',
        })
        self.assertEqual(resp_edit.status_code, 403)

        resp_del_post = member_client.post('/taskManager/%d/project_delete/' % self.project.id)
        self.assertEqual(resp_del_post.status_code, 403)
        self.assertTrue(Project.objects.filter(pk=self.project.id).exists())

        # 3. Навіть власник не може видаляти проєкт методом GET (405 Method Not Allowed)
        owner_client = self._login('sec_owner', 'OwnerTestPassword123!')
        resp_get_del = owner_client.get('/taskManager/%d/project_delete/' % self.project.id)
        self.assertEqual(resp_get_del.status_code, 405)
        self.assertTrue(Project.objects.filter(pk=self.project.id).exists())

    # --- V-05: download file IDOR ---
    def test_v05_download_requires_auth_and_project_membership(self):
        # 1. Анонімний запит блокується
        anon = Client()
        resp_anon = anon.get('/taskManager/download/%d/' % self.proj_file.id)
        self.assertEqual(resp_anon.status_code, 302)

        # 2. Користувач поза проєктом отримує 403
        member_client = self._login('sec_member', 'MemberTestPassword123!')
        resp_other = member_client.get('/taskManager/download/%d/' % self.proj_file.id)
        self.assertEqual(resp_other.status_code, 403)

        # 3. Учасник проєкту може завантажити файл
        owner_client = self._login('sec_owner', 'OwnerTestPassword123!')
        resp_ok = owner_client.get('/taskManager/download/%d/' % self.proj_file.id)
        self.assertEqual(resp_ok.status_code, 200)
        self.assertEqual(resp_ok.content, b'synthetic-project-document')

    # --- V-06: tm_settings restricted to superuser ---
    def test_v06_tm_settings_restricted_to_superuser(self):
        anon = Client()
        self.assertEqual(anon.get('/taskManager/settings/').status_code, 302)

        member_client = self._login('sec_member', 'MemberTestPassword123!')
        self.assertEqual(member_client.get('/taskManager/settings/').status_code, 403)

        admin_client = self._login('sec_admin', 'AdminTestPassword123!')
        resp_admin = admin_client.get('/taskManager/settings/')
        self.assertEqual(resp_admin.status_code, 200)
        self.assertNotIn(b'SECRET_KEY', resp_admin.content)

    # --- T-07: task & note IDOR ---
    def test_t07_task_and_note_idor_blocked(self):
        member_client = self._login('sec_member', 'MemberTestPassword123!')

        resp_task = member_client.get('/taskManager/%d/%d/' % (self.project.id, self.task.id))
        self.assertEqual(resp_task.status_code, 403)

        resp_del_task = member_client.post('/taskManager/%d/task_delete/%d' % (self.project.id, self.task.id))
        self.assertEqual(resp_del_task.status_code, 403)
        self.assertTrue(Task.objects.filter(pk=self.task.id).exists())

        resp_del_note = member_client.post(
            '/taskManager/%d/%d/note_delete/%d' % (self.project.id, self.task.id, self.note.id)
        )
        self.assertEqual(resp_del_note.status_code, 403)
        self.assertTrue(Notes.objects.filter(pk=self.note.id).exists())

    # --- T-09 / T-12 / T-13: hardened settings & CSRF ---
    def test_t09_t12_security_settings_hardened(self):
        self.assertGreaterEqual(len(settings.SECRET_KEY), 32)
        self.assertNotIn('0yxzudryd8', settings.SECRET_KEY)
        self.assertNotIn('PickleSerializer', settings.SESSION_SERIALIZER)
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertNotIn(
            'django.contrib.auth.hashers.MD5PasswordHasher',
            settings.PASSWORD_HASHERS,
        )
