from django.core.management.base import BaseCommand, CommandError
from mongoengine.connection import get_db
import pymongo
from datetime import datetime
from org_service.models_mongo import Organization
from org_service.utils.slug_utils import generate_org_slug, get_collection_name
import sys

class Command(BaseCommand):
    help = 'Safely renames an organization and its underlying collection with robust migration logic.'

    def add_arguments(self, parser):
        parser.add_argument('old_name', type=str, help='Current name of the organization')
        parser.add_argument('new_name', type=str, help='New name for the organization')
        parser.add_argument('--dry-run', action='store_true', help='Simulate migration without making changes')

    def handle(self, *args, **options):
        old_org_name = options['old_name']
        new_org_name = options['new_name']
        dry_run = options['dry_run']

        self.stdout.write(f"🔄 Starting migration process: '{old_org_name}' -> '{new_org_name}'")

        # 1. Validation
        if not old_org_name or not new_org_name:
             self.stderr.write("❌ Invalid input. Use: python manage.py migrate_org <old_name> <new_name>")
             return

        org = Organization.objects(name=old_org_name).first()
        if not org:
            raise CommandError(f"❌ Organization '{old_org_name}' not found.")

        # Calc Slugs & Collections
        # Note: We trust the command input implies these are meant to be Names, so we generate slugs from them.
        new_slug = generate_org_slug(new_org_name)
        old_collection = org.collection_name
        new_collection = get_collection_name(new_slug)

        self.stdout.write(f"📌 Old collection: {old_collection}")
        self.stdout.write(f"📌 New collection target: {new_collection}")

        if Organization.objects(slug=new_slug).first():
            raise CommandError(f"❌ Target '{new_org_name}' (slug: {new_slug}) already exists. Aborting.")

        db = get_db()
        existing_colls = db.list_collection_names()
        
        if old_collection not in existing_colls:
             raise CommandError(f"❌ Source collection '{old_collection}' does not exist in DB.")

        if new_collection in existing_colls:
             raise CommandError(f"❌ Target collection '{new_collection}' already exists. Aborting safety check.")

        # 2. Dry Run Check
        if dry_run:
            doc_count = db[old_collection].count_documents({})
            self.stdout.write(self.style.SUCCESS("🔍 DRY RUN SUMMARY:"))
            self.stdout.write(f"   - Would lock org '{org.name}'")
            self.stdout.write(f"   - Would move {doc_count} documents")
            self.stdout.write(f"   - Would rename collection {old_collection} -> {new_collection}")
            self.stdout.write(f"   - Would update metadata slug to '{new_slug}'")
            return

        # 3. Execution Phase
        try:
            # Lock
            self.stdout.write("🔒 Locking organization record...")
            org.is_migrating = True
            org.save()

            migrated = False
            
            # Attempt A: Atomic Rename
            self.stdout.write("📁 Trying atomic renameCollection...")
            try:
                # renameCollection needs admin rights usually, works within same DB
                db.rename_collection(old_collection, new_collection)
                self.stdout.write(self.style.SUCCESS("✔ Atomic rename successful"))
                migrated = True
            except pymongo.errors.OperationFailure as e:
                self.stdout.write(self.style.WARNING(f"⚠️ Atomic rename failed ({e}). Falling back to Copy/Drop..."))

            # Attempt B: Copy Fallback
            if not migrated:
                self.stdout.write(f"📦 Copying documents from {old_collection}...")
                source = db[old_collection]
                dest = db[new_collection]
                
                cursor = source.find().batch_size(500)
                # Bulk write is faster/safer
                ops = []
                count = 0
                for doc in cursor:
                    ops.append(pymongo.InsertOne(doc))
                    if len(ops) >= 500:
                        dest.bulk_write(ops)
                        count += len(ops)
                        ops = []
                if ops:
                    dest.bulk_write(ops)
                    count += len(ops)
                
                self.stdout.write(f"   - Copied {count} documents.")

                # VERIFY
                count_src = source.count_documents({})
                count_dest = dest.count_documents({})
                
                if count_src != count_dest:
                    self.stdout.write(self.style.ERROR(f"❌ Verification failed! Source: {count_src}, Dest: {count_dest}"))
                    self.stdout.write("   - Rolling back new collection...")
                    dest.drop()
                    raise CommandError("Migration Verification Failed - Rolled back.")
                
                self.stdout.write(self.style.SUCCESS("✔ Verification successful"))
                
                # DROP
                self.stdout.write("🗑 Dropping old collection...")
                source.drop()


            # 4. Update Metadata
            self.stdout.write("📝 Updating organization metadata...")
            org.name = new_org_name
            org.slug = new_slug
            org.collection_name = new_collection
            org.is_migrating = False # Unlock
            org.updated_at = datetime.utcnow()
            org.save()

            self.stdout.write(self.style.SUCCESS(f"✨ Migration completed successfully! Org is now '{new_org_name}'"))

        except Exception as e:
            # Emergency Unlock attempt
            self.stdout.write(self.style.ERROR(f"💥 critical error during migration: {e}"))
            try:
                org.is_migrating = False
                org.save()
                self.stdout.write("🔓 Emergency unlock applied.")
            except:
                pass
            raise CommandError(f"Migration Failed: {e}")
