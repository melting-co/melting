export interface User {
  id: string;
  username: string;
  email: string;
  isAdmin?: boolean;
}

export interface ApiResponse<T> {
  status: 'success' | 'failed';
  message?: string;
  data?: T;
  error?: string;
}

export interface LoginRequest {
  username: string;
  password: string;
}

export interface LoginResponse {
  user: User;
}
