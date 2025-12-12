from django.urls import path
from .views import (
    OrganizationCreateView, 
    OrganizationGetView, 
    OrganizationUpdateView, 
    OrganizationDeleteView,
    AdminLoginView,
    HealthCheckView
)

app_name = "org_service"

urlpatterns = [
    path('org/create/', OrganizationCreateView.as_view(), name='create-org'),
    path('org/get/', OrganizationGetView.as_view(), name='get-org'),
    path('org/update/', OrganizationUpdateView.as_view(), name='update-org'),
    path('org/delete/', OrganizationDeleteView.as_view(), name='delete-org'),
    path('admin/login/', AdminLoginView.as_view(), name='admin-login'),
    path('health/', HealthCheckView.as_view(), name='health-check'),
]
