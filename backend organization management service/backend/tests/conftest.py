import pytest
import os
import django
from mongoengine import connect, disconnect
from mongoengine.connection import get_db

# This ensures Django is set up before any checks run
def pytest_configure(config):
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'app.settings')
    django.setup()

@pytest.fixture(scope='function', autouse=True)
def mongo_cleanup():
    """
    Clean up MongoDB before and after each test function.
    """
    # Disconnect any existing connections to avoid state leak
    disconnect()
    
    # Connect to test database
    connect('test_db', host='mongomock://localhost')
    
    yield
    
    # Cleanup
    db = get_db()
    # Drop all collections
    for name in db.list_collection_names():
        if name != 'system.indexes':
            db.drop_collection(name)
    disconnect()

@pytest.fixture
def auth_client():
    from rest_framework.test import APIClient
    return APIClient()

@pytest.fixture
def create_org_and_admin():
    """
    Helper to quickly create a validated organization and admin.
    """
    from org_service.services.org_service import OrgService
    def _create(name="Test Org", email="admin@test.com", password="password123"):
        return OrgService.create_organization(name, email, password)
    return _create

@pytest.fixture
def get_auth_token():
    """
    Helper to get a valid JWT for a user.
    """
    from org_service.services.auth_service import AuthService
    def _get_token(admin, org):
        return AuthService.generate_jwt(admin.id, org.id, org.slug)
    return _get_token
