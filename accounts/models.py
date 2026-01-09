from django.db import models
from django.db.models import Q
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager,PermissionsMixin
from django.utils import timezone
from django.urls import reverse
from django.conf import settings
import uuid
# Create your models here.
 
class UserManager(BaseUserManager):
    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set")

        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self._create_user(email, password, **extra_fields)

class User(AbstractBaseUser, PermissionsMixin):
    username = models.CharField(max_length=50, blank=True)
    email = models.EmailField(max_length=255, unique=True)
    first_name = models.CharField(max_length=250, blank=True)
    last_name = models.CharField(max_length=250, blank=True)
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    date_joined = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []  

    objects = UserManager()

    class Meta:
        ordering = ["-date_joined"]

    def __str__(self):
        return self.email

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self):
        return self.first_name or self.email.split("@")[0]

    def get_absolute_url(self):
        return reverse('users:detail', args=[self.pk])
    
class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, unique=True)
    bio = models.TextField(blank=True)
    profile_pic = models.ImageField(upload_to='profile_pics/', blank=True, null=True, default='default.png')

    def __str__(self):
        return self.user.email
    
    @property
    def full_name(self):
        return (self.user.get_full_name() or self.user.email).strip()
    
    @property
    def contacts_count(self):
        """Get number of accepted contacts."""
        return Contact.get_contacts(self).count()
    
    @property
    def pending_requests_count(self):
        """Get number of pending contact requests."""
        return Contact.get_pending_requests(self).count()
    
    @property
    def followers_count(self):
        """Get number of followers."""
        return self.followers.count()
    
    @property
    def following_count(self):
        """Get number of profiles being followed."""
        return self.following.count()
    
    def is_contact(self, other_profile):
        """Check if this profile is in contact with another profile."""
        return Contact.objects.filter((Q(sender=self, receiver=other_profile) | Q(sender=other_profile, receiver=self)) & Q(status=ContactStatus.ACCEPTED)).exists()
    
    def is_following(self, other_profile):
        """Check if this profile is following another profile."""
        return Follow.objects.filter(follower=self, following=other_profile).exists()
    
    def can_message(self, other_profile):
        """ Check if this profile can message another profile.Only contacts can message each other directly."""
        return self.is_contact(other_profile)


class ContactStatus(models.TextChoices): 
    PENDING = 'pending', 'Pending'
    ACCEPTED = 'accepted', 'Accepted'
    DECLINED = 'declined', 'Declined'
    BLOCKED = 'blocked', 'Blocked'

class Contact(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender = models.ForeignKey(Profile, on_delete=models.CASCADE,related_name='sent_contacts')
    receiver = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='received_contacts')
    status = models.CharField(max_length=20, choices=ContactStatus.choices, default=ContactStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['sender', 'receiver']
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.sender.user.email} -> {self.receiver.user.email} ({self.status})"
    
    def accept(self):
        self.status = ContactStatus.ACCEPTED
        self.save()
    
    def decline(self):
        self.status = ContactStatus.DECLINED
        self.save()
    
    def block(self):
        self.status = ContactStatus.BLOCKED
        self.save()
    
    @classmethod
    def get_contacts(cls, profile):
        return cls.objects.filter((Q(sender=profile) | Q(receiver=profile)) & Q(status=ContactStatus.ACCEPTED))
    
    @classmethod
    def get_pending_requests(cls, profile):
        return cls.objects.filter(receiver=profile, status=ContactStatus.PENDING)

class Follow(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    follower = models.ForeignKey(Profile, on_delete=models.CASCADE,related_name='following')
    following = models.ForeignKey(Profile, on_delete=models.CASCADE,related_name='followers')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['follower', 'following']
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.follower.user.email} follows {self.following.user.email}"