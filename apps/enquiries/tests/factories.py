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


def make_course(*, name="Python"):
    course, _ = Course.objects.get_or_create(name=name, defaults={"is_active": True})
    return course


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
