from rest_framework import serializers
from .models_mongo import Organization, Admin
from .utils.slug_utils import generate_org_slug

class OrganizationCreateSerializer(serializers.Serializer):
    organization_name = serializers.CharField(required=True)
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True)

    def validate(self, attrs):
        org_name = attrs.get('organization_name')
        email = attrs.get('email')

        # Generate slug to check for collisions
        slug = generate_org_slug(org_name)
        if Organization.objects(slug=slug).first():
            raise serializers.ValidationError({"error": "Organization with this name already exists."})

        if Admin.objects(email=email).first():
            raise serializers.ValidationError({"error": "Email is already registered."})

        return attrs

class OrganizationUpdateSerializer(serializers.Serializer):
    organization_name = serializers.CharField(required=True) # Identifier
    new_organization_name = serializers.CharField(required=False)
    email = serializers.EmailField(required=False)
    password = serializers.CharField(required=False, write_only=True)

    def validate(self, attrs):
        # Ensure at least one field is being updated
        if not any([attrs.get('new_organization_name'), attrs.get('email'), attrs.get('password')]):
            raise serializers.ValidationError({"error": "At least one field (new_organization_name, email, password) must be provided for update."})
        
        # If renaming, check uniqueness
        new_name = attrs.get('new_organization_name')
        if new_name:
            slug = generate_org_slug(new_name)
            if Organization.objects(slug=slug).first():
                raise serializers.ValidationError({"error": "New organization name is already taken."})
                
        # Check target org existence (basic check)
        current_name = attrs.get('organization_name')
        if not Organization.objects(name=current_name).first():
             raise serializers.ValidationError({"error": "Organization not found."})

        return attrs

class AdminLoginSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True)
    
    def validate(self, attrs):
        # We generally handle auth verification in the View/Service to keep serializer clean
        # but explicit field validation happens here automatically by DRF types.
        return attrs

class OrganizationDeleteSerializer(serializers.Serializer):
    organization_name = serializers.CharField(required=True)

    def validate(self, attrs):
        name = attrs.get('organization_name')
        if not Organization.objects(name=name).first():
            raise serializers.ValidationError({"error": "Organization not found."})
        return attrs
