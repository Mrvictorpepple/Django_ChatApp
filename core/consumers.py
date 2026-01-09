# core/consumers.py
import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone

from core.models import (
    GroupChat,
    GroupMessage,
    PrivateChat,
    PrivateChatMessage,
    ChatSeen
)
from accounts.models import Profile

from core.serializers import GroupMessageSerializer, PrivateMessageSerializer

#
# IMPORTANT RULE: no ORM objects escape the `@database_sync_to_async` wrappers.
# All helpers return primitives (ints, strings, dicts, lists).
#


# -------------------------
# DB helpers (sync wrapped)
# -------------------------

@database_sync_to_async
def db_get_profile_info_for_user(user_id):
    """
    Return small plain dict with profile_id, user_id and username.
    """
    profile = Profile.objects.select_related("user").get(user_id=user_id)
    return {"profile_id": profile.id, "user_id": profile.user.id, "username": profile.user.username}


@database_sync_to_async
def db_get_group_chat_info(group_id):
    """
    Return a minimal group info dict and ensure group exists.
    """
    g = GroupChat.objects.get(group_id=group_id)
    return {"group_id": g.group_id, "group_name": g.group_name}


@database_sync_to_async
def db_get_private_chat_info(chat_id):
    c = PrivateChat.objects.get(chat_id=chat_id)
    # return profile ids and user ids for members to avoid touching ORM later
    return {
        "chat_id": c.chat_id,
        "user1_profile_id": c.user1_id,
        "user1_user_id": c.user1.user.id,
        "user1_username": c.user1.user.username,
        "user2_profile_id": c.user2_id,
        "user2_user_id": c.user2.user.id,
        "user2_username": c.user2.user.username,
    }


@database_sync_to_async
def db_save_group_message_and_serialize(group_id, author_profile_id, body):
    """
    Create a GroupMessage and return serialized payload (dict).
    """
    from django.http import HttpRequest
    from rest_framework.request import Request
    
    group = GroupChat.objects.get(group_id=group_id)
    author = Profile.objects.get(id=author_profile_id)
    msg = GroupMessage.objects.create(group_chat=group, author=author, body=body)
    
    # Create a mock request for serializer context
    # Note: This is a simplified approach. For production, you might want to pass a real request.
    # Since WebSocket doesn't have HTTP request, we create a minimal one
    request = HttpRequest()
    request.META = {'SERVER_NAME': 'localhost', 'SERVER_PORT': '8000'}
    serializer_context = {'request': request}
    
    return GroupMessageSerializer(msg, context=serializer_context).data

@database_sync_to_async
def db_save_private_message_and_serialize(chat_id, author_profile_id, body):
    from django.http import HttpRequest
    
    chat = PrivateChat.objects.get(chat_id=chat_id)
    author = Profile.objects.get(id=author_profile_id)
    msg = PrivateChatMessage.objects.create(private_chat=chat, author=author, body=body)
    
    # Create a mock request for serializer context
    request = HttpRequest()
    request.META = {'SERVER_NAME': 'localhost', 'SERVER_PORT': '8000'}
    serializer_context = {'request': request}
    
    return PrivateMessageSerializer(msg, context=serializer_context).data


@database_sync_to_async
def db_get_group_member_infos(group_id):
    """
    Return list of dicts: [{'profile_id': ..., 'user_id': ..., 'username': ...}, ...]
    """
    chat = GroupChat.objects.get(group_id=group_id)
    qs = chat.members.select_related("user").all()
    return [{"profile_id": p.id, "user_id": p.user.id, "username": p.user.username} for p in qs]


@database_sync_to_async
def db_get_private_member_infos(chat_id):
    """
    Return list of dicts for private chat participants
    """
    c = PrivateChat.objects.select_related("user1__user", "user2__user").get(chat_id=chat_id)
    return [
        {"profile_id": c.user1.id, "user_id": c.user1.user.id, "username": c.user1.user.username},
        {"profile_id": c.user2.id, "user_id": c.user2.user.id, "username": c.user2.user.username},
    ]


@database_sync_to_async
def db_add_group_online_user(group_id, profile_id):
    chat = GroupChat.objects.get(group_id=group_id)
    chat.online_users.add(profile_id)


@database_sync_to_async
def db_remove_group_online_user(group_id, profile_id):
    chat = GroupChat.objects.get(group_id=group_id)
    chat.online_users.remove(profile_id)


@database_sync_to_async
def db_get_group_online_users(group_id):
    chat = GroupChat.objects.get(group_id=group_id)
    # return simple list of dicts
    return [{"profile_id": p.id, "user_id": p.user.id, "username": p.user.username}
            for p in chat.online_users.select_related("user").all()]


@database_sync_to_async
def db_add_private_online_user(chat_id, profile_id):
    chat = PrivateChat.objects.get(chat_id=chat_id)
    chat.online_users.add(profile_id)


@database_sync_to_async
def db_remove_private_online_user(chat_id, profile_id):
    chat = PrivateChat.objects.get(chat_id=chat_id)
    chat.online_users.remove(profile_id)


@database_sync_to_async
def db_get_private_online_users(chat_id):
    chat = PrivateChat.objects.get(chat_id=chat_id)
    return [{"profile_id": p.id, "user_id": p.user.id, "username": p.user.username}
            for p in chat.online_users.select_related("user").all()]


@database_sync_to_async
def db_update_chat_seen(profile_id, chat_type, chat_id):
    ChatSeen.objects.update_or_create(
        user_id=profile_id,
        chat_type=chat_type,
        chat_id=chat_id,
        defaults={"last_seen": timezone.now()}
    )


@database_sync_to_async
def db_get_last_seen(profile_id, chat_type, chat_id):
    try:
        cs = ChatSeen.objects.get(user_id=profile_id, chat_type=chat_type, chat_id=chat_id)
        return cs.last_seen
    except ChatSeen.DoesNotExist:
        return None


@database_sync_to_async
def db_get_last_group_message(group_id):
    from django.http import HttpRequest
    
    last = (GroupMessage.objects
            .filter(group_chat__group_id=group_id)
            .select_related("author", "author__user")
            .order_by("-timestamp")
            .first())
    
    if last:
        # Create mock request for serializer
        request = HttpRequest()
        request.META = {'SERVER_NAME': 'localhost', 'SERVER_PORT': '8000'}
        serializer_context = {'request': request}
        return GroupMessageSerializer(last, context=serializer_context).data
    return None

@database_sync_to_async
def db_get_last_private_message(chat_id):
    from django.http import HttpRequest
    
    last = (PrivateChatMessage.objects
            .filter(private_chat__chat_id=chat_id) 
            .select_related("author", "author__user")
            .order_by("-timestamp")
            .first())
    
    if last:
        # Create mock request for serializer
        request = HttpRequest()
        request.META = {'SERVER_NAME': 'localhost', 'SERVER_PORT': '8000'}
        serializer_context = {'request': request}
        return PrivateMessageSerializer(last, context=serializer_context).data
    return None

# media handling
@database_sync_to_async
def db_save_group_message_with_media(group_id, author_profile_id, body, media_file=None, media_type=None):
    group = GroupChat.objects.get(group_id=group_id)
    author = Profile.objects.get(id=author_profile_id)
    
    msg = GroupMessage.objects.create(
        group_chat=group, 
        author=author, 
        body=body,
        media_file=media_file,
        media_type=media_type
    )
    return GroupMessageSerializer(msg).data

@database_sync_to_async
def db_save_private_message_with_media(chat_id, author_profile_id, body, media_file=None, media_type=None):
    chat = PrivateChat.objects.get(chat_id=chat_id)
    author = Profile.objects.get(id=author_profile_id)
    
    msg = PrivateChatMessage.objects.create(
        private_chat=chat, 
        author=author, 
        body=body,
        media_file=media_file,
        media_type=media_type
    )
    return PrivateMessageSerializer(msg).data

@database_sync_to_async
def save_media_file(file_data, chat_type, chat_id, author_profile_id, body):
    import base64
    from django.core.files.base import ContentFile
    import uuid
    from django.http import HttpRequest
    
    print(f"DEBUG save_media_file: Chat type={chat_type}, Chat ID={chat_id}")
    print(f"DEBUG: File data keys: {list(file_data.keys())}")
    print(f"DEBUG: File type: {file_data.get('type')}")
    print(f"DEBUG: File name: {file_data.get('name')}")
    
    try:
        # Get the base64 data
        full_data = file_data['data']
        
        # Check if it's a data URL or raw base64
        if ';base64,' in full_data:
            format_part, base64_str = full_data.split(';base64,')
            print(f"DEBUG: Splitting data URL, format: {format_part}")
        else:
            # Assume it's already raw base64
            base64_str = full_data
            format_part = file_data.get('type', 'application/octet-stream')
        
        # Extract file extension
        if '/' in format_part:
            ext = format_part.split('/')[-1]
        else:
            # Try to get extension from filename
            filename = file_data.get('name', '')
            if '.' in filename:
                ext = filename.split('.')[-1]
            else:
                ext = 'bin'
        
        # Clean extension (remove possible query strings)
        ext = ext.split('?')[0].split('#')[0]
        
        # Create file name
        file_name = f"{uuid.uuid4()}.{ext}"
        print(f"DEBUG: Generated filename: {file_name}")
        
        # Create Django file object
        file_content = ContentFile(base64.b64decode(base64_str), name=file_name)
        print(f"DEBUG: File content created, size: {len(file_content)}")
        
        # Determine media type
        mime_type = file_data.get('type', '').lower()
        print(f"DEBUG: MIME type: {mime_type}")
        
        if mime_type.startswith('image/'):
            media_type = 'image'
        elif mime_type.startswith('video/'):
            media_type = 'video'
        elif mime_type.startswith('audio/'):
            media_type = 'audio'
        elif 'pdf' in mime_type or 'document' in mime_type or 'msword' in mime_type or 'text/' in mime_type:
            media_type = 'document'
        elif 'application' in mime_type:
            media_type = 'document'  # Default documents to 'document' type
        else:
            media_type = 'document'  # Default
        
        print(f"DEBUG: Media type determined as: {media_type}")
        
        # Create mock request for serializer
        request = HttpRequest()
        request.META = {'SERVER_NAME': 'localhost', 'SERVER_PORT': '8000'}
        serializer_context = {'request': request}
        
        # Create the message
        if chat_type == 'group':
            group = GroupChat.objects.get(group_id=chat_id)
            author = Profile.objects.get(id=author_profile_id)
            msg = GroupMessage.objects.create(
                group_chat=group,
                author=author,
                body=body or file_data.get('name', 'Shared a file'),
                media_file=file_content,
                media_type=media_type
            )
            print(f"DEBUG: Group message created with ID: {msg.id}")
            return GroupMessageSerializer(msg, context=serializer_context).data
        else:
            chat = PrivateChat.objects.get(chat_id=chat_id)
            author = Profile.objects.get(id=author_profile_id)
            msg = PrivateChatMessage.objects.create(
                private_chat=chat,
                author=author,
                body=body or file_data.get('name', 'Shared a file'),
                media_file=file_content,
                media_type=media_type
            )
            print(f"DEBUG: Private message created with ID: {msg.id}")
            return PrivateMessageSerializer(msg, context=serializer_context).data
            
    except Exception as e:
        print(f"ERROR in save_media_file: {str(e)}")
        import traceback
        traceback.print_exc()
        # Re-raise the exception so the consumer can handle it
        raise    

    
# -------------------------
# Consumers
# -------------------------


class ChatListConsumer(AsyncWebsocketConsumer):
    """
    Personal 'chatlist_{user_id}' channel. Group/Private consumers will send updates here.
    """

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close()
            return

        self.user_id = user.id
        self.room_name = f"chatlist_{self.user_id}"
        await self.channel_layer.group_add(self.room_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.room_name, self.channel_name)

    async def chat_list_update(self, event):
        # event must contain chat_type, chat_id, name, updated_at (iso), last_message (dict or None), unread (bool)
        await self.send(text_data=json.dumps({
            "type": "chat_list_update",
            "chat_type": event.get("chat_type"),
            "chat_id": event.get("chat_id"),
            "name": event.get("name"),
            "updated_at": event.get("updated_at"),
            "last_message": event.get("last_message"),
            "unread": event.get("unread", False)
        }))


class GroupChatConsumer(AsyncWebsocketConsumer):
    """
    Consumer for group chat.
    """

    async def connect(self):
        self.group_id = self.scope["url_route"]["kwargs"]["group_id"]
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close()
            return

        # Get profile info as plain dict
        profile_info = await db_get_profile_info_for_user(user.id)
        self.profile_id = profile_info["profile_id"]
        self.profile_user_id = profile_info["user_id"]
        self.profile_username = profile_info["username"]

        # Ensure group exists and get basic info
        try:
            group_info = await db_get_group_chat_info(self.group_id)
            self.group_name = group_info["group_name"]
        except GroupChat.DoesNotExist:
            await self.close()
            return

        # membership check using plain dicts returned by db_get_group_member_infos
        member_infos = await db_get_group_member_infos(self.group_id)
        member_user_ids = {m["user_id"] for m in member_infos}
        if self.profile_user_id not in member_user_ids:
            await self.close()
            return

        self.room_name = f"group_{self.group_id}"
        await self.channel_layer.group_add(self.room_name, self.channel_name)
        await self.accept()

        # add to online list and broadcast online users
        await db_add_group_online_user(self.group_id, self.profile_id)
        online_users = await db_get_group_online_users(self.group_id)
        await self.channel_layer.group_send(
            self.room_name,
            {
                "type": "online_users",
                "users": online_users,
                "count": len(online_users)
            }
        )

        # update seen for this connecting user
        await db_update_chat_seen(self.profile_id, "group", self.group_id)

    async def disconnect(self, close_code):
        # remove online user and broadcast
        await db_remove_group_online_user(self.group_id, self.profile_id)
        online_users = await db_get_group_online_users(self.group_id)
        await self.channel_layer.group_send(
            self.room_name,
            {
                "type": "online_users",
                "users": online_users,
                "count": len(online_users)
            }
        )
        await self.channel_layer.group_discard(self.room_name, self.channel_name)

    async def receive(self, text_data):
        payload = json.loads(text_data)
        message = payload.get("message")
        action = payload.get("action")
        media_data = payload.get("media")  # NEW: Check for media data

        if action == "seen":
            await db_update_chat_seen(self.profile_id, "group", self.group_id)
            return

        # Handle media messages
        if media_data:
            # Save media file and get serialized message
            serialized_msg = await save_media_file(
                media_data, 
                "group", 
                self.group_id, 
                self.profile_id, 
                message or media_data.get('name', 'Shared a file')
            )
            message_text = media_data.get('name', 'Shared a file')
        elif message:
            # Regular text message
            serialized_msg = await db_save_group_message_and_serialize(self.group_id, self.profile_id, message)
            message_text = message
        else:
            return

        # Broadcast message to room participants 
        await self.channel_layer.group_send(
            self.room_name,
            {
                "type": "chat_message",
                "message": message_text, 
                "payload": serialized_msg,
                "author_user_id": self.profile_user_id,
                "author_username": self.profile_username,
                "timestamp": serialized_msg.get("timestamp") if isinstance(serialized_msg, dict) else None,
                "message_id": serialized_msg.get("id") if isinstance(serialized_msg, dict) else None,  
                "media_url": serialized_msg.get("media_url") if isinstance(serialized_msg, dict) else None,  
                "media_type": serialized_msg.get("media_type") if isinstance(serialized_msg, dict) else None,  
            }
        )

        # Prepare chatlist payload
        last_message_payload = await db_get_last_group_message(self.group_id)
        chat_item = {
            "chat_type": "group",
            "chat_id": self.group_id,
            "name": self.group_name,
            "updated_at": last_message_payload.get("timestamp") if last_message_payload else None,
            "last_message": last_message_payload
        }

        # send chatlist update to each member's personal group
        member_infos = await db_get_group_member_infos(self.group_id)
        for m in member_infos:
            member_profile_id = m["profile_id"]
            member_user_id = m["user_id"]

            last_seen = await db_get_last_seen(member_profile_id, "group", self.group_id)
            unread = False if last_seen and (last_message_payload and last_message_payload.get("timestamp") <= last_seen.isoformat()) else True

            await self.channel_layer.group_send(
                f"chatlist_{member_user_id}",
                {
                    "type": "chat_list_update",
                    **chat_item,
                    "unread": unread
                }
            )


    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            "type": "message",
            "message": event["message"],
            "payload": event.get("payload"),
            "author_user_id": event.get("author_user_id"),
            "author_username": event.get("author_username"),
            "timestamp": event.get("timestamp"),
            "message_id": event.get("message_id"),  
            "media_url": event.get("media_url"),    
            "media_type": event.get("media_type")   
        }))

    async def online_users(self, event):
        await self.send(text_data=json.dumps({
            "type": "online_users",
            "users": event.get("users", []),
            "count": event.get("count", 0)
        }))


class PrivateChatConsumer(AsyncWebsocketConsumer):
    """
    Consumer for private chat.
    """

    async def connect(self):
        self.chat_id = self.scope["url_route"]["kwargs"]["chat_id"]
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close()
            return

        profile_info = await db_get_profile_info_for_user(user.id)
        self.profile_id = profile_info["profile_id"]
        self.profile_user_id = profile_info["user_id"]
        self.profile_username = profile_info["username"]

        try:
            chat_info = await db_get_private_chat_info(self.chat_id)
        except PrivateChat.DoesNotExist:
            await self.close()
            return

        # membership check using profile ids
        if self.profile_id not in (chat_info["user1_profile_id"], chat_info["user2_profile_id"]):
            await self.close()
            return

        self.room_name = f"private_{chat_info['chat_id']}"
        await self.channel_layer.group_add(self.room_name, self.channel_name)
        await self.accept()

        # mark online and broadcast
        await db_add_private_online_user(self.chat_id, self.profile_id)
        online_users = await db_get_private_online_users(self.chat_id)
        await self.channel_layer.group_send(
            self.room_name,
            {
                "type": "online_users",
                "users": online_users,
                "count": len(online_users)
            }
        )

        # update seen
        await db_update_chat_seen(self.profile_id, "private", self.chat_id)

    async def disconnect(self, close_code):
        await db_remove_private_online_user(self.chat_id, self.profile_id)
        online_users = await db_get_private_online_users(self.chat_id)
        await self.channel_layer.group_send(
            self.room_name,
            {
                "type": "online_users",
                "users": online_users,
                "count": len(online_users)
            }
        )
        await self.channel_layer.group_discard(self.room_name, self.channel_name)

    async def receive(self, text_data):
        payload = json.loads(text_data)
        message = payload.get("message")
        action = payload.get("action")
        media_data = payload.get("media")  # NEW: Check for media data

        if action == "seen":
            await db_update_chat_seen(self.profile_id, "private", self.chat_id)
            return

        # Handle media messages
        if media_data:
            # Save media file and get serialized message
            serialized_msg = await save_media_file(
                media_data, 
                "private", 
                self.chat_id, 
                self.profile_id, 
                message or media_data.get('name', 'Shared a file')
            )
            message_text = media_data.get('name', 'Shared a file')
        elif message:
            # Regular text message
            serialized_msg = await db_save_private_message_and_serialize(self.chat_id, self.profile_id, message)
            message_text = message
        else:
            return

        # broadcast to room
        await self.channel_layer.group_send(
            self.room_name,
            {
                "type": "chat_message",
                "message": message_text,
                "payload": serialized_msg,
                "author_user_id": self.profile_user_id,
                "author_username": self.profile_username,
                "timestamp": serialized_msg.get("timestamp") if isinstance(serialized_msg, dict) else None,
                "message_id": serialized_msg.get("id") if isinstance(serialized_msg, dict) else None,  
                "media_url": serialized_msg.get("media_url") if isinstance(serialized_msg, dict) else None,
                "media_type": serialized_msg.get("media_type") if isinstance(serialized_msg, dict) else None,  
            }
        )

        # Prepare and send chatlist update to both participants
        last_message_payload = await db_get_last_private_message(self.chat_id)
        chat_item = {
            "chat_type": "private",
            "chat_id": self.chat_id,
            "name": None,
            "updated_at": last_message_payload.get("timestamp") if last_message_payload else None,
            "last_message": last_message_payload
        }

        member_infos = await db_get_private_member_infos(self.chat_id)
        for m in member_infos:
            member_profile_id = m["profile_id"]
            member_user_id = m["user_id"]

            last_seen = await db_get_last_seen(member_profile_id, "private", self.chat_id)
            unread = False if last_seen and (last_message_payload and last_message_payload.get("timestamp") <= last_seen.isoformat()) else True

            await self.channel_layer.group_send(
                f"chatlist_{member_user_id}",
                {
                    "type": "chat_list_update",
                    **chat_item,
                    "unread": unread
                }
            )
    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            "type": "message",
            "message": event["message"],
            "payload": event.get("payload"), 
            "author_user_id": event.get("author_user_id"),
            "author_username": event.get("author_username"),
            "timestamp": event.get("timestamp"),
            "message_id": event.get("message_id"),  
            "media_url": event.get("media_url"),    
            "media_type": event.get("media_type")   
        }))

    async def online_users(self, event):
        await self.send(text_data=json.dumps({
            "type": "online_users",
            "users": event.get("users", []),
            "count": event.get("count", 0)
        }))
