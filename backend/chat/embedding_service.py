import json
import logging
import math
from typing import List, Dict, Any, Optional, Tuple
import requests
import numpy as np
from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from .models import Conversation, ConversationEmbedding

logger = logging.getLogger(__name__)


class EmbeddingService:
    """
    Service for generating embeddings and performing semantic search.
    """
    
    @staticmethod
    def get_embedding_api_url() -> str:
        """Get the embedding API URL."""
        if settings.USE_LOCAL_LLM:
            # LM Studio might support embeddings, but for now use OpenAI-compatible
            return f"{settings.LM_STUDIO_URL}/embeddings"
        else:
            # Use OpenRouter for embeddings
            return "https://openrouter.ai/api/v1/embeddings"
    
    @staticmethod
    def get_embedding_headers() -> Dict[str, str]:
        """Get headers for embedding API requests."""
        if settings.USE_LOCAL_LLM:
            return {"Content-Type": "application/json"}
        else:
            return {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                "HTTP-Referer": "http://localhost:3000",
                "X-Title": "Chat Summarizer"
            }
    
    @classmethod
    def generate_embedding(cls, text: str) -> Optional[List[float]]:
        """
        Generate an embedding vector for the given text.
        
        Args:
            text: The text to generate embedding for
            
        Returns:
            List of floats representing the embedding vector, or None if failed
        """
        try:
            # For local LLM, we might need to use a different approach
            # For now, we'll use OpenRouter's embedding endpoint
            payload = {
                "model": "text-embedding-ada-002",
                "input": text[:8000]  # Limit text length
            }
            
            response = requests.post(
                cls.get_embedding_api_url(),
                headers=cls.get_embedding_headers(),
                json=payload,
                timeout=30
            )
            
            response.raise_for_status()
            result = response.json()
            
            if 'data' in result and len(result['data']) > 0:
                return result['data'][0]['embedding']
            else:
                logger.error(f"Invalid embedding response: {result}")
                return None
                
        except Exception as e:
            logger.error(f"Error generating embedding: {str(e)}", exc_info=True)
            # Fallback: return a simple hash-based embedding for development
            return cls._fallback_embedding(text)
    
    @staticmethod
    def _fallback_embedding(text: str) -> List[float]:
        """
        Generate a simple fallback embedding using text features.
        This is a basic implementation for development/testing.
        """
        # Simple hash-based embedding (not semantic, but works for testing)
        import hashlib
        hash_obj = hashlib.md5(text.encode())
        hash_hex = hash_obj.hexdigest()
        # Convert to 128-dim vector (simple approach)
        embedding = []
        for i in range(0, len(hash_hex), 2):
            val = int(hash_hex[i:i+2], 16) / 255.0
            embedding.append(val)
        # Pad to 128 dimensions
        while len(embedding) < 128:
            embedding.append(0.0)
        return embedding[:128]
    
    @classmethod
    def cosine_similarity(cls, vec1: List[float], vec2: List[float]) -> float:
        """
        Calculate cosine similarity between two vectors.
        
        Args:
            vec1: First vector
            vec2: Second vector
            
        Returns:
            Cosine similarity score between 0 and 1
        """
        try:
            # Convert to numpy arrays for efficient computation
            v1 = np.array(vec1)
            v2 = np.array(vec2)
            
            # Normalize vectors
            norm1 = np.linalg.norm(v1)
            norm2 = np.linalg.norm(v2)
            
            if norm1 == 0 or norm2 == 0:
                return 0.0
            
            # Calculate cosine similarity
            dot_product = np.dot(v1, v2)
            similarity = dot_product / (norm1 * norm2)
            
            # Ensure result is between 0 and 1
            return max(0.0, min(1.0, float(similarity)))
            
        except Exception as e:
            logger.error(f"Error calculating cosine similarity: {str(e)}", exc_info=True)
            return 0.0
    
    @classmethod
    def generate_and_store_embedding(cls, conversation: Conversation) -> Optional[ConversationEmbedding]:
        """
        Generate and store embedding for a conversation.
        
        Args:
            conversation: The Conversation object
            
        Returns:
            ConversationEmbedding object or None if failed
        """
        try:
            # Create text representation of conversation
            text_parts = []
            
            # Add title if available
            if conversation.title:
                text_parts.append(f"Title: {conversation.title}")
            
            # Add summary if available
            if conversation.summary:
                text_parts.append(f"Summary: {conversation.summary}")
            
            # Add all messages
            messages = conversation.messages.order_by('created_at')
            for msg in messages:
                text_parts.append(f"{msg.role}: {msg.content}")
            
            # Combine all text
            full_text = "\n".join(text_parts)
            
            # Generate embedding
            embedding_vector = cls.generate_embedding(full_text)
            
            if embedding_vector is None:
                logger.error(f"Failed to generate embedding for conversation {conversation.id}")
                return None
            
            # Store embedding
            embedding_obj, created = ConversationEmbedding.objects.update_or_create(
                conversation=conversation,
                defaults={
                    'embedding': embedding_vector,
                    'embedding_model': 'text-embedding-ada-002'
                }
            )
            
            logger.info(f"{'Created' if created else 'Updated'} embedding for conversation {conversation.id}")
            return embedding_obj
            
        except Exception as e:
            logger.error(f"Error generating and storing embedding: {str(e)}", exc_info=True)
            return None
    
    @classmethod
    def semantic_search(
        cls,
        query: str,
        user,
        limit: int = 5,
        min_similarity: float = 0.3
    ) -> List[Tuple[Conversation, float]]:
        """
        Perform semantic search across conversations.
        
        Args:
            query: The search query
            user: The user to search conversations for
            limit: Maximum number of results
            min_similarity: Minimum similarity score (0-1)
            
        Returns:
            List of tuples (Conversation, similarity_score) sorted by similarity
        """
        try:
            # Generate embedding for query
            query_embedding = cls.generate_embedding(query)
            
            if query_embedding is None:
                logger.error("Failed to generate query embedding")
                return []
            
            # Get all conversations for this user (both active and inactive)
            # For conversations without embeddings, we'll generate them on the fly or use text search
            conversations_with_embeddings = Conversation.objects.filter(
                user=user,
                embedding__isnull=False
            ).select_related('embedding')
            
            # Also include conversations without embeddings for text-based search
            conversations_without_embeddings = Conversation.objects.filter(
                user=user,
                embedding__isnull=True
            )
            
            # Calculate similarities for conversations with embeddings
            results = []
            for conv in conversations_with_embeddings:
                try:
                    conv_embedding = conv.embedding.embedding
                    similarity = cls.cosine_similarity(query_embedding, conv_embedding)
                    
                    if similarity >= min_similarity:
                        results.append((conv, similarity))
                except Exception as e:
                    logger.error(f"Error calculating similarity for conversation {conv.id}: {str(e)}")
                    continue
            
            # For conversations without embeddings, generate embedding on the fly or use text matching
            for conv in conversations_without_embeddings[:limit * 2]:  # Limit to avoid too many API calls
                try:
                    # Generate embedding for the conversation
                    conv_embedding_obj = cls.generate_and_store_embedding(conv)
                    if conv_embedding_obj and conv_embedding_obj.embedding:
                        similarity = cls.cosine_similarity(query_embedding, conv_embedding_obj.embedding)
                        if similarity >= min_similarity:
                            results.append((conv, similarity))
                except Exception as e:
                    logger.error(f"Error generating embedding for conversation {conv.id}: {str(e)}")
                    # Fallback: simple text matching
                    query_lower = query.lower()
                    conv_text = f"{conv.title or ''} {conv.summary or ''}".lower()
                    if query_lower in conv_text:
                        results.append((conv, 0.5))  # Lower similarity score for text match
                    continue
            
            # Sort by similarity (descending)
            results.sort(key=lambda x: x[1], reverse=True)
            
            # Return top results
            return results[:limit]
            
        except Exception as e:
            logger.error(f"Error in semantic search: {str(e)}", exc_info=True)
            return []
    
    @classmethod
    def find_similar_conversations(
        cls,
        conversation: Conversation,
        user,
        limit: int = 3,
        min_similarity: float = 0.4
    ) -> List[Tuple[Conversation, float]]:
        """
        Find conversations similar to the given conversation.
        Used for context-based suggestions.
        
        Args:
            conversation: The reference conversation
            user: The user to search conversations for
            limit: Maximum number of results
            min_similarity: Minimum similarity score (0-1)
            
        Returns:
            List of tuples (Conversation, similarity_score) sorted by similarity
        """
        try:
            # Get embedding for the reference conversation
            try:
                conv_embedding_obj = conversation.embedding
                if conv_embedding_obj is None:
                    # Generate embedding if it doesn't exist
                    conv_embedding_obj = cls.generate_and_store_embedding(conversation)
                    if conv_embedding_obj is None:
                        return []
                
                conv_embedding = conv_embedding_obj.embedding
            except ConversationEmbedding.DoesNotExist:
                # Generate embedding if it doesn't exist
                conv_embedding_obj = cls.generate_and_store_embedding(conversation)
                if conv_embedding_obj is None:
                    return []
                conv_embedding = conv_embedding_obj.embedding
            
            # Get all other conversations with embeddings for this user
            other_conversations = Conversation.objects.filter(
                user=user,
                is_active=False,
                embedding__isnull=False
            ).exclude(id=conversation.id).select_related('embedding')
            
            # Calculate similarities
            results = []
            for other_conv in other_conversations:
                try:
                    other_embedding = other_conv.embedding.embedding
                    similarity = cls.cosine_similarity(conv_embedding, other_embedding)
                    
                    if similarity >= min_similarity:
                        results.append((other_conv, similarity))
                except Exception as e:
                    logger.error(f"Error calculating similarity: {str(e)}")
                    continue
            
            # Sort by similarity (descending)
            results.sort(key=lambda x: x[1], reverse=True)
            
            # Return top results
            return results[:limit]
            
        except Exception as e:
            logger.error(f"Error finding similar conversations: {str(e)}", exc_info=True)
            return []

