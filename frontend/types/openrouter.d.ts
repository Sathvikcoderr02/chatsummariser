declare module '@/lib/openrouter' {
  interface OpenRouterMessage {
    role: 'user' | 'assistant' | 'system';
    content: string;
  }

  interface OpenRouterResponse {
    choices: Array<{
      message: {
        content: string;
      };
    }>;
  }

  export const openrouter: {
    sendMessage(messages: OpenRouterMessage[]): Promise<string>;
  };
}
