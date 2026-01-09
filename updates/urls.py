from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

app_name = 'updates'

router = DefaultRouter()
router.register(r'posts', views.UpdatePostViewSet, basename='post')
router.register(r'comments/(?P<post_id>[^/.]+)', views.CommentViewSet, basename='comment')


urlpatterns = [
    path('', views.updates_home, name='updates_home'),
    path('global/', views.global_updates, name='global_updates'),
    path('like/<uuid:post_id>/', views.like_update, name='like_update'),
    path('comment/<uuid:post_id>/', views.comments, name='comments'),
    
    # API endpoints
    path('api/', include(router.urls)),
    
] 
