import json
import logging
from typing import List, Dict, Any, Optional
import requests
from django.conf import settings
from django.utils import timezone

from .models import Conversation, Message, ConversationAnalysis

logger = logging.getLogger(__name__)


class AIService:
    """
    Service class for handling AI-related operations.
    Supports both local LM Studio and OpenAI API.
    """
    
    @staticmethod
    def get_headers() -> Dict[str, str]:
        """Get headers for API requests."""
        if settings.USE_LOCAL_LLM:
            return {"Content-Type": "application/json"}
        else:
            return {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                "HTTP-Referer": "http://localhost:3000",
                "X-Title": "Chat Summarizer"
            }
    
    @staticmethod
    def get_api_url() -> str:
        """Get the appropriate API URL based on configuration."""
        if settings.USE_LOCAL_LLM:
            return f"{settings.LM_STUDIO_URL}/chat/completions"
        else:
            return "https://openrouter.ai/api/v1/chat/completions"
    
    @classmethod
    def get_chat_response(cls, messages: List[Dict[str, str]], stream: bool = False) -> Dict[str, Any]:
        """
        Get a response from the AI model.
        
        Args:
            messages: List of message dicts with 'role' and 'content' keys
            stream: Whether to stream the response (returns generator if True)
            
        Returns:
            Dict containing 'content' and 'metadata' (or generator if stream=True)
        """
        try:
            # Ensure messages are in the correct format
            formatted_messages = []
            for msg in messages:
                formatted_messages.append({
                    'role': msg.get('role', 'user'),
                    'content': str(msg.get('content', '')),  # Ensure content is string
                })
            
            # Prepare the request payload
            payload = {
                "model": "openai/gpt-3.5-turbo",  # Specify the model for OpenRouter
                "messages": formatted_messages,
                "temperature": 0.7,
                "max_tokens": 2000,
                "stream": stream
            }
            
            if stream:
                # Return a generator for streaming
                return cls._stream_chat_response(payload)
            
            # Make the API request
            response = requests.post(
                cls.get_api_url(),
                headers=cls.get_headers(),
                json=payload,
                timeout=30
            )
            
            # Log the response for debugging
            logger.debug(f"OpenRouter response status: {response.status_code}")
            logger.debug(f"OpenRouter response: {response.text}")
            
            response.raise_for_status()
            
            # Extract the response content
            result = response.json()
            if 'choices' not in result or not result['choices']:
                raise ValueError("Invalid response format from AI service")
                
            content = result['choices'][0]['message']['content']
            
            return {
                'content': content,
                'metadata': {
                    'model': result.get('model', 'unknown'),
                    'usage': result.get('usage', {})
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting chat response: {str(e)}", exc_info=True)
            return {
                'content': "I'm sorry, I encountered an error processing your request. Please try again.",
                'metadata': {'error': str(e)}
            }
    
    @classmethod
    def _stream_chat_response(cls, payload: Dict[str, Any]):
        """
        Stream chat response from the AI model.
        
        Args:
            payload: Request payload for the API
            
        Yields:
            Dict with 'content' chunk and 'done' flag
        """
        try:
            response = requests.post(
                cls.get_api_url(),
                headers=cls.get_headers(),
                json=payload,
                stream=True,
                timeout=60
            )
            
            response.raise_for_status()
            
            full_content = ""
            for line in response.iter_lines():
                if line:
                    line_str = line.decode('utf-8')
                    if line_str.startswith('data: '):
                        data_str = line_str[6:]  # Remove 'data: ' prefix
                        if data_str.strip() == '[DONE]':
                            yield {'content': '', 'done': True, 'metadata': {}}
                            break
                        
                        try:
                            data = json.loads(data_str)
                            if 'choices' in data and len(data['choices']) > 0:
                                delta = data['choices'][0].get('delta', {})
                                content_chunk = delta.get('content', '')
                                if content_chunk:
                                    full_content += content_chunk
                                    yield {
                                        'content': content_chunk,
                                        'done': False,
                                        'metadata': {}
                                    }
                        except json.JSONDecodeError:
                            continue
            
            # Final yield with complete content
            yield {
                'content': '',
                'done': True,
                'metadata': {'full_content': full_content}
            }
            
        except Exception as e:
            logger.error(f"Error streaming chat response: {str(e)}", exc_info=True)
            yield {
                'content': "I'm sorry, I encountered an error processing your request.",
                'done': True,
                'metadata': {'error': str(e)}
            }
    
    @classmethod
    def generate_conversation_summary(cls, messages) -> str:
        """
        Generate a summary of a conversation.
        
        Args:
            messages: QuerySet or list of Message objects
            
        Returns:
            Generated summary as a string
        """
        # Convert messages to the format expected by the API
        message_list = [
            {'role': msg.role, 'content': msg.content}
            for msg in messages
        ]
        
        # Prepare the system message
        # Count messages for context
        num_messages = len(message_list)
        
        system_message = {
            'role': 'system',
            'content': f"""
You are a conversation summarization assistant. Your task is to create a comprehensive summary of the following conversation.

IMPORTANT: You must provide ONLY a summary of what was discussed. Do NOT respond as if you are part of the conversation. Do NOT ask questions or offer help. ONLY summarize.

The conversation contains {num_messages} messages. Analyze ALL messages and create a summary that includes:

1. Main topics and subjects discussed
2. Key questions asked by the user
3. Important answers or information provided
4. Any specific facts, dates, names, or details mentioned
5. The overall purpose or outcome of the conversation

Format your response as a clear, informative summary paragraph (3-5 sentences) that someone could read to understand what happened in this conversation.

Example format: "The conversation covered [topic]. The user asked about [question] and received information about [answer]. Key points discussed included [details]. The conversation concluded with [outcome]."

Now summarize the following conversation:
            """
        }
        
        # Add the system message to the beginning
        messages_with_instruction = [system_message] + message_list
        
        try:
            # Get the summary from the AI
            response = cls.get_chat_response(messages_with_instruction)
            return response['content'].strip()
            
        except Exception as e:
            logger.error(f"Error generating summary: {str(e)}", exc_info=True)
            return "Summary unavailable"
    
    @classmethod
    def analyze_conversation(cls, conversation: Conversation) -> Optional[ConversationAnalysis]:
        """
        Analyze a conversation and save the analysis.
        
        Args:
            conversation: The Conversation object to analyze
            
        Returns:
            The created ConversationAnalysis object, or None if analysis failed
        """
        try:
            # Get all messages in the conversation
            messages = conversation.messages.order_by('created_at')
            
            # Convert messages to the format expected by the API
            message_list = [
                {'role': msg.role, 'content': msg.content}
                for msg in messages
            ]
            
            # Prepare the system message for analysis
            system_message = {
                'role': 'system',
                'content': """
                You are an AI assistant that analyzes conversations. 
                Analyze the following conversation and provide:
                1. Key topics discussed (as a JSON array)
                2. Overall sentiment (as a JSON object with 'label' and 'score')
                3. Any action items or next steps (as a JSON array)
                
                Respond with a JSON object in this format:
                {
                    "key_topics": ["topic1", "topic2", ...],
                    "sentiment": {"label": "positive/neutral/negative", "score": 0.0-1.0},
                    "action_items": ["item1", "item2", ...]
                }
                """
            }
            
            # Add the system message to the beginning
            messages_with_instruction = [system_message] + message_list
            
            # Get the analysis from the AI
            response = cls.get_chat_response(messages_with_instruction)
            analysis_data = json.loads(response['content'])
            
            # Create or update the analysis
            analysis, created = ConversationAnalysis.objects.update_or_create(
                conversation=conversation,
                defaults={
                    'key_topics': analysis_data.get('key_topics', []),
                    'sentiment': analysis_data.get('sentiment', {}),
                    'action_items': analysis_data.get('action_items', []),
                    'metadata': {
                        'model': response.get('metadata', {}).get('model', 'unknown'),
                        'analysis_date': timezone.now().isoformat()
                    }
                }
            )
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing conversation: {str(e)}", exc_info=True)
            return None
    
    @classmethod
    def query_conversations(
        cls, 
        query: str, 
        conversations: List[Conversation],
        include_messages: bool = False
    ) -> Dict[str, Any]:
        """
        Query past conversations using natural language.
        
        Args:
            query: The natural language query
            conversations: List of Conversation objects to search through
            include_messages: Whether to include full message content in the response
            
        Returns:
            Dict containing 'results' and 'answer'
        """
        try:
            # Prepare conversation data for the prompt
            conversation_data = []
            for conv in conversations:
                conv_data = {
                    'id': str(conv.id),
                    'title': conv.title or f"Conversation from {conv.created_at.date()}",
                    'created_at': conv.created_at.isoformat(),
                    'summary': conv.summary or "No summary available"
                }
                
                if include_messages:
                    conv_data['messages'] = [
                        {'role': msg.role, 'content': msg.content}
                        for msg in conv.messages.order_by('created_at')
                    ]
                
                conversation_data.append(conv_data)
            
            # Prepare the system message
            system_message = {
                'role': 'system',
                'content': f"""
                You are an AI assistant that helps users find information from past conversations.
                You have access to the following conversations:
                
                {json.dumps(conversation_data, indent=2)}
                
                The user is asking: {query}
                
                Please provide:
                1. A natural language answer to their question
                2. A list of relevant conversation IDs that support your answer
                
                Respond with a JSON object in this format:
                {{
                    "answer": "Your answer here",
                    "relevant_conversation_ids": ["id1", "id2", ...]
                }}
                """
            }
            
            # Get the response from the AI
            response = cls.get_chat_response([system_message])
            result = json.loads(response['content'])
            
            # Filter the conversations to only include the relevant ones
            relevant_ids = set(result.get('relevant_conversation_ids', []))
            relevant_conversations = [
                conv for conv in conversations 
                if str(conv.id) in relevant_ids
            ]
            
            # Prepare the response
            return {
                'answer': result.get('answer', 'No relevant information found.'),
                'results': [
                    {
                        'id': str(conv.id),
                        'title': conv.title or f"Conversation from {conv.created_at.date()}",
                        'created_at': conv.created_at.isoformat(),
                        'summary': conv.summary or "No summary available"
                    }
                    for conv in relevant_conversations
                ]
            }
            
        except Exception as e:
            logger.error(f"Error querying conversations: {str(e)}", exc_info=True)
            return {
                'answer': "I encountered an error processing your query. Please try again.",
                'results': []
            }
