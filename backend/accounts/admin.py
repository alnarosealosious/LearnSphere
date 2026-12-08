from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


class CustomUserAdmin(UserAdmin):

    fieldsets = (UserAdmin.fieldsets or())+ (
        ('Extra Information', {
            'fields': ('role', 'phone_number')
        }),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Extra Information', {
            'fields': ('role', 'phone_number')
        }),
    )

    list_display = ('username', 'email', 'role', 'is_staff')
    list_filter = ('role', 'is_staff')


admin.site.register(User, CustomUserAdmin)



