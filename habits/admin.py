from django.contrib import admin
from .models import Habit, HabitProgress, AccountabilityPartner, Message


admin.site.register(Habit)
admin.site.register(HabitProgress)
admin.site.register(AccountabilityPartner)
admin.site.register(Message)
