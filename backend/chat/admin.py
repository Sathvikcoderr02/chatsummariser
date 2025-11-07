from django.contrib import admin
from django.utils.html import format_html
from .models import Conversation, Message, ConversationAnalysis


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    readonly_fields = ('created_at', 'formatted_content')
    fields = ('role', 'formatted_content', 'created_at')
    
    def formatted_content(self, obj):
        return format_html('<div style="max-width: 500px; overflow: auto;">{}</div>', obj.content)
    formatted_content.short_description = 'Content'


class ConversationAnalysisInline(admin.StackedInline):
    model = ConversationAnalysis
    extra = 0
    readonly_fields = ('created_at', 'updated_at')
    can_delete = False


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'user', 'created_at', 'updated_at', 'is_active')
    list_filter = ('is_active', 'created_at', 'updated_at')
    search_fields = ('title', 'user__email', 'user__username')
    readonly_fields = ('created_at', 'updated_at')
    inlines = [MessageInline, ConversationAnalysisInline]
    fieldsets = (
        (None, {
            'fields': ('title', 'user', 'is_active', 'summary')
        }),
        ('Metadata', {
            'classes': ('collapse',),
            'fields': ('metadata', 'created_at', 'updated_at'),
        }),
    )


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'conversation', 'role', 'truncated_content', 'created_at')
    list_filter = ('role', 'created_at')
    search_fields = ('content', 'conversation__title', 'conversation__user__email')
    readonly_fields = ('created_at', 'formatted_content')
    
    def truncated_content(self, obj):
        return obj.content[:100] + '...' if len(obj.content) > 100 else obj.content
    truncated_content.short_description = 'Content'
    
    def formatted_content(self, obj):
        return format_html('<div style="max-width: 800px; overflow: auto;">{}</div>', obj.content)
    formatted_content.short_description = 'Full Content'


@admin.register(ConversationAnalysis)
class ConversationAnalysisAdmin(admin.ModelAdmin):
    list_display = ('id', 'conversation', 'created_at', 'updated_at')
    list_filter = ('created_at', 'updated_at')
    readonly_fields = ('created_at', 'updated_at')
    search_fields = ('conversation__title', 'conversation__user__email')
    fieldsets = (
        (None, {
            'fields': ('conversation',)
        }),
        ('Analysis', {
            'fields': ('key_topics', 'sentiment', 'action_items')
        }),
        ('Metadata', {
            'classes': ('collapse',),
            'fields': ('metadata', 'created_at', 'updated_at'),
        }),
    )
