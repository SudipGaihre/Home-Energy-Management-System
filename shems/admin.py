from django.contrib import admin
from .models import Appliance, EnergyUsage, Homeowner, Notification, PricingPlan

@admin.register(Homeowner)
class HomeownerAdmin(admin.ModelAdmin):
    list_display = ("user_name", "email", "role", "created_at")
    search_fields = ("user_name", "email")

@admin.register(Appliance)
class ApplianceAdmin(admin.ModelAdmin):
    list_display = ("name", "appliance_type", "homeowner", "is_on", "malfunctioning")
    list_filter = ("appliance_type", "is_on", "malfunctioning")

@admin.register(EnergyUsage)
class EnergyUsageAdmin(admin.ModelAdmin):
    list_display = ("appliance", "homeowner", "timestamp", "usage_kwh", "cost")
    list_filter = ("homeowner", "appliance")

@admin.register(PricingPlan)
class PricingPlanAdmin(admin.ModelAdmin):
    list_display = ("name", "pricing_type", "base_rate", "peak_rate", "renewable_discount")

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("homeowner", "message", "created_at")
