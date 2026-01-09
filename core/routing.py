from django.urls import path
from . import consumers

websocket_urlpatterns = [
    path('ws/chats/group/<str:group_id>/', consumers.GroupChatConsumer.as_asgi()),
    path('ws/chats/private/<str:chat_id>/', consumers.PrivateChatConsumer.as_asgi()),
    path('ws/chatlist/', consumers.ChatListConsumer.as_asgi()),
]
