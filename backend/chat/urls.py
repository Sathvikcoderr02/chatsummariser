from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from .authentication import RegisterView

router = DefaultRouter()
router.register(r'conversations', views.ConversationViewSet, basename='conversation')

# Nested router for messages under conversations
conversation_router = DefaultRouter()
conversation_router.register(r'messages', views.MessageViewSet, basename='message')

urlpatterns = [
    path('', include(router.urls)),
    path('conversations/<int:conversation_id>/', include(conversation_router.urls)),
    path('query/', views.QueryView.as_view(), name='query-conversations'),
    path('analytics/', views.AnalyticsView.as_view(), name='analytics'),
    path('auth/register/', RegisterView.as_view(), name='register'),
]
