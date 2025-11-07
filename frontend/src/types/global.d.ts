// This file ensures TypeScript understands the @/ alias
declare module '@/context/AuthContext' {
  import { AuthContextType } from '../../src/context/AuthContext';
  export const useAuth: () => AuthContextType;
}
