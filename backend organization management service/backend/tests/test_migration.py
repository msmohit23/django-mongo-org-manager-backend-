import pytest
from django.core.management import call_command
from org_service.models_mongo import Organization
from mongoengine.connection import get_db
from rest_framework import status
import pymongo

@pytest.mark.django_db
class TestMigration:

    def test_migration_success_and_metadata(self, create_org_and_admin):
        # Setup
        org, _ = create_org_and_admin(name="Old Corp")
        old_coll = "org_old_corp"
        
        # Populate some data
        db = get_db()
        db[old_coll].insert_one({"data": "important"})
        
        # Run Migration
        call_command('migrate_org', 'Old Corp', 'New Corp')
        
        # Verify Metadata
        org.reload()
        assert org.name == "New Corp"
        assert org.slug == "new-corp"
        assert org.collection_name == "org_new_corp"
        
        # Verify Data Moved
        assert "org_new_corp" in db.list_collection_names()
        assert "org_old_corp" not in db.list_collection_names()
        assert db["org_new_corp"].count_documents({}) == 1

    def test_migration_lock_enforcement(self, create_org_and_admin, get_auth_token, auth_client):
        """
        Verify that while migrating, updates are blocked.
        """
        org, admin = create_org_and_admin(name="Lock Corp")
        token = get_auth_token(admin, org)
        
        # Manually lock it
        org.is_migrating = True
        org.save()
        
        # Try update
        auth_client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        response = auth_client.put('/org/update/', {
            "organization_name": "Lock Corp",
            "email": "new@email.com"
        })
        
        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        assert "migrating" in str(response.data)

    def test_migration_fallback_logic(self, create_org_and_admin, mocker):
        """
        Simulate atomic rename failure to trigger copy logic.
        """
        org, _ = create_org_and_admin(name="Fallback Corp")
        
        db = get_db()
        db[org.collection_name].insert_one({"test": "doc"})
        
        # Mock rename to fail
        # We need to mock the pymongo database object's rename_collection method?
        # That's hard because get_db returns a dynamic object.
        # Instead, we rely on the command logic handling OperationFailure.
        # Actually proper way is to patch 'pymongo.database.Database.rename_collection'
        
        with mocker.patch('pymongo.database.Database.rename_collection', side_effect=pymongo.errors.OperationFailure("Mock Fail")):
             call_command('migrate_org', 'Fallback Corp', 'Success Corp')
             
        # Verify it still worked via copy
        org.reload()
        assert org.name == "Success Corp"
        assert "org_success_corp" in db.list_collection_names()
        assert db["org_success_corp"].count_documents({}) == 1
