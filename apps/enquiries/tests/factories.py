from django.contrib.auth import get_user_model

from apps.accounts.models import User
from apps.courses.models import Course
from apps.enquiries.models import Enquiry
from common.choices import EnquirySource, EnquiryStatus


def make_user(*, username="counsellor1", role=User.Role.COUNSELLOR, **kwargs):
    UserModel = get_user_model()
    defaults = {
        "role": role,
        "email": f"{username}@example.com",
    }
    defaults.update(kwargs)
    user = UserModel.objects.create_user(
        username=username,
        password="pass12345",
        **defaults,
    )
    return user


def _unique_course_code(preferred: str) -> str:
    preferred = (preferred or "XX").strip().upper()
    if len(preferred) != 2 or not preferred.isalpha():
        preferred = "XX"
    used = set(Course.objects.values_list("course_code", flat=True))
    if preferred not in used:
        return preferred
    for a in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        for b in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            candidate = f"{a}{b}"
            if candidate not in used:
                return candidate
    raise RuntimeError("No free course codes left in test DB.")


def _default_course_code(name: str) -> str:
    letters = "".join(ch for ch in name.upper() if ch.isalpha())
    return (letters + "XX")[:2]


def make_course(*, name="Python", course_code=None):
    preferred = (course_code or _default_course_code(name)).strip().upper()
    course = Course.objects.filter(name=name).first()
    if course:
        if not course.course_code:
            course.course_code = _unique_course_code(preferred)
            course.save(update_fields=["course_code"])
        return course
    return Course.objects.create(
        name=name,
        course_code=_unique_course_code(preferred),
        is_active=True,
    )


def make_enquiry(*, user=None, course=None, **kwargs):
    user = user or make_user()
    course = course or make_course()
    defaults = {
        "candidate_name": "Rahul Kumar",
        "mobile": "9876543210",
        "course": course,
        "source": EnquirySource.WALK_IN,
        "status": EnquiryStatus.NEW,
        "created_by": user,
        "assigned_to": user,
    }
    defaults.update(kwargs)
    return Enquiry.objects.create(**defaults)
