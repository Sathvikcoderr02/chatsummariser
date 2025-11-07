import json
import logging
from datetime import datetime
from typing import Dict, Any
from io import BytesIO
from django.http import HttpResponse
from django.utils import timezone

from .models import Conversation, Message

logger = logging.getLogger(__name__)


class ExportService:
    """
    Service for exporting conversations in multiple formats.
    """
    
    @classmethod
    def export_json(cls, conversation: Conversation) -> HttpResponse:
        """
        Export conversation as JSON.
        
        Args:
            conversation: The Conversation object to export
            
        Returns:
            HttpResponse with JSON content
        """
        try:
            messages = conversation.messages.order_by('created_at')
            
            export_data = {
                'conversation': {
                    'id': conversation.id,
                    'title': conversation.title or 'Untitled',
                    'created_at': conversation.created_at.isoformat(),
                    'updated_at': conversation.updated_at.isoformat(),
                    'is_active': conversation.is_active,
                    'summary': conversation.summary,
                },
                'messages': [
                    {
                        'id': msg.id,
                        'role': msg.role,
                        'content': msg.content,
                        'created_at': msg.created_at.isoformat(),
                    }
                    for msg in messages
                ],
                'exported_at': timezone.now().isoformat(),
            }
            
            # Add analysis if available
            try:
                analysis = conversation.analysis
                export_data['analysis'] = {
                    'key_topics': analysis.key_topics,
                    'sentiment': analysis.sentiment,
                    'action_items': analysis.action_items,
                }
            except:
                pass
            
            json_text = json.dumps(export_data, indent=2, ensure_ascii=False)
            response = HttpResponse(
                json_text,
                content_type='application/json; charset=utf-8'
            )
            # Sanitize filename - remove special characters
            safe_title = (conversation.title or 'untitled').replace('/', '_').replace('\\', '_').replace(':', '_')[:50]
            filename = f"conversation_{conversation.id}_{safe_title}.json"
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
            
        except Exception as e:
            logger.error(f"Error exporting JSON: {str(e)}", exc_info=True)
            raise
    
    @classmethod
    def export_markdown(cls, conversation: Conversation) -> HttpResponse:
        """
        Export conversation as Markdown.
        
        Args:
            conversation: The Conversation object to export
            
        Returns:
            HttpResponse with Markdown content
        """
        try:
            messages = conversation.messages.order_by('created_at')
            
            md_content = []
            md_content.append(f"# {conversation.title or 'Untitled Conversation'}\n")
            md_content.append(f"**Created:** {conversation.created_at.strftime('%Y-%m-%d %H:%M:%S')}\n")
            md_content.append(f"**Last Updated:** {conversation.updated_at.strftime('%Y-%m-%d %H:%M:%S')}\n")
            md_content.append(f"**Status:** {'Active' if conversation.is_active else 'Ended'}\n")
            
            if conversation.summary:
                md_content.append(f"\n## Summary\n\n{conversation.summary}\n")
            
            # Add analysis if available
            try:
                analysis = conversation.analysis
                if analysis.key_topics or analysis.sentiment or analysis.action_items:
                    md_content.append("\n## Analysis\n\n")
                    
                    if analysis.key_topics:
                        md_content.append("### Key Topics\n")
                        for topic in analysis.key_topics:
                            md_content.append(f"- {topic}\n")
                        md_content.append("\n")
                    
                    if analysis.sentiment:
                        md_content.append(f"### Sentiment\n")
                        md_content.append(f"- **Label:** {analysis.sentiment.get('label', 'N/A')}\n")
                        md_content.append(f"- **Score:** {analysis.sentiment.get('score', 'N/A')}\n\n")
                    
                    if analysis.action_items:
                        md_content.append("### Action Items\n")
                        for item in analysis.action_items:
                            md_content.append(f"- {item}\n")
                        md_content.append("\n")
            except:
                pass
            
            md_content.append("\n## Messages\n\n")
            
            for msg in messages:
                role_emoji = "👤" if msg.role == 'user' else "🤖" if msg.role == 'assistant' else "⚙️"
                md_content.append(f"### {role_emoji} {msg.role.capitalize()}\n\n")
                md_content.append(f"*{msg.created_at.strftime('%Y-%m-%d %H:%M:%S')}*\n\n")
                md_content.append(f"{msg.content}\n\n")
                md_content.append("---\n\n")
            
            md_content.append(f"\n*Exported on {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}*\n")
            
            md_text = ''.join(md_content)
            response = HttpResponse(
                md_text,
                content_type='text/markdown; charset=utf-8'
            )
            # Sanitize filename - remove special characters
            safe_title = (conversation.title or 'untitled').replace('/', '_').replace('\\', '_').replace(':', '_')[:50]
            filename = f"conversation_{conversation.id}_{safe_title}.md"
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
            
        except Exception as e:
            logger.error(f"Error exporting Markdown: {str(e)}", exc_info=True)
            raise
    
    @classmethod
    def export_pdf(cls, conversation: Conversation) -> HttpResponse:
        """
        Export conversation as PDF.
        
        Args:
            conversation: The Conversation object to export
            
        Returns:
            HttpResponse with PDF content
        """
        try:
            # Try to import reportlab, fallback to simple text-based PDF
            try:
                from reportlab.lib.pagesizes import letter, A4
                from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
                from reportlab.lib.units import inch
                from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
                from reportlab.lib.enums import TA_LEFT, TA_CENTER
                from reportlab.pdfbase import pdfmetrics
                from reportlab.pdfbase.ttfonts import TTFont
            except ImportError:
                # Fallback: return error message
                return HttpResponse(
                    json.dumps({'error': 'PDF export requires reportlab. Install with: pip install reportlab'}),
                    content_type='application/json',
                    status=500
                )
            
            messages = conversation.messages.order_by('created_at')
            
            # Create PDF buffer
            buffer = BytesIO()
            doc = SimpleDocTemplate(buffer, pagesize=A4)
            story = []
            
            # Define styles
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=18,
                textColor='#0D9488',  # Teal color
                spaceAfter=12,
                alignment=TA_CENTER
            )
            
            heading_style = ParagraphStyle(
                'CustomHeading',
                parent=styles['Heading2'],
                fontSize=14,
                textColor='#EC4899',  # Pink color
                spaceAfter=6,
            )
            
            normal_style = styles['Normal']
            normal_style.fontSize = 10
            normal_style.leading = 14
            
            # Title
            story.append(Paragraph(conversation.title or 'Untitled Conversation', title_style))
            story.append(Spacer(1, 0.2*inch))
            
            # Metadata
            metadata_text = f"""
            <b>Created:</b> {conversation.created_at.strftime('%Y-%m-%d %H:%M:%S')}<br/>
            <b>Last Updated:</b> {conversation.updated_at.strftime('%Y-%m-%d %H:%M:%S')}<br/>
            <b>Status:</b> {'Active' if conversation.is_active else 'Ended'}<br/>
            <b>Total Messages:</b> {messages.count()}
            """
            story.append(Paragraph(metadata_text, normal_style))
            story.append(Spacer(1, 0.3*inch))
            
            # Summary
            if conversation.summary:
                story.append(Paragraph("Summary", heading_style))
                story.append(Paragraph(conversation.summary, normal_style))
                story.append(Spacer(1, 0.2*inch))
            
            # Analysis
            try:
                analysis = conversation.analysis
                if analysis.key_topics or analysis.sentiment or analysis.action_items:
                    story.append(Paragraph("Analysis", heading_style))
                    
                    if analysis.key_topics:
                        topics_text = "<b>Key Topics:</b><br/>" + "<br/>".join([f"• {topic}" for topic in analysis.key_topics])
                        story.append(Paragraph(topics_text, normal_style))
                        story.append(Spacer(1, 0.1*inch))
                    
                    if analysis.sentiment:
                        sentiment_text = f"<b>Sentiment:</b> {analysis.sentiment.get('label', 'N/A')} (Score: {analysis.sentiment.get('score', 'N/A')})"
                        story.append(Paragraph(sentiment_text, normal_style))
                        story.append(Spacer(1, 0.1*inch))
                    
                    if analysis.action_items:
                        items_text = "<b>Action Items:</b><br/>" + "<br/>".join([f"• {item}" for item in analysis.action_items])
                        story.append(Paragraph(items_text, normal_style))
                    
                    story.append(Spacer(1, 0.3*inch))
            except:
                pass
            
            # Messages
            story.append(Paragraph("Conversation Messages", heading_style))
            story.append(Spacer(1, 0.2*inch))
            
            for msg in messages:
                role_color = '#9333EA' if msg.role == 'user' else '#EC4899' if msg.role == 'assistant' else '#6B7280'
                role_text = f'<b><font color="{role_color}">{msg.role.capitalize()}</font></b>'
                timestamp = msg.created_at.strftime('%Y-%m-%d %H:%M:%S')
                
                story.append(Paragraph(f"{role_text} - <i>{timestamp}</i>", normal_style))
                story.append(Spacer(1, 0.05*inch))
                
                # Escape HTML in content
                content = msg.content.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                # Convert newlines to <br/>
                content = content.replace('\n', '<br/>')
                story.append(Paragraph(content, normal_style))
                story.append(Spacer(1, 0.2*inch))
            
            # Footer
            story.append(Spacer(1, 0.3*inch))
            footer_text = f"<i>Exported on {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}</i>"
            story.append(Paragraph(footer_text, normal_style))
            
            # Build PDF
            doc.build(story)
            buffer.seek(0)
            
            pdf_content = buffer.read()
            response = HttpResponse(pdf_content, content_type='application/pdf')
            # Sanitize filename - remove special characters
            safe_title = (conversation.title or 'untitled').replace('/', '_').replace('\\', '_').replace(':', '_')[:50]
            filename = f"conversation_{conversation.id}_{safe_title}.pdf"
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
            
        except Exception as e:
            logger.error(f"Error exporting PDF: {str(e)}", exc_info=True)
            # Fallback to JSON if PDF fails
            return cls.export_json(conversation)

