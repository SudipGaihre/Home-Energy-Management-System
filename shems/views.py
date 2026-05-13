from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .forms import ApplianceForm, PricingPlanForm, ServiceRequestForm, UserRegisterForm
from .models import Appliance, EnergyManagementSystem, EnergyUsage, Homeowner, Notification, PricingPlan, ServiceRequest


def create_user_profile(username, email, password, role, is_superuser=False, is_staff=False):
    if is_superuser:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"email": email, "is_superuser": True, "is_staff": True},
        )
        if created:
            user.set_password(password)
            user.is_superuser = True
            user.is_staff = True
            user.save()
    else:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"email": email, "is_staff": is_staff},
        )
        if created:
            user.set_password(password)
            user.save()

    profile, _ = Homeowner.objects.get_or_create(
        user=user,
        defaults={"user_name": username, "email": email, "role": role},
    )
    return profile


def get_profile(user):
    profile = getattr(user, "homeowner", None)
    if profile is None and user.is_superuser:
        profile = Homeowner.objects.create(
            user=user,
            user_name=user.username,
            email=user.email,
            role="admin",
        )
    return profile


def ensure_sample_data():
    if not Homeowner.objects.exists():
        homeowner = create_user_profile("homeowner", "owner@example.com", "homeowner123", "homeowner")
        create_user_profile("admin", "admin@example.com", "admin123", "admin", is_superuser=True, is_staff=True)
        create_user_profile("technician", "tech@example.com", "tech123", "technician")
        EnergyManagementSystem().create_appliance("light", homeowner, "Living Room Light")
        EnergyManagementSystem().create_appliance("ac", homeowner, "Bedroom AC")
        EnergyManagementSystem().create_appliance("fridge", homeowner, "Kitchen Fridge")
    if not PricingPlan.objects.exists():
        PricingPlan.objects.create(name="Standard Flat Rate", pricing_type="flat", base_rate=0.20)
        PricingPlan.objects.create(name="Peak Hour Rate", pricing_type="time_of_use", base_rate=0.18, peak_rate=0.40)
        PricingPlan.objects.create(name="Green Energy", pricing_type="green", base_rate=0.22, renewable_discount=0.20)


@login_required(login_url="shems:login")
def dashboard(request):
    ensure_sample_data()
    profile = get_profile(request.user)
    if not profile:
        return redirect("shems:register")

    if profile.is_admin:
        homeowners = Homeowner.objects.all()
        appliances = Appliance.objects.select_related("homeowner").all()
        notifications = Notification.objects.order_by("-created_at")[:10]
        total_consumption = EnergyManagementSystem().total_consumption()
        total_cost = EnergyManagementSystem().total_cost()
    elif profile.is_technician:
        homeowners = Homeowner.objects.filter(role="homeowner")
        appliances = Appliance.objects.filter(malfunctioning=True).select_related("homeowner")
        notifications = Notification.objects.order_by("-created_at")[:10]
        total_consumption = EnergyManagementSystem().total_consumption()
        total_cost = EnergyManagementSystem().total_cost()
    else:
        homeowners = [profile]
        appliances = profile.appliances.all()
        notifications = profile.notifications.order_by("-created_at")[:10]
        total_consumption = profile.energy_usages.aggregate(total=Sum("usage_kwh"))["total"] or 0.0
        total_cost = profile.energy_usages.aggregate(total=Sum("cost"))["total"] or 0.0

    pricing_plans = PricingPlan.objects.all()
    return render(
        request,
        "shems/dashboard.html",
        {
            "homeowners": homeowners,
            "appliances": appliances,
            "pricing_plans": pricing_plans,
            "notifications": notifications,
            "total_consumption": total_consumption,
            "total_cost": total_cost,
            "user_role": profile.role,
            "is_admin": profile.is_admin,
            "is_technician": profile.is_technician,
        },
    )


@login_required(login_url="shems:login")
def appliance_list(request):
    profile = get_profile(request.user)
    if profile is None:
        return redirect("shems:login")

    if profile.is_admin:
        appliances = Appliance.objects.select_related("homeowner").all()
    elif profile.is_technician:
        appliances = Appliance.objects.filter(malfunctioning=True).select_related("homeowner")
    else:
        appliances = profile.appliances.all()

    pricing_plans = PricingPlan.objects.all()
    return render(request, "shems/appliance_list.html", {"appliances": appliances, "pricing_plans": pricing_plans, "user_role": profile.role})


@login_required(login_url="shems:login")
def toggle_appliance(request, appliance_id):
    profile = get_profile(request.user)
    if profile is None:
        return redirect("shems:login")

    appliance = get_object_or_404(Appliance, pk=appliance_id)
    if not profile.is_homeowner or appliance.homeowner != profile:
        messages.error(request, "Only homeowners may toggle their own appliances.")
        return redirect(reverse("shems:appliance_list"))

    appliance.toggle()
    if appliance.is_on:
        EnergyManagementSystem().record_usage(appliance)
    return redirect(reverse("shems:dashboard"))


@login_required(login_url="shems:login")
def report_failure(request, appliance_id):
    profile = get_profile(request.user)
    if profile is None or not profile.is_homeowner:
        messages.error(request, "Only homeowners may report appliance failures.")
        return redirect("shems:appliance_list")

    appliance = get_object_or_404(Appliance, pk=appliance_id, homeowner=profile)
    if appliance.malfunctioning:
        messages.info(request, "This appliance is already reported as malfunctioning.")
        return redirect("shems:appliance_list")

    appliance.malfunctioning = True
    appliance.save()
    EnergyManagementSystem().observer_manager.notify(
        "system_failure",
        {
            "homeowner": profile,
            "message": f"System failure reported: {appliance.name} requires technician attention.",
        },
    )
    messages.success(request, f"Appliance '{appliance.name}' has been reported as malfunctioning.")
    return redirect("shems:appliance_list")


@login_required(login_url="shems:login")
def pricing_plan_list(request):
    profile = get_profile(request.user)
    if profile is None:
        return redirect("shems:login")

    pricing_plans = PricingPlan.objects.all()
    active_plan = PricingPlan.get_active_plan()
    return render(
        request,
        "shems/pricing_plan_list.html",
        {"pricing_plans": pricing_plans, "active_plan": active_plan, "user_role": profile.role, "is_admin": profile.is_admin},
    )


@login_required(login_url="shems:login")
def notification_list(request):
    profile = get_profile(request.user)
    if profile is None:
        return redirect("shems:login")

    if profile.is_admin or profile.is_technician:
        notifications = Notification.objects.select_related("homeowner").order_by("-created_at")
    else:
        notifications = profile.notifications.order_by("-created_at")

    return render(request, "shems/notification_list.html", {"notifications": notifications, "user_role": profile.role})


def login_view(request):
    ensure_sample_data()
    if request.user.is_authenticated:
        return redirect("shems:dashboard")

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect("shems:dashboard")
        messages.error(request, "Invalid username or password.")

    return render(request, "shems/login.html", {})


def logout_view(request):
    logout(request)
    return redirect("shems:login")


def register(request):
    ensure_sample_data()
    if request.user.is_authenticated:
        return redirect("shems:dashboard")

    form = UserRegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            user = form.save(commit=False)
            user.save()
            role = form.cleaned_data["role"]
            Homeowner.objects.create(user=user, user_name=user.username, email=user.email, role=role)
            login(request, user)
            messages.success(request, "Your account has been created successfully!")
            return redirect("shems:dashboard")
        except Exception as e:
            messages.error(request, f"Registration error: {str(e)}")

    return render(request, "shems/register.html", {"form": form})


# ===== HOMEOWNER FEATURES =====

@login_required(login_url="shems:login")
def add_appliance(request):
    # Homeowners can add new appliances
    profile = get_profile(request.user)
    if profile is None or not profile.is_homeowner:
        messages.error(request, "Only homeowners can add appliances.")
        return redirect("shems:dashboard")

    form = ApplianceForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        appliance = form.save(commit=False)
        appliance.homeowner = profile
        appliance.save()
        messages.success(request, f"Appliance '{appliance.name}' added successfully!")
        return redirect("shems:appliance_list")

    return render(request, "shems/add_appliance.html", {"form": form})


@login_required(login_url="shems:login")
def delete_appliance(request, appliance_id):
    # Homeowners can delete their appliances
    profile = get_profile(request.user)
    appliance = get_object_or_404(Appliance, pk=appliance_id)

    if appliance.homeowner != profile:
        messages.error(request, "You can only delete your own appliances.")
        return redirect("shems:appliance_list")

    appliance_name = appliance.name
    appliance.delete()
    messages.success(request, f"Appliance '{appliance_name}' deleted successfully!")
    return redirect("shems:appliance_list")


@login_required(login_url="shems:login")
def energy_history(request):
    # Homeowners view their energy usage history
    profile = get_profile(request.user)
    if profile is None:
        return redirect("shems:login")

    if profile.is_admin:
        usage_records = EnergyUsage.objects.select_related("appliance", "homeowner").order_by("-timestamp")
    elif profile.is_technician:
        messages.error(request, "Technicians do not have access to energy history.")
        return redirect("shems:dashboard")
    else:
        usage_records = profile.energy_usages.select_related("appliance").order_by("-timestamp")

    return render(
        request,
        "shems/energy_history.html",
        {
            "usage_records": usage_records,
            "user_role": profile.role,
            "is_admin": profile.is_admin,
            "is_technician": profile.is_technician,
        },
    )


@login_required(login_url="shems:login")
def billing(request):
    profile = get_profile(request.user)
    if profile is None:
        return redirect("shems:login")

    if profile.is_technician:
        messages.error(request, "Technicians do not have access to billing.")
        return redirect("shems:dashboard")

    if profile.is_admin:
        bills = (
            Homeowner.objects.filter(role="homeowner")
            .annotate(
                total_usage=Sum("energy_usages__usage_kwh"),
                total_cost=Sum("energy_usages__cost"),
            )
            .order_by("user_name")
        )
        total_bill_produced = (
            Homeowner.objects.filter(role="homeowner").aggregate(total=Sum("energy_usages__cost"))
            ["total"]
            or 0.0
        )
        return render(
            request,
            "shems/billing.html",
            {
                "user_role": profile.role,
                "is_admin": profile.is_admin,
                "bills": bills,
                "total_bill_produced": total_bill_produced,
            },
        )

    usage_records = profile.energy_usages.select_related("appliance").order_by("-timestamp")
    total_usage = usage_records.aggregate(total=Sum("usage_kwh"))["total"] or 0.0
    total_cost = usage_records.aggregate(total=Sum("cost"))["total"] or 0.0
    return render(
        request,
        "shems/billing.html",
        {
            "user_role": profile.role,
            "is_admin": profile.is_admin,
            "usage_records": usage_records,
            "total_usage": total_usage,
            "total_cost": total_cost,
        },
    )


# ===== ADMIN FEATURES =====n
@login_required(login_url="shems:login")
def manage_pricing(request, plan_id=None):
    # Admin can manage pricing plans
    profile = get_profile(request.user)
    if profile is None or not profile.is_admin:
        messages.error(request, "Only admins can manage pricing.")
        return redirect("shems:dashboard")

    plan = None
    if plan_id is not None:
        plan = get_object_or_404(PricingPlan, pk=plan_id)

    form = PricingPlanForm(request.POST or None, instance=plan)
    pricing_plans = PricingPlan.objects.all()

    if request.method == "POST" and form.is_valid():
        saved_plan = form.save()
        if plan is None:
            messages.success(request, "Pricing plan added successfully!")
        else:
            messages.success(request, f"Pricing plan '{saved_plan.name}' updated successfully!")
        return redirect("shems:manage_pricing")

    return render(request, "shems/manage_pricing.html", {"form": form, "pricing_plans": pricing_plans, "editing_plan": plan})


@login_required(login_url="shems:login")
def delete_pricing_plan(request, plan_id):
    profile = get_profile(request.user)
    if profile is None or not profile.is_admin:
        messages.error(request, "Only admins can delete pricing plans.")
        return redirect("shems:dashboard")

    plan = get_object_or_404(PricingPlan, pk=plan_id)
    plan_name = plan.name
    plan.delete()
    messages.success(request, f"Pricing plan '{plan_name}' deleted successfully.")
    return redirect("shems:manage_pricing")


@login_required(login_url="shems:login")
def activate_pricing_plan(request, plan_id):
    profile = get_profile(request.user)
    if profile is None or not profile.is_admin:
        messages.error(request, "Only admins can activate pricing plans.")
        return redirect("shems:manage_pricing")

    plan = get_object_or_404(PricingPlan, pk=plan_id)
    PricingPlan.objects.filter(active=True).update(active=False)
    plan.active = True
    plan.save()
    messages.success(request, f"Pricing plan '{plan.name}' is now active.")
    return redirect("shems:manage_pricing")


@login_required(login_url="shems:login")
def manage_users(request):
    # Admin can view and manage all users
    profile = get_profile(request.user)
    if profile is None or not profile.is_admin:
        messages.error(request, "Only admins can manage users.")
        return redirect("shems:dashboard")

    homeowners = Homeowner.objects.all()
    total_users = homeowners.count()
    admin_count = homeowners.filter(role="admin").count()
    tech_count = homeowners.filter(role="technician").count()
    homeowner_count = homeowners.filter(role="homeowner").count()

    return render(
        request,
        "shems/manage_users.html",
        {
            "homeowners": homeowners,
            "total_users": total_users,
            "admin_count": admin_count,
            "tech_count": tech_count,
            "homeowner_count": homeowner_count,
        },
    )


# ===== TECHNICIAN FEATURES =====

@login_required(login_url="shems:login")
def repair_appliance(request, appliance_id):
    # Technician can mark an appliance as repaired
    profile = get_profile(request.user)
    if profile is None or not profile.is_technician:
        messages.error(request, "Only technicians can repair appliances.")
        return redirect("shems:dashboard")

    appliance = get_object_or_404(Appliance, pk=appliance_id)
    if appliance.malfunctioning:
        appliance.malfunctioning = False
        appliance.save()
        messages.success(request, f"Appliance '{appliance.name}' marked as repaired!")
        notification_msg = f"Technician repaired device: {appliance.name}"
        Notification.objects.create(homeowner=appliance.homeowner, message=notification_msg)
    else:
        messages.info(request, "This appliance is already in good condition.")

    return redirect("shems:dashboard")


# ===== SERVICE REQUEST FEATURES =====

@login_required(login_url="shems:login")
def create_service_request(request):
    # Homeowners can create service requests
    profile = get_profile(request.user)
    if profile is None or not profile.is_homeowner:
        messages.error(request, "Only homeowners can create service requests.")
        return redirect("shems:dashboard")

    form = ServiceRequestForm(request.POST or None, homeowner=profile)
    if request.method == "POST" and form.is_valid():
        service_request = form.save(commit=False)
        service_request.homeowner = profile
        service_request.save()
        messages.success(request, "Service request submitted successfully! Technicians have been notified.")
        return redirect("shems:service_requests")

    return render(request, "shems/create_service_request.html", {"form": form})


@login_required(login_url="shems:login")
def service_requests(request):
    profile = get_profile(request.user)
    if profile is None:
        return redirect("shems:login")

    if profile.is_admin:
        service_requests = ServiceRequest.objects.select_related("homeowner", "appliance").all()
    elif profile.is_technician:
        service_requests = ServiceRequest.objects.select_related("homeowner", "appliance").all()
    else:
        service_requests = profile.service_requests.select_related("appliance").all()

    return render(request, "shems/service_requests.html", {"service_requests": service_requests, "user_role": profile.role})


@login_required(login_url="shems:login")
def update_service_request(request, request_id):
    # Technicians can update service request status
    profile = get_profile(request.user)
    if profile is None or not profile.is_technician:
        messages.error(request, "Only technicians can update service requests.")
        return redirect("shems:service_requests")

    service_request = get_object_or_404(ServiceRequest, pk=request_id)
    if request.method == "POST":
        new_status = request.POST.get("status")
        if new_status in ["pending", "in_progress", "completed", "cancelled"]:
            service_request.status = new_status
            service_request.save()
            messages.success(request, f"Service request status updated to {new_status.replace('_', ' ').title()}.")
            if new_status == "completed":
                Notification.objects.create(
                    homeowner=service_request.homeowner,
                    message=f"Your service request for {service_request.appliance.name} has been completed."
                )
        else:
            messages.error(request, "Invalid status.")
    return redirect("shems:service_requests")

