from django.urls import path
from .views import ChatAPIView, ProfileAPIView


urlpatterns = [
    # This maps the URL /api/v1/chat/ to your ChatAPIView class
    path('chat/', ChatAPIView.as_view(), name='chat_api'),

    # Maps POST request to /api/v1/profile/ to the ProfileAPIView
    path('profile/', ProfileAPIView.as_view(), name='profile_api'),
]