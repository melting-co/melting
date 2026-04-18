/** Shared API response type used across all hooks and contexts. */
export interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}
