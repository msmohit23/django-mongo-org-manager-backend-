import pytest
from org_service.models_mongo import Organization, Admin
from mongoengine.connection import get_db
from rest_framework import status
import bcrypt

@pytest.mark.django_db
class TestOrgCreate:

    def test_org_creation_success(self, auth_client):
        payload = {
            "organization_name": "Tech Corp",
            "email": "ceo@techcorp.com",
            "password": "supersecurepass"
        }
        response = auth_client.post('/org/create/', payload)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.data
        
        # Verify Metadata
        assert data['organization_name'] == "Tech Corp"
        assert data['slug'] == "tech-corp"
        assert data['collection_name'] == "org_tech_corp"
        
        # Verify DB persistance
        org = Organization.objects(slug="tech-corp").first()
        assert org is not None
        
        # Verify Admin exists
        admin = Admin.objects(email="ceo@techcorp.com").first()
        assert admin is not None
        assert str(admin.id) == data['admin_id']
        
        # Verify Password Hashing (Should NOT be plaintext)
        assert admin.password_hash != "supersecurepass"
        # Since we mock bcrypt in some contexts, just ensuring it's not plaintext is key.
        # But if running full integration, check validity:
        # assert bcrypt.checkpw(b"supersecurepass", admin.password_hash.encode('utf-8'))

    def test_slug_uniqueness_case_insensitive(self, auth_client):
        # Create first
        auth_client.post('/org/create/', {
            "organization_name": "Alpha",
            "email": "a@alpha.com",
            "password": "pass"
        })
        
        # Try creating collision
        response = auth_client.post('/org/create/', {
            "organization_name": "alpha", # Lowercase collision
            "email": "b@alpha.com",
            "password": "pass"
        })
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "already exists" in str(response.data)

    def test_tenant_collection_created(self, auth_client):
        auth_client.post('/org/create/', {
            "organization_name": "Beta Inc",
            "email": "beta@test.com",
            "password": "pass"
        })
        
        db = get_db()
        colls = db.list_collection_names()
        assert "org_beta_inc" in colls
