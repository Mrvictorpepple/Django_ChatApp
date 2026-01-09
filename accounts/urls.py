from . import views
from django.urls import path, include
from rest_framework.routers import DefaultRouter


app_name = "accounts"

router = DefaultRouter()
router.register(r'contacts', views.ContactViewSet, basename='contact')
router.register(r'follows', views.FollowViewSet, basename='follow')


urlpatterns = [
    path("signup/", views.signup_view, name="signup"),
    path("signup_otp/", views.signup_otp_view, name="signup_otp"),
    path("resend_otp/", views.resend_otp_view, name="resend_otp"),

    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),

    path("password_reset/", views.password_reset_request_view, name="password_reset_request"),
    path("password_reset_verify/", views.password_reset_verify_view, name="password_reset_verify"),

    path('api/', include(router.urls)),
    path('api/search/', views.UserSearchView.as_view(), name='user_search'),
    path('api/contacts/<uuid:pk>/accept/', views.ContactViewSet.as_view({'post': 'accept'}), name='contact_accept'),
    path('api/contacts/<uuid:pk>/decline/', views.ContactViewSet.as_view({'post': 'decline'}), name='contact_decline'),
    path('api/contacts/<uuid:pk>/block/', views.ContactViewSet.as_view({'post': 'block'}), name='contact_block'),
]

