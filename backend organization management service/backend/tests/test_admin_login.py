import pytest
import jwt
from django.conf import settings
from org_service.models_mongo import Admin, Organization
from rest_framework import status

@pytest.mark.django_db
class TestAdminLogin:
    
    def test_login_success_and_jwt_claims(self, auth_client, create_org_and_admin):
        # Setup
        org, admin = create_org_and_admin(email="login@test.com", password="securepass")
        
        # Valid login
        payload = {
            "email": "login@test.com",
            "password": "securepass"
        }
        response = auth_client.post('/admin/login/', payload)
        
        assert response.status_code == status.HTTP_200_OK
        token = response.data['token']
        
        # Verify Claims
        decoded = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        assert decoded['admin_id'] == str(admin.id)
        assert decoded['org_id'] == str(org.id)
        assert decoded['org_slug'] == org.slug
        assert 'exp' in decoded
        
    def test_login_negative_cases(self, auth_client, create_org_and_admin):
        create_org_and_admin(email="real@test.com", password="realpassword")
        
        # Case 1: Missing email
        response = auth_client.post('/admin/login/', {"password": "realpassword"})
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        
        # Case 2: Missing password
        response = auth_client.post('/admin/login/', {"email": "real@test.com"})
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        
        # Case 3: Wrong email
        response = auth_client.post('/admin/login/', {"email": "fake@test.com", "password": "realpassword"})
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        
        # Case 4: Wrong password
        response = auth_client.post('/admin/login/', {"email": "real@test.com", "password": "wrongpassword"})
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_wrong_auth_header_format(self, auth_client, create_org_and_admin, get_auth_token):
        org, admin = create_org_and_admin()
        token = get_auth_token(admin, org)
        
        # Try accessing protected route with bad header
        auth_client.credentials(HTTP_AUTHORIZATION=f'Basic {token}') # Wrong prefix
        response = auth_client.put('/org/update/', {})
        
        # Should be forbidden or unauthorized (Auth class returns None -> falls back to permission denied)
        assert response.status_code in [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN]
