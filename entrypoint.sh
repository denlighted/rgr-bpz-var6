#!/bin/sh
set -e

if [ ! -f /app/db.sqlite3 ]; then
    python manage.py migrate --noinput
    python manage.py loaddata fixtures/users.json fixtures/usersProfiles.json fixtures/taskManagerProjects.json fixtures/taskManagerTasks.json fixtures/taskManagerNotes.json
fi

exec python manage.py runserver 0.0.0.0:8000 --noreload
