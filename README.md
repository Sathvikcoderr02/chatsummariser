# AI Chat Portal with Conversation Intelligence

A full-stack web application with AI integration for intelligent chat management and conversation analysis. Built with Django REST Framework backend and Next.js frontend.



### Core Features
- **Real-time Chat**: Interactive conversation with LLM (OpenRouter/LM Studio)
- **Conversation Management**: Store, organize, and archive chats
- **Conversation Intelligence**: Ask questions about past conversations using AI
- **Semantic Search**: Find conversations by meaning, not just keywords
- **AI Analysis**: Automatic summaries, key points, and insights extraction
- **Modern UI**: Clean, responsive chat interface with dark mode support

### Advanced Features
- **Vector Embeddings**: Semantic search using embeddings for intelligent conversation retrieval
- **Streaming Responses**: Real-time streaming of AI responses using Server-Sent Events
- **Conversation Suggestions**: Context-based suggestions for similar conversations
- **Advanced Indexing**: Optimized database queries with semantic search capabilities

## Tech Stack

### Backend
- **Framework**: Django 5.2.7
- **API**: Django REST Framework 3.16.1
- **Database**: PostgreSQL
- **Authentication**: JWT (djangorestframework-simplejwt)
- **AI Integration**: OpenRouter API / LM Studio
- **Vector Search**: Custom embedding service with numpy

### Frontend
- **Framework**: Next.js 16.0.1
- **Language**: TypeScript
- **Styling**: Tailwind CSS 4
- **State Management**: TanStack Query (React Query)
- **HTTP Client**: Axios

## Installation

### Prerequisites
- Python 3.11+
- Node.js 18+
- PostgreSQL 12+
- npm or yarn

### Backend Setup

1. **Clone the repository**
```bash
git clone <repository-url>
cd chat-summarizer
```

2. **Create and activate virtual environment**
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install Python dependencies**
```bash
cd backend
pip install -r requirements.txt
```

4. **Set up PostgreSQL database**
```bash
# Create database
createdb chat_portal

# Or using psql
psql -U postgres
CREATE DATABASE chat_portal;
```

5. **Configure environment variables**
Create a `.env` file in the project root:
```env
# Database
DB_NAME=chat_portal
DB_USER=postgres
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=5432

# Django
SECRET_KEY=your-secret-key-here
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# AI Integration
USE_LOCAL_LLM=False
OPENROUTER_API_KEY=your-openrouter-api-key
LM_STUDIO_URL=http://localhost:1234/v1

# Optional: For local LLM
# USE_LOCAL_LLM=True
```

6. **Run migrations**
```bash
cd backend
python manage.py migrate
```

7. **Create superuser (optional)**
```bash
python manage.py createsuperuser
```

8. **Start the backend server**
```bash
python manage.py runserver
```

The backend will be available at `http://localhost:8000`

### Frontend Setup

1. **Navigate to frontend directory**
```bash
cd frontend
```

2. **Install dependencies**
```bash
npm install
```

3. **Start the development server**
```bash
npm run dev
```

The frontend will be available at `http://localhost:3000`

## Database Schema

### Conversations Table
- `id`: Primary key
- `title`: Conversation title
- `user`: Foreign key to User
- `created_at`: Creation timestamp
- `updated_at`: Last update timestamp
- `is_active`: Boolean (active/ended)
- `summary`: AI-generated summary (text)
- `metadata`: JSON field for additional data

### Messages Table
- `id`: Primary key
- `conversation`: Foreign key to Conversation
- `role`: 'user', 'assistant', or 'system'
- `content`: Message content (text)
- `created_at`: Creation timestamp
- `metadata`: JSON field for additional data

### ConversationAnalysis Table
- `id`: Primary key
- `conversation`: OneToOne relation to Conversation
- `key_topics`: JSON array of topics
- `sentiment`: JSON object with label and score
- `action_items`: JSON array of action items
- `created_at`: Creation timestamp
- `updated_at`: Last update timestamp

### ConversationEmbedding Table
- `id`: Primary key
- `conversation`: OneToOne relation to Conversation
- `embedding`: JSON array (vector embedding)
- `embedding_model`: Model name used
- `created_at`: Creation timestamp
- `updated_at`: Last update timestamp

## API Endpoints

### Authentication
- `POST /api/auth/token/` - Obtain JWT token
- `POST /api/auth/token/refresh/` - Refresh JWT token
- `POST /api/auth/token/verify/` - Verify JWT token
- `POST /api/auth/register/` - Register new user

### Conversations
- `GET /api/conversations/` - List all conversations
- `POST /api/conversations/` - Create new conversation
- `GET /api/conversations/{id}/` - Get conversation details
- `POST /api/conversations/{id}/end/` - End conversation and generate summary
- `GET /api/conversations/{id}/suggestions/` - Get similar conversations

### Messages
- `GET /api/conversations/{id}/messages/` - Get messages in conversation
- `POST /api/conversations/{id}/messages/` - Send message (supports `?stream=true`)

### Query
- `POST /api/query/` - Query past conversations with semantic search

### API Documentation
- OpenAPI schema available at `/api/schema/`
- Swagger UI available at `/api/schema/swagger-ui/`
- ReDoc available at `/api/schema/redoc/`

## Usage Examples

### Starting a New Conversation
1. Click "New Chat" button in the sidebar
2. Enter a title for your conversation
3. Start chatting with the AI

### Ending a Conversation
1. Click "End Conversation" button above the input field
2. Confirm the action
3. View the generated summary at the top of the chat

### Querying Past Conversations
1. Navigate to "Intelligence" page
2. Enter a natural language query (e.g., "What did I discuss about travel?")
3. View AI-generated answer with relevant conversations

### Using Semantic Search
The query endpoint automatically uses semantic search when enabled. It:
- Generates embeddings for conversations
- Finds similar conversations based on meaning
- Returns results with similarity scores

## Testing

### Test with curl

**Authenticate:**
```bash
curl -X POST http://localhost:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"username": "testuser", "password": "yourpassword"}'
```

**Create conversation:**
```bash
curl -X POST http://localhost:8000/api/conversations/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title": "Test Conversation"}'
```

**Send message:**
```bash
curl -X POST http://localhost:8000/api/conversations/1/messages/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"content": "Hello, how are you?"}'
```

**End conversation:**
```bash
curl -X POST http://localhost:8000/api/conversations/1/end/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json"
```

**Query conversations:**
```bash
curl -X POST http://localhost:8000/api/query/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query": "What did I discuss about AI?", "limit": 5}'
```

## Project Structure

```
chat-summarizer/
├── backend/
│   ├── backend/          # Django project settings
│   │   ├── settings.py
│   │   ├── urls.py
│   │   └── wsgi.py
│   ├── chat/              # Main app
│   │   ├── models.py      # Database models
│   │   ├── views.py       # API views
│   │   ├── serializers.py # DRF serializers
│   │   ├── ai_service.py  # AI integration
│   │   ├── embedding_service.py  # Semantic search
│   │   ├── urls.py        # URL routing
│   │   └── migrations/    # Database migrations
│   └── manage.py
├── frontend/
│   ├── app/               # Next.js app directory
│   │   ├── dashboard/     # Dashboard pages
│   │   ├── login/         # Login page
│   │   └── layout.tsx
│   ├── src/
│   │   ├── lib/           # API client
│   │   └── context/       # React context
│   └── package.json
├── venv/                  # Python virtual environment
├── requirements.txt        # Python dependencies
└── README.md              # This file
```

## Configuration

### AI Integration Options

**Option 1: OpenRouter (Recommended for production)**
```env
USE_LOCAL_LLM=False
OPENROUTER_API_KEY=your-api-key
```

**Option 2: LM Studio (Local, no API key needed)**
```env
USE_LOCAL_LLM=True
LM_STUDIO_URL=http://localhost:1234/v1
```

### Environment Variables

Create a `.env` file in the project root with the following variables:
- `DB_NAME`: PostgreSQL database name
- `DB_USER`: PostgreSQL username
- `DB_PASSWORD`: PostgreSQL password
- `DB_HOST`: Database host (default: localhost)
- `DB_PORT`: Database port (default: 5432)
- `SECRET_KEY`: Django secret key
- `DEBUG`: Debug mode (True/False)
- `ALLOWED_HOSTS`: Comma-separated list of allowed hosts
- `USE_LOCAL_LLM`: Use local LLM (True/False)
- `OPENROUTER_API_KEY`: OpenRouter API key
- `LM_STUDIO_URL`: LM Studio URL (if using local LLM)

## Deployment

### Backend Deployment
1. Set `DEBUG=False` in production
2. Configure proper `ALLOWED_HOSTS`
3. Set up PostgreSQL database
4. Run `python manage.py collectstatic`
5. Use a production WSGI server (e.g., Gunicorn)

### Frontend Deployment
1. Build the application: `npm run build`
2. Start production server: `npm start`
3. Or deploy to Vercel/Netlify

## API Documentation

The API documentation is available via OpenAPI/Swagger:

- **Swagger UI**: `http://localhost:8000/api/schema/swagger-ui/`
- **ReDoc**: `http://localhost:8000/api/schema/redoc/`
- **OpenAPI Schema**: `http://localhost:8000/api/schema/`

All endpoints are documented with request/response schemas, authentication requirements, and examples.

## Screenshots

> **Note**: Screenshots should be added here showing:
> - Login page
> - Chat interface with conversation
> - Intelligence page with query results
> - Conversation list with search

## Architecture Diagram

> **Note**: Architecture diagram should be added here showing:
> - Conversation storage flow
> - Message processing flow
> - Embedding generation flow
> - Query and semantic search flow

### High-Level Architecture

```
User → Frontend (Next.js) → Backend API (Django) → PostgreSQL
                                    ↓
                            AI Service (OpenRouter/LM Studio)
                                    ↓
                            Embedding Service
                                    ↓
                            Vector Search & Analysis
```

## Sample Data

### Sample Conversation Example

**Conversation Title**: "Planning a Trip to Japan"

**Messages**:
- User: "I'm planning a trip to Japan. What are the best cities to visit?"
- Assistant: "Japan offers many amazing cities. Popular destinations include Tokyo, Kyoto, Osaka, and Hiroshima..."
- User: "What's the best time to visit?"
- Assistant: "The best times are spring (March-May) for cherry blossoms or autumn (September-November) for fall colors..."

**Generated Summary**: "The conversation covered travel planning for Japan, discussing best cities to visit including Tokyo, Kyoto, Osaka, and Hiroshima. The user inquired about the best time to visit, and recommendations were provided for spring (cherry blossoms) and autumn (fall colors) seasons."

**Analysis**:
- Key Topics: ["Japan travel", "Tourism", "Seasonal travel"]
- Sentiment: {"label": "positive", "score": 0.85}
- Action Items: ["Research flights to Japan", "Plan itinerary for Tokyo and Kyoto"]

### Sample Query Example

**Query**: "What did I discuss about travel last week?"

**AI Response**: "You discussed travel planning for Japan, including recommendations for cities like Tokyo, Kyoto, and Osaka. The conversation also covered the best times to visit, with suggestions for spring and autumn seasons."

**Relevant Conversations**:
- "Planning a Trip to Japan" (similarity: 92%)
- "European Travel Ideas" (similarity: 45%)

To test the application, you can:
1. Create a user account via registration
2. Start conversations and send messages
3. End conversations to generate summaries
4. Query past conversations using the Intelligence page

## Troubleshooting

### Backend Issues
- **Database connection error**: Check PostgreSQL is running and credentials are correct
- **Migration errors**: Run `python manage.py makemigrations` then `python manage.py migrate`
- **AI API errors**: Verify API keys are set correctly in `.env`

### Frontend Issues
- **API connection error**: Ensure backend is running on port 8000
- **Authentication errors**: Check token is being stored in localStorage
- **Build errors**: Clear `.next` folder and `node_modules`, then reinstall


