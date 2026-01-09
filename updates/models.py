from django.db import models
from django.conf import settings
from accounts.models import Profile
import uuid

class UpdatePost(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    author = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='update_posts')
    caption = models.TextField(blank=True, null=True)
    media_file = models.FileField(upload_to='updates/media/')
    media_type = models.CharField(max_length=20, choices=[
        ('image', 'Image'),
        ('video', 'Video'),
        ('audio', 'Audio'),
        ('status', 'Status') 
    ])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
     
    visibility = models.CharField(max_length=20, choices=[
        ('public', 'Public'),
        ('contacts', 'Contacts Only'),
        ('private', 'Private')
    ], default='public')
    is_status = models.BooleanField(default=False) 
    duration_hours = models.IntegerField(default=24)
    
    
    likes_count = models.IntegerField(default=0)
    comments_count = models.IntegerField(default=0)
    shares_count = models.IntegerField(default=0)

    def can_view(self, profile):
        """Check if a profile can view this post."""
        if self.visibility == 'public':
            return True
        elif self.visibility == 'contacts':
            return self.author.is_contact(profile)
        elif self.visibility == 'private':
            return self.author == profile
        return False
    
    def can_comment(self, profile):
        """Check if a profile can comment on this post."""
        if self.visibility == 'public':
            return True
        elif self.visibility == 'contacts':
            return self.author.is_contact(profile)
        elif self.visibility == 'private':
            return self.author == profile
        return False
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Update by {self.author.user.username} at {self.created_at}"

class UpdateLike(models.Model):
    post = models.ForeignKey(UpdatePost, on_delete=models.CASCADE, related_name='likes')
    user = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='update_likes')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta: 
        unique_together = ['post', 'user']
 
class UpdateComment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    post = models.ForeignKey(UpdatePost, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='update_comments')
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='replies')
    
    class Meta:
        ordering = ['created_at']

class UpdateView(models.Model):
    post = models.ForeignKey(UpdatePost, on_delete=models.CASCADE, related_name='views')
    viewer = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='update_views')
    viewed_at = models.DateTimeField(auto_now_add=True)
    
    class Meta: 
        unique_together = ['post', 'viewer']