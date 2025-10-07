from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from firebase_admin import firestore
from django.conf import settings
import json
import os
from .gemini_client import get_ai_response
from django.contrib.auth.models import AnonymousUser

# Initialize Firestore client
db = firestore.client()

class ChatAPIView(APIView):
    """
    Handles conversational AI interaction, fetching user context from Firestore
    and conditionally requiring authentication for personalization/updates.
    """
    def post(self, request):
        user_message = request.data.get('message')
        chat_history = request.data.get('history', [])
        
        # 1. Determine User ID and Authentication Status
        is_authenticated = request.user.is_authenticated and not isinstance(request.user, AnonymousUser)
        
        if is_authenticated:
            user_id = request.user.username  # We store UID in the username field
        else:
            # For unauthenticated users, we cannot access private Firestore data.
            user_id = "ANONYMOUS_USER"

        if not user_message:
            return Response({"error": "Message field is required."}, status=status.HTTP_400_BAD_REQUEST)

        # 2. Fetch Context (Only if Authenticated)
        user_profile = {"status": "User must sign in for personalized profile access."}
        current_inventory = {"status": "User must sign in to track inventory."}

        if is_authenticated:
            try:
                # Construct base reference for the user's private data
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

        # 4. Process AI Response for Inventory Update Command
        update_command = None
        
        if ai_text and ai_text.startswith("INVENTORY_UPDATE:"):
            try:
                command_line = ai_text.split('\n')[0]
                _, item_name, quantity = command_line.split(':', 2)
                update_command = {"item": item_name.strip(), "quantity": quantity.strip()}
                ai_text = "\n".join(ai_text.split('\n')[1:]).strip()
            except (IndexError, ValueError) as e:
                print(f"Failed to parse INVENTORY_UPDATE command in response: {ai_text}. Error: {e}")

        # 5. Update Inventory in Firestore (Only if Authenticated)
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