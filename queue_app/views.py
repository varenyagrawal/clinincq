import json
import time
import threading
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import StreamingHttpResponse, JsonResponse, HttpResponseForbidden
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from django.utils import timezone

from .models import DayState, ResetLog, Token

# --- SSE broadcast ---

_sse_clients = []
_sse_lock = threading.Lock()


def _broadcast(data: dict):
    payload = f"data: {json.dumps(data)}\n\n"
    with _sse_lock:
        for q in list(_sse_clients):
            try:
                q.append(payload)
            except Exception:
                pass


def _state_dict(state):
    return {
        "junior": state.junior_current,
        "senior": state.senior_current,
        "issued": state.total_issued,
    }


# --- Public display ---

def public_display(request):
    state = DayState.today()
    return render(request, "queue_app/public_display.html", {"state": state})


def display_board(request):
    state = DayState.today()
    return render(request, "queue_app/display_board.html", {"state": state})


# --- SSE endpoint ---

def sse_events(request):
    client_queue = []
    with _sse_lock:
        _sse_clients.append(client_queue)

    def event_stream():
        state = DayState.today()
        yield f"data: {json.dumps(_state_dict(state))}\n\n"
        try:
            while True:
                if client_queue:
                    yield client_queue.pop(0)
                else:
                    # heartbeat every 15s to keep connection alive
                    yield ": heartbeat\n\n"
                    time.sleep(15)
        except GeneratorExit:
            pass
        finally:
            with _sse_lock:
                if client_queue in _sse_clients:
                    _sse_clients.remove(client_queue)

    response = StreamingHttpResponse(event_stream(), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


# --- Receptionist: issue token ---

def receptionist_pin(request):
    if request.session.get("receptionist_authenticated"):
        return redirect("token_issue")
    error = None
    if request.method == "POST":
        pin = request.POST.get("pin", "").strip()
        if pin == settings.RECEPTIONIST_PIN:
            request.session["receptionist_authenticated"] = True
            return redirect("token_issue")
        error = "Incorrect PIN."
    return render(request, "queue_app/receptionist_pin.html", {"error": error})


def token_issue(request):
    if not request.session.get("receptionist_authenticated"):
        return redirect("receptionist_pin")
    state = DayState.today()
    token_number = None
    token_name = None
    error = None
    if request.method == "POST":
        name = request.POST.get("patient_name", "").strip()
        if not name:
            error = "Please enter the patient's name."
        else:
            state.total_issued += 1
            state.save()
            token_number = state.total_issued
            token_name = name
            Token.objects.create(number=token_number, name=name)
            _broadcast(_state_dict(state))
    return render(request, "queue_app/token_issue.html", {
        "state": state,
        "token_number": token_number,
        "token_name": token_name,
        "error": error,
    })


def serving_names(request):
    """Internal endpoint: returns names of patients currently being served.
    Only called by the in-clinic display board — not linked from any public page."""
    state = DayState.today()
    today = timezone.localdate()

    def get_name(number):
        if number == 0:
            return ""
        try:
            return Token.objects.get(number=number, date=today).name
        except Token.DoesNotExist:
            return ""

    return JsonResponse({
        "junior_name": get_name(state.junior_current),
        "senior_name": get_name(state.senior_current),
    })


def receptionist_logout(request):
    request.session.pop("receptionist_authenticated", None)
    return redirect("receptionist_pin")


# --- Doctor controls ---

def _doctor_control(request, role):
    """Shared logic for junior/senior doctor control pages."""
    state = DayState.today()
    if request.method == "POST":
        action = request.POST.get("action")
        if role == "junior":
            current = state.junior_current
            if action == "next" and current < state.total_issued:
                state.junior_current += 1
            elif action == "prev" and current > 0:
                state.junior_current -= 1
            elif action == "skip" and current < state.total_issued:
                state.junior_current += 1
            state.save()
        elif role == "senior":
            current = state.senior_current
            if action == "next" and current < state.junior_current:
                state.senior_current += 1
            elif action == "prev" and current > 0:
                state.senior_current -= 1
            elif action == "skip" and current < state.junior_current:
                state.senior_current += 1
            state.save()
        _broadcast(_state_dict(state))
        return redirect(f"doctor_{role}")

    waiting = state.total_issued - state.junior_current if role == "junior" \
        else state.junior_current - state.senior_current
    return render(request, "queue_app/doctor_control.html", {
        "state": state,
        "role": role,
        "role_label": role.capitalize(),
        "current": state.junior_current if role == "junior" else state.senior_current,
        "waiting": max(0, waiting),
    })


@login_required
def doctor_junior(request):
    if request.user.username != "junior" and not request.user.is_superuser:
        return HttpResponseForbidden("Access denied.")
    return _doctor_control(request, "junior")


@login_required
def doctor_senior(request):
    if request.user.username != "senior" and not request.user.is_superuser:
        return HttpResponseForbidden("Access denied.")
    return _doctor_control(request, "senior")


# --- Auth ---

def login_view(request):
    error = None
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            next_url = request.GET.get("next", "/")
            return redirect(next_url)
        error = "Invalid username or password."
    return render(request, "queue_app/login.html", {"error": error})


@login_required
def logout_view(request):
    logout(request)
    return redirect("login")


@login_required
def change_password(request):
    error = None
    success = None
    if request.method == "POST":
        old = request.POST.get("old_password", "")
        new1 = request.POST.get("new_password1", "")
        new2 = request.POST.get("new_password2", "")
        if not request.user.check_password(old):
            error = "Current password is incorrect."
        elif new1 != new2:
            error = "New passwords do not match."
        elif len(new1) < 4:
            error = "Password must be at least 4 characters."
        else:
            request.user.set_password(new1)
            request.user.save()
            update_session_auth_hash(request, request.user)
            success = "Password changed successfully."
    return render(request, "queue_app/change_password.html", {"error": error, "success": success})


# --- Reset ---

@login_required
def reset_day(request):
    if not request.user.is_superuser:
        return HttpResponseForbidden("Only admin can reset.")
    error = None
    success = None
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "reset":
            state = DayState.today()
            state.junior_current = 0
            state.senior_current = 0
            state.total_issued = 0
            state.save()
            Token.objects.filter(date=timezone.localdate()).delete()
            ResetLog.objects.create(reset_by=request.user.username)
            _broadcast(_state_dict(state))
            success = "Day has been reset. All counters are back to 0."
        elif action == "change_pin":
            new_pin = request.POST.get("new_pin", "").strip()
            if not new_pin.isdigit() or len(new_pin) < 4:
                error = "PIN must be at least 4 digits."
            else:
                # Write new PIN to settings file at runtime (persists in memory only;
                # for production, write to a local config file or env var)
                settings.RECEPTIONIST_PIN = new_pin
                success = f"Receptionist PIN changed to {new_pin}. Note: restart server to make permanent."
        elif action == "change_doctor_password":
            doctor = request.POST.get("doctor")
            new_pass = request.POST.get("new_password", "")
            if doctor in ("junior", "senior") and len(new_pass) >= 4:
                try:
                    u = User.objects.get(username=doctor)
                    u.set_password(new_pass)
                    u.save()
                    success = f"Password for {doctor} doctor changed."
                except User.DoesNotExist:
                    error = f"User '{doctor}' not found. Run: python manage.py setup_clinic"
            else:
                error = "Invalid doctor or password too short."

    logs = ResetLog.objects.order_by("-reset_at")[:10]
    return render(request, "queue_app/reset.html", {
        "error": error,
        "success": success,
        "logs": logs,
        "current_pin": settings.RECEPTIONIST_PIN,
    })
