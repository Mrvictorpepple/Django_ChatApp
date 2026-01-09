from django.urls import path
from .views import *
from rest_framework.routers import DefaultRouter


urlpatterns = [ 
    path('', home_view,name='home'),
    path('chats/', chat_list_view, name='chats'),
    path('chats/groups/<str:group_id>/', group_chat_view, name='group_chat'),
    path('chats/groups/<str:group_id>/profile/', group_chat_profile, name='group_chat_profile'),
    path('chats/private/<str:chat_id>/', private_chat_view, name='private_chat'),
    path('chats/private/<str:chat_id>/profile/', chat_profile, name='chat_profile'),
    path('api/chats/', ChatListView.as_view(), name='api_chats'),
    path('api/chats/search/', ChatSearchAPIView.as_view(), name='api_chats_search'),
]



router = DefaultRouter()
router.register('group_chat', GroupMessageViewSet, basename='group_chat')
router.register('private_chat', PrivateMessageViewSet, basename='private_chat')
urlpatterns += router.urls