from django.db import models
import shortuuid
import uuid
from accounts.models import Profile
# Create your models here.


def chat_media_upload_path(instance, filename):
    # Generate unique filename
    ext = filename.split('.')[-1]
    filename = f"{uuid.uuid4()}.{ext}"
    
    if isinstance(instance, GroupMessage):
        return f'chat_media/group/{instance.group_chat.group_id}/{filename}'
    else:  
        return f'chat_media/private/{instance.private_chat.chat_id}/{filename}'


class ChatSeen(models.Model):
    user = models.ForeignKey(Profile, on_delete=models.CASCADE)
    chat_type = models.CharField(max_length=10, choices=[("private","Private"),("group","Group")])
    chat_id = models.CharField(max_length=50) 
    last_seen = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("user", "chat_type", "chat_id")


class GroupChat(models.Model):
    group_id = models.CharField(primary_key=True, max_length=22, unique=True, default=shortuuid.uuid)
    group_name = models.CharField(max_length=60)
    online_users = models.ManyToManyField(Profile, related_name="online_now", blank=True)
    members = models.ManyToManyField(Profile, related_name='chat_groups', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    group_image = models.ImageField(upload_to='group_image/', blank=True, null=True, default='default.png')
    

    def __str__(self):  
        return self.group_name 
    

class GroupMessage(models.Model):
    group_chat = models.ForeignKey(GroupChat, related_name='chat_messages', on_delete=models.CASCADE)
    author = models.ForeignKey(Profile, on_delete=models.CASCADE)
    body = models.CharField(max_length=500)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    media_file = models.FileField(upload_to=chat_media_upload_path, null=True, blank=True)
    media_type = models.CharField(max_length=20, null=True, blank=True)  # 'image', 'video', 'document', 'audio'
    
    def save(self, *args, **kwargs):
        # Auto-detect media type if media_file is uploaded
        if self.media_file and not self.media_type:
            file_type = self.media_file.name.split('.')[-1].lower()
            if file_type in ['jpg', 'jpeg', 'png', 'gif', 'webp']:
                self.media_type = 'image'
            elif file_type in ['mp4', 'mov', 'avi', 'mkv']:
                self.media_type = 'video'
            elif file_type in ['mp3', 'wav', 'ogg']:
                self.media_type = 'audio'
            else:
                self.media_type = 'document'
        super().save(*args, **kwargs)



    def __str__(self):
        return f"Message by {self.author.user.username}"
    
    class Meta:
         ordering = ['timestamp']

    
    
class PrivateChat(models.Model):
    chat_id = models.CharField(primary_key=True, max_length=22, unique=True,default=shortuuid.uuid)
    user1 = models.ForeignKey(Profile, related_name="private_chats1", on_delete=models.CASCADE)
    user2 = models.ForeignKey(Profile, related_name="private_chats2", on_delete=models.CASCADE)
    online_users = models.ManyToManyField(Profile, related_name="online", blank=True)
    

    def __str__(self):
        return f'{self.user1} and {self.user2} chat' 
    
    def save(self, *args, **kwargs):
        if self.user1.id > self.user2.id:
            self.user1, self.user2 = self.user2, self.user1
        super().save(*args, **kwargs)

    class Meta:
        unique_together = ('user1', 'user2')


     

class PrivateChatMessage(models.Model):
    private_chat = models.ForeignKey(PrivateChat, on_delete=models.CASCADE, related_name='chat_messages')
    author = models.ForeignKey(Profile, on_delete=models.CASCADE)
    body = models.CharField(max_length=500)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    media_file = models.FileField(upload_to=chat_media_upload_path, null=True, blank=True)
    media_type = models.CharField(max_length=20, null=True, blank=True)
    
    def save(self, *args, **kwargs):
        # Same auto-detect logic as GroupMessage
        if self.media_file and not self.media_type:
            file_type = self.media_file.name.split('.')[-1].lower()
            if file_type in ['jpg', 'jpeg', 'png', 'gif', 'webp']:
                self.media_type = 'image'
            elif file_type in ['mp4', 'mov', 'avi', 'mkv']:
                self.media_type = 'video'
            elif file_type in ['mp3', 'wav', 'ogg']:
                self.media_type = 'audio'
            else:
                self.media_type = 'document'
        super().save(*args, **kwargs)


    def __str__(self):
        return f"Message by {self.author.user.username}"
    
    class Meta:
        ordering = ['timestamp']
    