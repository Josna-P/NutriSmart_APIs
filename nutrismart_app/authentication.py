import firebase_admin
from firebase_admin import auth
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from django.contrib.auth.models import User
from django.conf import settings



class FirebaseAuthentication(BaseAuthentication):
    """
    Custom Django REST Framework Authentication class that validates Firebase ID tokens.
    """
    def authenticate(self, request):
        auth_header = request.META.get('HTTP_AUTHORIZATION')

        if not auth_header:
            return None

        # Expects format: "Bearer <token>"
        try:
            token_type, token = auth_header.split()
        except ValueError:
            raise AuthenticationFailed('Invalid token header. Format should be "Bearer <token>".')

        if token_type.lower() != 'bearer':
            return None
        
        try:
            # 1. Verify the Firebase ID token
            # This makes an external call to Google/Firebase to validate the token's signature and expiry
            decoded_token = auth.verify_id_token(token)
            
            # The 'uid' is the unique user ID from Firebase, which we use as the user identifier
            uid = decoded_token.get('uid')
            
            # 2. Check if a Django user exists for this UID
            # We use Django's built-in User model for session/permission tracking,
            # mapping the Firebase UID to the Django username.
            try:
                # Get or create a placeholder Django user for this Firebase UID
                # We don't use Django's password system, only the UID for identification
                user, created = User.objects.get_or_create(username=uid)
                
                # The user object is returned and attached to request.user
                return (user, token) 

            except Exception as e:
                # Handle database errors during user lookup
                print(f"Django User Lookup Error: {e}")
                raise AuthenticationFailed('Could not retrieve user details.')

        except auth.InvalidIdTokenError:
            # This exception is raised if the token is expired, tampered with, or invalid
            raise AuthenticationFailed('Invalid Firebase ID token.')
        except Exception as e:
            # Catch all other exceptions (e.g., network issues)
            print(f"Firebase Authentication Error: {e}")
            raise AuthenticationFailed('Authentication failed due to server error.')

        return None