import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List
from django.db.models import Count, Avg, Q
from django.utils import timezone
from django.db.models.functions import TruncDate, TruncDay, TruncWeek, TruncMonth

from .models import Conversation, Message, ConversationAnalysis

logger = logging.getLogger(__name__)


class AnalyticsService:
    """
    Service for generating analytics and statistics about conversations.
    """
    
    @classmethod
    def get_conversation_trends(cls, user, days: int = 30) -> Dict[str, Any]:
        """
        Get conversation trends over time.
        
        Args:
            user: The user to get analytics for
            days: Number of days to look back
            
        Returns:
            Dict with conversation trends data
        """
        try:
            end_date = timezone.now()
            start_date = end_date - timedelta(days=days)
            
            # Get conversations created in the time period
            conversations = Conversation.objects.filter(
                user=user,
                created_at__gte=start_date,
                created_at__lte=end_date
            )
            
            # Daily trends
            daily_trends = conversations.annotate(
                date=TruncDate('created_at')
            ).values('date').annotate(
                count=Count('id')
            ).order_by('date')
            
            daily_data = []
            for item in daily_trends:
                date_obj = item.get('date')
                if date_obj:
                    # Handle both date and datetime objects
                    if hasattr(date_obj, 'date'):
                        date_str = date_obj.date().strftime('%Y-%m-%d')
                    else:
                        date_str = date_obj.strftime('%Y-%m-%d')
                    daily_data.append({
                        'date': date_str,
                        'conversations': item['count']
                    })
            
            # Weekly trends
            weekly_trends = conversations.annotate(
                week=TruncWeek('created_at')
            ).values('week').annotate(
                count=Count('id')
            ).order_by('week')
            
            weekly_data = []
            for item in weekly_trends:
                week_date = item.get('week')
                if week_date:
                    # Format as ISO week format
                    year, week, _ = week_date.isocalendar()
                    weekly_data.append({
                        'week': f"{year}-W{week:02d}",
                        'conversations': item['count']
                    })
            
            # Monthly trends
            monthly_trends = conversations.annotate(
                month=TruncMonth('created_at')
            ).values('month').annotate(
                count=Count('id')
            ).order_by('month')
            
            monthly_data = []
            for item in monthly_trends:
                month_date = item.get('month')
                if month_date:
                    monthly_data.append({
                        'month': month_date.strftime('%Y-%m'),
                        'conversations': item['count']
                    })
            
            return {
                'daily': daily_data,
                'weekly': weekly_data,
                'monthly': monthly_data,
                'period': {
                    'start': start_date.isoformat(),
                    'end': end_date.isoformat(),
                    'days': days
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting conversation trends: {str(e)}", exc_info=True)
            return {
                'daily': [],
                'weekly': [],
                'monthly': [],
                'period': {}
            }
    
    @classmethod
    def get_message_statistics(cls, user, days: int = 30) -> Dict[str, Any]:
        """
        Get message statistics.
        
        Args:
            user: The user to get analytics for
            days: Number of days to look back
            
        Returns:
            Dict with message statistics
        """
        try:
            end_date = timezone.now()
            start_date = end_date - timedelta(days=days)
            
            # Get messages from conversations in the time period
            conversations = Conversation.objects.filter(
                user=user,
                created_at__gte=start_date,
                created_at__lte=end_date
            )
            
            messages = Message.objects.filter(
                conversation__in=conversations
            )
            
            # Total messages
            total_messages = messages.count()
            
            # Messages by role
            messages_by_role = messages.values('role').annotate(
                count=Count('id')
            )
            
            role_data = {item['role']: item['count'] for item in messages_by_role}
            
            # Average messages per conversation
            avg_messages = conversations.annotate(
                message_count=Count('messages')
            ).aggregate(
                avg=Avg('message_count')
            )['avg'] or 0
            
            # Messages over time (daily)
            daily_messages = messages.annotate(
                date=TruncDate('created_at')
            ).values('date').annotate(
                count=Count('id')
            ).order_by('date')
            
            daily_message_data = []
            for item in daily_messages:
                date_obj = item.get('date')
                if date_obj:
                    # Handle both date and datetime objects
                    if hasattr(date_obj, 'date'):
                        date_str = date_obj.date().strftime('%Y-%m-%d')
                    else:
                        date_str = date_obj.strftime('%Y-%m-%d')
                    daily_message_data.append({
                        'date': date_str,
                        'messages': item['count']
                    })
            
            return {
                'total_messages': total_messages,
                'by_role': role_data,
                'avg_per_conversation': round(avg_messages, 2),
                'daily': daily_message_data
            }
            
        except Exception as e:
            logger.error(f"Error getting message statistics: {str(e)}", exc_info=True)
            return {
                'total_messages': 0,
                'by_role': {},
                'avg_per_conversation': 0,
                'daily': []
            }
    
    @classmethod
    def get_conversation_statistics(cls, user, days: int = 30) -> Dict[str, Any]:
        """
        Get overall conversation statistics.
        
        Args:
            user: The user to get analytics for
            days: Number of days to look back
            
        Returns:
            Dict with conversation statistics
        """
        try:
            end_date = timezone.now()
            start_date = end_date - timedelta(days=days)
            
            # All conversations (not just in time period)
            all_conversations = Conversation.objects.filter(user=user)
            
            # Conversations in time period
            period_conversations = all_conversations.filter(
                created_at__gte=start_date,
                created_at__lte=end_date
            )
            
            # Total statistics
            total_conversations = all_conversations.count()
            active_conversations = all_conversations.filter(is_active=True).count()
            ended_conversations = all_conversations.filter(is_active=False).count()
            
            # Period statistics
            period_total = period_conversations.count()
            period_active = period_conversations.filter(is_active=True).count()
            period_ended = period_conversations.filter(is_active=False).count()
            
            # Average conversation duration (for ended conversations)
            ended_conversations = all_conversations.filter(
                is_active=False,
                created_at__isnull=False,
                updated_at__isnull=False
            )
            
            total_duration_seconds = 0
            count = 0
            for conv in ended_conversations:
                duration = conv.updated_at - conv.created_at
                total_duration_seconds += duration.total_seconds()
                count += 1
            
            avg_duration_hours = (total_duration_seconds / count / 3600) if count > 0 else 0
            
            # Conversations with summaries
            conversations_with_summaries = all_conversations.exclude(
                summary__isnull=True
            ).exclude(summary='').count()
            
            return {
                'total': total_conversations,
                'active': active_conversations,
                'ended': ended_conversations,
                'period': {
                    'total': period_total,
                    'active': period_active,
                    'ended': period_ended,
                    'days': days
                },
                'avg_duration_hours': round(avg_duration_hours, 2),
                'with_summaries': conversations_with_summaries,
                'summary_percentage': round(
                    (conversations_with_summaries / total_conversations * 100) if total_conversations > 0 else 0,
                    2
                )
            }
            
        except Exception as e:
            logger.error(f"Error getting conversation statistics: {str(e)}", exc_info=True)
            return {
                'total': 0,
                'active': 0,
                'ended': 0,
                'period': {'total': 0, 'active': 0, 'ended': 0, 'days': days},
                'avg_duration_hours': 0,
                'with_summaries': 0,
                'summary_percentage': 0
            }
    
    @classmethod
    def get_sentiment_trends(cls, user, days: int = 30) -> Dict[str, Any]:
        """
        Get sentiment trends from conversation analysis.
        
        Args:
            user: The user to get analytics for
            days: Number of days to look back
            
        Returns:
            Dict with sentiment trends
        """
        try:
            end_date = timezone.now()
            start_date = end_date - timedelta(days=days)
            
            # Get analyses for conversations in the time period
            conversations = Conversation.objects.filter(
                user=user,
                created_at__gte=start_date,
                created_at__lte=end_date
            )
            
            analyses = ConversationAnalysis.objects.filter(
                conversation__in=conversations
            )
            
            # Sentiment distribution
            sentiment_counts = {}
            sentiment_scores = []
            
            for analysis in analyses:
                if analysis.sentiment:
                    label = analysis.sentiment.get('label', 'neutral')
                    score = analysis.sentiment.get('score', 0.5)
                    
                    sentiment_counts[label] = sentiment_counts.get(label, 0) + 1
                    sentiment_scores.append(score)
            
            avg_sentiment_score = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 0.5
            
            return {
                'distribution': sentiment_counts,
                'average_score': round(avg_sentiment_score, 2),
                'total_analyzed': analyses.count()
            }
            
        except Exception as e:
            logger.error(f"Error getting sentiment trends: {str(e)}", exc_info=True)
            return {
                'distribution': {},
                'average_score': 0.5,
                'total_analyzed': 0
            }
    
    @classmethod
    def get_all_analytics(cls, user, days: int = 30) -> Dict[str, Any]:
        """
        Get all analytics data.
        
        Args:
            user: The user to get analytics for
            days: Number of days to look back
            
        Returns:
            Dict with all analytics data
        """
        return {
            'conversation_trends': cls.get_conversation_trends(user, days),
            'message_statistics': cls.get_message_statistics(user, days),
            'conversation_statistics': cls.get_conversation_statistics(user, days),
            'sentiment_trends': cls.get_sentiment_trends(user, days),
            'generated_at': timezone.now().isoformat()
        }

