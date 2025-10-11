from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from firebase_admin import firestore
from django.conf import settings
import json
from .gemini_client import get_ai_response
from django.contrib.auth.models import AnonymousUser
from rest_framework.permissions import IsAuthenticated
import firebase_admin

# Helper function to safely get the Firestore client
def get_firestore_client():
    # Only returns the client if the Firebase Admin SDK is initialized
    if firebase_admin._apps:
        return firestore.client()
    return None


class ChatAPIView(APIView):
    """
    Handles conversational AI interaction. Authenticates user if possible, 
    but allows unauthenticated chat for introductory experience.
    """
    def post(self, request):
        db = get_firestore_client()
        if not db:
            return Response({"error": "Server initialization failed (Firebase)."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        user_message = request.data.get('message')
        chat_history = request.data.get('history', [])
        
        # 1. Determine User ID and Authentication Status
        is_authenticated = request.user.is_authenticated and not isinstance(request.user, AnonymousUser)
        
        if is_authenticated:
            user_id = request.user.username  # Firebase UID stored in username field
        else:
            user_id = "ANONYMOUS_USER"

        if not user_message:
            return Response({"error": "Message field is required."}, status=status.HTTP_400_BAD_REQUEST)

        # 2. Fetch Context (Only if Authenticated)
        user_profile = {"status": "User must sign in for personalized profile access."}
        current_inventory = {"status": "User must sign in to track inventory."}

        if is_authenticated:
            try:
                app_id = getattr(settings, 'APP_ID', 'default-app-id')
                user_doc_ref = db.collection(u'artifacts').document(app_id).collection(u'users').document(user_id)
                
                # Fetch Profile
                profile_doc = user_doc_ref.collection(u'profile').document(u'nutritional_goals').get()
                user_profile = profile_doc.to_dict() if profile_doc.exists else user_profile

                # Fetch Inventory
                inventory_docs = user_doc_ref.collection(u'inventory').stream()
                current_inventory = {doc.id: doc.to_dict() for doc in inventory_docs}
                if not current_inventory:
                     current_inventory = {"status": "Inventory is empty."}

            except Exception as e:
                print(f"Firestore Fetch Error for user {user_id}: {e}")
                user_profile["status"] += f" (Error: {e})"
                current_inventory["status"] += f" (Error: {e})"

        # 3. Get AI Response from Gemini
        ai_text, error = get_ai_response(user_id, chat_history, user_message, user_profile, current_inventory)

        if error:
            return Response({"error": ai_text, "details": error}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        # 4. Process AI Response for Inventory Update Command (Only if Authenticated)
        update_command = None
        
        if ai_text and ai_text.startswith("INVENTORY_UPDATE:") and is_authenticated:
            try:
                command_line = ai_text.split('\n')[0]
                _, item_name, quantity = command_line.split(':', 2)
                update_command = {"item": item_name.strip(), "quantity": quantity.strip()}
                ai_text = "\n".join(ai_text.split('\n')[1:]).strip()
            except (IndexError, ValueError) as e:
                print(f"Failed to parse INVENTORY_UPDATE command in response: {ai_text}. Error: {e}")

        # 5. Update Inventory in Firestore (Only if command and authentication are present)
        if update_command and is_authenticated:
            try:
                item = update_command['item']
                quantity = update_command['quantity']
                item_doc_ref = user_doc_ref.collection(u'inventory').document(item)
                item_doc_ref.set({'quantity': quantity, 'last_updated': firestore.SERVER_TIMESTAMP}, merge=True)
            except Exception as e:
                print(f"Firestore Update Error for user {user_id} on item {item}: {e}")
        
        # 6. Return the final AI response
        return Response({
            "response": ai_text,
            "inventory_update": update_command,
            "requires_auth": not is_authenticated # Tell the frontend if they need to sign in
        }, status=status.HTTP_200_OK)


class ProfileAPIView(APIView):
    """
    Handles secure saving of the user's nutritional profile data in Firestore.
    Requires authentication.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        db = get_firestore_client()
        if not db:
            return Response({"error": "Server initialization failed (Firebase)."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        # We ensure the user is authenticated by the time we reach this point
        user_id = request.user.username  # Firebase UID stored in username field
        profile_data = request.data.get('profile')

        if not profile_data:
            return Response({"error": "Profile data field is required."}, status=status.HTTP_400_BAD_REQUEST)
        
        # Simple validation: ensure it's a JSON object
        if not isinstance(profile_data, dict):
             return Response({"error": "Profile data must be a dictionary (JSON object)."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            # Construct document reference path: artifacts/{appId}/users/{userId}/profile/nutritional_goals
            app_id = getattr(settings, 'APP_ID', 'default-app-id')
            profile_doc_ref = db.collection(u'artifacts').document(app_id).collection(u'users').document(user_id).collection(u'profile').document(u'nutritional_goals')
            
            # Save the profile data securely
            profile_doc_ref.set(profile_data)

            return Response({"success": "Nutritional profile saved successfully."}, status=status.HTTP_200_OK)

        except Exception as e:
            print(f"Profile Save Error for user {user_id}: {e}")
            return Response({"error": "Failed to save profile data to Firestore."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)