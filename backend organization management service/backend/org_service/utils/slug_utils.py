from slugify import slugify
import re

def generate_org_slug(name: str) -> str:
    """
    Generates a slug from the organization name.
    Strictly [a-z0-9_]+.
    """
    # use python-slugify to get a base slug (it handles unicode etc)
    # separator='_' enforces underscores instead of dashes if we prefer snake_case
    base_slug = slugify(name, separator='_')
    
    # Validation: Ensure it contains only allowed chars (slugify usually does this but let's be strict)
    # and isn't empty.
    if not base_slug:
        raise ValueError("Organization name resulted in empty slug. Please use a valid name.")
        
    if not re.match(r'^[a-z0-9_]+$', base_slug):
        # Fallback cleanup if somehow slugify left something weird (unlikely with default settings)
        base_slug = re.sub(r'[^a-z0-9_]', '', base_slug)
        
    if not base_slug:
         raise ValueError("Organization name resulted in empty slug after cleanup.")
         
    return base_slug

def get_collection_name(slug: str) -> str:
    """
    Returns the collection name for a given org slug.
    """
    return f"org_{slug}"
