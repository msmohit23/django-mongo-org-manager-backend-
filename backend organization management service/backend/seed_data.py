import os
import django
import sys

# Setup Django environment manually if run directly
sys.path.append(os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "app.settings")
django.setup()

from org_service.services.org_service import OrgService

def seed():
    try:
        print("Seeding data...")
        org, admin = OrgService.create_organization(
            name="Seed Corp", 
            email="seed@example.com", 
            password="SeedPassword123"
        )
        print(f"Success! Created Org: {org.name} (Slug: {org.slug})")
        print(f"Admin Email: seed@example.com")
        print(f"Admin Password: SeedPassword123")
    except Exception as e:
        print(f"Seeding failed (maybe already exists?): {e}")

if __name__ == '__main__':
    seed()
