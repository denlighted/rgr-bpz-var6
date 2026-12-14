#     _  _                        __   __
#  __| |(_)__ _ _ _  __ _ ___   _ \ \ / /
# / _` || / _` | ' \/ _` / _ \_| ' \ V /
# \__,_|/ \__,_|_||_\__, \___(_)_||_\_/
#     |__/          |___/
#
#			INSECURE APPLICATION WARNING
#
# django.nV is a PURPOSELY INSECURE web-application
# meant to demonstrate Django security problems
# UNDER NO CIRCUMSTANCES should you take any code
# from django.nV for use in another web application!
#

import datetime
import mimetypes
import os
import codecs

from django.shortcuts import render, render_to_response, redirect, get_object_or_404
from django.http import HttpResponse, HttpResponseForbidden
from django.utils import timezone
from django.utils.http import is_safe_url
from django.template import RequestContext
from django.views.decorators.http import require_POST

from django.contrib import messages
from django.contrib.auth import authenticate
from django.contrib.auth import login as auth_login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, User
from django.contrib.auth import logout

from taskManager.models import Task, Project, Notes, File, UserProfile
from taskManager.misc import store_uploaded_file
from taskManager.forms import UserForm, ProjectFileForm, ProfileForm


def _is_admin(user):
    """Перевірка належності до ролі адміністратора (суперкористувач або група admin_g)."""
    return user.is_authenticated() and (
        user.is_superuser or user.groups.filter(name='admin_g').exists()
    )


def _can_access_project(user, project):
    """Централізована перевірка об'єктного доступу до проєкту (захист від IDOR)."""
    if not user.is_authenticated():
        return False
    return _is_admin(user) or project.users_assigned.filter(pk=user.pk).exists()


def _can_manage_project(user, project):
    """Перевірка права редагувати/видаляти проєкт (адмін або project_manager проєкту)."""
    if not user.is_authenticated():
        return False
    if _is_admin(user):
        return True
    is_manager = (
        user.groups.filter(name='project_managers').exists()
        or user.has_perm('project_edit')
    )
    return is_manager and project.users_assigned.filter(pk=user.pk).exists()


def manage_tasks(request, project_id):

    user = request.user
    proj = Project.objects.get(pk=project_id)

    if user.is_authenticated():

        if user.has_perm('can_change_task'):

            if request.method == 'POST':

                userid = request.POST.get("userid")
                taskid = request.POST.get("taskid")

                user = User.objects.get(pk=userid)
                task = Task.objects.get(pk=taskid)

                task.users_assigned.add(user)

                return redirect('/taskManager/')
            else:
                return render_to_response(
                    'taskManager/manage_tasks.html',
                    {
                        'tasks': Task.objects.filter(
                            project=proj).order_by('title'),
                        'users': User.objects.order_by('date_joined')},
                    RequestContext(request))

        else:
            return redirect('/taskManager/', {'permission': False})

    return redirect('/taskManager/', {'logged_in': False})


def manage_projects(request):

    user = request.user

    if user.is_authenticated():
        logged_in = True

        if user.has_perm('can_change_group'):

            if request.method == 'POST':

                userid = request.POST.get("userid")
                projectid = request.POST.get("projectid")

                user = User.objects.get(pk=userid)
                project = Project.objects.get(pk=projectid)

                project.users_assigned.add(user)

                return redirect('/taskManager/')
            else:

                return render_to_response(
                    'taskManager/manage_projects.html',
                    {
                        'projects': Project.objects.order_by('title'),
                        'users': User.objects.order_by('date_joined'),
                        'logged_in': logged_in},
                    RequestContext(request))

        else:
            return redirect('/taskManager/', {'permission': False})

    return redirect('/taskManager/', {'logged_in': False})

@login_required
def manage_groups(request):
    user = request.user

    # V-01 fix: перевірка прав адміністратора виконується ДО гілки POST/GET (CWE-862)
    if not (_is_admin(user) or user.has_perm('can_change_group')):
        return HttpResponseForbidden('Insufficient permissions to manage groups')

    user_list = User.objects.order_by('date_joined')

    if request.method == 'POST':
        post_data = request.POST.dict()
        accesslevel = post_data.get('accesslevel', '').strip()

        if accesslevel in ['admin_g', 'project_managers', 'team_member']:
            grp, _ = Group.objects.get_or_create(name=accesslevel)
            specified_user = get_object_or_404(User, pk=post_data.get('userid'))
            specified_user.groups.add(grp)
            specified_user.save()
            return render_to_response(
                'taskManager/manage_groups.html',
                {
                    'users': user_list,
                    'groups_changed': True,
                    'logged_in': True},
                RequestContext(request))

    return render_to_response(
        'taskManager/manage_groups.html',
        {
            'users': user_list,
            'logged_in': True},
        RequestContext(request))


@login_required
def upload(request, project_id):
    proj = get_object_or_404(Project, pk=project_id)
    if not _can_access_project(request.user, proj):
        return HttpResponseForbidden('Not authorized to upload files to this project')

    if request.method == 'POST':
        form = ProjectFileForm(request.POST, request.FILES)
        if form.is_valid():
            name = form.cleaned_data['name']
            upload_path = store_uploaded_file(name, form.cleaned_data['file'])
            # T-08 fix: Django ORM замість сирого SQL (CWE-89)
            File.objects.create(name=name, path=upload_path, project=proj)
            return redirect('/taskManager/' + project_id + '/', {'new_file_added': True})
    else:
        form = ProjectFileForm()
    return render_to_response(
        'taskManager/upload.html', {'form': form}, RequestContext(request))


@login_required
def download(request, file_id):
    # V-05 fix: автентифікація, перевірка участі в проєкті та канонізація шляху (CWE-639/CWE-22)
    file = get_object_or_404(File, pk=file_id)
    if not _can_access_project(request.user, file.project):
        return HttpResponseForbidden('Not authorized to download this file')

    base_uploads = os.path.realpath(
        os.path.join(os.path.dirname(os.path.realpath(__file__)), 'static', 'taskManager', 'uploads')
    )
    target_path = os.path.realpath(
        os.path.join(os.path.dirname(os.path.realpath(__file__)), file.path.lstrip('/'))
    )
    if not target_path.startswith(base_uploads + os.sep):
        return HttpResponseForbidden('Invalid file path')

    with open(target_path, 'rb') as fh:
        content = fh.read()
    response = HttpResponse(content=content)
    response['Content-Type'] = mimetypes.guess_type(target_path)[0] or 'application/octet-stream'
    response['Content-Disposition'] = 'attachment; filename="%s"' % os.path.basename(file.name)
    return response


def download_profile_pic(request, user_id):

    user = User.objects.get(pk=user_id)
    filepath = user.userprofile.image
    if len(filepath) > 1:
        return redirect(filepath)
    else:
        return redirect('/static/taskManager/uploads/default.png')
    #filename = user.get_full_name()+"."+filepath.split(".")[-1]
    # try:
    #	abspath = open(filepath, 'rb')
    # except:
    #	abspath = open("./taskmanager"+filepath, 'rb')
    #response = HttpResponse(content=abspath.read())
    #response['Content-Type']= mimetypes.guess_type(filepath)[0]
    # return response

@login_required
def task_create(request, project_id):
    proj = get_object_or_404(Project, pk=project_id)
    if not _can_access_project(request.user, proj):
        return HttpResponseForbidden('Not authorized to create tasks in this project')

    if request.method == 'POST':
        text = request.POST.get('text', False)
        task_title = request.POST.get('task_title', False)
        now = timezone.now()
        task_duedate = timezone.now() + datetime.timedelta(weeks=1)
        if request.POST.get('task_duedate', '') != '':
            task_duedate = datetime.datetime.fromtimestamp(
                int(request.POST.get('task_duedate', False)))

        task = Task(
            text=text,
            title=task_title,
            start_date=now,
            due_date=task_duedate,
            project=proj)

        task.save()
        task.users_assigned = [request.user]

        return redirect('/taskManager/' + project_id +
                        '/', {'new_task_added': True})
    else:
        return render_to_response(
            'taskManager/task_create.html', {'proj_id': project_id}, RequestContext(request))


@login_required
def task_edit(request, project_id, task_id):
    proj = get_object_or_404(Project, pk=project_id)
    if not _can_access_project(request.user, proj):
        return HttpResponseForbidden('Not authorized to edit tasks in this project')
    task = get_object_or_404(Task, pk=task_id, project=proj)

    if request.method == 'POST':
        text = request.POST.get('text', False)
        task_title = request.POST.get('task_title', False)
        task_completed = request.POST.get('task_completed', False)

        task.title = task_title
        task.text = text
        task.completed = True if task_completed == "1" else False
        task.save()
        return redirect('/taskManager/' + project_id + '/' + task_id)
    else:
        return render_to_response(
            'taskManager/task_edit.html', {'task': task}, RequestContext(request))


@login_required
@require_POST
def task_delete(request, project_id, task_id):
    proj = get_object_or_404(Project, pk=project_id)
    if not _can_access_project(request.user, proj):
        return HttpResponseForbidden('Not authorized to delete tasks in this project')
    task = get_object_or_404(Task, pk=task_id, project=proj)
    task.delete()
    return redirect('/taskManager/' + project_id + '/')


@login_required
def task_complete(request, project_id, task_id):
    proj = get_object_or_404(Project, pk=project_id)
    if not _can_access_project(request.user, proj):
        return HttpResponseForbidden('Not authorized to modify tasks in this project')
    task = get_object_or_404(Task, pk=task_id, project=proj)
    task.completed = not task.completed
    task.save()
    return redirect('/taskManager/' + project_id)


@login_required
def project_create(request):

    if request.method == 'POST':

        title = request.POST.get('title', False)
        text = request.POST.get('text', False)
        project_priority = int(request.POST.get('project_priority', False))
        now = timezone.now()
        project_duedate = timezone.make_aware(datetime.datetime.fromtimestamp(
            int(request.POST.get('project_duedate', False))))

        project = Project(title=title,
                          text=text,
                          priority=project_priority,
                          due_date=project_duedate,
                          start_date=now)
        project.save()
        project.users_assigned = [request.user.id]

        return redirect('/taskManager/', {'new_project_added': True})
    else:
        return render_to_response(
            'taskManager/project_create.html',
            {},
            RequestContext(request))


@login_required
def project_edit(request, project_id):
    # V-04 fix: автентифікація, перевірка належності та ролі (CWE-639/CWE-862)
    proj = get_object_or_404(Project, pk=project_id)
    if not _can_manage_project(request.user, proj):
        return HttpResponseForbidden('Not authorized to edit this project')

    if request.method == 'POST':
        title = request.POST.get('title', False)
        text = request.POST.get('text', False)
        project_priority = int(request.POST.get('project_priority', False))
        project_duedate = datetime.datetime.fromtimestamp(
            int(request.POST.get('project_duedate', False)))

        proj.title = title
        proj.text = text
        proj.priority = project_priority
        proj.due_date = project_duedate
        proj.save()

        return redirect('/taskManager/' + project_id + '/')
    else:
        return render_to_response(
            'taskManager/project_edit.html', {'proj': proj}, RequestContext(request))


@login_required
@require_POST
def project_delete(request, project_id):
    # V-04 fix: лише POST + перевірка автентифікації, належності та ролі (CWE-639/CWE-862)
    project = get_object_or_404(Project, pk=project_id)
    if not _can_manage_project(request.user, project):
        return HttpResponseForbidden('Not authorized to delete this project')
    project.delete()
    return redirect('/taskManager/dashboard')


def logout_view(request):
    logout(request)
    next_url = request.GET.get('redirect', '/taskManager/')
    if not is_safe_url(url=next_url, host=request.get_host()):
        next_url = '/taskManager/'
    return redirect(next_url)


def login(request):
    if request.method == 'POST':
        username = request.POST.get('username', False)
        password = request.POST.get('password', False)

        if User.objects.filter(username=username).exists():
            user = authenticate(username=username, password=password)
            if user is not None:
                if user.is_active:
                    auth_login(request, user)
                    # Redirect to a success page.
                    return redirect('/taskManager/')
                else:
                    # Return a 'disabled account' error message
                    return redirect('/taskManager/', {'disabled_user': True})
            else:
                # Return an 'invalid login' error message.
                return render(request,
                              'taskManager/login.html',
                              {'failed_login': False})
        else:
            return render(request,
                          'taskManager/login.html',
                          {'invalid_username': False})
    else:
        return render_to_response(
            'taskManager/login.html',
            {},
            RequestContext(request))


def register(request):

    context = RequestContext(request)

    registered = False

    if request.method == 'POST':

        user_form = UserForm(data=request.POST)

        # If the form is valid...
        if user_form.is_valid():
            # V-02 fix: заборона Mass Assignment, примусові найменші привілеї (CWE-915)
            user = user_form.save(commit=False)
            user.is_staff = False
            user.is_superuser = False
            user.set_password(user_form.cleaned_data['password'])
            user.save()

            grp, _ = Group.objects.get_or_create(name='team_member')
            user.groups.add(grp)

            user.userProfile = UserProfile.objects.create(user=user)
            user.userProfile.save()

            registered = True

        else:
            print(user_form.errors)

    # Not a HTTP POST, so we render our form using two ModelForm instances.
    # These forms will be blank, ready for user input.
    else:
        user_form = UserForm()

    # Render the template depending on the context.
    return render_to_response(
        'taskManager/register.html',
        {'user_form': user_form, 'registered': registered},
        context)


def index(request):
    sorted_projects = Project.objects.order_by('-start_date')

    admin_level = False

    if request.user.groups.filter(name='admin_g').exists():
        admin_level = True

    list_to_show = []
    for project in sorted_projects:
        if(project.users_assigned.filter(username=request.user.username)).exists():
            list_to_show.append(project)

    if request.user.is_authenticated():
        return redirect("/taskManager/dashboard")
    else:
        return render(
            request,
            'taskManager/index.html',
            {'project_list': sorted_projects,
             'user': request.user,
             'admin_level': admin_level}
        )


def profile_view(request, user_id):
    try:
        user = User.objects.get(pk=user_id)
    except User.DoesNotExist:
        return redirect("/taskManager/dashboard")

    if request.user.groups.filter(name='admin_g').exists():
        role = "Admin"
    elif request.user.groups.filter(name='project_managers').exists():
        role = "Project Manager"
    else:
        role = "Team Member"

    sorted_projects = Project.objects.filter(
        users_assigned=request.user.id).order_by('title')

    return render(request, 'taskManager/profile_view.html',
                  {'user': user, 'role': role, 'project_list': sorted_projects})


def project_details(request, project_id):
    proj = Project.objects.filter(
        users_assigned=request.user.id,
        pk=project_id)
    if not proj:
        messages.warning(
            request,
            'You are not authorized to view this project')
        return redirect('/taskManager/dashboard')
    else:
        proj = Project.objects.get(pk=project_id)
        user_can_edit = request.user.has_perm('project_edit')

        return render(request, 'taskManager/project_details.html',
                      {'proj': proj, 'user_can_edit': user_can_edit})

@login_required
def note_create(request, project_id, task_id):
    proj = get_object_or_404(Project, pk=project_id)
    if not _can_access_project(request.user, proj):
        return HttpResponseForbidden('Not authorized to add notes in this project')
    parent_task = get_object_or_404(Task, pk=task_id, project=proj)

    if request.method == 'POST':
        note_title = request.POST.get('note_title', False)
        text = request.POST.get('text', False)

        note = Notes(
            title=note_title,
            text=text,
            user=request.user,
            task=parent_task)

        note.save()
        return redirect('/taskManager/' + project_id + '/' +
                        task_id, {'new_note_added': True})
    else:
        return render_to_response(
            'taskManager/note_create.html', {'task_id': task_id}, RequestContext(request))


@login_required
def note_edit(request, project_id, task_id, note_id):
    proj = get_object_or_404(Project, pk=project_id)
    if not _can_access_project(request.user, proj):
        return HttpResponseForbidden('Not authorized to edit notes in this project')
    task = get_object_or_404(Task, pk=task_id, project=proj)
    note = get_object_or_404(Notes, pk=note_id, task=task)

    if request.method == 'POST':
        text = request.POST.get('text', False)
        note_title = request.POST.get('note_title', False)

        note.title = note_title
        note.text = text
        note.save()
        return redirect('/taskManager/' + project_id + '/' + task_id)
    else:
        return render_to_response(
            'taskManager/note_edit.html', {'note': note}, RequestContext(request))


@login_required
@require_POST
def note_delete(request, project_id, task_id, note_id):
    proj = get_object_or_404(Project, pk=project_id)
    if not _can_access_project(request.user, proj):
        return HttpResponseForbidden('Not authorized to delete notes in this project')
    task = get_object_or_404(Task, pk=task_id, project=proj)
    note = get_object_or_404(Notes, pk=note_id, task=task)
    note.delete()
    return redirect('/taskManager/' + project_id + '/' + task_id)


@login_required
def task_details(request, project_id, task_id):
    proj = get_object_or_404(Project, pk=project_id)
    if not _can_access_project(request.user, proj):
        return HttpResponseForbidden('Not authorized to view this task')
    task = get_object_or_404(Task, pk=task_id, project=proj)

    logged_in = True
    admin_level = _is_admin(request.user)
    pmanager_level = request.user.groups.filter(name='project_managers').exists()

    assigned_to = (
        task.users_assigned.filter(username=request.user.username).exists()
        or admin_level
        or (pmanager_level and proj.users_assigned.filter(username=request.user.username).exists())
    )

    return render(request,
                  'taskManager/task_details.html',
                  {'task': task,
                   'assigned_to': assigned_to,
                   'logged_in': logged_in,
                   'completed_task': "Yes" if task.completed else "No"})


def dashboard(request):
    sorted_projects = Project.objects.filter(
        users_assigned=request.user.id).order_by('title')
    sorted_tasks = Task.objects.filter(
        users_assigned=request.user.id).order_by('title')
    return render(request,
                  'taskManager/dashboard.html',
                  {'project_list': sorted_projects,
                   'user': request.user,
                   'task_list': sorted_tasks})


def project_list(request):
    sorted_projects = Project.objects.filter(
        users_assigned=request.user.id).order_by('title')
    user_can_edit = request.user.has_perm('project_edit')
    user_can_delete = request.user.has_perm('project_delete')
    user_can_add = request.user.has_perm('project_add')
    return render(request,
                  'taskManager/project_list.html',
                  {'project_list': sorted_projects,
                   'user': request.user,
                   'user_can_edit': user_can_edit,
                   'user_can_delete': user_can_delete,
                   'user_can_add': user_can_add})


def task_list(request):
    my_task_list = Task.objects.filter(users_assigned=request.user.id)
    return render(request, 'taskManager/task_list.html',
                  {'task_list': my_task_list, 'user': request.user})


def search(request):
    query = request.GET.get('q', '')

    my_project_list = Project.objects.filter(
        users_assigned=request.user.id).filter(
            title__icontains=query).order_by('title')
    my_task_list = Task.objects.filter(
        users_assigned=request.user.id).filter(
            title__icontains=query).order_by('title')
    return render(request,
                  'taskManager/search.html',
                  {'q': query,
                   'task_list': my_task_list,
                   'project_list': my_project_list,
                   'user': request.user})


def tutorials(request):
    return render(request,
                  'taskManager/tutorials.html',
                  {'user': request.user})


def show_tutorial(request, vuln_id):
    if vuln_id in [
            "injection",
            "brokenauth",
            "xss",
            "idor",
            "misconfig",
            "exposure",
            "access",
            "csrf",
            "components",
            "redirects"]:
        return render(request, 'taskManager/tutorials/' + vuln_id + '.html')
    else:
        return render(request,
                      'taskManager/tutorials.html',
                      {'user': request.user})


def profile(request):
    return render(request, 'taskManager/profile.html', {'user': request.user})

@login_required
def profile_by_id(request, user_id):
    # V-03 fix: автентифікація, перевірка власника, CSRF та використання form.cleaned_data (CWE-639/862/352)
    if request.user.id != int(user_id) and not _is_admin(request.user):
        return HttpResponseForbidden('Not authorized to access another user profile')

    user = get_object_or_404(User, pk=user_id)

    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES)
        if form.is_valid():
            if form.cleaned_data.get('first_name') is not None:
                user.first_name = form.cleaned_data['first_name']
            if form.cleaned_data.get('last_name') is not None:
                user.last_name = form.cleaned_data['last_name']
            if form.cleaned_data.get('email') is not None:
                user.email = form.cleaned_data['email']
            if form.cleaned_data.get('picture'):
                picture = form.cleaned_data['picture']
                user.userprofile.image = store_uploaded_file(picture.name, picture)
                user.userprofile.save()
            user.save()
            messages.info(request, "User Updated")

    return render(request, 'taskManager/profile.html', {'user': user})


def reset_password(request):

    if request.method == 'POST':

        reset_token = request.POST.get('reset_token')

        try:
            userprofile = UserProfile.objects.get(reset_token = reset_token)
            if timezone.now() > userprofile.reset_token_expiration:
                # Reset the token and move on
                userprofile.reset_token_expiration = timezone.now()
                userprofile.reset_token = ''
                userprofile.save()
                return redirect('/taskManager/')

        except UserProfile.DoesNotExist:
            messages.warning(request, 'Invalid password reset token')
            return render(request, 'taskManager/reset_password.html')

        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')
        if new_password != confirm_password:
            messages.warning(request, 'Passwords do not match')
            return render(request, 'taskManager/reset_password.html')

        # Reset the user's password + remove the tokens
        userprofile.user.set_password(new_password)
        userprofile.reset_token = ''
        userprofile.reset_token_expiration = timezone.now()
        userprofile.user.save()
        userprofile.save()

        messages.success(request, 'Password has been successfully reset')
        return redirect('/taskManager/login')

    return render(request, 'taskManager/reset_password.html')

# Vuln: Username Enumeration

def forgot_password(request):

    if request.method == 'POST':
        t_email = request.POST.get('email')

        try:
            reset_user = User.objects.get(email=t_email)

            # Generate secure random 6 digit number
            res = ""
            nums = [x for x in os.urandom(6)]
            for x in nums:
                res = res + str(x)

            reset_token = res[:6]
            reset_user.userprofile.reset_token = reset_token
            reset_user.userprofile.reset_token_expiration = timezone.now() + datetime.timedelta(minutes=10)
            reset_user.userprofile.save()
            reset_user.save()

            reset_user.email_user(
                "Reset your password",
                "You can reset your password at /taskManager/reset_password/. Use \"{}\" as your token. This link will only work for 10 minutes.".format(reset_token))

            messages.success(request, 'Check your email for a reset token')
            return redirect('/taskManager/reset_password')
        except User.DoesNotExist:
            messages.warning(request, 'Check your email for a reset token')

    return render(request, 'taskManager/forgot_password.html')

@login_required
def change_password(request):

    if request.method == 'POST':
        user = request.user
        old_password = request.POST.get('old_password')
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')

        if authenticate(username=user.username, password=old_password):
            if new_password == confirm_password:
                user.set_password(new_password)
                user.save()
                messages.success(request, 'Password Updated')
            else:
                messages.warning(request, 'Passwords do not match')
        else:
            messages.warning(request, 'Invalid Password')

    return render(request,
                  'taskManager/change_password.html',
                  {'user': request.user})


@login_required
def tm_settings(request):
    # V-06 fix: доступ лише суперкористувачу та фільтрація секретів із request.META (CWE-862/CWE-200)
    if not request.user.is_superuser:
        return HttpResponseForbidden('Superuser access required')
    sensitive_tokens = ('SECRET', 'KEY', 'PASS', 'TOKEN', 'COOKIE', 'AUTH')
    safe_settings = {
        k: v for k, v in request.META.items()
        if not any(tok in k.upper() for tok in sensitive_tokens)
    }
    return render(request,
                  'taskManager/settings.html',
                  {'settings': safe_settings})
