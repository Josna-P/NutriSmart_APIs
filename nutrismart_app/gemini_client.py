import os
import json
from google import genai
from google.genai.errors import APIError
from firebase_admin import firestore 

# Initialize Gemini Client (reads API key from environment variable)
try:
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY environment variable is not set.")
    client = genai.Client(api_key=GEMINI_API_KEY)
except ValueError as e:
    print(f"Error initializing Gemini client: {e}")
    client = None

def sanitize_firestore_data(data):
    """
    Safely converts Firestore Timestamp objects to ISO 8601 strings.
    Uses hasattr() to check for the required method, bypassing dependency conflicts.
    """
    if isinstance(data, dict):
        return {k: sanitize_firestore_data(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [sanitize_firestore_data(item) for item in data]
    # Use the universal check for isoformat method
    elif hasattr(data, 'isoformat'): 
        return data.isoformat()
    else:
        return data

def get_ai_response(user_id, chat_history, user_message, user_profile, current_inventory):
    """
    Calls the Gemini API with detailed context about the user's profile and inventory.
    """
    if not client:
        return "AI service is unavailable due to missing API key configuration.", None

    # --- 1. Sanitize Data ---
    sanitized_inventory = sanitize_firestore_data(current_inventory)
    sanitized_profile = sanitize_firestore_data(user_profile)

    # --- 2. Build the System Instruction (Context) ---
    system_instruction_parts = [
        "You are NutriSmart, a world-class Conversational AI for grocery planning and nutrition.",
        "Your primary goal is to provide personalized, actionable grocery item suggestions based on the user's nutritional profile and current inventory.",
        "The user's ID is: {user_id}",
        "",
        "--- USER PROFILE AND STATUS (Important Context) ---",
        "Nutritional Deficiencies/Goals: {profile}",
        "Current Home Inventory (Item: {{quantity, last_updated}}): {inventory}",
        "--- END USER PROFILE ---",
        "",
        "RULES:",
        "1. **Shopping Suggestion Protocol:** When the user asks for shopping suggestions or a list, you MUST generate a list of items that are NOT currently in the inventory but are highly recommended based on the 'Nutritional Deficiencies/Goals'. Explain the benefit of each item.",
        "2. **Inventory Update Protocol:** If the user mentions *buying*, *consuming*, *using*, or *running out of* a grocery item, you MUST output a special command before your natural language response.",
        "   - Command Format: INVENTORY_UPDATE:<item_name>:<quantity_or_status>",
        "   - Example: If the user says 'I bought 2 kg of spinach', your response starts with: INVENTORY_UPDATE:spinach:2 kg",
        "   - Example: If the user says 'I ran out of milk', your response starts with: INVENTORY_UPDATE:milk:0 units",
        "   - The final output MUST contain this command on its own line followed by your friendly response.",
        "3. **Focus:** Keep responses conversational, concise, and focused on groceries, nutrition, or recipes.",
        "4. **Formatting:** Use Markdown for readability.",
    ]

    system_prompt = "\n".join(system_instruction_parts).format(
        user_id=user_id,
        profile=json.dumps(sanitized_profile, indent=2),
        inventory=json.dumps(sanitized_inventory, indent=2)
    )

    # --- 3. Build the Conversation Query ---
    full_query = f"User's past chat summary: {chat_history}\n\nUser's NEW message: {user_message}"

    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=full_query,
            config=genai.types.GenerateContentConfig(
                system_instruction=system_prompt
            )
        )
        return response.text, None

    except APIError as e:
        print(f"Gemini API Error for user {user_id}: {e}")
        return "I am sorry, I encountered an error communicating with the AI service. Please try again.", str(e)
    except Exception as e:
        print(f"Unexpected error: {e}")
        return "An unexpected error occurred on the server.", str(e)