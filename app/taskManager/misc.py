""" misc.py contains miscellaneous helper functions for taskManager """

import os
import uuid


def store_uploaded_file(title, uploaded_file):
    """Safely stores an uploaded file on disk without invoking OS shell (CWE-78/CWE-22)."""
    upload_dir_path = os.path.join(
        os.path.dirname(os.path.realpath(__file__)),
        'static', 'taskManager', 'uploads',
    )
    if not os.path.exists(upload_dir_path):
        os.makedirs(upload_dir_path)

    _, ext = os.path.splitext(os.path.basename(title or ''))
    safe_ext = ''.join(ch for ch in ext if ch.isalnum() or ch == '.')[:10]
    safe_name = '%s%s' % (uuid.uuid4().hex, safe_ext)
    dest_path = os.path.realpath(os.path.join(upload_dir_path, safe_name))

    if not dest_path.startswith(os.path.realpath(upload_dir_path) + os.sep):
        raise ValueError('Invalid upload path')

    with open(dest_path, 'wb') as destination:
        for chunk in uploaded_file.chunks():
            destination.write(chunk)

    return '/static/taskManager/uploads/%s' % safe_name
