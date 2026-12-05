import React, { createContext, useCallback, useEffect, useMemo, useState } from 'react';
import {
  createUserWithEmailAndPassword,
  onIdTokenChanged,
  sendEmailVerification,
  sendPasswordResetEmail,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut,
  updateProfile,
  type User,
} from 'firebase/auth';
import { auth, googleProvider, isFirebaseConfigured } from '../firebase';
import { apiFetch, getApiBaseUrl } from '../api/client';

export interface SyncedUserProfile {
  uid: string;
  email: string | null;
  name: string | null;
  photo_url: string | null;
  email_verified: boolean;
  sign_in_provider: string | null;
  synced: boolean;
  persisted: boolean;
  synced_at?: string;
}

export interface AuthContextType {
  user: User | null;
  syncedUser: SyncedUserProfile | null;
  loading: boolean;
  syncing: boolean;
  authError: string | null;
  backendSyncWarning: string | null;
  isAuthenticated: boolean;
  emailVerified: boolean;
  isFirebaseConfigured: boolean;
  loginWithEmail: (email: string, password: string) => Promise<void>;
  registerWithEmail: (name: string, email: string, password: string) => Promise<void>;
  loginWithGoogle: () => Promise<void>;
  sendPasswordReset: (email: string) => Promise<void>;
  resendVerificationEmail: () => Promise<void>;
  refreshSession: () => Promise<void>;
  logout: () => Promise<void>;
  getIdToken: (forceRefresh?: boolean) => Promise<string | null>;
  clearError: () => void;
}

export const AuthContext = createContext<AuthContextType | undefined>(undefined);

function formatFirebaseAuthError(error: unknown): string {
  const err = error as { code?: string; message?: string };
  const code = err?.code || '';

  switch (code) {
    case 'auth/invalid-email':
      return 'Please enter a valid email address.';
    case 'auth/user-disabled':
      return 'This account has been disabled. Please contact support.';
    case 'auth/user-not-found':
    case 'auth/wrong-password':
    case 'auth/invalid-credential':
      return 'Incorrect email or password. Please check your credentials and try again.';
    case 'auth/email-already-in-use':
      return 'An account with this email already exists. Try signing in instead.';
    case 'auth/weak-password':
      return 'Password is too weak. Use at least 6 characters.';
    case 'auth/too-many-requests':
      return 'Too many attempts. Please wait a few minutes before trying again.';
    case 'auth/popup-closed-by-user':
      return 'Google sign-in window was closed before completing authentication.';
    case 'auth/popup-blocked':
      return 'Sign-in popup was blocked by your browser. Please allow popups and try again.';
    case 'auth/network-request-failed':
      return 'Network error while contacting authentication servers. Check your connection.';
    case 'auth/requires-recent-login':
      return 'For security, please sign in again before performing this action.';
    case 'auth/operation-not-allowed':
      return 'This sign-in method is not enabled in Firebase Authentication. Enable Email/Password and Google in Firebase Console → Authentication → Sign-in method.';
    case 'auth/unauthorized-domain': {
      const host = typeof window !== 'undefined' ? window.location.hostname : 'this domain';
      return `This domain (${host}) is not authorized for Firebase sign-in. Add ${host} in Firebase Console → Authentication → Settings → Authorized domains.`;
    }
    default:
      return err?.message || 'Authentication failed. Please try again.';
  }
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [syncedUser, setSyncedUser] = useState<SyncedUserProfile | null>(null);
  const [loading, setLoading] = useState<boolean>(isFirebaseConfigured);
  const [syncing, setSyncing] = useState<boolean>(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [backendSyncWarning, setBackendSyncWarning] = useState<string | null>(null);

  const syncUserWithBackend = useCallback(async (firebaseUser: User) => {
    setSyncing(true);
    setBackendSyncWarning(null);
    try {
      const token = await firebaseUser.getIdToken();
      const res = await apiFetch('/api/v1/auth/sync', {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });
      const contentType = res.headers.get('content-type') || '';
      if (contentType.includes('text/html')) {
        setBackendSyncWarning(
          `Backend API URL is not configured for ${window.location.origin}. Set VITE_API_BASE_URL to your Render backend URL in Vercel and redeploy.`
        );
        return;
      }
      if (res.ok) {
        const json = await res.json();
        if (json?.success && json?.data) {
          setSyncedUser(json.data as SyncedUserProfile);
          return;
        }
      }
      const errBody = await res.json().catch(() => null);
      setBackendSyncWarning(
        errBody?.error?.message || `Backend session verification returned status ${res.status}.`
      );
    } catch {
      const apiBase = getApiBaseUrl();
      setBackendSyncWarning(
        apiBase
          ? `Cannot connect to backend (${apiBase}). Verify Render is live and CORS_ORIGINS includes ${window.location.origin}.`
          : `Unable to reach backend (${window.location.origin}). Set VITE_API_BASE_URL to your Render URL in Vercel and redeploy.`
      );
    } finally {
      setSyncing(false);
    }
  }, []);

  useEffect(() => {
    if (!auth) {
      setLoading(false);
      return;
    }

    const unsubscribe = onIdTokenChanged(auth, async (nextUser) => {
      setUser(nextUser);
      if (nextUser) {
        await syncUserWithBackend(nextUser);
      } else {
        setSyncedUser(null);
        setBackendSyncWarning(null);
      }
      setLoading(false);
    });

    return () => unsubscribe();
  }, [syncUserWithBackend]);

  const clearError = useCallback(() => setAuthError(null), []);

  const loginWithEmail = useCallback(async (email: string, password: string) => {
    if (!auth) {
      throw new Error('Firebase authentication is not configured.');
    }
    setAuthError(null);
    try {
      await signInWithEmailAndPassword(auth, email.trim(), password);
    } catch (err) {
      const msg = formatFirebaseAuthError(err);
      setAuthError(msg);
      throw new Error(msg);
    }
  }, []);

  const registerWithEmail = useCallback(async (name: string, email: string, password: string) => {
    if (!auth) {
      throw new Error('Firebase authentication is not configured.');
    }
    setAuthError(null);
    try {
      const cred = await createUserWithEmailAndPassword(auth, email.trim(), password);
      const trimmedName = name.trim();
      if (trimmedName) {
        await updateProfile(cred.user, { displayName: trimmedName });
      }
      try {
        await sendEmailVerification(cred.user);
      } catch {
        // Non-fatal if verification email rate-limited immediately on signup
      }
      await cred.user.getIdToken(true);
      await syncUserWithBackend(cred.user);
    } catch (err) {
      const msg = formatFirebaseAuthError(err);
      setAuthError(msg);
      throw new Error(msg);
    }
  }, [syncUserWithBackend]);

  const loginWithGoogle = useCallback(async () => {
    if (!auth || !googleProvider) {
      throw new Error('Google sign-in is not configured.');
    }
    setAuthError(null);
    try {
      await signInWithPopup(auth, googleProvider);
    } catch (err) {
      const msg = formatFirebaseAuthError(err);
      setAuthError(msg);
      throw new Error(msg);
    }
  }, []);

  const sendPasswordReset = useCallback(async (email: string) => {
    if (!auth) {
      throw new Error('Firebase authentication is not configured.');
    }
    setAuthError(null);
    try {
      await sendPasswordResetEmail(auth, email.trim());
    } catch (err) {
      const msg = formatFirebaseAuthError(err);
      setAuthError(msg);
      throw new Error(msg);
    }
  }, []);

  const resendVerificationEmail = useCallback(async () => {
    if (!auth?.currentUser) {
      throw new Error('No signed-in user found.');
    }
    setAuthError(null);
    try {
      await sendEmailVerification(auth.currentUser);
    } catch (err) {
      const msg = formatFirebaseAuthError(err);
      setAuthError(msg);
      throw new Error(msg);
    }
  }, []);

  const refreshSession = useCallback(async () => {
    if (!auth?.currentUser) return;
    await auth.currentUser.reload();
    await auth.currentUser.getIdToken(true);
    setUser(auth.currentUser);
    await syncUserWithBackend(auth.currentUser);
  }, [syncUserWithBackend]);

  const logout = useCallback(async () => {
    if (!auth) return;
    setAuthError(null);
    await signOut(auth);
    setUser(null);
    setSyncedUser(null);
  }, []);

  const getIdToken = useCallback(async (forceRefresh = false): Promise<string | null> => {
    if (!auth?.currentUser) return null;
    return auth.currentUser.getIdToken(forceRefresh);
  }, []);

  const value = useMemo<AuthContextType>(
    () => ({
      user,
      syncedUser,
      loading,
      syncing,
      authError,
      backendSyncWarning,
      isAuthenticated: Boolean(user),
      emailVerified: Boolean(user?.emailVerified),
      isFirebaseConfigured,
      loginWithEmail,
      registerWithEmail,
      loginWithGoogle,
      sendPasswordReset,
      resendVerificationEmail,
      refreshSession,
      logout,
      getIdToken,
      clearError,
    }),
    [
      user,
      syncedUser,
      loading,
      syncing,
      authError,
      backendSyncWarning,
      loginWithEmail,
      registerWithEmail,
      loginWithGoogle,
      sendPasswordReset,
      resendVerificationEmail,
      refreshSession,
      logout,
      getIdToken,
      clearError,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};
