from django.contrib import admin
from django.urls import path, include
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

schema_view = get_schema_view(
   openapi.Info(
      title="Organization Management API",
      default_version='v1',
      description="API for managing multi-tenant organizations",
      contact=openapi.Contact(email="admin@example.com"),
   ),
   public=True,
   permission_classes=[permissions.AllowAny],
)
# Hack: drf-yasg doesn't expose security_definitions easily in get_schema_view without a custom generator or decorators.
# Standard way is to rely on authentication classes or decorators on views.
# But valid openapi requires securityDefinitions. 
# We'll stick to view decorators or assuming it picks up from REST_FRAMEWORK settings if using `drf_yasg.inspectors`.
# To Force it:
from drf_yasg.generators import OpenAPISchemaGenerator
class CustomSchemaGenerator(OpenAPISchemaGenerator):
    def get_schema(self, request=None, public=False):
        schema = super().get_schema(request, public)
        schema.securityDefinitions = {
            'Bearer': {
                'type': 'apiKey',
                'name': 'Authorization',
                'in': 'header'
            }
        }
        schema.security = [{'Bearer': []}]
        return schema

schema_view = get_schema_view(
   openapi.Info(
      title="Organization Management API",
      default_version='v1',
      description="API for managing multi-tenant organizations",
   ),
   public=True,
   permission_classes=[permissions.AllowAny],
   generator_class=CustomSchemaGenerator,
)


urlpatterns = [
    # path('admin/', admin.site.urls), # Django admin not strictly needed for Mongo models unless configured
    path('', include('org_service.urls')),
    
    # Docs
    path('api/docs/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('api/redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
]
