from django.contrib import admin
from django.utils.html import format_html
from django.db.models import Count, Q
from .models import UpdatePost, UpdateView, UpdateLike, UpdateComment


# Inline Admin Classes
class UpdateCommentInline(admin.TabularInline):
    model = UpdateComment
    extra = 0
    readonly_fields = ['author', 'text', 'created_at', 'parent']
    fields = ['author', 'text', 'parent', 'created_at']
    ordering = ('-created_at',)
    classes = ['collapse']
    
    def has_add_permission(self, request, obj=None):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


class UpdateLikeInline(admin.TabularInline):
    model = UpdateLike
    extra = 0
    readonly_fields = ['user', 'created_at']
    fields = ['user', 'created_at']
    ordering = ('-created_at',)
    classes = ['collapse']
    
    def has_add_permission(self, request, obj=None):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


class UpdateViewInline(admin.TabularInline):
    model = UpdateView
    extra = 0
    readonly_fields = ['viewer', 'viewed_at']
    fields = ['viewer', 'viewed_at']
    ordering = ('-viewed_at',)
    classes = ['collapse']
    
    def has_add_permission(self, request, obj=None):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


# Custom Filters
class MediaTypeFilter(admin.SimpleListFilter):
    title = 'Media Type'
    parameter_name = 'media_type'
    
    def lookups(self, request, model_admin):
        return [
            ('image', 'Images'),
            ('video', 'Videos'),
            ('audio', 'Audio'),
        ]
    
    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(media_type=self.value())


class VisibilityFilter(admin.SimpleListFilter):
    title = 'Visibility'
    parameter_name = 'visibility'
    
    def lookups(self, request, model_admin):
        return [
            ('public', 'Public'),
            ('contacts', 'Contacts Only'),
            ('private', 'Private'),
        ]
    
    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(visibility=self.value())


class EngagementFilter(admin.SimpleListFilter):
    title = 'Engagement Level'
    parameter_name = 'engagement'
    
    def lookups(self, request, model_admin):
        return [
            ('high', 'High Engagement'),
            ('medium', 'Medium Engagement'),
            ('low', 'Low Engagement'),
        ]
    
    def queryset(self, request, queryset):
        if self.value() == 'high':
            return queryset.filter(
                Q(likes_count__gte=50) | Q(comments_count__gte=20)
            )
        elif self.value() == 'medium':
            return queryset.filter(
                likes_count__gte=10, likes_count__lt=50,
                comments_count__gte=5, comments_count__lt=20
            )
        elif self.value() == 'low':
            return queryset.filter(
                likes_count__lt=10, comments_count__lt=5
            )
        return queryset


# Custom Actions
@admin.action(description='Mark selected posts as public')
def make_public(modeladmin, request, queryset):
    queryset.update(visibility='public')
    modeladmin.message_user(request, f"{queryset.count()} posts marked as public.")

@admin.action(description='Mark selected posts as private')
def make_private(modeladmin, request, queryset):
    queryset.update(visibility='private')
    modeladmin.message_user(request, f"{queryset.count()} posts marked as private.")

@admin.action(description='Delete engagement data')
def clear_engagement_data(modeladmin, request, queryset):
    for post in queryset:
        post.likes_count = 0
        post.comments_count = 0
        post.shares_count = 0
        post.save()
    UpdateLike.objects.filter(post__in=queryset).delete()
    UpdateComment.objects.filter(post__in=queryset).delete()
    modeladmin.message_user(
        request, 
        f"Engagement data cleared for {queryset.count()} posts."
    )


# Main Admin Classes
@admin.register(UpdatePost)
class UpdatePostAdmin(admin.ModelAdmin):
    list_display = [
        'id_short', 
        'author_link', 
        'media_preview',
        'caption_short', 
        'media_type_badge',
        'visibility_badge',
        'engagement_stats',
        'created_at_relative',
    ]
    list_display_links = ['id_short', 'author_link']
    list_filter = [
        MediaTypeFilter,
        VisibilityFilter,
        EngagementFilter,
        'created_at',
        'author',
    ]
    search_fields = [
        'caption',
        'author__user__username',
        'author__user__email',
    ]
    readonly_fields = [
        'id',
        'media_preview_large',
        'engagement_stats_detailed',
        'likes_count',
        'comments_count',
        'shares_count',
        'created_at',
        'updated_at',
    ]
    fieldsets = (
        ('Post Information', {
            'fields': ('id', 'author', 'caption', 'visibility'),
            'classes': ('wide',),
        }),
        ('Media', {
            'fields': ('media_type', 'media_file', 'media_preview_large'),
            'classes': ('wide', 'collapse'),
        }),
        ('Engagement Statistics', {
            'fields': (
                'engagement_stats_detailed',
                'likes_count',
                'comments_count',
                'shares_count',
            ),
            'classes': ('wide',),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('wide', 'collapse'),
        }),
    )
    inlines = [UpdateCommentInline, UpdateLikeInline, UpdateViewInline]
    actions = [make_public, make_private, clear_engagement_data]
    date_hierarchy = 'created_at'
    ordering = ('-created_at',)
    list_per_page = 25
    
    # Custom list display methods
    def id_short(self, obj):
        return str(obj.id)[:8]
    id_short.short_description = 'ID'
    id_short.admin_order_field = 'id'
    
    def author_link(self, obj):
        url = f"/admin/accounts/profile/{obj.author.id}/change/"
        return format_html(
            '<a href="{}">{}</a>',
            url,
            obj.author.user.username
        )
    author_link.short_description = 'Author'
    author_link.admin_order_field = 'author__user__username'
    
    def media_preview(self, obj):
        if obj.media_file:
            if obj.media_type == 'image':
                return format_html(
                    '<img src="{}" style="width: 50px; height: 50px; object-fit: cover; border-radius: 5px;" />',
                    obj.media_file.url
                )
            elif obj.media_type == 'video':
                return format_html(
                    '<div style="width: 50px; height: 50px; background: #f0f0f0; border-radius: 5px; display: flex; align-items: center; justify-content: center;">'
                    '<span style="font-size: 12px;">🎥</span>'
                    '</div>'
                )
        return 'No media'
    media_preview.short_description = 'Media'
    
    def caption_short(self, obj):
        if obj.caption:
            return obj.caption[:50] + ('...' if len(obj.caption) > 50 else '')
        return 'No caption'
    caption_short.short_description = 'Caption'
    
    def media_type_badge(self, obj):
        color_map = {
            'image': 'green',
            'video': 'blue',
            'audio': 'orange',
        }
        color = color_map.get(obj.media_type, 'gray')
        return format_html(
            '<span style="background: {}; color: white; padding: 2px 8px; border-radius: 10px; font-size: 12px;">{}</span>',
            color,
            obj.media_type.upper()
        )
    media_type_badge.short_description = 'Type'
    media_type_badge.admin_order_field = 'media_type'
    
    def visibility_badge(self, obj):
        color_map = {
            'public': 'green',
            'contacts': 'orange',
            'private': 'red',
        }
        color = color_map.get(obj.visibility, 'gray')
        return format_html(
            '<span style="background: {}; color: white; padding: 2px 8px; border-radius: 10px; font-size: 12px;">{}</span>',
            color,
            obj.visibility.upper()
        )
    visibility_badge.short_description = 'Visibility'
    visibility_badge.admin_order_field = 'visibility'
    
    def engagement_stats(self, obj):
        return format_html(
            '<div style="font-size: 12px;">'
            '❤️ {} &nbsp; 💬 {} &nbsp; 🔗 {}'
            '</div>',
            obj.likes_count,
            obj.comments_count,
            obj.shares_count
        )
    engagement_stats.short_description = 'Engagement'
    
    def created_at_relative(self, obj):
        from django.utils import timezone
        now = timezone.now()
        diff = now - obj.created_at
        
        if diff.days > 365:
            years = diff.days // 365
            return f'{years}y ago'
        elif diff.days > 30:
            months = diff.days // 30
            return f'{months}m ago'
        elif diff.days > 0:
            return f'{diff.days}d ago'
        elif diff.seconds > 3600:
            hours = diff.seconds // 3600
            return f'{hours}h ago'
        elif diff.seconds > 60:
            minutes = diff.seconds // 60
            return f'{minutes}m ago'
        else:
            return 'Just now'
    created_at_relative.short_description = 'Posted'
    created_at_relative.admin_order_field = 'created_at'
    
    # Detailed view methods
    def media_preview_large(self, obj):
        if obj.media_file:
            if obj.media_type == 'image':
                return format_html(
                    '<img src="{}" style="max-width: 300px; max-height: 300px; object-fit: contain;" />',
                    obj.media_file.url
                )
            elif obj.media_type == 'video':
                return format_html(
                    '<video controls style="max-width: 300px; max-height: 300px;">'
                    '<source src="{}" type="video/mp4">'
                    'Your browser does not support the video tag.'
                    '</video>',
                    obj.media_file.url
                )
        return 'No media available'
    media_preview_large.short_description = 'Media Preview'
    
    def engagement_stats_detailed(self, obj):
        # Get actual counts from related objects
        actual_likes = UpdateLike.objects.filter(post=obj).count()
        actual_comments = UpdateComment.objects.filter(post=obj).count()
        actual_views = UpdateView.objects.filter(post=obj).count()
        
        return format_html(
            '<div style="margin: 10px 0;">'
            '<div style="display: flex; gap: 20px; margin-bottom: 10px;">'
            '<div><strong>Likes:</strong> {} (stored: {})</div>'
            '<div><strong>Comments:</strong> {} (stored: {})</div>'
            '<div><strong>Views:</strong> {}</div>'
            '</div>'
            '<div style="font-size: 12px; color: #666;">'
            'Note: Stored counts might differ from actual counts if caching is enabled.'
            '</div>'
            '</div>',
            actual_likes, obj.likes_count,
            actual_comments, obj.comments_count,
            actual_views
        )
    engagement_stats_detailed.short_description = 'Engagement Statistics'
    
    # Override save method to update counts
    def save_model(self, request, obj, form, change):
        if not change:  # New object
            obj.likes_count = 0
            obj.comments_count = 0
            obj.shares_count = 0
        super().save_model(request, obj, form, change)
    
    # Custom queryset for better performance
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        queryset = queryset.select_related('author', 'author__user')
        return queryset


@admin.register(UpdateComment)
class UpdateCommentAdmin(admin.ModelAdmin):
    list_display = [
        'id_short',
        'post_link',
        'author_link',
        'text_short',
        'has_parent',
        'created_at_relative',
    ]
    list_display_links = ['id_short', 'post_link']
    list_filter = [
        'created_at',
        'post',
        'author',
        'parent',
    ]
    search_fields = [
        'text',
        'post__caption',
        'author__user__username',
        'post__author__user__username',
    ]
    readonly_fields = [
        'id',
        'created_at',
        'replies_count',
    ]
    fieldsets = (
        ('Comment Information', {
            'fields': ('id', 'post', 'author', 'text', 'parent'),
        }),
        ('Statistics', {
            'fields': ('replies_count',),
            'classes': ('wide',),
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('wide', 'collapse'),
        }),
    )
    ordering = ('-created_at',)
    list_per_page = 25
    
    # Custom methods
    def id_short(self, obj):
        return str(obj.id)[:8]
    id_short.short_description = 'ID'
    
    def post_link(self, obj):
        url = f"/admin/updates/updatepost/{obj.post.id}/change/"
        return format_html(
            '<a href="{}">{}</a>',
            url,
            f"Post: {str(obj.post.id)[:8]}..."
        )
    post_link.short_description = 'Post'
    
    def author_link(self, obj):
        url = f"/admin/accounts/profile/{obj.author.id}/change/"
        return format_html(
            '<a href="{}">{}</a>',
            url,
            obj.author.user.username
        )
    author_link.short_description = 'Author'
    
    def text_short(self, obj):
        return obj.text[:50] + ('...' if len(obj.text) > 50 else '')
    text_short.short_description = 'Comment'
    
    def has_parent(self, obj):
        if obj.parent:
            return format_html(
                '<span style="color: green;">✓</span>'
            )
        return format_html(
            '<span style="color: gray;">✗</span>'
        )
    has_parent.short_description = 'Reply'
    has_parent.boolean = True
    
    def created_at_relative(self, obj):
        from django.utils import timezone
        now = timezone.now()
        diff = now - obj.created_at
        
        if diff.days > 0:
            return f'{diff.days}d ago'
        elif diff.seconds > 3600:
            hours = diff.seconds // 3600
            return f'{hours}h ago'
        elif diff.seconds > 60:
            minutes = diff.seconds // 60
            return f'{minutes}m ago'
        else:
            return 'Just now'
    created_at_relative.short_description = 'Commented'
    
    def replies_count(self, obj):
        count = UpdateComment.objects.filter(parent=obj).count()
        return count
    replies_count.short_description = 'Replies'
    
    # Custom queryset
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        queryset = queryset.select_related('post', 'author', 'author__user', 'parent')
        return queryset


@admin.register(UpdateLike)
class UpdateLikeAdmin(admin.ModelAdmin):
    list_display = [
        'post_link',
        'user_link',
        'created_at_relative',
    ]
    list_filter = [
        'created_at',
        'post',
        'user',
    ]
    search_fields = [
        'post__caption',
        'user__user__username',
    ]
    readonly_fields = ['created_at']
    ordering = ('-created_at',)
    list_per_page = 25
    
    def post_link(self, obj):
        url = f"/admin/updates/updatepost/{obj.post.id}/change/"
        return format_html(
            '<a href="{}">{}</a>',
            url,
            f"Post: {str(obj.post.id)[:8]}..."
        )
    post_link.short_description = 'Post'
    
    def user_link(self, obj):
        url = f"/admin/accounts/profile/{obj.user.id}/change/"
        return format_html(
            '<a href="{}">{}</a>',
            url,
            obj.user.user.username
        )
    user_link.short_description = 'User'
    
    def created_at_relative(self, obj):
        from django.utils import timezone
        now = timezone.now()
        diff = now - obj.created_at
        
        if diff.days > 0:
            return f'{diff.days}d ago'
        elif diff.seconds > 3600:
            hours = diff.seconds // 3600
            return f'{hours}h ago'
        elif diff.seconds > 60:
            minutes = diff.seconds // 60
            return f'{minutes}m ago'
        else:
            return 'Just now'
    created_at_relative.short_description = 'Liked'
    
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        queryset = queryset.select_related('post', 'user', 'user__user')
        return queryset


@admin.register(UpdateView)
class UpdateViewAdmin(admin.ModelAdmin):
    list_display = [
        'post_link',
        'viewer_link',
        'viewed_at_relative',
    ]
    list_filter = [
        'viewed_at',
        'post',
        'viewer',
    ]
    search_fields = [
        'post__caption',
        'viewer__user__username',
    ]
    readonly_fields = ['viewed_at']
    ordering = ('-viewed_at',)
    list_per_page = 25
    
    def post_link(self, obj):
        url = f"/admin/updates/updatepost/{obj.post.id}/change/"
        return format_html(
            '<a href="{}">{}</a>',
            url,
            f"Post: {str(obj.post.id)[:8]}..."
        )
    post_link.short_description = 'Post'
    
    def viewer_link(self, obj):
        url = f"/admin/accounts/profile/{obj.viewer.id}/change/"
        return format_html(
            '<a href="{}">{}</a>',
            url,
            obj.viewer.user.username
        )
    viewer_link.short_description = 'Viewer'
    
    def viewed_at_relative(self, obj):
        from django.utils import timezone
        now = timezone.now()
        diff = now - obj.viewed_at
        
        if diff.days > 0:
            return f'{diff.days}d ago'
        elif diff.seconds > 3600:
            hours = diff.seconds // 3600
            return f'{hours}h ago'
        elif diff.seconds > 60:
            minutes = diff.seconds // 60
            return f'{minutes}m ago'
        else:
            return 'Just now'
    viewed_at_relative.short_description = 'Viewed'
    
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        queryset = queryset.select_related('post', 'viewer', 'viewer__user')
        return queryset


# Optional: Custom admin site configuration
class UpdatesAdminSite(admin.AdminSite):
    site_header = "Updates Administration"
    site_title = "Updates Admin"
    index_title = "Welcome to Updates Administration"

