from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _
from .models import *
from django.contrib.auth.models import User
from django.utils.html import format_html

User = get_user_model()


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('email', 'username', 'first_name', 'last_name', 'is_active', 'is_staff', 'is_superuser')
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'groups')

    search_fields = ('email', 'username', 'first_name', 'last_name')
    ordering = ('email',)

    fieldsets = (
        (None, {'fields': ('email', 'username', 'password')}),
        (_('Personal info'), {'fields': ('first_name', 'last_name')}),
        (_('Permissions'), {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        (_('Important dates'), {'fields': ('last_login', 'date_joined')}),
    )

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'username', 'password1', 'password2', 'is_active', 'is_staff', 'is_superuser')}
         ),
    )

    readonly_fields = ('last_login', 'date_joined')



class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    verbose_name_plural = 'Profile'
    fk_name = 'user'
    readonly_fields = ('contacts_count_display', 'followers_count_display', 
                      'following_count_display', 'pending_requests_count_display')
    
    def contacts_count_display(self, instance):
        return instance.contacts_count
    contacts_count_display.short_description = 'Total Contacts'
    
    def followers_count_display(self, instance):
        return instance.followers_count
    followers_count_display.short_description = 'Followers'
    
    def following_count_display(self, instance):
        return instance.following_count
    following_count_display.short_description = 'Following'
    
    def pending_requests_count_display(self, instance):
        return instance.pending_requests_count
    pending_requests_count_display.short_description = 'Pending Requests'



@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ('id', 'sender_display', 'receiver_display', 'status', 
                   'created_at', 'updated_at')
    list_filter = ('status', 'created_at', 'updated_at')
    search_fields = ('sender__user__email', 'sender__user__username',
                    'receiver__user__email', 'receiver__user__username')
    readonly_fields = ('id', 'created_at', 'updated_at')
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Contact Information', {
            'fields': ('id', 'sender', 'receiver', 'status')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at')
        }),
    )
    
    def sender_display(self, obj):
        return f"{obj.sender.user.email} ({obj.sender.user.username})"
    sender_display.short_description = 'Sender'
    sender_display.admin_order_field = 'sender__user__email'
    
    def receiver_display(self, obj):
        return f"{obj.receiver.user.email} ({obj.receiver.user.username})"
    receiver_display.short_description = 'Receiver'
    receiver_display.admin_order_field = 'receiver__user__email'
    
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        queryset = queryset.select_related(
            'sender__user', 
            'receiver__user'
        )
        return queryset
    
    
    actions = ['mark_as_accepted', 'mark_as_declined', 'mark_as_blocked']
    
    def mark_as_accepted(self, request, queryset):
        updated = queryset.update(status=ContactStatus.ACCEPTED)
        self.message_user(request, f"{updated} contact(s) marked as accepted.")
    mark_as_accepted.short_description = "Mark selected contacts as accepted"
    
    def mark_as_declined(self, request, queryset):
        updated = queryset.update(status=ContactStatus.DECLINED)
        self.message_user(request, f"{updated} contact(s) marked as declined.")
    mark_as_declined.short_description = "Mark selected contacts as declined"
    
    def mark_as_blocked(self, request, queryset):
        updated = queryset.update(status=ContactStatus.BLOCKED)
        self.message_user(request, f"{updated} contact(s) marked as blocked.")
    mark_as_blocked.short_description = "Mark selected contacts as blocked"
    
    
    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        
        if hasattr(response, 'context_data'):
            counts = {
                'total': Contact.objects.count(),
                'pending': Contact.objects.filter(status=ContactStatus.PENDING).count(),
                'accepted': Contact.objects.filter(status=ContactStatus.ACCEPTED).count(),
                'declined': Contact.objects.filter(status=ContactStatus.DECLINED).count(),
                'blocked': Contact.objects.filter(status=ContactStatus.BLOCKED).count(),
            }
            response.context_data['status_counts'] = counts
        
        return response



@admin.register(Follow)
class FollowAdmin(admin.ModelAdmin):
    list_display = ('id', 'follower_display', 'following_display', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('follower__user__email', 'follower__user__username',
                    'following__user__email', 'following__user__username')
    readonly_fields = ('id', 'created_at')
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Follow Information', {
            'fields': ('id', 'follower', 'following')
        }),
        ('Timestamp', {
            'fields': ('created_at',)
        }),
    )
    
    def follower_display(self, obj):
        return f"{obj.follower.user.email} ({obj.follower.user.username})"
    follower_display.short_description = 'Follower'
    follower_display.admin_order_field = 'follower__user__email'
    
    def following_display(self, obj):
        return f"{obj.following.user.email} ({obj.following.user.username})"
    following_display.short_description = 'Following'
    following_display.admin_order_field = 'following__user__email'
    
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        queryset = queryset.select_related(
            'follower__user', 
            'following__user'
        )
        return queryset
    
    # Action to remove duplicate follows
    actions = ['remove_duplicates']
    
    def remove_duplicates(self, request, queryset):
        from django.db.models import Count
        duplicates = (
            Follow.objects
            .values('follower', 'following')
            .annotate(count=Count('id'))
            .filter(count__gt=1)
        )
        
        for dup in duplicates:
            # Keep the first, delete the rest
            Follow.objects.filter(
                follower=dup['follower'],
                following=dup['following']
            ).order_by('created_at')[1:].delete()
        
        self.message_user(request, f"Removed duplicate follow relationships.")
    remove_duplicates.short_description = "Remove duplicate follow relationships"



@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user_display', 'profile_pic_display', 'contacts_count_display',
                   'followers_count_display', 'following_count_display')
    search_fields = ('user__email', 'user__username', 'user__first_name', 
                    'user__last_name')
    readonly_fields = ('id', 'user', 'contacts_count_display', 
                      'followers_count_display', 'following_count_display',
                      'pending_requests_count_display') 
    list_per_page = 25
    
    fieldsets = (
        ('Profile Information', {
            'fields': ('id', 'user', 'profile_pic', 'bio', 'location')
        }),
        ('Social Stats', {
            'fields': ('contacts_count_display', 'followers_count_display',
                      'following_count_display', 'pending_requests_count_display')
        }),
    )
    
    def user_display(self, obj):
        return f"{obj.user.email} ({obj.user.username})"
    user_display.short_description = 'User'
    user_display.admin_order_field = 'user__email'
    
    def profile_pic_display(self, obj):
        if obj.profile_pic:
            return format_html(
                '<img src="{}" style="width: 50px; height: 50px; border-radius: 50%;" />',
                obj.profile_pic.url
            )
        return "No Image"
    profile_pic_display.short_description = 'Profile Picture'
    
    def contacts_count_display(self, obj):
        return obj.contacts_count
    contacts_count_display.short_description = 'Contacts'
    contacts_count_display.admin_order_field = 'user__sent_contacts'
    
    def followers_count_display(self, obj):
        return obj.followers_count
    followers_count_display.short_description = 'Followers'
    
    def following_count_display(self, obj):
        return obj.following_count
    following_count_display.short_description = 'Following'
    
    def pending_requests_count_display(self, obj):
        return obj.pending_requests_count
    pending_requests_count_display.short_description = 'Pending Requests'
    
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        queryset = queryset.select_related('user')
        return queryset
    
    # Inlines for related objects
    class ContactInline(admin.TabularInline):
        model = Contact
        fk_name = 'sender'
        extra = 0
        readonly_fields = ('receiver_display', 'status', 'created_at')
        
        def receiver_display(self, obj):
            return f"{obj.receiver.user.email}"
        receiver_display.short_description = 'Receiver'
        
        def has_add_permission(self, request, obj):
            return False
        
        def has_change_permission(self, request, obj=None):
            return False
    
    class ReceivedContactInline(admin.TabularInline):
        model = Contact
        fk_name = 'receiver'
        extra = 0
        readonly_fields = ('sender_display', 'status', 'created_at')
        
        def sender_display(self, obj):
            return f"{obj.sender.user.email}"
        sender_display.short_description = 'Sender'
        
        def has_add_permission(self, request, obj):
            return False
        
        def has_change_permission(self, request, obj=None):
            return False
    
    class FollowingInline(admin.TabularInline):
        model = Follow
        fk_name = 'follower'
        extra = 0
        readonly_fields = ('following_display', 'created_at')
        
        def following_display(self, obj):
            return f"{obj.following.user.email}"
        following_display.short_description = 'Following'
        
        def has_add_permission(self, request, obj):
            return False
    
    class FollowersInline(admin.TabularInline):
        model = Follow
        fk_name = 'following'
        extra = 0
        readonly_fields = ('follower_display', 'created_at')
        
        def follower_display(self, obj):
            return f"{obj.follower.user.email}"
        follower_display.short_description = 'Follower'
        
        def has_add_permission(self, request, obj):
            return False
    
    def get_inlines(self, request, obj=None):
        if obj:
            return [
                self.ContactInline,
                self.ReceivedContactInline,
                self.FollowingInline,
                self.FollowersInline,
            ]
        return []



