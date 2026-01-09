from rest_framework import serializers
from .models import *
from django.contrib.auth import get_user_model

User = get_user_model()

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "username", "first_name", "last_name"]


class LightUserSerializer(serializers.ModelSerializer):
    profile_pic = serializers.SerializerMethodField()
    class Meta:
        model = User
        fields = ['id', 'username', 'profile_pic']

    def get_profile_pic(self, obj):
        if hasattr(obj, 'profile_pic') and obj.profile_pic:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.profile_pic.url)
            return obj.profile_pic.url
        return None


class ProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = Profile
        fields = ["id","user","bio","profile_pic","full_name",]



class UserSearchSerializer(serializers.ModelSerializer):
    profile_pic = serializers.ImageField(source='profile.profile_pic', read_only=True)
    is_contact = serializers.SerializerMethodField()
    is_following = serializers.SerializerMethodField()
    contact_status = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = ['id', 'email', 'username', 'first_name', 'last_name', 
                 'profile_pic', 'is_contact', 'is_following', 'contact_status']
    
    def get_is_contact(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.profile.is_contact(request.user.profile)
        return False
    
    def get_is_following(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return request.user.profile.is_following(obj.profile)
        return False
    
    def get_contact_status(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            contact = Contact.objects.filter(
                (Q(sender=request.user.profile, receiver=obj.profile) |
                 Q(sender=obj.profile, receiver=request.user.profile))
            ).first()
            return contact.status if contact else None
        return None

class ContactSerializer(serializers.ModelSerializer):
    sender_email = serializers.EmailField(source='sender.user.email', read_only=True)
    sender_name = serializers.CharField(source='sender.user.get_full_name', read_only=True)
    sender_avatar = serializers.ImageField(source='sender.profile_pic', read_only=True)
    receiver_email = serializers.EmailField(source='receiver.user.email', read_only=True)
    receiver_name = serializers.CharField(source='receiver.user.get_full_name', read_only=True)
    receiver_avatar = serializers.ImageField(source='receiver.profile_pic', read_only=True)
    
    class Meta:
        model = Contact
        fields = ['id', 'sender', 'sender_email', 'sender_name', 'sender_avatar',
                 'receiver', 'receiver_email', 'receiver_name', 'receiver_avatar',
                 'status', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

class CreateContactSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    message = serializers.CharField(max_length=500, required=False, allow_blank=True)
    
    def validate_email(self, value):
        # Check if user exists
        try:
            user = User.objects.get(email=value)
        except User.DoesNotExist:
            raise serializers.ValidationError("User with this email does not exist.")
        
        # Check if trying to add self
        if self.context['request'].user == user:
            raise serializers.ValidationError("You cannot add yourself as a contact.")
        
        return value
    
    def create(self, validated_data):
        sender = self.context['request'].user.profile
        receiver_email = validated_data['email']
        receiver = User.objects.get(email=receiver_email).profile
        
        # Check if contact already exists
        existing_contact = Contact.objects.filter(
            (Q(sender=sender, receiver=receiver) |
             Q(sender=receiver, receiver=sender))
        ).first()
        
        if existing_contact:
            if existing_contact.status == ContactStatus.BLOCKED:
                raise serializers.ValidationError("This contact is blocked.")
            elif existing_contact.status == ContactStatus.PENDING:
                raise serializers.ValidationError("Contact request already pending.")
            elif existing_contact.status == ContactStatus.ACCEPTED:
                raise serializers.ValidationError("Already contacts.")
            else:
                # If declined, update to pending
                existing_contact.status = ContactStatus.PENDING
                existing_contact.save()
                return existing_contact
        
        # Create new contact request
        contact = Contact.objects.create(
            sender=sender,
            receiver=receiver,
            status=ContactStatus.PENDING
        )
        return contact

class FollowSerializer(serializers.ModelSerializer):
    follower_email = serializers.EmailField(source='follower.user.email', read_only=True)
    follower_name = serializers.CharField(source='follower.user.get_full_name', read_only=True)
    following_email = serializers.EmailField(source='following.user.email', read_only=True)
    following_name = serializers.CharField(source='following.user.get_full_name', read_only=True)
    
    class Meta:
        model = Follow
        fields = ['id', 'follower', 'follower_email', 'follower_name', 'following', 'following_email', 'following_name', 'created_at']
        read_only_fields = ['id', 'created_at']