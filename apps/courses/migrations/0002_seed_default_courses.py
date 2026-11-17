from django.db import migrations


DEFAULT_COURSES = [
    "Python",
    "Java",
    "Fullstack",
    "Spoken English",
    "Spanish",
    "MS Office",
    "Tally",
    "C Language",
]


def seed_courses(apps, schema_editor):
    Course = apps.get_model("courses", "Course")
    for name in DEFAULT_COURSES:
        Course.objects.get_or_create(name=name, defaults={"is_active": True})


def unseed_courses(apps, schema_editor):
    Course = apps.get_model("courses", "Course")
    Course.objects.filter(name__in=DEFAULT_COURSES).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("courses", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_courses, unseed_courses),
    ]
