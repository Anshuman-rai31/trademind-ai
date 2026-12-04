import React, { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { AuthPage } from './AuthPage';
import { LandingPage } from './LandingPage';

interface ProtectedRouteProps {
  children: React.ReactNode;
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ children }) => {
  const { isAuthenticated, loading } = useAuth();
  const [unauthView, setUnauthView] = useState<'landing' | 'login' | 'register'>('landing');

  useEffect(() => {
    if (!isAuthenticated) {
      setUnauthView('landing');
    }
  }, [isAuthenticated]);

  if (loading) {
    return (
      <div className="min-h-screen w-full bg-[#518f9e] flex items-center justify-center p-6">
        <div className="bg-white rounded-3xl px-8 py-6 shadow-2xl flex items-center gap-3 text-slate-800">
          <Loader2 className="w-5 h-5 animate-spin text-slate-900" />
          <span className="text-sm font-semibold">Verifying your TradeMind session...</span>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    if (unauthView === 'landing') {
      return (
        <LandingPage
          onLoginClick={() => setUnauthView('login')}
          onRegisterClick={() => setUnauthView('register')}
        />
      );
    }

    return (
      <AuthPage
        initialMode={unauthView}
        onBackToLanding={() => setUnauthView('landing')}
      />
    );
  }

  return <>{children}</>;
};
