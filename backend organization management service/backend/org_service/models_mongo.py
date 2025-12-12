import mongoengine as me
from datetime import datetime

class Organization(me.Document):
    """
    Master metadata for an organization.
    Stores the configuration for a tenant, including its unique slug which determines
    the underlying MongoDB collection name for data isolation.
    """
    name = me.StringField(required=True)
    slug = me.StringField(required=True, unique=True)
    collection_name = me.StringField(required=True)
    admin_id = me.StringField(required=True) # Kept for backward compat / easy lookup
    
    # Safety Lock
    is_migrating = me.BooleanField(default=False)
    
    # Timestamps for auditing
    created_at = me.DateTimeField(default=datetime.utcnow)
    updated_at = me.DateTimeField(default=datetime.utcnow)

    meta = {
        'collection': 'organizations',
        'indexes': [
            {'fields': ['slug'], 'unique': True}
        ]
    }
    
    def save(self, *args, **kwargs):
        self.updated_at = datetime.utcnow()
        return super(Organization, self).save(*args, **kwargs)

class Admin(me.Document):
    """
    Global admin users who manage organizations.
    Each admin has secure credentials and references the organization(s) they manage.
    """
    email = me.EmailField(required=True, unique=True)
    password_hash = me.StringField(required=True)  # Renamed from password for security clarity
    role = me.StringField(default="admin")         # For future RBAC (e.g. read-only vs full)
    
    # Relationships
    # Using ReferenceField for strict integrity. 
    # 'organizations' list allows one admin to potentially manage multiple orgs in the future.
    organizations = me.ListField(me.ReferenceField(Organization))
    
    # Primary organization reference (for simple 1:1 lookups)
    organization = me.ReferenceField(Organization) 

    # Timestamps
    created_at = me.DateTimeField(default=datetime.utcnow)
    updated_at = me.DateTimeField(default=datetime.utcnow)
    
    meta = {
        'collection': 'admins',
        'indexes': [
            {'fields': ['email'], 'unique': True},
            {'fields': ['organization'], 'unique': False}
        ]
    }

    def save(self, *args, **kwargs):
        self.updated_at = datetime.utcnow()
        return super(Admin, self).save(*args, **kwargs)

class ActivityLog(me.Document):
    """
    Audit trail for critical system actions.
    Logs who did what and when, ensuring accountability.
    """
    action = me.StringField(required=True)
    admin_id = me.StringField()
    org_id = me.StringField()
    details = me.DictField()
    timestamp = me.DateTimeField(default=datetime.utcnow)

    meta = {
        'collection': 'activity_logs',
        'indexes': [
            'admin_id',
            'org_id',
            '-timestamp'
        ]
    }
