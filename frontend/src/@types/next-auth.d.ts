// Type declarations for @/ alias
declare module '@/context/AuthContext' {
  import { AuthContextType } from '../../src/context/AuthContext';
  export const useAuth: () => AuthContextType;
  export const AuthProvider: React.FC<{ children: React.ReactNode }>;
}
