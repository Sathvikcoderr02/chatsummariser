'use client';

import { createContext, useContext, useEffect, useState, type ReactNode, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import { authAPI } from '../lib/api';

declare global {
  interface Window {
    localStorage: Storage;
  }
}

interface AuthContextType {
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const router = useRouter();

  const login = useCallback(async (username: string, password: string) => {
    try {
      const data = await authAPI.login(username, password);
      if (typeof window !== 'undefined') {
        localStorage.setItem('access_token', data.access);
        localStorage.setItem('refresh_token', data.refresh);
        setIsAuthenticated(true);
        window.location.href = '/dashboard';
      }
    } catch (error) {
      console.error('Login failed:', error);
      throw new Error('Login failed. Please check your credentials and try again.');
    }
  }, []);

  const logout = useCallback(() => {
    if (typeof window !== 'undefined') {
      localStorage.removeItem('access_token');
      localStorage.removeItem('refresh_token');
      setIsAuthenticated(false);
      router.push('/login');
    }
  }, [router]);

  useEffect(() => {
    const checkAuth = async () => {
      if (typeof window === 'undefined') {
        setIsLoading(false);
        return;
      }

      const accessToken = localStorage.getItem('access_token');
      
      if (!accessToken) {
        setIsLoading(false);
        return;
      }

      try {
        // Only verify token if we have one
        if (accessToken) {
          await authAPI.verifyToken(accessToken);
          setIsAuthenticated(true);
        }
      } catch (err) {
        console.log('Token verification failed, attempting refresh...', err);
        try {
          const refreshToken = localStorage.getItem('refresh_token');
          if (refreshToken) {
            const data = await authAPI.refreshToken(refreshToken);
            localStorage.setItem('access_token', data.access);
            if (data.refresh) {
              localStorage.setItem('refresh_token', data.refresh);
            }
            setIsAuthenticated(true);
          } else {
            console.log('No refresh token available');
            throw new Error('No refresh token available');
          }
        } catch (refreshError) {
          console.log('Token refresh failed, logging out...', refreshError);
          localStorage.removeItem('access_token');
          localStorage.removeItem('refresh_token');
          setIsAuthenticated(false);
        }
      } finally {
        setIsLoading(false);
      }
    };

    // Execute the auth check
    checkAuth();
  }, []);

  const value = {
    isAuthenticated,
    isLoading,
    login,
    logout
  };

  return (
    <AuthContext.Provider value={value}>
      {!isLoading && children}
    </AuthContext.Provider>
  );
}

// Export the hook with proper typing
export function useAuth() {
  const context = useContext(AuthContext);
  
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  
  return context;
}
