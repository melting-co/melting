export interface AdminUser {
  id: string;
  username: string;
  email: string;
  is_active: boolean;
  is_admin: boolean;
  created_at: string | null;
  last_login: string | null;
}

export interface AdminUserDetails extends AdminUser {
  must_change_password: boolean;
  failed_login_attempts: number;
  locked_until: string | null;
  updated_at: string | null;
}

export interface UpdateUserRequest {
  is_active?: boolean;
  is_admin?: boolean;
}
