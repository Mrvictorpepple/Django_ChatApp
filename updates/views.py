from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db.models import Count, Q, F
from django.core.exceptions import PermissionDenied
from django.db import models
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import JSONParser, MultiPartParser, FormParser
from .models import UpdatePost, UpdateLike, UpdateComment, UpdateView
from .serializers import *
from accounts.models import Contact, ContactStatus, Profile
import uuid  




def get_visible_posts(profile):
    accepted_contacts = Contact.objects.filter((Q(sender=profile) | Q(receiver=profile)) & Q(status=ContactStatus.ACCEPTED))
    
    contact_profiles = []
    for contact in accepted_contacts:
        if contact.sender == profile:
            contact_profiles.append(contact.receiver)
        else:
            contact_profiles.append(contact.sender)
    
    # Get profiles the user is following
    followed_profiles = profile.following.all()
    
    # Combine all profiles the user has relationships with (including themselves)
    related_profiles = set(contact_profiles + list(followed_profiles) + [profile])
    
    # Get posts based on visibility rules:
    # 1. User's own posts (all visibility levels)
    own_posts = UpdatePost.objects.filter(author=profile)
    
    # 2. Posts from contacts with 'contacts' or 'public' visibility
    contact_posts = UpdatePost.objects.filter(author__in=contact_profiles, visibility__in=['contacts', 'public'])
    
    # 3. Posts from followed users with 'public' visibility
    followed_public_posts = UpdatePost.objects.filter(author__in=followed_profiles, visibility='public')
    
    # 4. Other public posts (from non-contacts, non-followed users)
    other_public_posts = UpdatePost.objects.filter(visibility='public').exclude(author__in=related_profiles)
    
    all_visible_posts = (own_posts | contact_posts | followed_public_posts | other_public_posts).distinct()
    
    return all_visible_posts.order_by('-created_at')



@login_required
def updates_home(request):
    profile = request.user.profile
    accepted_contacts = Contact.objects.filter(
        (Q(sender=profile) | Q(receiver=profile)) &
        Q(status=ContactStatus.ACCEPTED)
    )
    
    contact_profiles = []
    for contact in accepted_contacts:
        if contact.sender == profile:
            contact_profiles.append(contact.receiver)
        else:
            contact_profiles.append(contact.sender)
     
    contacts_posts = UpdatePost.objects.filter(Q(author__in=contact_profiles) & Q(visibility__in=['contacts', 'public']))
    
    own_posts = UpdatePost.objects.filter(author=profile)
    updates = (contacts_posts | own_posts).distinct()
    
    updates = updates.select_related('author', 'author__user').prefetch_related('likes', 'comments', 'views').order_by('-created_at')
    
    updates = updates.annotate(user_liked=Count('likes', filter=Q(likes__user=profile)))
    
    context = {'updates': updates, 'profile': profile, 'view': 'contacts', 'contacts_count': len(contact_profiles)}
    return render(request, 'updates.html', context)


@login_required
def global_updates(request):
    profile = request.user.profile
    updates = UpdatePost.objects.filter(visibility='public')
    
    updates = updates.select_related('author', 'author__user').prefetch_related('likes', 'comments', 'views').order_by('-created_at')
    
    updates = updates.annotate(user_liked=Count('likes', filter=Q(likes__user=profile)))
    
    context = {'updates': updates,'profile': profile,'view': 'global'}
    return render(request, 'updates.html', context)


class UpdatePostViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    
    def get_serializer_class(self):
        if self.action == 'list':
            return UpdatePostListSerializer
        elif self.action in ['create', 'update', 'partial_update']:
            return CreateUpdatePostSerializer
        return UpdatePostSerializer
    
    def get_queryset(self):
        profile = self.request.user.profile
        view_type = self.request.query_params.get('view', 'contacts')
        
        if view_type == 'global':
            queryset = UpdatePost.objects.filter(visibility='public')
        else:
            accepted_contacts = Contact.objects.filter((Q(sender=profile) | Q(receiver=profile)) & Q(status=ContactStatus.ACCEPTED))
            
            contact_profiles = []
            for contact in accepted_contacts:
                if contact.sender == profile:
                    contact_profiles.append(contact.receiver)
                else:
                    contact_profiles.append(contact.sender)
            
            queryset = UpdatePost.objects.filter(Q(author__in=contact_profiles) & Q(visibility__in=['contacts', 'public'])) | UpdatePost.objects.filter(author=profile)
        
        queryset = queryset.select_related('author', 'author__user').prefetch_related('likes', 'comments', 'views').order_by('-created_at')
        
        return queryset.distinct()
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        context['profile'] = self.request.user.profile
        return context
    
    def perform_create(self, serializer):
        serializer.save(author=self.request.user.profile)
    
    @action(detail=False, methods=['get'])
    def contacts(self, request):
        profile = request.user.profile
        
        accepted_contacts = Contact.objects.filter((Q(sender=profile) | Q(receiver=profile)) & Q(status=ContactStatus.ACCEPTED))
        
        contact_profiles = []
        for contact in accepted_contacts:
            if contact.sender == profile:
                contact_profiles.append(contact.receiver)
            else:
                contact_profiles.append(contact.sender)
        
        queryset = self.get_queryset().filter(Q(author__in=contact_profiles) | Q(author=profile))
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def global_posts(self, request):
        queryset = self.get_queryset().filter(visibility='public')
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def like(self, request, pk=None):
        post = self.get_object()
        profile = request.user.profile
        
        if not post.can_view(profile):
            return Response({'error': 'Cannot access this post'}, status=status.HTTP_403_FORBIDDEN)
        
        like, created = UpdateLike.objects.get_or_create(post=post, user=profile)
        
        if created:
            post.likes_count += 1
            post.save()
            return Response({'liked': True, 'count': post.likes_count})
        else:
            like.delete()
            post.likes_count -= 1
            post.save()
            return Response({'liked': False, 'count': post.likes_count})
    
    @action(detail=True, methods=['post'])
    def view(self, request, pk=None):
        post = self.get_object()
        profile = request.user.profile
        
        if not post.can_view(profile):
            return Response({'error': 'Cannot access this post'}, status=status.HTTP_403_FORBIDDEN)
        
        view, created = UpdateView.objects.get_or_create(post=post, viewer=profile)
        
        if created:
            post.views_count += 1
            post.save()
        
        return Response({'viewed': True, 'count': post.views_count})



@login_required
def like_update(request, post_id):
    if request.method == 'POST':
        post = get_object_or_404(UpdatePost, id=post_id)
        profile = request.user.profile
        
        # Check if user can view this post
        if not post.can_view(profile):
            return JsonResponse({'error': 'Cannot access this post'}, status=403)
        
        # Check if already liked
        like, created = UpdateLike.objects.get_or_create(post=post, user=profile)
        
        if created:
            post.likes_count += 1
            post.save()
            return JsonResponse({'liked': True, 'count': post.likes_count})
        else:
            like.delete()
            post.likes_count -= 1
            post.save()
            return JsonResponse({'liked': False, 'count': post.likes_count})
    
    return JsonResponse({'error': 'Invalid request'}, status=400)


class CommentViewSet(viewsets.ModelViewSet):
    serializer_class = UpdateCommentSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        post_id = self.kwargs.get('post_id')
        post = get_object_or_404(UpdatePost, id=post_id)
        profile = self.request.user.profile
        
        if not post.can_view(profile):
            raise PermissionDenied("You cannot view comments for this post")
        
        return UpdateComment.objects.filter(post=post, parent=None)
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        post_id = self.kwargs.get('post_id')
        context['post'] = get_object_or_404(UpdatePost, id=post_id)
        context['request'] = self.request
        context['profile'] = self.request.user.profile
        return context
    
    def perform_create(self, serializer):
        post = serializer.context['post']
        profile = self.request.user.profile
        
        # Check if user can comment on this post
        if not post.can_comment(profile):
            raise PermissionDenied("You cannot comment on this post")
        
        comment = serializer.save(
            post=post,
            author=profile
        )
        
        # Update comment count
        UpdatePost.objects.filter(id=post.id).update(
            comments_count=models.F('comments_count') + 1
        )
    
    def destroy(self, request, *args, **kwargs):
        comment = self.get_object()
        
        if comment.author != request.user.profile:
            return Response(
                {'error': 'You can only delete your own comments'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        post = comment.post
        response = super().destroy(request, *args, **kwargs)
        
        # Update comment count
        UpdatePost.objects.filter(id=post.id).update(comments_count=models.F('comments_count') - 1)
        
        return response
    
    @action(detail=True, methods=['post'])
    def reply(self, request, pk=None, post_id=None):
        parent_comment = self.get_object()
        post = get_object_or_404(UpdatePost, id=post_id)
        profile = request.user.profile
        
        # Check if user can comment on this post
        if not post.can_comment(profile):
            return Response({'error': 'You cannot reply to comments on this post'}, status=status.HTTP_403_FORBIDDEN)
        
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        reply = serializer.save(post=post, author=profile, parent=parent_comment)
        
        UpdatePost.objects.filter(id=post.id).update(comments_count=models.F('comments_count') + 1)
        
        return Response(serializer.data, status=status.HTTP_201_CREATED)


@login_required
def comments(request, post_id):
    if request.method == 'POST':
        from rest_framework.request import Request
        
        # Create a DRF request object
        drf_request = Request(request, parsers=[JSONParser(), MultiPartParser(), FormParser()])
        
        # Create viewset instance
        viewset = CommentViewSet()
        viewset.request = drf_request
        viewset.kwargs = {'post_id': post_id}
        viewset.format_kwarg = None
        
        # Call create method
        return viewset.create(drf_request)
    
    return JsonResponse({'error': 'Invalid request'}, status=400)

