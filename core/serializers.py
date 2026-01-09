from rest_framework import serializers
from .models import *
from accounts.serializers import *



class GroupMessageSerializer(serializers.ModelSerializer):
    author = LightUserSerializer(read_only=True)
    media_url = serializers.SerializerMethodField()
    media_type = serializers.CharField(read_only=True)
    file_name = serializers.SerializerMethodField()
    file_size = serializers.SerializerMethodField()

    class Meta:
        model = GroupMessage
        fields = ['id', 'author', 'body', 'timestamp', 'media_file', 'media_type', 'media_url', 'file_name', 'file_size']
        read_only_fields = ['media_url', 'file_name', 'file_size']

    def get_media_url(self, obj):
        if obj.media_file:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.media_file.url)
            return obj.media_file.url
        return None

    def get_file_name(self, obj):
        if obj.media_file:
            return obj.media_file.name.split('/')[-1]
        return None

    def get_file_size(self, obj):
        if obj.media_file and hasattr(obj.media_file, 'size'):
            return obj.media_file.size
        return None


class GroupSerializer(serializers.ModelSerializer):
    online_users = LightUserSerializer(many=True, read_only=True)
    members = ProfileSerializer(many=True, read_only=True)
    online_count = serializers.IntegerField(source="online_users.count", read_only=True)
    last_message = serializers.SerializerMethodField()
    group_image_url = serializers.SerializerMethodField()

    class Meta:
        model = GroupChat
        fields = ['group_id', 'group_name', 'created_at', 'members', 'online_users', 'online_count', 'last_message', 'group_image', 'group_image_url']

    def get_last_message(self, obj):
        last = obj.chat_messages.order_by('-timestamp').first()
        return GroupMessageSerializer(last, context=self.context).data if last else None

    def get_group_image_url(self, obj):
        if obj.group_image:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.group_image.url)
            return obj.group_image.url
        return None

class PrivateMessageSerializer(serializers.ModelSerializer):
    author = LightUserSerializer(read_only=True)
    media_url = serializers.SerializerMethodField()
    media_type = serializers.CharField(read_only=True)
    file_name = serializers.SerializerMethodField()
    file_size = serializers.SerializerMethodField()

    class Meta:
        model = PrivateChatMessage
        fields = ['id', 'author', 'body', 'timestamp', 'media_file', 'media_type', 'media_url', 'file_name', 'file_size']
        read_only_fields = ['media_url', 'file_name', 'file_size']

    def get_media_url(self, obj):
        if obj.media_file:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.media_file.url)
            return obj.media_file.url
        return None

    def get_file_name(self, obj):
        if obj.media_file:
            return obj.media_file.name.split('/')[-1]
        return None

    def get_file_size(self, obj):
        if obj.media_file and hasattr(obj.media_file, 'size'):
            return obj.media_file.size
        return None

class PrivateChatSerializer(serializers.ModelSerializer):
    user1 = ProfileSerializer(read_only=True)
    user2 = ProfileSerializer(read_only=True)
    last_message = serializers.SerializerMethodField()
    online_users = ProfileSerializer(many=True, read_only=True)
    other_user = serializers.SerializerMethodField()
    avatar_url = serializers.SerializerMethodField()

    class Meta:
        model = PrivateChat
        fields = ['chat_id', 'user1', 'user2', 'last_message', 'online_users', 'other_user', 'avatar_url']

    def get_last_message(self, obj):
        last = obj.chat_messages.order_by('-timestamp').first()
        return PrivateMessageSerializer(last, context=self.context).data if last else None

    def get_other_user(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            user_profile = request.user.profile
            return ProfileSerializer(
                obj.user2 if user_profile == obj.user1 else obj.user1,
                context=self.context
            ).data
        return None

    def get_avatar_url(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            user_profile = request.user.profile
            other_user = obj.user2 if user_profile == obj.user1 else obj.user1
            if hasattr(other_user, 'profile_pic') and other_user.profile_pic:
                if request:
                    return request.build_absolute_uri(other_user.profile_pic.url)
                return other_user.profile_pic.url
        return None


class ChatListItemSerializer(serializers.Serializer):
    chat_type = serializers.CharField()
    chat_id = serializers.CharField() 
    name = serializers.CharField()
    last_message = serializers.SerializerMethodField()
    online_users = serializers.SerializerMethodField()
    updated_at = serializers.DateTimeField()
    unread_count = serializers.IntegerField(default=0, read_only=True) 
    avatar_url = serializers.CharField(allow_null=True, read_only=True)  
    keyword_message_id = serializers.IntegerField(allow_null=True, read_only=True)

    def get_last_message(self, obj):
        # Check if we have a custom display_message from search context
        display_messages = self.context.get('display_messages', {})
        chat_id = obj.get("chat_id")
        
        if chat_id in display_messages:
            display_msg = display_messages[chat_id]
            if display_msg:
                if obj["chat_type"] == "private":
                    return PrivateMessageSerializer(display_msg, context=self.context).data
                else:
                    return GroupMessageSerializer(display_msg, context=self.context).data
        
        # Fall back to original logic
        if obj["chat_type"] == "private":
            last = obj["instance"].chat_messages.order_by('-timestamp').first()
            return PrivateMessageSerializer(last, context=self.context).data if last else None
        else:
            last = obj["instance"].chat_messages.order_by('-timestamp').first()
            return GroupMessageSerializer(last, context=self.context).data if last else None

    def get_online_users(self, obj):
        serializer = LightUserSerializer(obj["instance"].online_users.all(), many=True, context=self.context)
        return serializer.data
    
    def get_avatar_url(self, obj):
        # First check if avatar_url is already in the object
        if obj.get("avatar_url"):
            return obj["avatar_url"]
        
        # Otherwise, calculate it based on chat type
        request = self.context.get('request')
        if not request:
            return None
            
        if obj["chat_type"] == "private":
            chat = obj["instance"]
            user_profile = request.user.profile
            other_user = chat.user2 if user_profile == chat.user1 else chat.user1
            
            if hasattr(other_user, 'profile_pic') and other_user.profile_pic:
                return request.build_absolute_uri(other_user.profile_pic.url)
        else:
            # Group chat
            group = obj["instance"]
            if hasattr(group, 'group_image') and group.group_image:
                return request.build_absolute_uri(group.group_image.url)
        
        return None