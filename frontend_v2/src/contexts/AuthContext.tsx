/**
 * Authentication Context
 *
 * Manages auth state with cookie-based sessions (no localStorage tokens).
 * Pattern matches v1 frontend for consistency.
 *
 * V2 Changes:
 * - Email-only authentication (no username)
 * - Login uses email instead of username
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react';
import { API_ENDPOINTS } from '@/lib/constants';

// =============================================================================
// Types
// =============================================================================

export interface User {
  id: string;
  email: string;
  isAdmin: boolean;
  mustChangePassword: boolean;
  createdAt: string;
}

interface AuthContextType {
  isAuthenticated: boolean;
  isAdmin: boolean;
  user: User | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  refetchUser: () => Promise<void>;
}

// =============================================================================
// Context
// =============================================================================

const AuthContext = createContext<AuthContextType | undefined>(undefined);

// =============================================================================
// Provider
// =============================================================================

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const isAuthenticated = user !== null;
  const isAdmin = user?.isAdmin ?? false;

  // Check for existing session on mount
  useEffect(() => {
    const checkSession = async () => {
      try {
        const response = await fetch(API_ENDPOINTS.AUTH.ME, {
          credentials: 'include',
        });

        if (response.ok) {
          const data = await response.json();
          if (data.status === 'success' && data.data) {
            setUser({
              id: data.data.user_id,
              email: data.data.email,
              isAdmin: data.data.is_admin ?? false,
              mustChangePassword: data.data.must_change_password ?? false,
              createdAt: data.data.created_at,
            });
          }
        }
      } catch (error) {
        console.error('Session check failed:', error);
      } finally {
        setIsLoading(false);
      }
    };

    checkSession();
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const response = await fetch(API_ENDPOINTS.AUTH.LOGIN, {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ email, password }),
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.message || 'Login failed');
    }

    if (data.status === 'success' && data.data) {
      setUser({
        id: data.data.user_id,
        email: data.data.email,
        isAdmin: data.data.is_admin ?? false,
        mustChangePassword: data.data.must_change_password ?? false,
        createdAt: data.data.created_at,
      });
    } else {
      throw new Error(data.message || 'Login failed');
    }
  }, []);

  const refetchUser = useCallback(async () => {
    try {
      const response = await fetch(API_ENDPOINTS.AUTH.ME, {
        credentials: 'include',
      });

      if (response.ok) {
        const data = await response.json();
        if (data.status === 'success' && data.data) {
          setUser((prevUser) => ({
            id: data.data.user_id,
            email: data.data.email,
            isAdmin: data.data.is_admin ?? false,
            mustChangePassword: data.data.must_change_password ?? false,
            createdAt: prevUser?.createdAt ?? data.data.created_at,
          }));
        }
      }
    } catch (error) {
      console.error('Failed to refetch user:', error);
    }
  }, []);

  const logout = useCallback(async () => {
    try {
      await fetch(API_ENDPOINTS.AUTH.LOGOUT, {
        method: 'POST',
        credentials: 'include',
      });
    } catch (error) {
      console.error('Logout request failed:', error);
    } finally {
      setUser(null);
    }
  }, []);

  const register = useCallback(async (email: string, password: string) => {
    const response = await fetch(API_ENDPOINTS.AUTH.REGISTER, {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ email, password }),
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.message || 'Registration failed');
    }

    // Auto-login after registration
    await login(email, password);
  }, [login]);

  return (
    <AuthContext.Provider
      value={{
        isAuthenticated,
        isAdmin,
        user,
        isLoading,
        login,
        logout,
        register,
        refetchUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

// =============================================================================
// Hook
// =============================================================================

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
