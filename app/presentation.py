"""Display-only helpers for templates (labels and formatting, no business rules)."""
from .models import Category, RegistrationStatus, Role

CATEGORY_LABELS = {
    Category.WORKSHOP: "کارگاه",
    Category.SEMINAR: "سمینار",
    Category.COMPETITION: "مسابقه",
    Category.FIELD_TRIP: "بازدید علمی",
    Category.OTHER: "سایر",
}
ROLE_LABELS = {Role.STUDENT: "دانشجو", Role.ORGANIZER: "برگزارکننده", Role.ADMIN: "مدیر سامانه"}
STATUS_LABELS = {
    RegistrationStatus.CONFIRMED: "ثبت‌نام قطعی",
    RegistrationStatus.WAITLISTED: "فهرست انتظار",
}


def register(app):
    app.jinja_env.filters["datetime"] = lambda value: value.strftime("%Y-%m-%d  %H:%M")

    @app.context_processor
    def labels():
        return {
            "Role": Role,
            "Status": RegistrationStatus,
            "category_labels": CATEGORY_LABELS,
            "role_labels": ROLE_LABELS,
            "status_labels": STATUS_LABELS,
        }
