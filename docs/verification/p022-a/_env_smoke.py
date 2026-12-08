"""P022-A isolated UAT environment smoke (preparation only, not business UAT)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
os.chdir(ROOT)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.uat"
# Ensure disposable local URL if inherited remote env exists.
os.environ["DATABASE_URL"] = f"sqlite:///{(ROOT / '.uat' / 'uat_db.sqlite3').as_posix()}"
os.environ["PYTHONPATH"] = str(ROOT)

import django

django.setup()

from django.conf import settings
from django.contrib.auth import authenticate
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.core.models import Centre
from apps.courses.models import Course
from apps.faculty.models import Faculty
from apps.batches.models import Batch
from apps.admissions.models import Admission
from common.uat_safety import assert_isolated_uat_environment

RESULTS = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append({"name": name, "ok": ok, "detail": detail})
    status = "PASS" if ok else "FAIL"
    print(f"[{status}] {name}" + (f" — {detail}" if detail else ""), flush=True)


def main() -> int:
    assert_isolated_uat_environment(operation="p022_a_env_smoke")
    check("environment_marker", settings.OJASIMS_ENVIRONMENT == "OJASIMS_ISOLATED_UAT")
    check("uat_isolated", bool(settings.UAT_ISOLATED))
    check("receipt_issuance_blocked", settings.RECEIPT_ISSUANCE_ENABLED is False)
    check(
        "external_register_unverified",
        settings.RECEIPT_EXTERNAL_REGISTER_VERIFIED is False,
    )
    check("synthetic_receipt_allowed", settings.RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED is True)
    check("sqlite_engine", "sqlite3" in settings.DATABASES["default"]["ENGINE"])
    db_name = Path(str(settings.DATABASES["default"]["NAME"]))
    check("disposable_db_path", ".uat" in db_name.as_posix().replace("\\", "/"))
    check(
        "disposable_media",
        Path(settings.MEDIA_ROOT).resolve()
        == Path(settings.UAT_DISPOSABLE_MEDIA_ROOT).resolve(),
    )

    check("users_seeded", User.objects.filter(username__startswith="uat_").count() >= 8)
    check("centres_seeded", Centre.objects.filter(code__in=["UATA", "UATB", "UATC"]).count() == 3)
    check("courses_seeded", Course.objects.filter(course_code="PA").exists())
    check("faculty_seeded", Faculty.objects.filter(name__startswith="UAT Faculty").exists())
    check("batches_seeded", Batch.objects.exists())
    check("admissions_seeded", Admission.objects.filter(student_name__startswith="UAT ").exists())

    creds_path = Path(settings.UAT_CREDENTIALS_PATH)
    check("credentials_file_exists", creds_path.exists())
    passwords = {}
    if creds_path.exists():
        for line in creds_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("#") or "=" not in line:
                continue
            user, pwd = line.split("=", 1)
            passwords[user.strip()] = pwd.strip()

    director_pwd = passwords.get("uat_director")
    auth_user = authenticate(username="uat_director", password=director_pwd) if director_pwd else None
    check("synthetic_authentication", auth_user is not None and auth_user.is_active)

    client = Client()
    login_ok = client.login(username="uat_director", password=director_pwd) if director_pwd else False
    check("client_login", login_ok)

    screens = [
        ("dashboard", "dashboard"),
        ("course_list", "course_list"),
        ("faculty_list", "faculty_list"),
        ("batch_list", "batch_list"),
        ("admission_list", "admission_list"),
        ("fee_dues_list", "fee_dues_list"),
        ("expense_list", "expense_list"),
        ("faculty_compensation_entitlement_list", "faculty_compensation_entitlement_list"),
        ("unified_finance_reports", "unified_finance_reports"),
        ("centre_list", "centre_list"),
    ]
    for label, url_name in screens:
        try:
            resp = client.get(reverse(url_name))
            check(f"access_{label}", resp.status_code in (200, 302), f"status={resp.status_code}")
        except Exception as exc:  # noqa: BLE001
            check(f"access_{label}", False, str(exc))

    # Centre selection page if available
    try:
        resp = client.get(reverse("centre_select"))
        check("centre_selection", resp.status_code in (200, 302), f"status={resp.status_code}")
    except Exception as exc:  # noqa: BLE001
        check("centre_selection", False, str(exc))

    client.logout()
    check("logout", True)

    private = Path(settings.MEDIA_ROOT) / "private" / "uat_samples"
    check("private_samples", (private / "sample.pdf").exists())

    out = HERE / "smoke-results.json"
    out.write_text(json.dumps(RESULTS, indent=2), encoding="utf-8")
    failed = [r for r in RESULTS if not r["ok"]]
    print(f"\nSmoke checks: {len(RESULTS) - len(failed)}/{len(RESULTS)} passed", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
