from django.shortcuts import render, redirect
from django.views.decorators.csrf import csrf_protect
from django.contrib import messages
from django.core.cache import cache
from django.contrib.auth import authenticate,login,logout, get_user_model
from django.contrib.auth.decorators import login_required
from .forms import *
from accounts.tasks import send_otp_email_task
import random
from django.http import JsonResponse
from rest_framework import viewsets, permissions, status, generics, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.db.models import Q
from .models import *
from .serializers import *


def generate_otp():
    return random.randint(100000, 999999)

@csrf_protect
def signup_view(request):
    if request.method == 'POST':
        form = SignupForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data

            otp = generate_otp()

            # Cache OTP + user data for 5 minutes
            cache.set(f'otp_{data["email"]}', otp, timeout=300)
            cache.set(f'data_{data["email"]}', data, timeout=300)

            send_otp_email_task.delay(data["email"], otp)

            return redirect(f'/accounts/signup_otp/?email={data["email"]}')
    else:
        form = SignupForm()

    return render(request, 'accounts/signup.html', {'form': form})

@csrf_protect
def signup_otp_view(request):
    email = request.GET.get('email')
    user_data = cache.get(f'data_{email}')

    if not user_data:
        messages.error(request, "Signup session expired. Please try again.")
        return redirect('accounts:signup')

    if request.method == 'POST':
        form = SignupOTPForm(request.POST)
        if form.is_valid():
            otp_input = form.cleaned_data['otp']
            otp_real = cache.get(f'otp_{email}')

            if otp_real and str(otp_real) == str(otp_input):
                user = get_user_model().objects.create_user(
                    username=user_data['username'],
                    email=email,
                    password=user_data['password'],
                    first_name=user_data['first_name'],
                    last_name=user_data['last_name'],
                    phone_number=user_data.get('phone_number', '')
                )

                login(request, user)
                return redirect('chats')
            else:
                messages.error(request, "Invalid OTP")
    else:
        form = SignupOTPForm()

    return render(request, 'accounts/signup_otp.html', {'form': form, 'email': email})


@csrf_protect
def resend_otp_view(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        user_data = cache.get(f'data_{email}')

        if not user_data:
            return JsonResponse({'status': 'error', 'message': 'User data not found.'}, status=400)

        # Check cooldown
        cooldown_key = f'otp_cooldown_{email}'
        if cache.get(cooldown_key):
            return JsonResponse({
                'status': 'error',
                'message': 'Please wait 60 seconds before requesting another OTP.'
            }, status=429)

        new_otp = str(random.randint(100000, 999999))

        cache.set(f'otp_{email}', new_otp, 300) 
        cache.set(cooldown_key, True, 60) 

        send_otp_email_task.delay(email, new_otp)

        return JsonResponse({'status': 'success', 'message': 'OTP resent successfully.'})

    return JsonResponse({'status': 'error', 'message': 'Invalid request.'}, status=400)


@csrf_protect
def login_view(request):
    if request.user.is_authenticated:
        return redirect(request.GET.get('next', 'chats'))

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email'].lower()
            password = form.cleaned_data['password']
            user = authenticate(email=email, password=password)
            if user:
                login(request, user)
                return redirect(request.GET.get('next', 'chats'))
            else:
                messages.error(request, 'Invalid Email or Password')
                return redirect('accounts:login')
    else:
        form = LoginForm()

    return render(request, 'accounts/login.html', {'form': form})


@login_required(login_url="accounts:login")
def logout_view(request):
    logout(request)
    messages.success(request, 'You have successfully logged out!')
    return redirect('home')


@csrf_protect
def password_reset_request_view(request):
    if request.method == 'POST':
        form = PasswordResetRequestForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email'].lower()
            if not get_user_model().objects.filter(email=email).exists():
                messages.error(request, "Email not registered")
                return redirect('accounts:password_reset_request')

            otp = generate_otp()
            cache.set(f'password_reset_otp_{email}', otp, 300)
            send_otp_email_task.delay(email, otp)

            return redirect(f'/accounts/password_reset_verify/?email={email}')
    else:
        form = PasswordResetRequestForm()

    return render(request, 'accounts/password_reset_request.html', {'form': form})


@csrf_protect
def password_reset_verify_view(request):
    email = request.GET.get('email')
    if not email:
        return redirect('accounts:password_reset_request')

    if request.method == 'POST':
        form = PasswordResetForm(request.POST)
        if form.is_valid():
            otp_input = form.cleaned_data['otp']
            otp_real = cache.get(f'password_reset_otp_{email}')

            if otp_real and str(otp_real) == str(otp_input):
                user = get_user_model().objects.get(email=email)
                user.set_password(form.cleaned_data['new_password'])
                user.save()
                messages.success(request, 'Password reset successful. You can now login.')
                return redirect('accounts:login')
            else:
                messages.error(request, 'Invalid OTP')
    else:
        form = PasswordResetForm()

    return render(request, 'accounts/password_reset_verify.html', {'form': form, 'email': email})




User = get_user_model()

class UserSearchView(generics.ListAPIView):
    serializer_class = UserSearchSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [filters.SearchFilter]
    search_fields = ['email', 'username', 'first_name', 'last_name']
    
    def get_queryset(self):
        return User.objects.exclude(id=self.request.user.id).select_related('profile')

class ContactViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    
    def get_serializer_class(self):
        if self.action == 'create':
            return CreateContactSerializer
        return ContactSerializer
    
    def get_queryset(self):
        profile = self.request.user.profile
        status_filter = self.request.query_params.get('status', None)
        
        queryset = Contact.objects.filter(Q(sender=profile) | Q(receiver=profile)).select_related('sender__user', 'receiver__user')
        
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        return queryset
    
    @action(detail=False, methods=['get'])
    def pending(self, request):
        profile = request.user.profile
        pending_requests = Contact.get_pending_requests(profile)
        serializer = self.get_serializer(pending_requests, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def accepted(self, request):
        profile = request.user.profile
        accepted_contacts = Contact.get_contacts(profile)
        serializer = self.get_serializer(accepted_contacts, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def accept(self, request, pk=None):
        contact = self.get_object()
        
        # Check if user is the receiver
        if contact.receiver != request.user.profile:
            return Response({'error': 'You can only accept requests sent to you.'},status=status.HTTP_403_FORBIDDEN)
        
        contact.accept()
        return Response({'status': 'Contact request accepted.'})
    
    @action(detail=True, methods=['post'])
    def decline(self, request, pk=None):
        contact = self.get_object()
        
        # Check if user is the receiver
        if contact.receiver != request.user.profile:
            return Response({'error': 'You can only decline requests sent to you.'},status=status.HTTP_403_FORBIDDEN)
        
        contact.decline()
        return Response({'status': 'Contact request declined.'})
    
    @action(detail=True, methods=['post'])
    def block(self, request, pk=None):
        contact = self.get_object()
        
        # Check if user is involved in the contact
        if contact.sender != request.user.profile and contact.receiver != request.user.profile:
            return Response({'error': 'You can only block your contacts.'},status=status.HTTP_403_FORBIDDEN)
        
        contact.block()
        return Response({'status': 'Contact blocked.'})
    
    def destroy(self, request, *args, **kwargs):
        contact = self.get_object()
        
        # Check if user is involved in the contact
        if contact.sender != request.user.profile and contact.receiver != request.user.profile:
            return Response({'error': 'You can only remove your contacts.'},status=status.HTTP_403_FORBIDDEN)
        
        self.perform_destroy(contact)
        return Response(status=status.HTTP_204_NO_CONTENT)

class FollowViewSet(viewsets.ModelViewSet):
    serializer_class = FollowSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        profile = self.request.user.profile
        return Follow.objects.filter(follower=profile).select_related('following__user', 'follower__user')
    
    def create(self, request, *args, **kwargs):
        following_id = request.data.get('following_id')
        
        if not following_id:
            return Response(
                {'error': 'following_id is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get the profile to follow
        following_profile = get_object_or_404(Profile, id=following_id)
        
        # Check if trying to follow self
        if following_profile == request.user.profile:
            return Response({'error': 'You cannot follow yourself.'}, status=status.HTTP_400_BAD_REQUEST)
        
        # Check if already following
        if Follow.objects.filter(follower=request.user.profile, following=following_profile).exists():
            return Response({'error': 'Already following this user.'}, status=status.HTTP_400_BAD_REQUEST)
        
        # Create follow relationship
        follow = Follow.objects.create(follower=request.user.profile,following=following_profile)
        
        serializer = self.get_serializer(follow)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    @action(detail=False, methods=['get'])
    def followers(self, request):
        profile = request.user.profile
        followers = Follow.objects.filter(following=profile).select_related('follower__user')
        serializer = self.get_serializer(followers, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def following(self, request):
        return self.list(request)