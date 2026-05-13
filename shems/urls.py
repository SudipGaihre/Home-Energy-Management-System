from django.urls import path
from . import views

app_name = "shems"

urlpatterns = [
    # Auth
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("register/", views.register, name="register"),
    # Dashboard & Notifications
    path("", views.dashboard, name="dashboard"),
    path("notifications/", views.notification_list, name="notification_list"),
    # Appliances (all roles)
    path("appliances/", views.appliance_list, name="appliance_list"),
    path("toggle/<int:appliance_id>/", views.toggle_appliance, name="toggle_appliance"),
    path("report-failure/<int:appliance_id>/", views.report_failure, name="report_failure"),
    # Homeowner Features
    path("appliances/add/", views.add_appliance, name="add_appliance"),
    path("appliances/delete/<int:appliance_id>/", views.delete_appliance, name="delete_appliance"),
    path("energy-history/", views.energy_history, name="energy_history"),
    path("billing/", views.billing, name="billing"),
    # Pricing
    path("pricing/", views.pricing_plan_list, name="pricing_plan_list"),
    # Admin Features
    path("admin-console/pricing/manage/", views.manage_pricing, name="manage_pricing"),
    path("admin-console/pricing/manage/<int:plan_id>/", views.manage_pricing, name="edit_pricing_plan"),
    path("admin-console/pricing/activate/<int:plan_id>/", views.activate_pricing_plan, name="activate_pricing_plan"),
    path("admin-console/pricing/delete/<int:plan_id>/", views.delete_pricing_plan, name="delete_pricing_plan"),
    path("admin-console/users/", views.manage_users, name="manage_users"),
    # Technician Features
    path("technician/repair/<int:appliance_id>/", views.repair_appliance, name="repair_appliance"),
    # Service Request Features
    path("service-requests/", views.service_requests, name="service_requests"),
    path("service-requests/create/", views.create_service_request, name="create_service_request"),
    path("service-requests/update/<int:request_id>/", views.update_service_request, name="update_service_request"),
]

