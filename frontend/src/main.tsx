import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { AuthProvider } from '@/contexts/AuthContext';
import { ToastProvider } from '@/contexts/ToastContext';
import { ProfileStatusProvider } from '@/contexts/ProfileStatusContext';
import { App } from '@/app/App';
import './index.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <ProfileStatusProvider>
          <ToastProvider>
            <App />
          </ToastProvider>
        </ProfileStatusProvider>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>
);
