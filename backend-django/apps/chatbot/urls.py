from django.urls import path

from apps.chatbot import views

urlpatterns = [
    path("chat/", views.ChatView.as_view(), name="chat"),
    path("chat/history/", views.ChatHistoryView.as_view(), name="chat-history"),
]
