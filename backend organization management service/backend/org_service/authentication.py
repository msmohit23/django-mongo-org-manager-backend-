from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from .services.auth_service import AuthService

class JWTAuthentication(BaseAuthentication):
    def authenticate(self, request):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return None

        # Fix 1: Robust Bearer parsing
        if not auth_header.startswith('Bearer '):
            return None
            
        try:
            token = auth_header.split(' ')[1]
        except IndexError:
            raise AuthenticationFailed({"error": "Token missing in Authorization header"})

        try:
            payload = AuthService.decode_jwt(token)
        except AuthenticationFailed as e:
            # Re-raise explicit DRF exceptions from service
            raise e
        except Exception:
            raise AuthenticationFailed({"error": "Invalid or expired token"})

        # Fix 3: Validate required claims
        required_claims = ['admin_id', 'org_id', 'org_slug']
        for claim in required_claims:
            if claim not in payload:
                raise AuthenticationFailed({"error": "Token payload malformed (missing context)"})

        # Fix 4: Enhanced User Object
        user = SimpleUser(payload)
        return (user, token)

class SimpleUser:
    """
    Lightweight user object to satisfy DRF expectation request.user
    Carries tenant context.
    """
    def __init__(self, payload):
        self.payload = payload
        self.is_authenticated = True
        self.pk = payload.get('admin_id')
        self.admin_id = payload.get('admin_id')
        self.org_id = payload.get('org_id')
        self.org_slug = payload.get('org_slug')
        self.email = payload.get('email') # If we added it to token, useful for logging
        
    def __str__(self):
        return f"Admin({self.admin_id}) @ Org({self.org_slug})"
