import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  KeyRound,
  Loader2,
  Lock,
  Mail,
  ShieldCheck,
  User as UserIcon,
  Wallet,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { AlpineValleyBackdrop, MistyBotanicalBackdrop } from './AureliaBackdrops';

type AuthMode = 'login' | 'register' | 'reset';

interface AuthPageProps {
  initialMode?: AuthMode;
  onBackToLanding?: () => void;
}

export const AuthPage: React.FC<AuthPageProps> = ({
  initialMode = 'login',
  onBackToLanding,
}) => {
  const {
    loginWithEmail,
    registerWithEmail,
    loginWithGoogle,
    sendPasswordReset,
    authError,
    clearError,
    isFirebaseConfigured,
  } = useAuth();

  const [mode, setMode] = useState<AuthMode>(initialMode);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);

  useEffect(() => {
    setMode(initialMode);
    setLocalError(null);
    setInfoMessage(null);
    clearError();
  }, [initialMode, clearError]);

  const switchMode = (nextMode: AuthMode) => {
    setMode(nextMode);
    setLocalError(null);
    setInfoMessage(null);
    clearError();
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLocalError(null);
    setInfoMessage(null);
    clearError();

    if (!email.trim()) {
      setLocalError('Please enter your email address.');
      return;
    }

    if (mode === 'reset') {
      setSubmitting(true);
      try {
        await sendPasswordReset(email);
        setInfoMessage('Password reset email sent. Check your inbox for instructions.');
      } catch (err: any) {
        setLocalError(err?.message || 'Unable to send reset email.');
      } finally {
        setSubmitting(false);
      }
      return;
    }

    if (password.length < 6) {
      setLocalError('Password must be at least 6 characters.');
      return;
    }

    if (mode === 'register') {
      if (!name.trim()) {
        setLocalError('Please enter your full name.');
        return;
      }
      if (password !== confirmPassword) {
        setLocalError('Passwords do not match.');
        return;
      }
    }

    setSubmitting(true);
    try {
      if (mode === 'login') {
        await loginWithEmail(email, password);
      } else {
        await registerWithEmail(name, email, password);
      }
    } catch (err: any) {
      setLocalError(err?.message || 'Authentication failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleGoogleSignIn = async () => {
    setLocalError(null);
    setInfoMessage(null);
    clearError();
    setSubmitting(true);
    try {
      await loginWithGoogle();
    } catch (err: any) {
      setLocalError(err?.message || 'Google sign-in failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const displayError = localError || authError;

  return (
    <div className="min-h-screen w-full relative overflow-hidden bg-white text-[#1A1C19] font-aurelia-body antialiased selection:bg-[#D4E4CE] selection:text-[#1A1C19] flex flex-col justify-between p-4 sm:p-6">
      <MistyBotanicalBackdrop />

      {/* Top Minimal Floating Nav */}
      <header className="relative z-10 max-w-5xl w-full mx-auto flex items-center justify-between pt-2">
        <button
          type="button"
          onClick={onBackToLanding}
          className="inline-flex items-center gap-2.5 rounded-full bg-white/90 backdrop-blur-md border border-[#C2C8BD]/55 px-3.5 py-1.5 shadow-sm hover:bg-white transition-colors cursor-pointer"
        >
          <span className="inline-flex items-center justify-center w-7 h-7 rounded-full bg-[#1A1C19] text-white shrink-0">
            <svg className="w-3.5 h-3.5 fill-current" viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 2L14.8 9.2L22 12L14.8 14.8L12 22L9.2 14.8L2 12L9.2 9.2L12 2Z" />
            </svg>
          </span>
          <span className="font-aurelia-display text-[15px] font-semibold tracking-tight text-[#1A1C19]">
            TradeMind
          </span>
        </button>

        {onBackToLanding && (
          <button
            type="button"
            onClick={onBackToLanding}
            className="inline-flex items-center gap-1.5 rounded-full bg-white/90 backdrop-blur-md border border-[#C2C8BD]/55 px-4 py-2 text-[13px] font-medium text-[#424840] hover:text-[#1A1C19] hover:bg-white shadow-sm transition-colors cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Back to Home</span>
          </button>
        )}
      </header>

      {/* Main Split Auth Card */}
      <main className="relative z-10 w-full max-w-4xl mx-auto my-8">
        <div className="rounded-[24px] bg-white/95 backdrop-blur-md border border-[#C2C8BD]/55 shadow-2xl overflow-hidden grid grid-cols-1 md:grid-cols-12">
          {/* Left Scenic Brand Panel */}
          <div className="md:col-span-5 relative p-8 flex flex-col justify-between min-h-[280px] md:min-h-[540px] text-white overflow-hidden">
            <AlpineValleyBackdrop />

            <div className="relative z-10 space-y-3">
              <h1 className="font-aurelia-display text-[28px] sm:text-[32px] leading-[1.15] tracking-[-0.7px] font-semibold text-white">
                {mode === 'login' && 'Welcome back to your portfolio'}
                {mode === 'register' && 'Build your equity workspace'}
                {mode === 'reset' && 'Recover account access'}
              </h1>
              <p className="text-[14px] leading-[22px] text-white/90">
                Track Indian stocks, organize custom baskets, and test portfolio ideas in one clear space.
              </p>
            </div>

            <div className="relative z-10 space-y-2.5 mt-8">
              <div className="rounded-[16px] bg-white/95 backdrop-blur-md border border-white/60 p-3.5 text-[#1A1C19] shadow-lg flex items-center gap-3">
                <span className="inline-flex items-center justify-center w-9 h-9 rounded-full bg-[#D4E4CE] text-[#42643F] shrink-0">
                  <Wallet className="w-4 h-4" />
                </span>
                <div>
                  <div className="text-[13px] font-semibold text-[#1A1C19]">₹1,00,000 Virtual Capital</div>
                  <div className="text-[11px] text-[#424840]">Practice trades risk-free from day one</div>
                </div>
              </div>

              <div className="rounded-[16px] bg-white/95 backdrop-blur-md border border-white/60 p-3.5 text-[#1A1C19] shadow-lg flex items-center gap-3">
                <span className="inline-flex items-center justify-center w-9 h-9 rounded-full bg-[#D4E4CE] text-[#42643F] shrink-0">
                  <ShieldCheck className="w-4 h-4" />
                </span>
                <div>
                  <div className="text-[13px] font-semibold text-[#1A1C19]">Private Account Storage</div>
                  <div className="text-[11px] text-[#424840]">Your buckets and orders stay strictly yours</div>
                </div>
              </div>
            </div>
          </div>

          {/* Right Form Panel */}
          <div className="md:col-span-7 p-6 sm:p-10 flex flex-col justify-center bg-white">
            {/* Mode Switcher Pills for Sign In / Sign Up */}
            {mode !== 'reset' && (
              <div className="inline-flex self-start items-center bg-[#F4F4EE] border border-[#C2C8BD]/60 p-1 rounded-full gap-1 mb-6">
                <button
                  type="button"
                  onClick={() => switchMode('login')}
                  className={`px-4 py-1.5 rounded-full text-[13px] font-medium transition-colors cursor-pointer ${
                    mode === 'login'
                      ? 'bg-white text-[#1A1C19] shadow-xs'
                      : 'text-[#424840] hover:text-[#1A1C19]'
                  }`}
                >
                  Sign in
                </button>
                <button
                  type="button"
                  onClick={() => switchMode('register')}
                  className={`px-4 py-1.5 rounded-full text-[13px] font-medium transition-colors cursor-pointer ${
                    mode === 'register'
                      ? 'bg-white text-[#1A1C19] shadow-xs'
                      : 'text-[#424840] hover:text-[#1A1C19]'
                  }`}
                >
                  Create account
                </button>
              </div>
            )}

            <div className="mb-6">
              <h2 className="font-aurelia-display text-[26px] leading-[32px] tracking-[-0.5px] font-semibold text-[#1A1C19]">
                {mode === 'login' && 'Sign in to TradeMind'}
                {mode === 'register' && 'Create your account'}
                {mode === 'reset' && 'Reset your password'}
              </h2>
              <p className="text-[13px] text-[#424840] mt-1">
                {mode === 'login' && 'Enter your email and password to continue.'}
                {mode === 'register' && 'Register with your email or continue with Google.'}
                {mode === 'reset' && 'Enter your email and we will send you a reset link.'}
              </p>
            </div>

            {!isFirebaseConfigured && (
              <div className="mb-4 p-3 rounded-[14px] bg-amber-50 border border-amber-200 text-amber-800 text-[12px] flex items-start gap-2">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>
                  Authentication service is not configured yet. Please contact your administrator.
                </span>
              </div>
            )}

            {displayError && (
              <div className="mb-4 p-3 rounded-[14px] bg-[#FFDAD6]/60 border border-[#C81E1E]/30 text-[#93000A] text-[12px] flex items-start gap-2">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{displayError}</span>
              </div>
            )}

            {infoMessage && (
              <div className="mb-4 p-3 rounded-[14px] bg-[#D4E4CE]/70 border border-[#42643F]/30 text-[#173717] text-[12px] flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{infoMessage}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === 'register' && (
                <div>
                  <label className="block text-[12px] font-medium text-[#1A1C19] mb-1.5">Full Name</label>
                  <div className="relative">
                    <UserIcon className="w-4 h-4 text-[#73796F] absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="Alex Morgan"
                      className="w-full pl-10 pr-4 py-2.5 rounded-[14px] border border-[#C2C8BD] bg-[#FAFAF4] focus:bg-white focus:border-[#42643F] focus:outline-none text-[14px] text-[#1A1C19] placeholder:text-[#73796F] transition-colors"
                      disabled={submitting}
                      autoComplete="name"
                    />
                  </div>
                </div>
              )}

              <div>
                <label className="block text-[12px] font-medium text-[#1A1C19] mb-1.5">Email Address</label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-[#73796F] absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="w-full pl-10 pr-4 py-2.5 rounded-[14px] border border-[#C2C8BD] bg-[#FAFAF4] focus:bg-white focus:border-[#42643F] focus:outline-none text-[14px] text-[#1A1C19] placeholder:text-[#73796F] transition-colors"
                    disabled={submitting}
                    autoComplete="email"
                  />
                </div>
              </div>

              {mode !== 'reset' && (
                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <label className="block text-[12px] font-medium text-[#1A1C19]">Password</label>
                    {mode === 'login' && (
                      <button
                        type="button"
                        onClick={() => switchMode('reset')}
                        className="text-[12px] font-medium text-[#42643F] hover:underline cursor-pointer"
                      >
                        Forgot password?
                      </button>
                    )}
                  </div>
                  <div className="relative">
                    <Lock className="w-4 h-4 text-[#73796F] absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      type="password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••"
                      className="w-full pl-10 pr-4 py-2.5 rounded-[14px] border border-[#C2C8BD] bg-[#FAFAF4] focus:bg-white focus:border-[#42643F] focus:outline-none text-[14px] text-[#1A1C19] placeholder:text-[#73796F] transition-colors"
                      disabled={submitting}
                      autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                    />
                  </div>
                </div>
              )}

              {mode === 'register' && (
                <div>
                  <label className="block text-[12px] font-medium text-[#1A1C19] mb-1.5">Confirm Password</label>
                  <div className="relative">
                    <KeyRound className="w-4 h-4 text-[#73796F] absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      type="password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="••••••••"
                      className="w-full pl-10 pr-4 py-2.5 rounded-[14px] border border-[#C2C8BD] bg-[#FAFAF4] focus:bg-white focus:border-[#42643F] focus:outline-none text-[14px] text-[#1A1C19] placeholder:text-[#73796F] transition-colors"
                      disabled={submitting}
                      autoComplete="new-password"
                    />
                  </div>
                </div>
              )}

              <button
                type="submit"
                disabled={submitting || !isFirebaseConfigured}
                className="w-full py-3 rounded-full bg-[#42643F] hover:bg-[#355233] disabled:opacity-50 text-white text-[14px] font-medium shadow-sm transition-colors flex items-center justify-center gap-2 cursor-pointer"
              >
                {submitting ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Please wait...</span>
                  </>
                ) : (
                  <>
                    <span>
                      {mode === 'login' && 'Sign In'}
                      {mode === 'register' && 'Create Account'}
                      {mode === 'reset' && 'Send Reset Link'}
                    </span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </form>

            {mode !== 'reset' && (
              <>
                <div className="my-5 flex items-center gap-3">
                  <div className="h-px flex-1 bg-[#E2E3DD]" />
                  <span className="text-[11px] font-medium text-[#73796F] uppercase tracking-wider">or</span>
                  <div className="h-px flex-1 bg-[#E2E3DD]" />
                </div>

                <button
                  type="button"
                  onClick={handleGoogleSignIn}
                  disabled={submitting || !isFirebaseConfigured}
                  className="w-full py-2.5 px-4 rounded-full border border-[#C2C8BD] hover:border-[#42643F] bg-white hover:bg-[#FAFAF4] disabled:opacity-50 text-[#1A1C19] text-[14px] font-medium transition-colors flex items-center justify-center gap-2.5 cursor-pointer"
                >
                  <svg className="w-4 h-4" viewBox="0 0 24 24" aria-hidden="true">
                    <path
                      fill="#4285F4"
                      d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"
                    />
                    <path
                      fill="#34A853"
                      d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z"
                    />
                    <path
                      fill="#FBBC05"
                      d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z"
                    />
                    <path
                      fill="#EA4335"
                      d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z"
                    />
                  </svg>
                  <span>Continue with Google</span>
                </button>
              </>
            )}

            <div className="mt-6 text-center text-[12px] text-[#424840]">
              {mode === 'login' && (
                <span>
                  New to TradeMind?{' '}
                  <button
                    type="button"
                    onClick={() => switchMode('register')}
                    className="font-semibold text-[#42643F] hover:underline cursor-pointer"
                  >
                    Create an account
                  </button>
                </span>
              )}
              {mode === 'register' && (
                <span>
                  Already have an account?{' '}
                  <button
                    type="button"
                    onClick={() => switchMode('login')}
                    className="font-semibold text-[#42643F] hover:underline cursor-pointer"
                  >
                    Sign in
                  </button>
                </span>
              )}
              {mode === 'reset' && (
                <span>
                  Remembered your password?{' '}
                  <button
                    type="button"
                    onClick={() => switchMode('login')}
                    className="font-semibold text-[#42643F] hover:underline cursor-pointer"
                  >
                    Back to sign in
                  </button>
                </span>
              )}
            </div>
          </div>
        </div>
      </main>

      <footer className="relative z-10 text-center text-[11px] text-[#424840]/85 pb-1">
        TradeMind simulated NSE equity practice platform
      </footer>
    </div>
  );
};
