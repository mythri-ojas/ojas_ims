from django.db import migrations, models


# Approved narrow B3 seed codes for P013 batch numbering (C24).
SEED_COURSE_CODES = {
    "Python": "PY",
    "Java": "JA",
    "Fullstack": "FS",
    "Spoken English": "SE",
    "Spanish": "SP",
    "MS Office": "MS",
    "Tally": "TA",
    "C Language": "CL",
}


def backfill_course_codes(apps, schema_editor):
    Course = apps.get_model("courses", "Course")
    used = set(
        Course.objects.exclude(course_code="")
        .exclude(course_code__isnull=True)
        .values_list("course_code", flat=True)
    )
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for course in Course.objects.all().order_by("id"):
        if course.course_code:
            course.course_code = course.course_code.strip().upper()
            course.save(update_fields=["course_code"])
            used.add(course.course_code)
            continue
        code = SEED_COURSE_CODES.get(course.name)
        if not code or code in used:
            # Deterministic fallback for unexpected rows: first letters + scan.
            letters = "".join(ch for ch in course.name.upper() if ch.isalpha())
            code = (letters + "XX")[:2]
            if code in used:
                for a in alphabet:
                    for b in alphabet:
                        candidate = f"{a}{b}"
                        if candidate not in used:
                            code = candidate
                            break
                    else:
                        continue
                    break
        course.course_code = code
        course.save(update_fields=["course_code"])
        used.add(code)


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("courses", "0002_seed_default_courses"),
    ]

    operations = [
        migrations.AddField(
            model_name="course",
            name="course_code",
            field=models.CharField(
                blank=True,
                default="",
                help_text="Stable two-letter code used in batch numbers (B5).",
                max_length=2,
            ),
        ),
        migrations.RunPython(backfill_course_codes, noop_reverse),
        migrations.AlterField(
            model_name="course",
            name="course_code",
            field=models.CharField(
                help_text="Stable two-letter code used in batch numbers (B5).",
                max_length=2,
                unique=True,
            ),
        ),
    ]
