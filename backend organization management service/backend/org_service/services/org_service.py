import mongoengine
import pymongo
import time
from django.conf import settings
from rest_framework.exceptions import ValidationError, NotFound, APIException
from mongoengine.connection import get_db

from ..models_mongo import Organization, Admin, ActivityLog
from ..utils.slug_utils import generate_org_slug, get_collection_name
from .auth_service import AuthService

class OrgService:
    @staticmethod
    def create_organization(name, email, password):
        """
        Creates a new organization, admin, and dynamic collection.
        Enforces strict uniqueness using slugified names.
        """
        # 1. Generate slug (already lowercased by util, but being explicit is good)
        slug = generate_org_slug(name)
        
        # 2. Check for collisions (Case-insensitive via slug)
        # Check if anyone beat us to it (names must be unique)
        if Organization.objects(slug=slug).first():
             raise ValidationError(f"Organization name '{name}' is already taken (slug: {slug}).")

        # Admins must be unique too. I thought about allowing multi-org admins here, 
        # but for this MVP, one email = one account keeps it simple.
        if Admin.objects(email=email).first():
            raise ValidationError(f"Admin email '{email}' is already registered.")

        # 3. Create Admin
        hashed_pw = AuthService.hash_password(password)
        admin = Admin(email=email, password_hash=hashed_pw)
        admin.save()
        
        collection_name = get_collection_name(slug)
        
        # 4. Create Organization Metadata
        org = Organization(
            name=name,
            slug=slug,
            collection_name=collection_name,
            admin_id=str(admin.id)
        )
        org.save()
        
        # 5. Link Admin -> Org
        admin.organizations.append(org)
        admin.organization = org
        admin.save()
        
        # 6. Initialize Dynamic Collection
        db = get_db()
        if collection_name not in db.list_collection_names():
            db.create_collection(collection_name)
            
        OrgService.log_activity("create_org", str(admin.id), str(org.id), {"name": name, "slug": slug})
            
        return org, admin

    @staticmethod
    def update_organization(org_id, new_name=None, new_email=None, new_password=None):
        org = Organization.objects(id=org_id).first()
        if not org:
            raise NotFound("Organization not found")
            
        changes = {}
        
        # Handle Rename & Migration
        if new_name and new_name != org.name:
            new_slug = generate_org_slug(new_name)
            if Organization.objects(slug=new_slug).first():
                raise ValidationError(f"Organization name '{new_name}' is already taken.")
                
            old_coll = org.collection_name
            new_coll = get_collection_name(new_slug)
            
            print(f"Starting migration: {old_coll} -> {new_coll}")
            OrgService.migrate_collection(old_coll, new_coll)
            
            org.name = new_name
            org.slug = new_slug
            org.collection_name = new_coll
            changes['renamed_from'] = old_coll
            changes['renamed_to'] = new_coll
            
        # Handle Admin Updates
        admin = Admin.objects(id=org.admin_id).first()
        if admin:
            if new_email and new_email != admin.email:
                if Admin.objects(email=new_email).first():
                    raise ValidationError("Email is already in use.")
                admin.email = new_email
                admin.save()
                changes['email_updated'] = True
                
            if new_password:
                admin.password_hash = AuthService.hash_password(new_password)
                admin.save()
                changes['password_updated'] = True
        
        org.save() # Updates updated_at automatically
        OrgService.log_activity("update_org", org.admin_id, str(org.id), changes)
        return org

    @staticmethod
    def delete_organization(org_id):
        org = Organization.objects(id=org_id).first()
        if not org:
             raise NotFound("Organization not found")
             
        # Cleanup Collection
        db = get_db()
        if org.collection_name in db.list_collection_names():
            db.drop_collection(org.collection_name)
            
        # Cleanup Admin
        admin = Admin.objects(id=org.admin_id).first()
        if admin:
            admin.delete()
            
        org.delete()

    @staticmethod
    def migrate_collection(old_name, new_name):
        """
        Robust migration logic: Atomic Rename -> Copy Fallback -> Rollback on Verify Failure.
        """
        db = get_db()
        
        try:
            # 1. Attempt Atomic Rename
            # This is the "Happy Path" - fast and safe.
            db[old_name].rename(new_name)
            return
        except pymongo.errors.OperationFailure as e:
            # Depending on the mongo setup (e.g. Atlas clusters sometimes), rename fails.
            # So we log it and try the hard way.
            print(f"Atomic rename didn't work ({e}). Falling back to manual copy.")
            
        # 2. Manual Copy Fallback
        if new_name in db.list_collection_names():
             raise APIException(f"Target collection {new_name} already exists. Migration aborted.")
             
        source = db[old_name]
        dest = db[new_name]
        
        try:
            # Batch Copy
            batch_size = 1000
            cursor = source.find({})
            docs = []
            for doc in cursor:
                docs.append(doc)
                if len(docs) >= batch_size:
                    dest.insert_many(docs)
                    docs = []
            if docs:
                dest.insert_many(docs)
                
            # 3. Verification
            count_src = source.count_documents({})
            count_dest = dest.count_documents({})
            
            if count_src != count_dest:
                 dest.drop() # Rollback destination
                 raise APIException(f"Count mismatch: {count_src} != {count_dest}. Migration rolled back.")
                 
            # 4. Cleanup
            source.drop()
            
        except Exception as e:
            # If anything blows up during copy, try to clean up new collection if partial
            if new_name in db.list_collection_names():
                db.drop_collection(new_name)
            raise APIException(f"Migration failed during copy phase: {str(e)}")

    @staticmethod
    def log_activity(action, admin_id, org_id, details):
        try:
           ActivityLog(
               action=action, 
               admin_id=str(admin_id) if admin_id else None, 
               org_id=str(org_id) if org_id else None, 
               details=details
           ).save()
        except Exception as e:
            print(f"Audit log failure: {e}")
