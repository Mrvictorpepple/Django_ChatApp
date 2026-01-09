from django.contrib import admin
from .models import GroupChat, GroupMessage, PrivateChat, PrivateChatMessage


class GroupMessageInline(admin.TabularInline):
    model = GroupMessage
    extra = 0
    readonly_fields = ('author', 'timestamp', 'media_type')
    ordering = ('-timestamp',)

@admin.register(GroupChat) 
class GroupChatAdmin(admin.ModelAdmin):
    list_display = ('group_name', 'created_at', 'online_count', 'member_count')
    search_fields = ('group_name',)
    inlines = [GroupMessageInline]
    filter_horizontal = ('members', 'online_users',)

    def online_count(self, obj):
        return obj.online_users.count()
    online_count.short_description = 'Online Users'

    def member_count(self, obj):
        return obj.members.count()
    member_count.short_description = 'Total Members'

class PrivateChatMessageInline(admin.TabularInline):
    model = PrivateChatMessage
    extra = 0
    readonly_fields = ('author', 'timestamp', 'media_type')
    ordering = ('-timestamp',)

@admin.register(PrivateChat)
class PrivateChatAdmin(admin.ModelAdmin):
    list_display = ('chat_id', 'user1', 'user2')
    search_fields = ('user1__user__username', 'user2__user__username')
    inlines = [PrivateChatMessageInline]
    filter_horizontal = ('online_users',)


@admin.register(GroupMessage)
class GroupMessageAdmin(admin.ModelAdmin):
    list_display = ('author', 'group_chat', 'timestamp', 'media_type')
    search_fields = ('author__user__username', 'body')
    list_filter = ('group_chat',)
    ordering = ('-timestamp',)

@admin.register(PrivateChatMessage)
class PrivateChatMessageAdmin(admin.ModelAdmin):
    list_display = ('author', 'private_chat', 'timestamp', 'media_type')
    search_fields = ('author__user__username', 'body')
    list_filter = ('private_chat',)
    ordering = ('-timestamp',)
