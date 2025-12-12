import jwt
import datetime
import os
from django.conf import settings
from rest_framework.exceptions import AuthenticationFailed
import bcrypt

class AuthService:
    # Use environment variable for rounds, default to 12 as per request
    BCRYPT_ROUNDS = int(os.getenv("BCRYPT_ROUNDS", 12))

    @staticmethod
    def hash_password(raw_password):
        """
        Hashes password using explicit bcrypt.
        Note: We switched to direct bcrypt usage to ensure strict control over rounds
        as per strict compliance requirements, rather than abstracting via Django's make_password
        (though make_password with BCryptSHA256PasswordHasher is also fine, this is more explicit).
        """
        salt = bcrypt.gensalt(rounds=AuthService.BCRYPT_ROUNDS)
        hashed = bcrypt.hashpw(raw_password.encode('utf-8'), salt)
        return hashed.decode('utf-8')

    @staticmethod
    def verify_password(raw_password, hashed_password):
        """
        Verifies a password against the stored bcrypt hash.
        """
        return bcrypt.checkpw(raw_password.encode('utf-8'), hashed_password.encode('utf-8'))

    @staticmethod
    def generate_jwt(admin_id, org_id, org_slug):
        """
        Generates a JWT containing specific tenant context claims.
        """
        try:
            payload = {
                'admin_id': str(admin_id),
                'org_id': str(org_id),
                'org_slug': org_slug,
                'exp': datetime.datetime.utcnow() + datetime.timedelta(seconds=settings.JWT_EXPIRY_SECONDS),
                'iat': datetime.datetime.utcnow(),
            }
            token = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
            return token
        except Exception as e:
            raise Exception(f"Failed to generate token: {str(e)}")

    @staticmethod
    def decode_jwt(token):
        """
        Decodes and validates the JWT.
        Raises DRF AuthenticationFailed exceptions for proper HTTP 401 responses.
        """
        try:
            payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
            return payload
        except jwt.ExpiredSignatureError:
            raise AuthenticationFailed("Token has expired")
        except jwt.InvalidTokenError:
            raise AuthenticationFailed("Invalid token provided")

    @staticmethod
    def validate_admin_access(request_admin_id, target_org_admin_id):
        """
        Helper to strictly authorize that the requesting admin owns the target org.
        """
        if str(request_admin_id) != str(target_org_admin_id):
            raise AuthenticationFailed("You are not authorized to perform actions on this organization.")
