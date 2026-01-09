from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import *
from rest_framework import generics, viewsets, permissions
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from .serializers import *
from django.core.exceptions import PermissionDenied
from django.db.models import Q, Max
from rest_framework.response import Response
from datetime import datetime
from django.http import JsonResponse





def home_view(request):
    return render(request, 'home.html')


@login_required
def chat_list_view(request):
    user_profile = request.user.profile

    # PRIVATE CHATS
    private_chats = (
        PrivateChat.objects
        .filter(Q(user1=user_profile) | Q(user2=user_profile))
        .select_related("user1__user", "user2__user")
        .prefetch_related("online_users", "chat_messages")
    )
    
    # GROUP CHATS
    group_chats = (
        GroupChat.objects
        .filter(members=user_profile)
        .prefetch_related("members__user", "online_users", "chat_messages")
    )

    all_chats = []
    group_chats_only = []

    # PRIVATE CHATS → goes to all_chats ONLY
    for chat in private_chats:
        last_msg = chat.chat_messages.last()
        other_user = chat.user2 if user_profile == chat.user1 else chat.user1

        seen = ChatSeen.objects.filter(
            user=user_profile,
            chat_type="private",
            chat_id=chat.chat_id
        ).first()

        if seen:
            unread_count = chat.chat_messages.filter(
                timestamp__gt=seen.last_seen
            ).exclude(author=user_profile).count()
        else:
            unread_count = chat.chat_messages.exclude(author=user_profile).count()

        
        avatar_url = None
        if hasattr(other_user, 'profile_pic') and other_user.profile_pic:
            avatar_url = request.build_absolute_uri(other_user.profile_pic.url)

        all_chats.append({
            "chat_type": "private",
            "chat_id": chat.chat_id,
            "name": other_user.user.username,
            "last_message": last_msg,
            "avatar_url": avatar_url, 
            "updated_at": last_msg.timestamp if last_msg else chat.user1.user.date_joined,
            "unread_count": unread_count,
        })

    # GROUP CHATS → goes to BOTH all_chats AND group_chats_only
    for group in group_chats:
        last_msg = group.chat_messages.last()

        seen = ChatSeen.objects.filter(
            user=user_profile,
            chat_type="group",
            chat_id=group.group_id
        ).first()

        if seen:
            unread_count = group.chat_messages.filter(
                timestamp__gt=seen.last_seen
            ).exclude(author=user_profile).count()
        else:
            unread_count = group.chat_messages.exclude(author=user_profile).count()

        # FIX: Get absolute URL for group image
        avatar_url = None
        if hasattr(group, 'group_image') and group.group_image:
            avatar_url = request.build_absolute_uri(group.group_image.url)

        item = {
            "chat_type": "group",
            "chat_id": group.group_id,
            "name": group.group_name,
            "last_message": last_msg,
            "avatar_url": avatar_url, 
            "updated_at": last_msg.timestamp if last_msg else group.created_at,
            "unread_count": unread_count,
        }

        all_chats.append(item)
        group_chats_only.append(item)

    # Sort newest first
    all_chats.sort(key=lambda x: x["updated_at"], reverse=True)
    group_chats_only.sort(key=lambda x: x["updated_at"], reverse=True)

    return render(request, 'chat-list.html', {
        "all_chats": all_chats,
        "group_chats": group_chats_only
    })




class ChatListView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ChatListItemSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def get_queryset(self):
        user_profile = self.request.user.profile

        private_chats = (
            PrivateChat.objects
            .filter(models.Q(user1=user_profile) | models.Q(user2=user_profile))
            .select_related("user1__user", "user2__user", "user1__profile_pic", "user2__profile_pic")
            .prefetch_related("online_users", "chat_messages")
        )
        
        group_chats = (
            GroupChat.objects
            .filter(members=user_profile)
            .select_related("group_image")
            .prefetch_related("members__user", "online_users", "chat_messages")
        )

        chat_items = []

        def get_preview(self, text):
            words = text.split()
            return " ".join(words[:4]) + ("..." if len(words) > 4 else "")

        # PRIVATE CHATS
        for chat in private_chats:
            last_msg = chat.chat_messages.last()
            preview = self.get_preview(last_msg.body) if last_msg else ""

            # Get avatar URL for private chat
            other_user = chat.user2 if user_profile == chat.user1 else chat.user1
            avatar_url = None
            if hasattr(other_user, 'profile_pic') and other_user.profile_pic:
                avatar_url = self.request.build_absolute_uri(other_user.profile_pic.url)

            chat_items.append({
                "chat_type": "private",
                "chat_id": chat.chat_id,
                "name": other_user.user.username,  # Changed from full_name to username
                "last_message": preview,
                "instance": chat,
                "updated_at": last_msg.timestamp if last_msg else chat.user1.user.date_joined,
                "avatar_url": avatar_url,  # ADD THIS
            })

        # GROUP CHATS
        for group in group_chats:
            last_msg = group.chat_messages.last()
            preview = self.get_preview(last_msg.body) if last_msg else ""

            # Get avatar URL for group chat
            avatar_url = None
            if hasattr(group, 'group_image') and group.group_image:
                avatar_url = self.request.build_absolute_uri(group.group_image.url)

            chat_items.append({
                "chat_type": "group",
                "chat_id": group.group_id,
                "name": group.group_name,
                "last_message": preview,
                "instance": group,
                "updated_at": last_msg.timestamp if last_msg else group.created_at,
                "avatar_url": avatar_url,  
            })

        # Sort by most recent activity
        chat_items.sort(key=lambda x: x["updated_at"], reverse=True)

        return chat_items



@login_required
def private_chat_view(request, chat_id):
    chat = get_object_or_404(PrivateChat, chat_id=chat_id)

    def can_initiate_chat(request, receiver_id):
        receiver_profile = get_object_or_404(Profile, id=receiver_id)
        
        # Check if they are contacts
        is_contact = Contact.objects.filter(
            (Q(sender=request.user.profile, receiver=receiver_profile) |
            Q(sender=receiver_profile, receiver=request.user.profile)) &
            Q(status=ContactStatus.ACCEPTED)
        ).exists()
        
        return is_contact

    
    def start_chat(request, receiver_id):
        if not can_initiate_chat(request, receiver_id):
            return JsonResponse({
                'error': 'You must be contacts to message this user.'
            }, status=403)


    if request.user.profile not in [chat.user1, chat.user2]:
        raise PermissionDenied("You are not allowed in this chat.")

    messages = chat.chat_messages.select_related('author', 'author__user').order_by('timestamp')
    
    message_serializer = PrivateMessageSerializer(messages, many=True, context={'request': request})
    
    if request.user.profile == chat.user1:
        other_user = chat.user2
    else:
        other_user = chat.user1

    ChatSeen.objects.update_or_create(
        user=request.user.profile,
        chat_type="private",
        chat_id=chat.chat_id,
        defaults={"last_seen": timezone.now()}
    )

    search_term = request.GET.get('search', '')
    message_id = request.GET.get('message_id', '')

    context = {
        'chat_type': 'private',
        'chat_name': other_user.user.username,
        'chat_id': chat.chat_id,
        "avatar_url": other_user.profile_pic.url if hasattr(other_user, 'profile_pic') and other_user.profile_pic else None,
        'messages': messages,
        'serialized_messages': message_serializer.data,
        'search_term': search_term,
        'highlight_message_id': message_id
    }
    return render(request, 'chat.html', context)

    
class PrivateMessageViewSet(viewsets.ModelViewSet):
    serializer_class = PrivateMessageSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'chat_id'

    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def get_queryset(self):
        chat_id = self.kwargs['chat_id']
        return (PrivateChatMessage.objects.filter(private_chat__chat_id=chat_id).select_related("author", "author__user", "private_chat").order_by('-timestamp'))

    def perform_create(self, serializer):
        chat = get_object_or_404(PrivateChat, chat_id=self.kwargs['chat_id'])

        if self.request.user.profile not in [chat.user1, chat.user2]:
            raise PermissionDenied("Not allowed")

        serializer.save(author=self.request.user.profile, private_chat=chat)



@login_required
def group_chat_view(request, group_id):
    group = get_object_or_404(GroupChat, group_id=group_id)

    if request.user.profile not in group.members.all():
        raise PermissionDenied("You are not a member of this group.")

    messages = group.chat_messages.select_related('author', 'author__user').order_by('timestamp')
    

    message_serializer = GroupMessageSerializer(messages, many=True, context={'request': request})
    
    avatar_url = None
    if messages.exists():
        first_msg = messages.first()
        if hasattr(first_msg.author, 'profile_pic') and first_msg.author.profile_pic:
            avatar_url = first_msg.author.profile_pic.url

    ChatSeen.objects.update_or_create(
        user=request.user.profile,
        chat_type="group",
        chat_id=group.group_id,
        defaults={"last_seen": timezone.now()}
    )
    
    search_term = request.GET.get('search', '')
    message_id = request.GET.get('message_id', '')

    context = {
        'chat_type': 'group',
        'chat_name': group.group_name,
        'chat_id': group.group_id,
        "avatar_url": avatar_url,
        'messages': messages,
        'serialized_messages': message_serializer.data,
        'search_term': search_term,
        'highlight_message_id': message_id,
    }
    return render(request, 'chat.html', context)



class GroupMessageViewSet(viewsets.ModelViewSet):
    serializer_class = GroupMessageSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'group_id'

    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def get_queryset(self):
        group_id = self.kwargs['group_id']
        return (
            GroupMessage.objects
            .filter(group_chat__group_id=group_id)
            .select_related("author", "author__user", "group_chat")
            .order_by('-timestamp')
        )

    def perform_create(self, serializer):
        group = get_object_or_404(GroupChat, group_id=self.kwargs['group_id'])

        if self.request.user.profile not in group.members.all():
            raise PermissionDenied("Not allowed")

        serializer.save(author=self.request.user.profile, group_chat=group)


def chat_profile(request, chat_id):
    chat = get_object_or_404(PrivateChat, chat_id=chat_id)

    if request.user.profile not in [chat.user1, chat.user2]:
        raise PermissionDenied()

    if request.user.profile == chat.user1:
        other_user = chat.user2
    else:
        other_user = chat.user1

    context = {
        "chat_type": "private",
        "chat": chat,
        "other": other_user,
        "avatar_url": other_user.profile_pic.url
    }
    return render(request, "chat-profile.html", context)

def group_chat_profile(request, group_id):
    group = get_object_or_404(GroupChat, group_id=group_id)

    if request.user.profile not in group.members.all():
        raise PermissionDenied()

    context = {
        "chat_type": "group",
        "group": group,
        "members": group.members.all(),
    }
    return render(request, "chat-profile.html", context)



class ChatSearchAPIView(ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ChatListItemSerializer

    def get_queryset(self):
        return PrivateChat.objects.none()
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def list(self, request, *args, **kwargs):
        user = request.user.profile
        q = request.query_params.get("q", "").strip().lower()
        search_type = request.query_params.get("type", "all")

        if not q:
            return Response([], status=200)

        # Helper function to get avatar URL
        def get_avatar_url(item, current_user):
            if item["chat_type"] == "private":
                chat = item["instance"]
                other_user = chat.user2 if current_user == chat.user1 else chat.user1
                
                # Check for avatar at different possible locations
                if hasattr(other_user, 'profile_pic') and other_user.profile_pic:
                    return other_user.profile_pic.url
                elif hasattr(other_user.user, 'avatar') and other_user.user.profile_pic:
                    return other_user.user.profile_pic.url
                elif hasattr(other_user.user, 'profile') and hasattr(other_user.user.profile, 'profile_pic') and other_user.user.profile.profile_pic:
                    return other_user.user.profile.profile_pic.url
                else:
                    return None
            else:
                # Group chat
                group = item["instance"]
                if hasattr(group, 'group_image') and group.group_image:
                    return group.group_image.url
                else:
                    return None
        
        # Helper function to get unread count using ChatSeen model
        def get_unread_count(item, current_user):
            if item["chat_type"] == "private":
                chat = item["instance"]
                # Get last seen time for this user in this chat
                try:
                    chat_seen = ChatSeen.objects.get(
                        user=current_user,
                        chat_type="private",
                        chat_id=chat.chat_id
                    )
                    last_seen = chat_seen.last_seen
                except ChatSeen.DoesNotExist:
                    last_seen = None
                
                # Count messages after last_seen where author is not current user
                if last_seen:
                    return chat.chat_messages.filter(
                        author=chat.user2 if current_user == chat.user1 else chat.user1,
                        timestamp__gt=last_seen
                    ).count()
                else:
                    # If never seen, count all messages from other user
                    return chat.chat_messages.filter(
                        author=chat.user2 if current_user == chat.user1 else chat.user1
                    ).count()
            else:
                # Group chat unread count
                group = item["instance"]
                try:
                    chat_seen = ChatSeen.objects.get(
                        user=current_user,
                        chat_type="group",
                        chat_id=group.group_id
                    )
                    last_seen = chat_seen.last_seen
                except ChatSeen.DoesNotExist:
                    last_seen = None
                
                # Count messages after last_seen
                if last_seen:
                    return group.chat_messages.filter(
                        timestamp__gt=last_seen
                    ).count()
                else:
                    # If never seen, count all messages
                    return group.chat_messages.count()

        # Combine results into lists with keyword match timestamps
        private_set = {}
        group_set = {}


        if search_type == 'all':
            # 1) Private chats matching usernames
            private_name_qs = PrivateChat.objects.filter(
                (Q(user1=user) | Q(user2=user)) & 
                (Q(user1__user__username__icontains=q) | Q(user2__user__username__icontains=q))
            )
            
            for chat in private_name_qs:
                if chat.chat_id not in private_set:
                    # Find most recent message containing keyword
                    keyword_msg = chat.chat_messages.filter(
                        body__icontains=q
                    ).order_by('-timestamp').first()

                    keyword_msg_id = keyword_msg.id if keyword_msg else None
                    
                    last_msg = chat.chat_messages.order_by('-timestamp').first()
                    
                    # Priority: keyword in username match gets current time as timestamp
                    if keyword_msg:
                        keyword_timestamp = keyword_msg.timestamp
                    else:
                        # For username matches without keyword in messages, use current time
                        keyword_timestamp = timezone.now()
                    
                    # Store the matching message OR the last message if no match found
                    display_message = keyword_msg if keyword_msg else last_msg
                    
                    private_set[chat.chat_id] = {
                        "chat_type": "private",
                        "chat_id": chat.chat_id,
                        "name": (chat.user2.user.username if user == chat.user1 else chat.user1.user.username),
                        "instance": chat,
                        "updated_at": last_msg.timestamp if last_msg else getattr(chat.user1.user, "date_joined", None),
                        "display_message": display_message,
                        "keyword_match_timestamp": keyword_timestamp,
                        "keyword_message_id": keyword_msg_id,
                        "has_keyword_in_message": bool(keyword_msg),
                        "avatar_url": get_avatar_url({
                            "chat_type": "private",
                            "instance": chat
                        }, user),
                        "unread_count": get_unread_count({
                            "chat_type": "private",
                            "instance": chat
                        }, user)
                    }

            # 2) Private chats with messages matching keyword
            private_from_msgs_qs = PrivateChat.objects.filter(
                (Q(user1=user) | Q(user2=user)) & 
                Q(chat_messages__body__icontains=q)
            ).distinct()
            
            for chat in private_from_msgs_qs:
                # Find most recent message containing keyword
                keyword_msg = chat.chat_messages.filter(
                    body__icontains=q
                ).order_by('-timestamp').first()

                keyword_msg_id = keyword_msg.id if keyword_msg else None
                
                last_msg = chat.chat_messages.order_by('-timestamp').first()
                
                private_set[chat.chat_id] = {
                    "chat_type": "private",
                    "chat_id": chat.chat_id,
                    "name": (chat.user2.user.username if user == chat.user1 else chat.user1.user.username),
                    "instance": chat,
                    "updated_at": last_msg.timestamp if last_msg else getattr(chat.user1.user, "date_joined", None),
                    "display_message": keyword_msg if keyword_msg else last_msg,
                    "keyword_match_timestamp": keyword_msg.timestamp if keyword_msg else None,
                    "keyword_message_id": keyword_msg_id,
                    "has_keyword_in_message": bool(keyword_msg),
                    "avatar_url": get_avatar_url({
                        "chat_type": "private",
                        "instance": chat
                    }, user),
                    "unread_count": get_unread_count({
                        "chat_type": "private",
                        "instance": chat
                    }, user)
                }

        if search_type in ['all', 'groups']:
            # 3) Group chats matching group_name
            group_set = {}
            group_name_qs = GroupChat.objects.filter(
                members=user,
                group_name__icontains=q
            )
        
            for group in group_name_qs:
                if group.group_id not in group_set:
                    # Find most recent message containing keyword
                    keyword_msg = group.chat_messages.filter(
                        body__icontains=q
                    ).order_by('-timestamp').first()

                    
                    last_msg = group.chat_messages.order_by('-timestamp').first()
                    
                    if keyword_msg:
                        keyword_timestamp = keyword_msg.timestamp
                    else:
                        # For group name matches without keyword in messages
                        keyword_timestamp = timezone.now()
                    
                    display_message = keyword_msg if keyword_msg else last_msg
                    
                    group_set[group.group_id] = {
                        "chat_type": "group",
                        "chat_id": group.group_id,
                        "name": group.group_name,
                        "instance": group,
                        "updated_at": last_msg.timestamp if last_msg else group.created_at,
                        "display_message": display_message,
                        "keyword_match_timestamp": keyword_timestamp,
                        "keyword_message_id": keyword_msg.id if keyword_msg else None,
                        "has_keyword_in_message": bool(keyword_msg),
                        "avatar_url": get_avatar_url({
                            "chat_type": "group",
                            "instance": group
                        }, user),
                        "unread_count": get_unread_count({
                            "chat_type": "group",
                            "instance": group
                        }, user)
                    }

            # 4) Group chats with messages matching keyword
            group_from_msgs_qs = GroupChat.objects.filter(
                Q(chat_messages__body__icontains=q), 
                members=user
            ).distinct()
            
            for group in group_from_msgs_qs:
                # Find most recent message containing keyword
                keyword_msg = group.chat_messages.filter(
                    body__icontains=q
                ).order_by('-timestamp').first()

                keyword_msg_id = keyword_msg.id if keyword_msg else None
                
                last_msg = group.chat_messages.order_by('-timestamp').first()
                
                group_set[group.group_id] = {
                    "chat_type": "group",
                    "chat_id": group.group_id,
                    "name": group.group_name,
                    "instance": group,
                    "updated_at": last_msg.timestamp if last_msg else group.created_at,
                    "display_message": keyword_msg if keyword_msg else last_msg,
                    "keyword_match_timestamp": keyword_msg.timestamp if keyword_msg else None,
                    "keyword_message_id": keyword_msg.id if keyword_msg else None,
                    "has_keyword_in_message": bool(keyword_msg),
                    "avatar_url": get_avatar_url({
                        "chat_type": "group",
                        "instance": group
                    }, user),
                    "unread_count": get_unread_count({
                        "chat_type": "group",
                        "instance": group
                    }, user)
                }

        # Final combined list
        if search_type == 'all':
            chat_items = list(private_set.values()) + list(group_set.values())
        else: 
            chat_items = list(group_set.values())

        # Sort by keyword_match_timestamp descending
        def _keyword_ts_key(item):
            t = item.get("keyword_match_timestamp")
            return t if t is not None else datetime.min.replace(tzinfo=timezone.get_current_timezone())

        chat_items.sort(key=_keyword_ts_key, reverse=True)

        # Prepare serializable data
        serializable_items = []
        for item in chat_items:
            # Create a dictionary that matches what the serializer expects
            serializable_item = {
                "chat_type": item["chat_type"],
                "chat_id": item["chat_id"],
                "name": item["name"],
                "updated_at": item["updated_at"],
                "instance": item["instance"],
                # Add custom fields that will be used in serializer
                "_display_message": item.get("display_message"),
                "_avatar_url": item.get("avatar_url"),
                "_unread_count": item.get("unread_count", 0),
                "_keyword_message_id": item.get("keyword_message_id")
            }
            serializable_items.append(serializable_item)

        # Create context for serializer
        context = self.get_serializer_context()
        context['display_messages'] = {item['chat_id']: item.get('_display_message') for item in serializable_items}
        context['avatar_urls'] = {item['chat_id']: item.get('_avatar_url') for item in serializable_items}
        context['unread_counts'] = {item['chat_id']: item.get('_unread_count', 0) for item in serializable_items}
        context['keyword_message_ids'] = {item['chat_id']: item.get('_keyword_message_id') for item in serializable_items}

        
        serializer = self.get_serializer(serializable_items, many=True, context=context)
        
        # Manually add avatar_url and unread_count to the serialized data
        data = serializer.data
        for i, item in enumerate(data):
            chat_id = serializable_items[i]['chat_id']
            item['avatar_url'] = context['avatar_urls'].get(chat_id)
            item['unread_count'] = context['unread_counts'].get(chat_id, 0)
            item['keyword_message_id'] = context['keyword_message_ids'].get(chat_id)
        
        return Response(data, status=200)