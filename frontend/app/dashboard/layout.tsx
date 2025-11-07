'use client';

import { useRouter } from 'next/navigation';
import { useAuth } from '@/context/AuthContext';
import { useEffect } from 'react';
import Link from 'next/link';

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { isAuthenticated, isLoading, logout } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.push('/login');
    }
  }, [isAuthenticated, isLoading, router]);

  if (isLoading || !isAuthenticated) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-indigo-500"></div>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100 transition-colors duration-200">
      {/* Fixed header */}
      <nav className="bg-white dark:bg-gray-800 shadow-sm fixed top-0 left-0 right-0 z-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between h-16">
            <div className="flex items-center">
              <div className="flex-shrink-0 flex items-center">
                <div className="relative w-6 h-6 mr-2">
                  <div className="absolute inset-0 bg-gradient-to-r from-teal-500 to-pink-500 rounded-md"></div>
                  <svg 
                    className="relative w-5 h-5 text-white m-0.5" 
                    fill="none" 
                    viewBox="0 0 24 24" 
                    stroke="currentColor"
                  >
                    <path 
                      strokeLinecap="round" 
                      strokeLinejoin="round" 
                      strokeWidth={2} 
                      d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" 
                    />
                  </svg>
                </div>
                <h1 className="text-xl font-bold bg-gradient-to-r from-teal-500 to-pink-500 bg-clip-text text-transparent">
                  AI Chat Portal
                </h1>
              </div>
              <div className="hidden sm:ml-6 sm:flex sm:space-x-2 mt-1">
                <Link 
                  href="/dashboard" 
                  className="text-teal-600 dark:text-teal-400 hover:bg-teal-50 dark:hover:bg-teal-900 px-4 py-2 rounded-md text-sm font-medium transition-colors duration-200"
                >
                  Chat
                </Link>
                <Link 
                  href="/dashboard/intelligence" 
                  className="text-teal-600 dark:text-teal-400 hover:bg-teal-50 dark:hover:bg-teal-900 px-4 py-2 rounded-md text-sm font-medium transition-colors duration-200"
                >
                  Intelligence
                </Link>
                <Link 
                  href="/dashboard/analytics" 
                  className="text-teal-600 dark:text-teal-400 hover:bg-teal-50 dark:hover:bg-teal-900 px-4 py-2 rounded-md text-sm font-medium transition-colors duration-200"
                >
                  Analytics
                </Link>
              </div>
            </div>
            <div className="hidden sm:ml-6 sm:flex sm:items-center">
              <button
                onClick={logout}
                className="text-sm font-medium bg-gradient-to-r from-teal-500 to-pink-500 text-white py-1.5 px-4 rounded-md hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-teal-500 transition-all duration-200 shadow-sm"
              >
                Sign out
              </button>
            </div>
          </div>
        </div>
      </nav>
      
      {/* Main content with padding to account for fixed header */}
      <main className="flex-1 pt-16 pb-6 overflow-y-auto">
        <div className="h-full max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          {children}
        </div>
      </main>
    </div>
  );
}
