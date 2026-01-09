from rest_framework import serializers
from .models import *
from accounts.serializers import ProfileSerializer
import uuid

class UpdateCommentSerializer(serializers.ModelSerializer):
    author = ProfileSerializer(read_only=True)
    replies = serializers.SerializerMethodField()
    reply_count = serializers.SerializerMethodField()
    
    class Meta:
        model = UpdateComment
        fields = ['id', 'post', 'author', 'text', 'created_at', 'parent', 'replies', 'reply_count']
        read_only_fields = ['id', 'author', 'created_at'] 
    
    def get_replies(self, obj):
        """Get replies for this comment."""
        replies = obj.replies.all().order_by('created_at')[:5]  # Limit to 5 replies
        return UpdateCommentSerializer(replies, many=True, context=self.context).data
    
    def get_reply_count(self, obj):
        """Get total number of replies."""
        return obj.replies.count()
    
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation['created_at_formatted'] = instance.created_at.strftime('%b %d, %Y %I:%M %p')
        representation['created_at_relative'] = self.get_relative_time(instance.created_at)
        
        return representation
    
    def get_relative_time(self, created_at):
        """Return human-readable relative time."""
        from django.utils import timezone
        now = timezone.now()
        diff = now - created_at
        
        if diff.days > 365:
            years = diff.days // 365
            return f'{years} year{"s" if years > 1 else ""} ago'
        elif diff.days > 30:
            months = diff.days // 30
            return f'{months} month{"s" if months > 1 else ""} ago'
        elif diff.days > 0:
            return f'{diff.days} day{"s" if diff.days > 1 else ""} ago'
        elif diff.seconds > 3600:
            hours = diff.seconds // 3600
            return f'{hours} hour{"s" if hours > 1 else ""} ago'
        elif diff.seconds > 60:
            minutes = diff.seconds // 60
            return f'{minutes} minute{"s" if minutes > 1 else ""} ago'
        else:
            return 'just now'
        

class UpdateLikeSerializer(serializers.ModelSerializer):
    user = ProfileSerializer(read_only=True)
    
    class Meta:
        model = UpdateLike
        fields = ['id', 'post', 'user', 'created_at']
        read_only_fields = ['id', 'created_at']


class UpdateViewSerializer(serializers.ModelSerializer):
    viewer = ProfileSerializer(read_only=True)
    
    class Meta:
        model = UpdateView
        fields = ['id', 'post', 'viewer', 'viewed_at']
        read_only_fields = ['id', 'viewed_at']



class UpdatePostSerializer(serializers.ModelSerializer):
    author = ProfileSerializer(read_only=True)
    media_url = serializers.SerializerMethodField()
    media_type_display = serializers.CharField(source='get_media_type_display', read_only=True)
    visibility_display = serializers.CharField(source='get_visibility_display', read_only=True)
    
    # Relationships
    likes = UpdateLikeSerializer(many=True, read_only=True)
    comments = UpdateCommentSerializer(many=True, read_only=True)
    views = UpdateViewSerializer(many=True, read_only=True)
    
    # Stats
    likes_count = serializers.IntegerField(read_only=True)
    comments_count = serializers.IntegerField(read_only=True)
    views_count = serializers.IntegerField(read_only=True)
    shares_count = serializers.IntegerField(read_only=True)
    
    # User-specific fields
    is_liked = serializers.SerializerMethodField()
    is_viewed = serializers.SerializerMethodField()
    can_view = serializers.SerializerMethodField()
    can_comment = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()
    
    # Formatted dates
    created_at_formatted = serializers.SerializerMethodField()
    updated_at_formatted = serializers.SerializerMethodField()
    created_at_relative = serializers.SerializerMethodField()
    
    class Meta:
        model = UpdatePost
        fields = [
            'id', 'author', 'caption', 'media_file', 'media_url', 'media_type',
            'media_type_display', 'visibility', 'visibility_display',
            'created_at', 'updated_at', 'created_at_formatted',
            'updated_at_formatted', 'created_at_relative',
            'likes_count', 'comments_count', 'views_count', 'shares_count',
            'likes', 'comments', 'views',
            'is_liked', 'is_viewed', 'can_view', 'can_comment',
            'can_edit', 'can_delete'
        ]
        read_only_fields = [
            'id', 'author', 'created_at', 'updated_at',
            'likes_count', 'comments_count', 'views_count', 'shares_count'
        ]
    
    def get_media_url(self, obj):
        """Get the full URL for the media file."""
        request = self.context.get('request')
        if obj.media_file and hasattr(obj.media_file, 'url'):
            if request:
                return request.build_absolute_uri(obj.media_file.url)
            return obj.media_file.url
        return None
    
    def get_is_liked(self, obj):
        """Check if the current user has liked this post."""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return UpdateLike.objects.filter(
                post=obj,
                user=request.user.profile
            ).exists()
        return False
    
    def get_is_viewed(self, obj):
        """Check if the current user has viewed this post."""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return UpdateView.objects.filter(
                post=obj,
                viewer=request.user.profile
            ).exists()
        return False
    
    def get_can_view(self, obj):
        """Check if the current user can view this post."""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.can_view(request.user.profile)
        return False
    
    def get_can_comment(self, obj):
        """Check if the current user can comment on this post."""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.can_comment(request.user.profile)
        return False
    
    def get_can_edit(self, obj):
        """Check if the current user can edit this post."""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.author == request.user.profile
        return False
    
    def get_can_delete(self, obj):
        """Check if the current user can delete this post."""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.author == request.user.profile
        return False
    
    def get_created_at_formatted(self, obj):
        """Get formatted creation date."""
        return obj.created_at.strftime('%B %d, %Y at %I:%M %p')
    
    def get_updated_at_formatted(self, obj):
        """Get formatted update date."""
        return obj.updated_at.strftime('%B %d, %Y at %I:%M %p')
    
    def get_created_at_relative(self, obj):
        """Get relative time since creation."""
        from django.utils import timezone
        now = timezone.now()
        diff = now - obj.created_at
        
        if diff.days > 365:
            years = diff.days // 365
            return f'{years} year{"s" if years > 1 else ""} ago'
        elif diff.days > 30:
            months = diff.days // 30
            return f'{months} month{"s" if months > 1 else ""} ago'
        elif diff.days > 0:
            return f'{diff.days} day{"s" if diff.days > 1 else ""} ago'
        elif diff.seconds > 3600:
            hours = diff.seconds // 3600
            return f'{hours} hour{"s" if hours > 1 else ""} ago'
        elif diff.seconds > 60:
            minutes = diff.seconds // 60
            return f'{minutes} minute{"s" if minutes > 1 else ""} ago'
        else:
            return 'just now'
    
    def validate(self, data):
        # Ensure media file is provided for creation
        if self.instance is None and 'media_file' not in data:
            raise serializers.ValidationError({
                'media_file': 'Media file is required for creating an update.'
            })
        
        # Validate media type based on file extension
        if 'media_file' in data:
            media_file = data['media_file']
            media_type = data.get('media_type', 'image')
            
            # Check file extension
            file_name = media_file.name.lower()
            
            if media_type == 'image':
                if not any(file_name.endswith(ext) for ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp']):
                    raise serializers.ValidationError({
                        'media_file': 'Invalid image format. Supported formats: JPG, PNG, GIF, WEBP'
                    })
            elif media_type == 'video':
                if not any(file_name.endswith(ext) for ext in ['.mp4', '.mov', '.avi', '.mkv', '.webm']):
                    raise serializers.ValidationError({
                        'media_file': 'Invalid video format. Supported formats: MP4, MOV, AVI, MKV, WEBM'
                    })
            elif media_type == 'audio':
                if not any(file_name.endswith(ext) for ext in ['.mp3', '.wav', '.ogg', '.m4a']):
                    raise serializers.ValidationError({
                        'media_file': 'Invalid audio format. Supported formats: MP3, WAV, OGG, M4A'
                    })
        
        return data
    
    def create(self, validated_data):
        # Get author
        validated_data['author'] = self.context['request'].user.profile
        
        # Ensure the ID is a UUID
        if 'id' not in validated_data:
            validated_data['id'] = uuid.uuid4()
        
        return super().create(validated_data)
    
    def update(self, instance, validated_data):
        if instance.author != self.context['request'].user.profile:
            raise serializers.ValidationError({'detail': 'You can only edit your own posts.'})
        
        # Don't allow changing media file in update (create a new post instead)
        if 'media_file' in validated_data and instance.media_file:
            raise serializers.ValidationError({'media_file': 'Cannot change media file. Create a new post instead.'})
        
        return super().update(instance, validated_data)


# Lightweight serializer for lists (to reduce payload size)
class UpdatePostListSerializer(serializers.ModelSerializer):
    author = ProfileSerializer(read_only=True)
    media_url = serializers.SerializerMethodField()
    media_type_display = serializers.CharField(source='get_media_type_display', read_only=True)
    likes_count = serializers.IntegerField(read_only=True)
    comments_count = serializers.IntegerField(read_only=True)
    is_liked = serializers.SerializerMethodField()
    created_at_relative = serializers.SerializerMethodField()
    
    class Meta:
        model = UpdatePost
        fields = [
            'id', 'author', 'caption', 'media_url', 'media_type', 'media_type_display', 'visibility', 'created_at',
            'likes_count', 'comments_count', 'is_liked', 'created_at_relative'
        ]
    
    def get_media_url(self, obj):
        request = self.context.get('request')
        if obj.media_file and hasattr(obj.media_file, 'url'):
            if request:
                return request.build_absolute_uri(obj.media_file.url)
            return obj.media_file.url
        return None
    
    def get_is_liked(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return UpdateLike.objects.filter(post=obj, user=request.user.profile).exists()
        return False
    
    def get_created_at_relative(self, obj):
        from django.utils import timezone
        now = timezone.now()
        diff = now - obj.created_at
        
        if diff.days > 0:
            return f'{diff.days}d'
        elif diff.seconds > 3600:
            hours = diff.seconds // 3600
            return f'{hours}h'
        elif diff.seconds > 60:
            minutes = diff.seconds // 60
            return f'{minutes}m'
        else:
            return 'now'


class CreateUpdatePostSerializer(serializers.ModelSerializer):
    status_gradient_start = serializers.CharField(write_only=True, required=False)
    status_gradient_end = serializers.CharField(write_only=True, required=False)
    font_family = serializers.CharField(write_only=True, required=False)

    media_file = serializers.FileField(required=False, allow_null=True)

    class Meta:
        model = UpdatePost
        fields = [
            'caption',
            'media_file',
            'media_type',
            'visibility',
            'is_status',
            'duration_hours',
            'status_gradient_start',
            'status_gradient_end',
            'font_family',
        ]

    def validate(self, data):
        if data.get('is_status'):
            if not data.get('caption'):
                raise serializers.ValidationError({'caption': 'Status must have text'})

            data['media_file'] = None
            data['media_type'] = 'status'

        else:
            if not data.get('media_file'):
                raise serializers.ValidationError({'media_file': 'Media required'})

        return data

    def create(self, validated_data):
        validated_data.pop('status_gradient_start', None)
        validated_data.pop('status_gradient_end', None)
        validated_data.pop('font_family', None)

        return super().create(validated_data)

    def to_representation(self, instance):
        data = super().to_representation(instance)

        request = self.context.get('request')
        if request and request.method == 'POST' and instance.is_status:
            data['status_style'] = {
                'gradient_start': request.data.get('status_gradient_start'),
                'gradient_end': request.data.get('status_gradient_end'),
                'font_family': request.data.get('font_family'),
                'duration_hours': request.data.get('duration_hours'),
            }

        return data




class UpdatePostStatsSerializer(serializers.ModelSerializer):
    likes_count = serializers.IntegerField(read_only=True)
    comments_count = serializers.IntegerField(read_only=True)
    views_count = serializers.IntegerField(read_only=True)
    shares_count = serializers.IntegerField(read_only=True)
    engagement_rate = serializers.SerializerMethodField()
    
    class Meta:
        model = UpdatePost
        fields = ['likes_count', 'comments_count', 'views_count', 'shares_count', 'engagement_rate']
    
    def get_engagement_rate(self, obj):
        total_interactions = obj.likes_count + obj.comments_count + obj.shares_count
        if obj.views_count > 0:
            return round((total_interactions / obj.views_count) * 100, 2)
        return 0