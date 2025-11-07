'use client';

import { useState, useRef, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { chatAPI } from '@/lib/api';
// Removed unused import

interface ApiResponse {
  user_message: {
    id: string;
    content: string;
    role: string;
    created_at: string;
  };
  ai_message: {
    id: string;
    content: string;
    role: string;
    created_at: string;
  };
  conversation?: {
    id: number;
    title: string;
  };
}

type Message = {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  created_at: string;
};

type Conversation = {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
  messages: Message[];
};

function ChatPage() {
  const [message, setMessage] = useState('');
  const [currentConversation, setCurrentConversation] = useState<{ id: number; title: string; is_active?: boolean } | null>(null);
  const [isLoadingResponse, setIsLoadingResponse] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const [chatTitle, setChatTitle] = useState('New Chat');
  const [searchQuery, setSearchQuery] = useState('');
  const [conversationSummary, setConversationSummary] = useState<string | null>(null);
  const [isEndingConversation, setIsEndingConversation] = useState(false);
  const [isExporting, setIsExporting] = useState(false);
  const [showExportMenu, setShowExportMenu] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const exportMenuRef = useRef<HTMLDivElement>(null);
  const queryClient = useQueryClient();

  const promptForChatName = (): Promise<string> => {
    return new Promise((resolve) => {
      const title = window.prompt('Enter a name for this chat:', 'New Chat');
      resolve(title || 'New Chat');
    });
  };

  // Create a new message mutation
  const { mutate: sendMessage } = useMutation<ApiResponse, Error, string>({
    mutationFn: async (content: string): Promise<ApiResponse> => {
      if (currentConversation === null) {
        // Create a new conversation with the message
        await createConversation(content);
        // The actual message sending is now handled in createConversation
        return {
          user_message: {
            id: `temp-${Date.now()}`,
            content,
            role: 'user',
            created_at: new Date().toISOString()
          },
          ai_message: {
            id: `temp-ai-${Date.now()}`,
            content: '',
            role: 'assistant',
            created_at: new Date().toISOString()
          }
        };
      } else {
        // Send message to existing conversation
        const response = await chatAPI.sendMessage(currentConversation.id, content);
        return {
          user_message: {
            id: `temp-${Date.now()}`,
            content,
            role: 'user',
            created_at: new Date().toISOString()
          },
          ai_message: response.ai_message
        };
      }
    },
    onMutate: async (content: string) => {
      // Optimistically update the UI
      const userMessage: Message = {
        id: `temp-${Date.now()}`,
        role: 'user',
        content,
        created_at: new Date().toISOString()
      };
      
      setMessages(prev => [...prev, userMessage]);
      setMessage('');
      setIsLoadingResponse(true);
      
      // Return a context object with the optimistic message
      return { userMessage };
    },
    onSuccess: (responseData: ApiResponse) => {
      try {
        console.log('API Response:', responseData); // Debug log
        
        // The backend returns the AI message in responseData.ai_message
        const aiMessage = responseData.ai_message;
        
        if (!aiMessage) {
          throw new Error('No AI message in response');
        }
        
        const assistantMessage: Message = {
          id: aiMessage.id || `msg-${Date.now()}`,
          role: 'assistant',
          content: aiMessage.content,
          created_at: aiMessage.created_at || new Date().toISOString()
        };
        
        console.log('Processed message:', assistantMessage); // Debug log
        
        // Update the messages with the server's response
        setMessages(prev => [...prev, assistantMessage]);
        
        // If this was a new conversation, update the current conversation
        if (responseData.conversation) {
          queryClient.invalidateQueries({ queryKey: ['conversations'] });
        }
      } catch (error) {
        console.error('Error processing response:', error);
        // Add an error message to the chat
        setMessages(prev => [...prev, {
          id: `error-${Date.now()}`,
          role: 'system',
          content: 'Sorry, there was an error processing the response.',
          created_at: new Date().toISOString()
        }]);
      }
    },
    onError: (error) => {
      console.error('Error sending message:', error);
      // Show error message to user
      setMessages(prev => [...prev, {
        id: `error-${Date.now()}`,
        role: 'system',
        content: 'Sorry, there was an error sending your message. Please try again.',
        created_at: new Date().toISOString()
      }]);
    },
    onSettled: () => {
      setIsLoadingResponse(false);
    }
  });
  
  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!message.trim() || isLoadingResponse) return;
    
    try {
      await sendMessage(message);
    } catch (error) {
      console.error('Error in handleSendMessage:', error);
    }
  };

  // Debug log for auth token
  useEffect(() => {
    const token = localStorage.getItem('access_token');
    console.log('Auth token exists:', !!token);
    console.log('Auth token:', token);
  }, []);

  // Fetch conversations with proper TypeScript types

  // Create a new conversation
  const { mutate: createConversation } = useMutation({
    mutationFn: async (initialMessage: string = '') => {
      const title = await promptForChatName();
      const newConversation = await chatAPI.createConversation(title);
      
      // If there's an initial message, send it after creating the conversation
      if (initialMessage) {
        await chatAPI.sendMessage(newConversation.id, initialMessage);
      }
      
      return { ...newConversation, messages: [] } as Conversation;
    },
    onSuccess: (data: Conversation) => {
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
      setCurrentConversation({ id: data.id, title: data.title });
      setChatTitle(data.title);
      setMessages(data.messages || []);
    },
  });

  // Auto-scroll to the bottom of the messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Close export menu when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (showExportMenu && exportMenuRef.current && !exportMenuRef.current.contains(event.target as Node)) {
        setShowExportMenu(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [showExportMenu]);

  // Load conversations on mount
  const { data: conversations = [], isLoading: isLoadingConversations } = useQuery<Conversation[]>({
    queryKey: ['conversations'],
    queryFn: async () => {
      const data = await chatAPI.getConversations();
      return Array.isArray(data) ? data : [];
    },
  });

  // Filter conversations based on search query
  const filteredConversations = conversations.filter((conv: Conversation) => {
    if (!searchQuery.trim()) return true;
    const query = searchQuery.toLowerCase();
    const title = (conv.title || '').toLowerCase();
    const date = new Date(conv.updated_at).toLocaleDateString().toLowerCase();
    return title.includes(query) || date.includes(query);
  });

  // Use the messages state for rendering
  const displayMessages = messages.length > 0 ? messages : [];
  
  // Handle conversation selection
  const handleSelectConversation = async (conversation: { id: number; title: string; is_active?: boolean }) => {
    setCurrentConversation(conversation);
    setChatTitle(conversation.title);
    setConversationSummary(null);
    setIsLoadingResponse(true);
    try {
      // Load full conversation details
      const convData = await chatAPI.getConversation(conversation.id);
      setCurrentConversation({ id: convData.id, title: convData.title, is_active: convData.is_active });
      setConversationSummary(convData.summary || null);
      // Load messages for the selected conversation
      const messages = await chatAPI.getMessages(conversation.id);
      setMessages(messages);
    } catch (error) {
      console.error('Error loading messages:', error);
      setMessages([]);
    } finally {
      setIsLoadingResponse(false);
    }
  };

  // End conversation mutation
  const { mutate: endConversation } = useMutation({
    mutationFn: async (conversationId: number) => {
      return await chatAPI.endConversation(conversationId);
    },
    onSuccess: (data) => {
      // Update conversation state
      if (currentConversation) {
        setCurrentConversation({ ...currentConversation, is_active: false });
      }
      // Set the summary
      setConversationSummary(data.summary || null);
      // Refresh conversations list
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
    },
    onError: (error) => {
      console.error('Error ending conversation:', error);
      alert('Failed to end conversation. Please try again.');
    },
    onSettled: () => {
      setIsEndingConversation(false);
    },
  });

  const handleEndConversation = () => {
    if (!currentConversation || !currentConversation.is_active) return;
    
    if (window.confirm('Are you sure you want to end this conversation? A summary will be generated.')) {
      setIsEndingConversation(true);
      endConversation(currentConversation.id);
    }
  };

  const handleExport = async (format: 'json' | 'markdown' | 'pdf') => {
    if (!currentConversation) return;
    
    setIsExporting(true);
    setShowExportMenu(false);
    
    try {
      const blob = await chatAPI.exportConversation(currentConversation.id, format);
      
      // Check if blob is valid
      if (!blob || blob.size === 0) {
        throw new Error('Empty response from server');
      }
      
      // Create download link
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      
      const extension = format === 'pdf' ? 'pdf' : format === 'markdown' ? 'md' : 'json';
      // Sanitize filename
      const safeTitle = (currentConversation.title || 'untitled')
        .replace(/[^a-z0-9]/gi, '_')
        .substring(0, 50);
      const filename = `conversation_${currentConversation.id}_${safeTitle}.${extension}`;
      a.download = filename;
      
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
    } catch (error: any) {
      console.error('Error exporting conversation:', error);
      const errorMessage = error?.response?.data?.detail || error?.message || 'Failed to export conversation. Please try again.';
      alert(`Export Error: ${errorMessage}`);
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div className="flex flex-1 bg-white dark:bg-gray-900 rounded-lg shadow overflow-hidden">
      {/* Sidebar */}
      <div className="w-64 border-r border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 flex flex-col h-[calc(100vh-8rem)]">
        <div className="p-4 border-b border-gray-200 dark:border-gray-700 space-y-3">
          <button
            onClick={() => createConversation('')}
            className="w-full bg-gradient-to-r from-teal-500 to-pink-500 text-white py-2.5 px-4 rounded-md text-sm font-medium hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-teal-500 transition-all duration-200 shadow-sm"
          >
            New Chat
          </button>
          {/* Search Bar */}
          <div className="relative">
            <input
              type="text"
              placeholder="Search conversations..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2 text-sm border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-white placeholder-gray-400 dark:placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-teal-500 focus:border-transparent"
            />
            <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
              <svg
                className="h-5 w-5 text-gray-400 dark:text-gray-500"
                xmlns="http://www.w3.org/2000/svg"
                viewBox="0 0 20 20"
                fill="currentColor"
              >
                <path
                  fillRule="evenodd"
                  d="M8 4a4 4 0 100 8 4 4 0 000-8zM2 8a6 6 0 1110.89 3.476l4.817 4.817a1 1 0 01-1.414 1.414l-4.816-4.816A6 6 0 012 8z"
                  clipRule="evenodd"
                />
              </svg>
            </div>
            {searchQuery && (
              <button
                onClick={() => setSearchQuery('')}
                className="absolute inset-y-0 right-0 pr-3 flex items-center"
              >
                <svg
                  className="h-5 w-5 text-gray-400 dark:text-gray-500 hover:text-gray-600 dark:hover:text-gray-300"
                  xmlns="http://www.w3.org/2000/svg"
                  viewBox="0 0 20 20"
                  fill="currentColor"
                >
                  <path
                    fillRule="evenodd"
                    d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z"
                    clipRule="evenodd"
                  />
                </svg>
              </button>
            )}
          </div>
        </div>
        <div className="flex-1 overflow-y-auto">
          {isLoadingConversations ? (
            <div className="flex justify-center items-center p-4">
              <div className="animate-spin rounded-full h-6 w-6 border-t-2 border-b-2 border-indigo-500 dark:border-gray-600"></div>
            </div>
          ) : filteredConversations.length === 0 ? (
            <div className="p-4 text-gray-500 dark:text-gray-400 text-sm text-center">
              {searchQuery ? (
                <>
                  No conversations found matching &quot;{searchQuery}&quot;
                  <button
                    onClick={() => setSearchQuery('')}
                    className="mt-2 text-teal-600 dark:text-teal-400 hover:underline"
                  >
                    Clear search
                  </button>
                </>
              ) : (
                'No conversations yet. Create one to get started!'
              )}
            </div>
          ) : (
            <div className="space-y-2">
              {filteredConversations.map((conv: Conversation) => (
                <div key={conv.id} className="border-b border-gray-200 dark:border-gray-700">
                  <div 
                    onClick={() => handleSelectConversation({ id: conv.id, title: conv.title, is_active: conv.is_active })}
                    className={`p-4 cursor-pointer hover:bg-gray-100 dark:hover:bg-gray-700 ${
                      currentConversation?.id === conv.id ? 'bg-indigo-50 dark:bg-gray-700 border-l-4 border-indigo-600' : ''
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex-1">
                        <div className="text-sm font-medium text-gray-900 dark:text-white truncate" title={conv.title}>
                          {conv.title}
                        </div>
                        <div className="text-xs text-gray-500 dark:text-gray-400">
                          {new Date(conv.updated_at).toLocaleDateString()}
                        </div>
                      </div>
                      {conv.is_active === false && (
                        <span className="ml-2 px-2 py-0.5 text-xs rounded-full bg-gray-200 dark:bg-gray-700 text-gray-600 dark:text-gray-400">
                          Ended
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Chat area */}
      <div className="flex-1 flex flex-col h-[calc(100vh-8rem)] bg-white dark:bg-gray-900">
        {/* Summary Display - Prominent at top */}
        {conversationSummary && (
          <div className="mx-4 mt-4 mb-2 p-4 bg-gradient-to-r from-teal-50 to-pink-50 dark:from-gray-800 dark:to-gray-700 rounded-xl border-2 border-teal-300 dark:border-teal-600 shadow-md">
            <div className="flex items-start">
              <div className="w-10 h-10 rounded-lg bg-gradient-to-r from-teal-500 to-pink-500 flex items-center justify-center mr-3 flex-shrink-0">
                <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                </svg>
              </div>
              <div className="flex-1">
                <h3 className="text-base font-bold text-gray-900 dark:text-white mb-2 flex items-center">
                  <span className="bg-gradient-to-r from-teal-600 to-pink-600 bg-clip-text text-transparent">Conversation Summary</span>
                  {currentConversation?.is_active === false && (
                    <span className="ml-2 px-2 py-0.5 text-xs rounded-full bg-orange-100 dark:bg-orange-900/30 text-orange-700 dark:text-orange-400">
                      Ended
                    </span>
                  )}
                </h3>
                <p className="text-sm text-gray-700 dark:text-gray-300 whitespace-pre-wrap leading-relaxed">{conversationSummary}</p>
              </div>
            </div>
          </div>
        )}

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {displayMessages.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-full">
              <h2 className="text-xl font-semibold mb-2 bg-gradient-to-r from-teal-500 to-pink-500 bg-clip-text text-transparent">
                {chatTitle}
              </h2>
              <p className="text-gray-500">
                <span className="bg-gradient-to-r from-teal-500 to-pink-500 bg-clip-text text-transparent font-medium">
                  Start a new conversation
                </span>
              </p>
            </div>
          ) : (
            displayMessages.map((msg) => (
              <div 
                key={msg.id} 
                className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div 
                  className={`max-w-3/4 rounded-lg p-4 text-white ${
                    msg.role === 'user' 
                      ? 'bg-purple-500' 
                      : 'bg-pink-500'
                  }`}
                >
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                  <p className="text-xs text-white text-opacity-80 mt-1">
                    {new Date(msg.created_at).toLocaleTimeString()}
                  </p>
                </div>
              </div>
            ))
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Input area */}
        <div className="border-t border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800">
          {/* Action buttons - above input field */}
          {currentConversation && (
            <div className="px-4 pt-3 pb-2 flex justify-end gap-2">
              {/* Export button with dropdown */}
              <div className="relative" ref={exportMenuRef}>
                <button
                  onClick={() => setShowExportMenu(!showExportMenu)}
                  disabled={isExporting}
                  className={`px-3 py-1.5 rounded-md text-xs font-medium transition-all duration-200 ${
                    isExporting
                      ? 'bg-gray-400 cursor-not-allowed text-white'
                      : 'bg-gradient-to-r from-teal-500 to-pink-500 text-white hover:opacity-90 shadow-sm hover:shadow'
                  } focus:outline-none focus:ring-2 focus:ring-offset-1 focus:ring-teal-500`}
                >
                  {isExporting ? (
                    <div className="flex items-center">
                      <svg className="animate-spin -ml-1 mr-1.5 h-3 w-3 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                      </svg>
                      Exporting...
                    </div>
                  ) : (
                    <div className="flex items-center">
                      <svg className="w-3 h-3 mr-1.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                      </svg>
                      Export
                    </div>
                  )}
                </button>
                {showExportMenu && !isExporting && (
                  <div className="absolute right-0 mt-2 w-56 rounded-lg shadow-xl bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 z-50 overflow-hidden">
                    <div className="py-1" role="menu">
                      <button
                        onClick={() => handleExport('json')}
                        className="block w-full text-left px-4 py-3 text-sm font-medium text-gray-700 dark:text-gray-300 hover:bg-teal-50 dark:hover:bg-gray-700 transition-colors duration-150"
                        role="menuitem"
                      >
                        <div className="flex items-center">
                          <svg className="w-5 h-5 mr-3 text-teal-600 dark:text-teal-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                          </svg>
                          <span>Export as JSON</span>
                        </div>
                      </button>
                      <div className="border-t border-gray-200 dark:border-gray-700"></div>
                      <button
                        onClick={() => handleExport('markdown')}
                        className="block w-full text-left px-4 py-3 text-sm font-medium text-gray-700 dark:text-gray-300 hover:bg-pink-50 dark:hover:bg-gray-700 transition-colors duration-150"
                        role="menuitem"
                      >
                        <div className="flex items-center">
                          <svg className="w-5 h-5 mr-3 text-pink-600 dark:text-pink-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                          </svg>
                          <span>Export as Markdown</span>
                        </div>
                      </button>
                      <div className="border-t border-gray-200 dark:border-gray-700"></div>
                      <button
                        onClick={() => handleExport('pdf')}
                        className="block w-full text-left px-4 py-3 text-sm font-medium text-gray-700 dark:text-gray-300 hover:bg-red-50 dark:hover:bg-gray-700 transition-colors duration-150"
                        role="menuitem"
                      >
                        <div className="flex items-center">
                          <svg className="w-5 h-5 mr-3 text-red-600 dark:text-red-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z" />
                          </svg>
                          <span>Export as PDF</span>
                        </div>
                      </button>
                    </div>
                  </div>
                )}
              </div>
              {/* End Conversation button */}
              {currentConversation.is_active !== false && (
                <button
                  onClick={handleEndConversation}
                  disabled={isEndingConversation}
                  className={`px-3 py-1.5 rounded-md text-xs font-medium transition-all duration-200 ${
                    isEndingConversation
                      ? 'bg-gray-400 cursor-not-allowed text-white'
                      : 'bg-gradient-to-r from-orange-500 to-red-500 text-white hover:opacity-90 shadow-sm hover:shadow'
                  } focus:outline-none focus:ring-2 focus:ring-offset-1 focus:ring-orange-500`}
                >
                  {isEndingConversation ? (
                    <div className="flex items-center">
                      <svg className="animate-spin -ml-1 mr-1.5 h-3 w-3 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                      </svg>
                      Ending...
                    </div>
                  ) : (
                    <div className="flex items-center">
                      <svg className="w-3 h-3 mr-1.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                      </svg>
                      End Conversation
                    </div>
                  )}
                </button>
              )}
            </div>
          )}
          <form onSubmit={handleSendMessage} className="p-4">
            <div className="flex items-center">
              <input
                type="text"
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder={currentConversation?.is_active === false ? "This conversation has ended" : "Type your message..."}
                className="flex-1 border border-gray-300 dark:border-gray-600 rounded-lg px-4 py-2 text-black dark:text-white bg-white dark:bg-gray-700 focus:outline-none focus:ring-2 focus:ring-indigo-500 mr-2 disabled:opacity-50 disabled:cursor-not-allowed"
                disabled={isLoadingResponse || currentConversation?.is_active === false}
              />
              <button
                type="submit"
                disabled={isLoadingResponse || !message.trim() || currentConversation?.is_active === false}
                className={`px-6 py-2.5 rounded-lg focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-teal-500 transition-all duration-200 ${
                  isLoadingResponse || !message.trim() || currentConversation?.is_active === false
                    ? 'bg-gray-400 cursor-not-allowed text-white'
                    : 'bg-gradient-to-r from-teal-500 to-pink-500 text-white hover:opacity-90 shadow-md'
                }`}
              >
              {isLoadingResponse ? (
                <div className="flex items-center">
                  <svg className="animate-spin -ml-1 mr-2 h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                  </svg>
                  Sending...
                </div>
              ) : 'Send'}
            </button>
          </div>
        </form>
        </div>
      </div>
    </div>
  );
}

export default ChatPage;
