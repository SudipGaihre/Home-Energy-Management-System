from datetime import datetime

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

ROLE_CHOICES = [
    ("homeowner", "Homeowner"),
    ("admin", "Admin"),
    ("technician", "Service Technician"),
]

APPLIANCE_TYPES = [
    ("light", "Light"),
    ("ac", "Air Conditioner"),
    ("fridge", "Fridge"),
    ("heater", "Heater"),
]

PRICING_CHOICES = [
    ("flat", "Flat Rate"),
    ("time_of_use", "Time of Use"),
    ("green", "Green Energy Discount"),
]

class Homeowner(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="homeowner", null=True, blank=True)
    user_name = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="homeowner")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Homeowner"
        verbose_name_plural = "Homeowners"

    def save(self, *args, **kwargs):
        if self.user:
            if not self.user_name:
                self.user_name = self.user.username
            if not self.email:
                self.email = self.user.email
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user_name} ({self.role})"

    @property
    def is_admin(self):
        return self.role == "admin"

    @property
    def is_technician(self):
        return self.role == "technician"

    @property
    def is_homeowner(self):
        return self.role == "homeowner"

class PricingStrategy:
    def calculate_cost(self, plan, usage_kwh, timestamp):
        raise NotImplementedError("Pricing strategy must implement calculate_cost")

class FlatRateStrategy(PricingStrategy):
    def calculate_cost(self, plan, usage_kwh, timestamp):
        return plan.base_rate * usage_kwh

class TimeOfUseStrategy(PricingStrategy):
    def calculate_cost(self, plan, usage_kwh, timestamp):
        hour = timestamp.hour
        if 18 <= hour < 22:
            return plan.peak_rate * usage_kwh
        return plan.base_rate * usage_kwh

class GreenEnergyDiscountStrategy(PricingStrategy):
    def calculate_cost(self, plan, usage_kwh, timestamp):
        standard_cost = plan.base_rate * usage_kwh
        discount = standard_cost * plan.renewable_discount
        return max(0.0, standard_cost - discount)

class PricingPlan(models.Model):
    name = models.CharField(max_length=100)
    pricing_type = models.CharField(max_length=20, choices=PRICING_CHOICES, default="flat")
    base_rate = models.FloatField(default=0.20)
    peak_rate = models.FloatField(default=0.35)
    renewable_discount = models.FloatField(default=0.15)
    active = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Pricing Plan"
        verbose_name_plural = "Pricing Plans"

    def __str__(self):
        return f"{self.name} ({self.pricing_type}){' [Active]' if self.active else ''}"

    @classmethod
    def get_active_plan(cls):
        active_plan = cls.objects.filter(active=True).first()
        if active_plan is not None:
            return active_plan
        return cls.objects.first()

    def get_strategy(self):
        if self.pricing_type == "time_of_use":
            return TimeOfUseStrategy()
        if self.pricing_type == "green":
            return GreenEnergyDiscountStrategy()
        return FlatRateStrategy()

    def calculate_cost(self, usage_kwh, timestamp=None):
        if timestamp is None:
            timestamp = timezone.now()
        strategy = self.get_strategy()
        return strategy.calculate_cost(self, usage_kwh, timestamp)

class Appliance(models.Model):
    homeowner = models.ForeignKey(Homeowner, on_delete=models.CASCADE, related_name="appliances")
    name = models.CharField(max_length=100)
    appliance_type = models.CharField(max_length=20, choices=APPLIANCE_TYPES)
    power_rating = models.FloatField(default=1.0)
    is_on = models.BooleanField(default=False)
    malfunctioning = models.BooleanField(default=False)
    scheduled_on = models.BooleanField(default=False)
    next_run = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Appliance"
        verbose_name_plural = "Appliances"

    def __str__(self):
        return f"{self.name} ({self.get_appliance_type_display()})"

    def power_consumed(self):
        return max(0.1, self.power_rating * 0.02)

    def toggle(self):
        self.is_on = not self.is_on
        self.save()
        return self.is_on


class ServiceRequest(models.Model):
    homeowner = models.ForeignKey(Homeowner, on_delete=models.CASCADE, related_name="service_requests")
    appliance = models.ForeignKey(Appliance, on_delete=models.CASCADE, related_name="service_requests")
    description = models.TextField()
    status = models.CharField(max_length=20, choices=[
        ("pending", "Pending"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ], default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Service Request"
        verbose_name_plural = "Service Requests"

    def __str__(self):
        return f"Service for {self.appliance.name} by {self.homeowner.user_name}"

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new:
            # Notify technicians via observer
            EnergyManagementSystem().observer_manager.notify(
                "service_request",
                {
                    "homeowner": self.homeowner,
                    "message": f"New service request: {self.appliance.name} - {self.description}",
                },
            )


class EnergyUsage(models.Model):
    appliance = models.ForeignKey(Appliance, on_delete=models.CASCADE, related_name="usage_records")
    homeowner = models.ForeignKey(Homeowner, on_delete=models.CASCADE, related_name="energy_usages")
    timestamp = models.DateTimeField(default=timezone.now)
    usage_kwh = models.FloatField()
    cost = models.FloatField()

    class Meta:
        verbose_name = "Energy Usage"
        verbose_name_plural = "Energy Usages"
        ordering = ["-timestamp"]

    def __str__(self):
        return f"{self.appliance.name} {self.usage_kwh:.2f} kWh"

class Notification(models.Model):
    homeowner = models.ForeignKey(Homeowner, on_delete=models.CASCADE, related_name="notifications")
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"

    def __str__(self):
        return f"Notification for {self.homeowner.user_name}"

class AbstractObserver:
    def update(self, event_type, context):
        raise NotImplementedError("Observer must implement update method")

class HomeownerObserver(AbstractObserver):
    def update(self, event_type, context):
        if event_type != "high_usage":
            return
        message = context.get("message")
        homeowner = context.get("homeowner")
        Notification.objects.create(homeowner=homeowner, message=message)

class TechnicianObserver(AbstractObserver):
    def update(self, event_type, context):
        if event_type not in ("device_malfunction", "system_failure", "service_request"):
            return
        message = context.get("message")
        technicians = Homeowner.objects.filter(role="technician")
        for technician in technicians:
            Notification.objects.create(homeowner=technician, message=message)

class ObserverManager:
    def __init__(self):
        self._observers = []

    def register(self, observer):
        self._observers.append(observer)

    def notify(self, event_type, context):
        for observer in self._observers:
            observer.update(event_type, context)

class ApplianceFactory:
    @staticmethod
    def create_appliance(appliance_type, homeowner, name):
        defaults = {
            "light": {"power_rating": 0.8},
            "ac": {"power_rating": 3.5},
            "fridge": {"power_rating": 1.2},
            "heater": {"power_rating": 2.8},
        }
        values = defaults.get(appliance_type, {"power_rating": 1.0})
        return Appliance.objects.create(
            homeowner=homeowner,
            name=name,
            appliance_type=appliance_type,
            power_rating=values["power_rating"],
        )

class EnergyManagementSystem:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init_observers()
        return cls._instance

    def _init_observers(self):
        self.observer_manager = ObserverManager()
        self.observer_manager.register(HomeownerObserver())
        self.observer_manager.register(TechnicianObserver())

    def create_appliance(self, appliance_type, homeowner, name):
        return ApplianceFactory.create_appliance(appliance_type, homeowner, name)

    def record_usage(self, appliance):
        pricing_plan = PricingPlan.get_active_plan()
        if pricing_plan is None:
            pricing_plan = PricingPlan.objects.create(
                name="Standard Plan",
                pricing_type="flat",
                base_rate=0.25,
                peak_rate=0.40,
                renewable_discount=0.15,
                active=True,
            )
        usage_kwh = appliance.power_consumed()
        cost = pricing_plan.calculate_cost(usage_kwh, timezone.now())
        usage = EnergyUsage.objects.create(
            appliance=appliance,
            homeowner=appliance.homeowner,
            usage_kwh=usage_kwh,
            cost=cost,
        )
        if usage_kwh >= 5.0:
            self.observer_manager.notify(
                "high_usage",
                {
                    "homeowner": appliance.homeowner,
                    "message": f"High energy usage detected: {usage_kwh:.2f} kWh for {appliance.name}.",
                },
            )
        if appliance.malfunctioning:
            self.observer_manager.notify(
                "device_malfunction",
                {
                    "homeowner": appliance.homeowner,
                    "message": f"Technician alert: {appliance.name} is malfunctioning.",
                },
            )
        return usage

    def total_consumption(self):
        return EnergyUsage.objects.aggregate(total=models.Sum("usage_kwh"))["total"] or 0.0

    def total_cost(self):
        return EnergyUsage.objects.aggregate(total=models.Sum("cost"))["total"] or 0.0
