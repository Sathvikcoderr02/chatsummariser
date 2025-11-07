import json
import logging
from datetime import datetime, timedelta

from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets, mixins
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Conversation, Message, ConversationAnalysis
from .serializers import (
    ConversationSerializer, 
    ConversationListSerializer,
    ChatMessageSerializer,
    ConversationQuerySerializer
)
from .ai_service import AIService
from .embedding_service import EmbeddingService
from .export_service import ExportService
from .analytics_service import AnalyticsService

logger = logging.getLogger(__name__)


class ConversationViewSet(viewsets.ModelViewSet):
    """
    API endpoint for managing conversations.
    """
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return Conversation.objects.filter(user=self.request.user).order_by('-updated_at')
    
    def get_serializer_class(self):
        if self.action == 'list':
            return ConversationListSerializer
        return ConversationSerializer
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
    
    @action(detail=True, methods=['post'])
    def end(self, request, pk=None):
        """
        End a conversation and generate a summary.
        """
        conversation = self.get_object()
        if not conversation.is_active:
            return Response(
                {'detail': 'Conversation is already ended.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Generate summary using AI
        messages = conversation.messages.order_by('created_at')
        summary = AIService.generate_conversation_summary(messages)
        
        # End the conversation
        conversation.end_conversation(summary=summary)
        
        # Generate analysis in the background
        AIService.analyze_conversation(conversation)
        
        # Generate and store embedding for semantic search
        try:
            EmbeddingService.generate_and_store_embedding(conversation)
        except Exception as e:
            logger.error(f"Error generating embedding: {str(e)}", exc_info=True)
            # Don't fail the request if embedding generation fails
        
        serializer = self.get_serializer(conversation)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def suggestions(self, request, pk=None):
        """
        Get similar conversations based on context (for suggestions).
        """
        conversation = self.get_object()
        
        try:
            similar_conversations = EmbeddingService.find_similar_conversations(
                conversation=conversation,
                user=request.user,
                limit=5,
                min_similarity=0.4
            )
            
            results = [
                {
                    'id': conv.id,
                    'title': conv.title or f"Conversation from {conv.created_at.date()}",
                    'created_at': conv.created_at.isoformat(),
                    'summary': conv.summary or "No summary available",
                    'similarity_score': float(score)
                }
                for conv, score in similar_conversations
            ]
            
            return Response({
                'suggestions': results,
                'count': len(results)
            })
            
        except Exception as e:
            logger.error(f"Error getting suggestions: {str(e)}", exc_info=True)
            return Response(
                {'detail': 'Error getting suggestions. Please try again.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
    
    @action(detail=True, methods=['get'])
    def export(self, request, pk=None):
        """
        Export conversation in multiple formats (JSON, Markdown, PDF).
        
        Query parameter: format (json, markdown, pdf)
        """
        conversation = self.get_object()
        export_format = request.query_params.get('format', 'json').lower()
        
        try:
            if export_format == 'json':
                return ExportService.export_json(conversation)
            elif export_format == 'markdown' or export_format == 'md':
                return ExportService.export_markdown(conversation)
            elif export_format == 'pdf':
                return ExportService.export_pdf(conversation)
            else:
                return Response(
                    {'detail': f'Unsupported format: {export_format}. Supported formats: json, markdown, pdf'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except Exception as e:
            logger.error(f"Error exporting conversation: {str(e)}", exc_info=True)
            return Response(
                {'detail': 'Error exporting conversation. Please try again.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class MessageViewSet(mixins.CreateModelMixin,
                    mixins.ListModelMixin,
                    viewsets.GenericViewSet):
    """
    API endpoint for managing messages within a conversation.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = ChatMessageSerializer
    
    def get_queryset(self):
        conversation_id = self.kwargs.get('conversation_id')
        return Message.objects.filter(
            conversation_id=conversation_id,
            conversation__user=self.request.user
        ).order_by('created_at')
    
    def create(self, request, conversation_id=None):
        """
        Send a message in a conversation and get AI response.
        """
        # Get the conversation
        try:
            conversation = Conversation.objects.get(
                id=conversation_id,
                user=request.user,
                is_active=True
            )
        except Conversation.DoesNotExist:
            return Response(
                {'detail': 'Active conversation not found.'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Validate the message
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        # Save user message
        user_message = Message.objects.create(
            conversation=conversation,
            role='user',
            content=serializer.validated_data['content'],
            metadata=serializer.validated_data.get('metadata', {})
        )
        
        # Check if streaming is requested
        stream = request.query_params.get('stream', 'false').lower() == 'true'
        
        # Get AI response
        try:
            # Get conversation history
            messages = list(conversation.messages.order_by('created_at').values('role', 'content'))
            
            if stream:
                # Return streaming response
                from django.http import StreamingHttpResponse
                import json as json_module
                
                def generate_stream():
                    full_content = ""
                    try:
                        for chunk in AIService.get_chat_response(messages, stream=True):
                            if chunk.get('done'):
                                # Save the complete message
                                if 'full_content' in chunk.get('metadata', {}):
                                    full_content = chunk['metadata']['full_content']
                                break
                            else:
                                content_chunk = chunk.get('content', '')
                                full_content += content_chunk
                                yield f"data: {json_module.dumps({'content': content_chunk, 'done': False})}\n\n"
                        
                        # Save AI response after streaming completes
                        if full_content:
                            ai_message = Message.objects.create(
                                conversation=conversation,
                                role='assistant',
                                content=full_content,
                                metadata={}
                            )
                            conversation.save()
                            yield f"data: {json_module.dumps({'done': True, 'message_id': ai_message.id})}\n\n"
                    except Exception as e:
                        logger.error(f"Error in streaming: {str(e)}", exc_info=True)
                        yield f"data: {json_module.dumps({'error': 'Streaming error', 'done': True})}\n\n"
                
                response = StreamingHttpResponse(
                    generate_stream(),
                    content_type='text/event-stream'
                )
                response['Cache-Control'] = 'no-cache'
                response['X-Accel-Buffering'] = 'no'
                return response
            else:
                # Get AI response (non-streaming)
                ai_response = AIService.get_chat_response(messages, stream=False)
                
                # Save AI response
                ai_message = Message.objects.create(
                    conversation=conversation,
                    role='assistant',
                    content=ai_response['content'],
                    metadata=ai_response.get('metadata', {})
                )
                
                # Update conversation timestamp
                conversation.save()
                
                return Response({
                    'user_message': {
                        'id': user_message.id,
                        'content': user_message.content,
                        'role': 'user',
                        'created_at': user_message.created_at
                    },
                    'ai_message': {
                        'id': ai_message.id,
                        'content': ai_message.content,
                        'role': 'assistant',
                        'created_at': ai_message.created_at
                    }
                })
            
        except Exception as e:
            logger.error(f"Error getting AI response: {str(e)}", exc_info=True)
            return Response(
                {'detail': 'Error getting AI response. Please try again.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )


class QueryView(APIView):
    """
    API endpoint for querying past conversations.
    Supports both semantic search and traditional filtering.
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        serializer = ConversationQuerySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        query = serializer.validated_data['query']
        conversation_id = serializer.validated_data.get('conversation_id')
        date_range = serializer.validated_data.get('date_range', {})
        limit = serializer.validated_data['limit']
        include_messages = serializer.validated_data['include_messages']
        use_semantic_search = request.data.get('use_semantic_search', True)
        
        # Use semantic search if enabled and no specific conversation_id
        if use_semantic_search and not conversation_id:
            try:
                # Perform semantic search
                semantic_results = EmbeddingService.semantic_search(
                    query=query,
                    user=request.user,
                    limit=limit,
                    min_similarity=0.3
                )
                
                if semantic_results:
                    conversations = [conv for conv, _ in semantic_results]
                    
                    # Apply date range filter if specified
                    if date_range:
                        start_date = date_range.get('start')
                        end_date = date_range.get('end')
                        if start_date:
                            conversations = [c for c in conversations if c.updated_at >= start_date]
                        if end_date:
                            conversations = [c for c in conversations if c.updated_at <= end_date]
                    
                    # Get AI response based on the query and conversations
                    try:
                        results = AIService.query_conversations(
                            query=query,
                            conversations=conversations,
                            include_messages=include_messages
                        )
                        
                        # Add similarity scores to results
                        similarity_map = {conv.id: score for conv, score in semantic_results}
                        for result in results.get('results', []):
                            conv_id = int(result['id'])
                            if conv_id in similarity_map:
                                result['similarity_score'] = float(similarity_map[conv_id])
                        
                        return Response(results)
                    except Exception as e:
                        logger.error(f"Error querying conversations: {str(e)}", exc_info=True)
                        return Response(
                            {'detail': 'Error processing your query. Please try again.'},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE
                        )
            except Exception as e:
                logger.error(f"Error in semantic search: {str(e)}", exc_info=True)
                # Fall back to traditional search
        
        # Traditional search (fallback or when semantic search is disabled)
        # Search in both active and inactive conversations
        queryset = Conversation.objects.filter(user=request.user)
        
        # Filter by conversation if specified
        if conversation_id:
            queryset = queryset.filter(id=conversation_id)
        
        # Filter by date range if specified
        if date_range:
            start_date = date_range.get('start')
            end_date = date_range.get('end')
            
            if start_date:
                queryset = queryset.filter(updated_at__gte=start_date)
            if end_date:
                queryset = queryset.filter(updated_at__lte=end_date)
        
        # Limit the number of conversations
        conversations = list(queryset.order_by('-updated_at')[:limit])
        
        if not conversations:
            return Response({
                'results': [],
                'answer': 'No relevant conversations found.'
            })
        
        # Get AI response based on the query and conversations
        try:
            results = AIService.query_conversations(
                query=query,
                conversations=conversations,
                include_messages=include_messages
            )
            return Response(results)
            
        except Exception as e:
            logger.error(f"Error querying conversations: {str(e)}", exc_info=True)
            return Response(
                {'detail': 'Error processing your query. Please try again.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )


class AnalyticsView(APIView):
    """
    API endpoint for conversation analytics and statistics.
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """
        Get analytics data for the authenticated user.
        
        Query parameters:
        - days: Number of days to look back (default: 30)
        """
        try:
            days = int(request.query_params.get('days', 30))
            if days < 1 or days > 365:
                days = 30
            
            analytics_data = AnalyticsService.get_all_analytics(request.user, days)
            
            # Ensure all data is JSON serializable
            import json
            try:
                json.dumps(analytics_data, default=str)
            except (TypeError, ValueError) as e:
                logger.error(f"Data serialization error: {str(e)}", exc_info=True)
                return Response(
                    {'detail': 'Error serializing analytics data.'},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
            
            return Response(analytics_data)
            
        except ValueError as e:
            logger.error(f"Invalid parameter in analytics request: {str(e)}", exc_info=True)
            return Response(
                {'detail': f'Invalid parameter: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            logger.error(f"Error getting analytics: {str(e)}", exc_info=True)
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return Response(
                {'detail': f'Error retrieving analytics: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
