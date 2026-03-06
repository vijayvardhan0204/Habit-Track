from django.urls import path
from . import views



urlpatterns = [
    path('', views.landing, name='landing'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('my-habits/', views.my_habits, name='my_habits'),
    path('add_habit/', views.add_habit, name='add_habit'),
    path('calendar/', views.calendar_view, name='calendar'),
    path('complete/<int:habit_id>/', views.mark_complete, name='complete'),
    path('edit_habit/<int:habit_id>/', views.edit_habit, name='edit_habit'),
    path('delete_habit/<int:habit_id>/', views.delete_habit, name='delete_habit'),
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),

    path("chat/", views.partner_chat, name="chat"),
    path("heatmap/", views.heatmap, name="heatmap"),
]
