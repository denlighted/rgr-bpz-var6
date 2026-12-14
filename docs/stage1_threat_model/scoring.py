"""Розрахунок базових оцінок CVSS v3.1 для моделі загроз django.nV (Варіант 6).

Використовує офіційний калькулятор курсу tools/cvss.py.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from cvss import base_score  # noqa: E402


def severity_label(score: float) -> str:
    if score == 0.0:
        return "немає"
    if score <= 3.9:
        return "низький"
    if score <= 6.9:
        return "середній"
    if score <= 8.9:
        return "високий"
    return "критичний"


THREATS = {
    "T-01": ("E", "manage_groups: вертикальне підвищення привілеїв (CWE-862)",
             "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H"),
    "T-02": ("E", "register (UserForm): Mass Assignment is_superuser/is_staff (CWE-915)",
             "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"),
    "T-03": ("E", "profile_by_id: IDOR + відсутність auth + CSRF (CWE-639/862/352)",
             "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"),
    "T-04": ("E", "project_delete / project_edit: IDOR без автентифікації (CWE-639/862)",
             "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:H/A:H"),
    "T-05": ("I", "download: IDOR завантаження чужих файлів проєктів (CWE-639/862)",
             "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N"),
    "T-06": ("I", "tm_settings: розкриття request.META без прав адміна (CWE-862/200)",
             "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N"),
    "T-07": ("E", "task_edit/delete/complete, note_edit/delete: IDOR (CWE-639/862)",
             "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:H/A:L"),
    "T-08": ("E", "upload / store_uploaded_file: OS Command Injection + SQLi (CWE-78/89)",
             "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"),
    "T-09": ("S", "settings.py: hardcoded SECRET_KEY + PickleSerializer (CWE-798/502)",
             "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"),
    "T-10": ("S", "Session cookie без HttpOnly/Secure + Stored XSS (CWE-1004/79)",
             "CVSS:3.1/AV:N/AC:L/PR:L/UI:R/S:C/C:H/I:L/A:N"),
    "T-11": ("S", "login/forgot_password/reset_password: перебір акаунтів і токена (CWE-204/307)",
             "CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N"),
    "T-12": ("I", "MD5PasswordHasher: слабке хешування паролів у БД (CWE-916)",
             "CVSS:3.1/AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N"),
    "T-13": ("T", "change_password / reset_password: відсутність CSRF-захисту (CWE-352)",
             "CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:U/C:N/I:H/A:N"),
    "T-14": ("R", "Відсутність реєстраційного журналу критичних дій (CWE-778)",
             "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:N/I:L/A:N"),
    "T-15": ("D", "upload: відсутність обмеження розміру файлів і квот (CWE-400/770)",
             "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H"),
    "T-16": ("I", "SMTP localhost:1025: передавання reset_token без TLS (CWE-319)",
             "CVSS:3.1/AV:A/AC:H/PR:N/UI:N/S:U/C:H/I:N/A:N"),
}


if __name__ == "__main__":
    high_or_crit = 0
    print(f"{'ID':<6} {'STRIDE':<7} {'CVSS':<6} {'Рівень':<11} {'Вектор'}")
    print("-" * 92)
    for tid, (cat, desc, vec) in THREATS.items():
        s = base_score(vec)
        lbl = severity_label(s)
        if s >= 7.0:
            high_or_crit += 1
        print(f"{tid:<6} {cat:<7} {s:<6.1f} {lbl:<11} {vec}")
    print("-" * 92)
    print(f"Усього загроз: {len(THREATS)} | Високий/критичний ризик (CVSS >= 7.0): {high_or_crit}")
