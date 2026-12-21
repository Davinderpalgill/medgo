from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import StaffRole, User


@admin.register(User)
class MedGoUserAdmin(UserAdmin):
    list_display = ("username", "first_name", "last_name", "role", "parent", "is_available")
    list_filter = ("role",)
    fieldsets = UserAdmin.fieldsets + (
        ("MedGO", {"fields": ("role", "staff_role", "phone", "parent", "is_available")}),
    )


admin.site.register(StaffRole)
