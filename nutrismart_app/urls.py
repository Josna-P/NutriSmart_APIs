from django.urls import path
from .views import ChatAPIView

urlpatterns = [
    # This maps the URL /api/v1/chat/ to your ChatAPIView class
    path('chat/', ChatAPIView.as_view(), name='chat_api'),
]