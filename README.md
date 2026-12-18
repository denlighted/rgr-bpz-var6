# Software Security — Coursework (RGR), Variant 6

Security assessment and hardening of the intentionally vulnerable web application **NetSPI/django.nV** (*Task Manager*, Python 3.6 / Django 1.8.3 / SQLite), focused on **Broken Access Control (OWASP A01:2021)**.

> All checks were performed strictly on a locally isolated Docker environment (`http://127.0.0.1:8000`, non-root user `10001:10001`, `cap_drop: ALL`) using synthetic fixture data. Do not deploy this application to production or public networks.

## Repository Structure

- `app/` — `django.nV` source code and security regression tests (`app/taskManager/tests.py`)
- `Dockerfile`, `docker-compose.yml`, `entrypoint.sh` — isolated Docker stand configuration
- `Dockerfile.scanners` — isolated scanner image (`Bandit`, `Semgrep`, `pip-audit`, `cyclonedx-bom`)
- `security/` — custom analysis rules (`semgrep_rules.yml`, `gitleaks.toml`)
- `reports/before/`, `reports/after/` — scanner JSON reports, `CycloneDX 1.5` SBOM, and regression test logs before and after remediation
- `docs/` — Stage 1–5 documentation (DFD, attack tree, screenshots) and the final report (in Ukrainian):
  - [`docs/Звіт.pdf`](docs/Звіт.pdf)
  - [`docs/Звіт.docx`](docs/Звіт.docx)
- `tools/` — CVSS v3.1 calculator (`cvss.py`) and diagram/report generation scripts

## Key Results

- **Threat Modeling (Stage 1):** 7 assets inventoried, DFD-1 with trust boundaries (`TB1`–`TB3`), 16 STRIDE threats (12 with CVSS ≥ 7.0), and an attack tree.
- **Automated Analysis (Stage 2):** `Bandit 1.7.10`, `Semgrep 1.86.0` (+7 custom rules), `pip-audit 2.7.3`, `cyclonedx-bom 4.6.1`, and `Gitleaks` (+ `django-secret-key` rule).
- **Manual Verification (Stage 3):** 6 confirmed Broken Access Control vulnerabilities (`V-01`–`V-06`, CVSS 7.5–9.8), including 2 logic flaws (`V-01`, `V-06`) missed by SAST.
- **Remediation & Testing (Stage 4):** regression tests improved from `1 OK / 8 FAIL` to **`9 OK / 0 FAIL`**; confirmed SAST and secrets findings dropped from `47 TP` to **`0 TP`**.
- **Residual Risks (Stage 5):** prioritized remediation plan (`P1`–`P3`, including migration off EOL Django 1.8.3) and DevSecOps CI/CD Quality Gates.

## Before / After Diff

The baseline vulnerable state is tagged as **`baseline-vulnerable`** (`eda3a69`). Compare remediation changes with:

```bash
git diff baseline-vulnerable..master -- app/
```

## Running the Isolated Stand

```bash
docker compose up --build
```

The application is bound strictly to `http://127.0.0.1:8000`.

Run the security regression tests:

```bash
docker exec rgr-django-nv python manage.py test taskManager
```

Stop the stand:

```bash
docker compose down
```
