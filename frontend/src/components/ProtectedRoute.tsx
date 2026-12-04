import React, { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { AuthPage } from './AuthPage';
import { LandingPage } from './LandingPage';
import { MistyBotanicalBackdrop } from './AureliaBackdrops';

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
      <div className="min-h-screen w-full relative overflow-hidden bg-white flex items-center justify-center p-6 font-aurelia-body">
        <MistyBotanicalBackdrop />
        <div className="relative z-10 bg-white/95 backdrop-blur-md border border-[#C2C8BD]/60 rounded-[24px] px-8 py-6 shadow-xl flex items-center gap-3 text-[#1A1C19]">
          <Loader2 className="w-5 h-5 animate-spin text-[#42643F]" />
          <span className="text-sm font-semibold">Verifying your Avarice session...</span>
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
