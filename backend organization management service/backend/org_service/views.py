from rest_framework import views, status, permissions
from rest_framework.response import Response
from .serializers import OrganizationCreateSerializer, AdminLoginSerializer, OrganizationUpdateSerializer, OrganizationDeleteSerializer
from .services.org_service import OrgService
from .services.auth_service import AuthService
from .models_mongo import Admin, Organization
from .authentication import JWTAuthentication
import mongoengine
import time
import logging

# Configure a simple logger
logger = logging.getLogger(__name__)

class HealthCheckView(views.APIView):
    permission_classes = [permissions.AllowAny]
    
    def get(self, request):
        """
        Robust health check inspecting Mongo connectivity and latency.
        """
        start = time.time()
        db_status = "connected"
        try:
            # Ping database
            db = mongoengine.connection.get_db()
            db.command('ping')
        except Exception:
            db_status = "disconnected"
            return Response({
                "status": "error",
                "mongodb": db_status,
                "version": "1.0.0"
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            
        latency = (time.time() - start) * 1000
        return Response({
            "status": "ok",
            "mongodb": db_status,
            "db_latency_ms": round(latency, 2),
            "version": "1.0.0"
        })

class OrganizationCreateView(views.APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        logger.info(f"Creating organization request received: {request.data.get('organization_name', 'UNKNOWN')}")
        
        serializer = OrganizationCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            org, admin = OrgService.create_organization(
                name=serializer.validated_data['organization_name'],
                email=serializer.validated_data['email'],
                password=serializer.validated_data['password']
            )
            
            logger.info(f"Organization created successfully: {org.name} (Slug: {org.slug})")
            
            return Response({
                "organization_name": org.name,
                "slug": org.slug,
                "collection_name": org.collection_name,
                "admin_id": str(admin.id),
                "created_at": org.created_at
            }, status=status.HTTP_201_CREATED)
            
        except mongoengine.ValidationError as e:
            return Response({"error": "Invalid data provided"}, status=status.HTTP_400_BAD_REQUEST)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"Failed to create organization: {e}")
            return Response({"error": "Internal server error"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class AdminLoginView(views.APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = AdminLoginSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
        email = serializer.validated_data['email']
        password = serializer.validated_data['password']
        
        logger.info(f"Admin login attempt: {email}")

        try:
            admin = Admin.objects(email=email).first()
            if admin and AuthService.verify_password(password, admin.password_hash):
                
                # Resolve primary organization
                org = None
                if admin.organization:
                    org = admin.organization
                elif admin.organizations:
                    org = admin.organizations[0]
                
                if not org:
                    return Response({"error": "Admin has no organization linked"}, status=status.HTTP_400_BAD_REQUEST)

                token = AuthService.generate_jwt(admin.id, org.id, org.slug)
                OrgService.log_activity("login", str(admin.id), str(org.id), {"email": email})

                return Response({
                    "token": token,
                    "admin_id": str(admin.id),
                    "org_id": str(org.id),
                    "org_slug": org.slug
                })
            
            logger.warning(f"Failed login attempt for {email}")
            return Response({"error": "Invalid credentials"}, status=status.HTTP_401_UNAUTHORIZED)
            
        except Exception as e:
            logger.error(f"Login error: {e}")
            return Response({"error": "Internal server error"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class OrganizationUpdateView(views.APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def put(self, request):
        """
        Update organization details. 
        Only the admin of the organization can perform this.
        """
        serializer = OrganizationUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        req_org_name = serializer.validated_data.get('organization_name')
        
        try:
            target_org = Organization.objects(name=req_org_name).first()
            if not target_org:
                 raise mongoengine.DoesNotExist

            # Enforce Ownership
            # Check the authenticated user's context
            if request.user.org_id != str(target_org.id):
                logger.warning(f"Unauthorized update attempt by {request.user.admin_id} on {target_org.name}")
                return Response({"error": "You are not authorized to update this organization"}, status=status.HTTP_403_FORBIDDEN)
            
            # Migration Lock Check
            if target_org.is_migrating:
                return Response({"error": "Organization is currently migrating. Please try again later."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

            logger.info(f"Updating organization: {target_org.name}")
            
            updated_org = OrgService.update_organization(
                org_id=target_org.id,
                new_name=serializer.validated_data.get('new_organization_name'),
                new_email=serializer.validated_data.get('email'),
                new_password=serializer.validated_data.get('password')
            )
            
            return Response({
                "organization_name": updated_org.name,
                "slug": updated_org.slug,
                "collection_name": updated_org.collection_name
            })
            
        except mongoengine.DoesNotExist:
            return Response({"error": "Organization not found"}, status=status.HTTP_404_NOT_FOUND)
        except mongoengine.ValidationError:
            return Response({"error": "Invalid data format"}, status=status.HTTP_400_BAD_REQUEST)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"Update failed: {e}")
            return Response({"error": "Internal server error"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class OrganizationDeleteView(views.APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request):
        serializer = OrganizationDeleteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        req_org_name = serializer.validated_data.get('organization_name')
        
        try:
            target_org = Organization.objects(name=req_org_name).first()
            if not target_org:
                 raise mongoengine.DoesNotExist

            # Enforce Ownership
            if request.user.org_id != str(target_org.id):
                logger.warning(f"Unauthorized delete attempt by {request.user.admin_id} on {target_org.name}")
                return Response({"error": "You are not authorized to delete this organization"}, status=status.HTTP_403_FORBIDDEN)

            # Migration Lock Check
            if target_org.is_migrating:
                return Response({"error": "Organization is currently migrating. Please try again later."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

            logger.info(f"Deleting organization: {target_org.name}")
            OrgService.delete_organization(target_org.id)
            
            return Response({"message": "Organization deleted successfully"})
            
        except mongoengine.DoesNotExist:
            return Response({"error": "Organization not found"}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            logger.error(f"Delete failed: {e}")
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class OrganizationGetView(views.APIView):
    def get(self, request):
        name = request.query_params.get('organization_name')
        if not name:
             return Response({"error": "Missing organization_name param"}, status=status.HTTP_400_BAD_REQUEST)
             
        org = Organization.objects(name=name).first()
        if not org:
            return Response({"error": "Organization not found"}, status=status.HTTP_404_NOT_FOUND)
            
        return Response({
            "organization_name": org.name,
            "slug": org.slug,
            "collection_name": org.collection_name,
            "admin_id": org.admin_id,
            "created_at": org.created_at
        })
