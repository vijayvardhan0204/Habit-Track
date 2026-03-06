from django.shortcuts import render, redirect
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.db.models import Q

from .models import Habit, HabitProgress, AccountabilityPartner, Message, WaitingPartner

from collections import Counter
from datetime import date, timedelta
import json


# -------------------------------
# LANDING PAGE
# -------------------------------
def landing(request):
    return render(request, "landing.html")


# -------------------------------
# STREAK CALCULATION
# -------------------------------
def calculate_streak(habit):

    progress = HabitProgress.objects.filter(
        habit=habit,
        completed=True
    ).order_by("-date")

    if not progress.exists():
        return 0

    streak = 0
    today = date.today()

    # if today not completed start from yesterday
    if progress.first().date != today:
        today = today - timedelta(days=1)

    for entry in progress:

        if entry.date == today:
            streak += 1
            today -= timedelta(days=1)

        else:
            break

    return streak

# -------------------------------
# REGISTER
# -------------------------------
def register(request):

    if request.method == "POST":

        username = request.POST.get("username")
        email = request.POST.get("email")
        password = request.POST.get("password")

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists")
            return redirect("register")

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password
        )

        login(request, user)

        return redirect("dashboard")

    return render(request, "register.html")


# -------------------------------
# LOGIN
# -------------------------------
def user_login(request):

    if request.method == "POST":

        login_input = (request.POST.get("username") or "").strip()
        password = request.POST.get("password")

        # Support login via either username or email.
        user_by_email = User.objects.filter(email__iexact=login_input).first()
        username = user_by_email.username if user_by_email else login_input

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:

            login(request, user)
            return redirect("dashboard")

        else:
            messages.error(request, "Invalid credentials")

    return render(request, "login.html")


# -------------------------------
# LOGOUT
# -------------------------------
@login_required
def user_logout(request):

    logout(request)

    return redirect("login")


# -------------------------------
# DASHBOARD
# -------------------------------
@login_required
def dashboard(request):

    habits = Habit.objects.filter(user=request.user)

    habit_data = []
    completed_today_count = 0

    for habit in habits:

        streak = calculate_streak(habit)
        is_completed = HabitProgress.objects.filter(habit=habit, date=date.today(), completed=True).exists()

        if is_completed:
            completed_today_count += 1

        habit_data.append({
            "habit": habit,
            "streak": streak,
            "is_completed": is_completed
        })

    total_habits = len(habits)
    completion_percentage = int((completed_today_count / total_habits) * 100) if total_habits > 0 else 0

    total_streak = sum([item["streak"] for item in habit_data])
    longest_streak = max([item["streak"] for item in habit_data], default=0)

    # -------------------------------
    # WEEKLY PROGRESS LOGIC
    # -------------------------------
    today = date.today()
    start_of_week = today - timedelta(days=today.weekday()) # Monday
    
    weekly_data = []
    total_weekly_habits = total_habits * 7
    completed_weekly_count = 0
    
    for i in range(7):
        current_date = start_of_week + timedelta(days=i)
        
        if total_habits > 0:
            completed_count = HabitProgress.objects.filter(
                habit__in=habits, 
                date=current_date, 
                completed=True
            ).count()
            is_all_completed = (completed_count == total_habits)
            completed_weekly_count += completed_count
        else:
            is_all_completed = False
            
        status = 'future'
        if current_date < today:
            status = 'completed' if is_all_completed else 'missed'
        elif current_date == today:
            status = 'completed' if is_all_completed else 'today'
            
        weekly_data.append({
            'day_name': current_date.strftime('%a')[:3].upper(),
            'day_number': current_date.day,
            'status': status
        })
        
    weekly_percentage = int((completed_weekly_count / total_weekly_habits) * 100) if total_weekly_habits > 0 else 0

    # find partner
    partner_relation = AccountabilityPartner.objects.filter(
        Q(user1=request.user) | Q(user2=request.user)
    ).first()

    partner = None
    partner_habits = []

    if partner_relation:

        if partner_relation.user1 == request.user:
            partner = partner_relation.user2
        else:
            partner = partner_relation.user1
        partner_habits_qs = Habit.objects.filter(user=partner)
        for habit in partner_habits_qs:
            is_completed = HabitProgress.objects.filter(habit=habit, date=today, completed=True).exists()
            partner_habits.append({
                "habit": habit,
                "is_completed": is_completed
            })
    return render(request, "dashboard.html", {
        "habit_data": habit_data,
        "partner": partner,
        "partner_habits": partner_habits,
        "completion_percentage": completion_percentage,
        "weekly_data": weekly_data,
        "weekly_percentage": weekly_percentage,
        "total_streak": total_streak,
        "longest_streak": longest_streak,
        "completed_today_count": completed_today_count
    })

# -------------------------------
# MY HABITS ONLY
# -------------------------------
@login_required
def my_habits(request):

    habits = Habit.objects.filter(user=request.user)
    habit_data = []

    today = date.today()

    for habit in habits:
        is_completed = HabitProgress.objects.filter(
            habit=habit,
            date=today,
            completed=True
        ).exists()

        habit_data.append({
            "habit": habit,
            "streak": calculate_streak(habit),
            "is_completed": is_completed
        })

    return render(request, "dashboard.html", {
        "habit_data": habit_data,
        "show_only_habits": True
    })

# -------------------------------
# ADD HABIT
# -------------------------------
@login_required
def add_habit(request):

    if request.method == "POST":

        title = request.POST.get("title")
        description = request.POST.get("description")

        Habit.objects.create(
            user=request.user,
            title=title,
            description=description
        )

        partner = match_partner(request.user)

        if partner:
            print("Partner matched:", partner.username)
        else:
            print("User added to waiting list")

        return redirect("dashboard")

    return render(request, "add_habit.html")

# -------------------------------
# EDIT HABIT
# -------------------------------
@login_required
def edit_habit(request, habit_id):

    habit = Habit.objects.get(id=habit_id, user=request.user)

    if request.method == "POST":

        habit.title = request.POST.get("title")
        habit.description = request.POST.get("description")

        habit.save()

        return redirect("dashboard")

    return render(request, "edit_habit.html", {"habit": habit})

# -------------------------------
# DELETE HABIT
# -------------------------------
@login_required
def delete_habit(request, habit_id):

    habit = Habit.objects.get(id=habit_id, user=request.user)

    habit.delete()

    return redirect("dashboard")


# -------------------------------
# MARK HABIT COMPLETE
# -------------------------------
@login_required
def mark_complete(request, habit_id):

    habit = Habit.objects.get(id=habit_id)

    was_created = False

    if not HabitProgress.objects.filter(
        habit=habit,
        date=date.today()
    ).exists():

        HabitProgress.objects.create(
            habit=habit,
            completed=True,
            date=date.today()
        )
        was_created = True

    if was_created:
        messages.success(request, "Habit completed! 🎉")

    return redirect("dashboard")


# -------------------------------
# CHAT WITH PARTNER
# -------------------------------
@login_required
def partner_chat(request):

    partner_relation = AccountabilityPartner.objects.filter(
        Q(user1=request.user) | Q(user2=request.user)
    ).first()

    if not partner_relation:

        return render(request, "chat.html", {
            "messages": []
        })

    # identify partner
    if partner_relation.user1 == request.user:
        partner_user = partner_relation.user2
    else:
        partner_user = partner_relation.user1

    messages_list = Message.objects.filter(
        sender__in=[request.user, partner_user],
        receiver__in=[request.user, partner_user]
    ).order_by("timestamp")

    if request.method == "POST":

        text = request.POST.get("message")

        Message.objects.create(
            sender=request.user,
            receiver=partner_user,
            content=text
        )

        return redirect("chat")

    return render(request, "chat.html", {
        "messages": messages_list,
        "partner": partner_user
    })


# -------------------------------
# PARTNER MATCHING SYSTEM
# -------------------------------
def match_partner(user):

    # Check if user already has partner
    existing_partner = AccountabilityPartner.objects.filter(
        Q(user1=user) | Q(user2=user)
    ).exists()

    if existing_partner:
        return None

    # Find waiting user
    waiting_user = WaitingPartner.objects.exclude(
        user=user
    ).first()

    if waiting_user:

        # Create partnership
        AccountabilityPartner.objects.create(
            user1=user,
            user2=waiting_user.user
        )

        # Remove waiting user
        waiting_user.delete()

        return waiting_user.user

    else:

        # Add user to waiting list only if not already
        if not WaitingPartner.objects.filter(user=user).exists():

            WaitingPartner.objects.create(user=user)

        return None


# -------------------------------
# HEATMAP
# -------------------------------
@login_required
def heatmap(request):

    today = date.today()

    # 1. Weekly Completion Rate
    weekly_labels = []
    weekly_data = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        weekly_labels.append(d.strftime('%a'))  # e.g. Mon, Tue
        count = HabitProgress.objects.filter(habit__user=request.user, date=d, completed=True).count()
        weekly_data.append(count)

    # 2. 30-Day Trend
    monthly_labels = []
    monthly_data = []
    for i in range(29, -1, -1):
        d = today - timedelta(days=i)
        monthly_labels.append(d.strftime('%d').lstrip('0') or '0')  # 1, 2, ..., 31
        count = HabitProgress.objects.filter(habit__user=request.user, date=d, completed=True).count()
        monthly_data.append(count)

    # 3. Habit Performance
    habits = Habit.objects.filter(user=request.user)
    habit_names = []
    habit_performance = []

    thirty_days_ago = today - timedelta(days=29)
    for h in habits:
        completions = HabitProgress.objects.filter(habit=h, date__gte=thirty_days_ago, completed=True).count()
        # Max 30 days possible completion
        ratio = completions / 30.0
        habit_names.append(h.title)
        habit_performance.append(round(ratio, 2))

    context = {
        "weekly_labels": json.dumps(weekly_labels),
        "weekly_data": json.dumps(weekly_data),
        "monthly_labels": json.dumps(monthly_labels),
        "monthly_data": json.dumps(monthly_data),
        "habit_names": json.dumps(habit_names),
        "habit_performance": json.dumps(habit_performance),
    }

    return render(request, "heatmap.html", context)


# -------------------------------
# CALENDAR VIEW
# -------------------------------
import calendar

@login_required
def calendar_view(request):
    habits = Habit.objects.filter(user=request.user)
    
    # Get selected habit
    selected_habit_id = request.GET.get('habit_id')
    selected_habit = None
    if selected_habit_id:
        selected_habit = habits.filter(id=selected_habit_id).first()
    elif habits.exists():
        selected_habit = habits.first()
        selected_habit_id = selected_habit.id

    # Get year and month from GET or default to current
    today = date.today()
    try:
        year = int(request.GET.get('year', today.year))
        month = int(request.GET.get('month', today.month))
    except ValueError:
        year = today.year
        month = today.month

    # Calculate previous and next months for navigation
    if month == 1:
        prev_month = 12
        prev_year = year - 1
    else:
        prev_month = month - 1
        prev_year = year

    if month == 12:
        next_month = 1
        next_year = year + 1
    else:
        next_month = month + 1
        next_year = year

    # Generate calendar grid
    cal = calendar.Calendar(firstweekday=6) # 0=Monday, 6=Sunday
    month_days = cal.monthdatescalendar(year, month)

    # Fetch completions for the selected habit in this month view
    completions = set()
    if selected_habit:
        # Get all dates from the calendar view (including trailing/leading days from other months)
        start_date = month_days[0][0]
        end_date = month_days[-1][-1]
        
        progress = HabitProgress.objects.filter(
            habit=selected_habit,
            date__range=[start_date, end_date],
            completed=True
        )
        for p in progress:
            completions.add(p.date)

    # Reformat month_days for the template
    calendar_grid = []
    for week in month_days:
        week_data = []
        for d in week:
            week_data.append({
                'date': d,
                'day': d.day,
                'is_current_month': d.month == month,
                'is_today': d == today,
                'is_completed': d in completions
            })
        calendar_grid.append(week_data)

    context = {
        'habits': habits,
        'selected_habit_id': int(selected_habit_id) if selected_habit_id else None,
        'month_name': calendar.month_name[month],
        'year': year,
        'current_month': month,
        'prev_month': prev_month,
        'prev_year': prev_year,
        'next_month': next_month,
        'next_year': next_year,
        'calendar_grid': calendar_grid,
        'weekdays': ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
    }

    return render(request, "calendar.html", context)
