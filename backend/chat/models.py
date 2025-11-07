from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()

class Conversation(models.Model):
    """
    Represents a conversation between a user and the AI.
    """
    title = models.CharField(max_length=255, blank=True)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='conversations'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    summary = models.TextField(blank=True, null=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-updated_at']
        indexes = [
            models.Index(fields=['user', 'updated_at']),
            models.Index(fields=['is_active']),
        ]

    def __str__(self):
        return f"{self.title or 'Untitled'} - {self.user.email}"

    def end_conversation(self, summary=None):
        """Mark the conversation as inactive and optionally set a summary."""
        self.is_active = False
        if summary:
            self.summary = summary
        self.save()
        return self


class Message(models.Model):
    """
    Represents a single message in a conversation.
    """
    ROLE_CHOICES = [
        ('user', 'User'),
        ('assistant', 'Assistant'),
        ('system', 'System'),
    ]

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name='messages'
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['conversation', 'created_at']),
            models.Index(fields=['role']),
        ]

    def __str__(self):
        return f"{self.role}: {self.content[:50]}{'...' if len(self.content) > 50 else ''}"

    def to_dict(self):
        """Convert message to dictionary for API responses."""
        return {
            'id': self.id,
            'role': self.role,
            'content': self.content,
            'created_at': self.created_at.isoformat(),
            'metadata': self.metadata
        }


class ConversationAnalysis(models.Model):
    """
    Stores AI-generated analysis of conversations.
    """
    conversation = models.OneToOneField(
        Conversation,
        on_delete=models.CASCADE,
        related_name='analysis'
    )
    key_topics = models.JSONField(default=list, blank=True)
    sentiment = models.JSONField(default=dict, blank=True)
    action_items = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name_plural = 'Conversation Analyses'
        ordering = ['-updated_at']

    def __str__(self):
        return f"Analysis for Conversation {self.conversation_id}"


class ConversationEmbedding(models.Model):
    """
    Stores vector embeddings for semantic search.
    """
    conversation = models.OneToOneField(
        Conversation,
        on_delete=models.CASCADE,
        related_name='embedding'
    )
    # Store embedding as JSON array (list of floats)
    embedding = models.JSONField(help_text="Vector embedding for semantic search")
    embedding_model = models.CharField(max_length=100, default='text-embedding-ada-002')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        indexes = [
            models.Index(fields=['conversation']),
        ]

    def __str__(self):
        return f"Embedding for Conversation {self.conversation_id}"
