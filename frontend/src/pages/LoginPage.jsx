import { useState } from 'react';
import {
  AlertTriangle,
  Eye,
  EyeOff,
  KeyRound,
  LogIn,
  UserPlus,
} from 'lucide-react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { useVenue } from '../hooks/useVenue';

function defaultRouteForRole(role) {
  if (role === 'admin') return '/admin';
  if (role === 'vendor') return '/vendor';
  if (role === 'runner') return '/runner';
  if (role === 'gate_staff') return '/gate-validation';
  return '/';
}

function resolvePostLoginRoute(role, redirectTarget) {
  const cleanTarget = (redirectTarget || '').trim();
  const isStaff =
    role === 'admin' ||
    role === 'vendor' ||
    role === 'runner' ||
    role === 'gate_staff';

  if (isStaff) {
    if (
      (role === 'admin' &&
        (cleanTarget.startsWith('/admin') ||
          cleanTarget.startsWith('/vendor') ||
          cleanTarget.startsWith('/runner') ||
          cleanTarget.startsWith('/gate-validation'))) ||
      (role === 'vendor' && cleanTarget.startsWith('/vendor')) ||
      (role === 'runner' && cleanTarget.startsWith('/runner')) ||
      (role === 'gate_staff' && cleanTarget.startsWith('/gate-validation'))
    ) {
      return cleanTarget;
    }
    return defaultRouteForRole(role);
  }

  if (cleanTarget && !cleanTarget.startsWith('/login') && !cleanTarget.startsWith('/register')) {
    return cleanTarget;
  }
  return '/';
}

export default function LoginPage() {
  const { login, isAuthenticated, user, sessionExpiredMessage, dismissSessionNotice } =
    useAuth();
  const { setSelectedVenueId, cartTotalCount } = useVenue();
  const navigate = useNavigate();
  const location = useLocation();

  const searchParams = new URLSearchParams(location.search);
  const redirectTarget = searchParams.get('redirect') || location.state?.from || '';

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!email.trim() || !password) {
      setErrorMessage('Please enter both your email address and password.');
      return;
    }
    setSubmitting(true);
    setErrorMessage('');
    try {
      const authResp = await login({ email: email.trim(), password });
      const role = authResp?.user?.role || 'visitor';
      const keepActiveCartVenue =
        role === 'visitor' &&
        cartTotalCount > 0 &&
        (redirectTarget.startsWith('/food') || redirectTarget.startsWith('/seatserve'));

      if (authResp?.user?.venue_id && !keepActiveCartVenue) {
        setSelectedVenueId(authResp.user.venue_id);
      }
      const nextRoute = resolvePostLoginRoute(role, redirectTarget);
      navigate(nextRoute, { replace: true });
    } catch (err) {
      setErrorMessage(
        err?.message || 'Sign in failed. Please check your credentials and try again.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto w-full max-w-[500px] space-y-5 py-2 sm:py-4">
      <div className="text-center">
        <h1 className="font-display text-2xl font-bold tracking-tight text-[#18221D] sm:text-3xl">
          Sign in to ARENA360
        </h1>
        <p className="mt-1.5 text-sm text-[#526059]">
          Access your digital passes, place SeatServe orders, or open your venue operations workspace.
        </p>
      </div>

      {sessionExpiredMessage ? (
        <div
          role="status"
          className="flex items-center justify-between gap-3 rounded-xl border border-[#E6D5A7] bg-[#FDF9EC] p-4 text-xs text-[#5C4612]"
        >
          <span>{sessionExpiredMessage}</span>
          <button
            type="button"
            onClick={dismissSessionNotice}
            className="font-semibold underline cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      ) : null}

      {isAuthenticated && user ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#C9DEC3] bg-[#F1FCE0] p-4 text-xs text-[#142D25]">
          <span>
            Currently signed in as <strong>{user.display_name}</strong> ({user.role.replace('_', ' ')}). Signing in below switches to another authenticated account.
          </span>
          <Link
            to={defaultRouteForRole(user.role)}
            className="min-h-[36px] rounded-lg bg-[#142D25] px-3 py-1.5 font-semibold text-white"
          >
            Go to workspace
          </Link>
        </div>
      ) : null}

      <form
        onSubmit={handleSubmit}
        className="space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-5 sm:p-6"
        noValidate
      >
        <div className="flex items-center gap-2.5 border-b border-[#E3E6E1] pb-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#142D25] text-[#B9F34D]">
            <KeyRound className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h2 className="font-display text-base font-bold text-[#18221D]">
              Account Sign In
            </h2>
            <p className="text-xs text-[#46534D]">
              Securely sign in to your account.
            </p>
          </div>
        </div>

          {errorMessage ? (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-lg border border-[#E8C5BA] bg-[#FDF3F0] p-3 text-xs text-[#7A2A18]"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{errorMessage}</span>
            </div>
          ) : null}

          <div>
            <label htmlFor="login-email" className="block text-xs font-semibold text-[#18221D]">
              Email address
            </label>
            <input
              id="login-email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@example.com"
              className="mt-1.5 min-h-[44px] w-full rounded-lg border border-[#D8DED9] bg-[#FAFAF7] px-3.5 text-sm text-[#18221D] focus:border-[#142D25] focus:bg-white focus:outline-none"
              required
            />
          </div>

          <div>
            <label htmlFor="login-password" className="block text-xs font-semibold text-[#18221D]">
              Password
            </label>
            <div className="relative mt-1.5">
              <input
                id="login-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                className="min-h-[44px] w-full rounded-lg border border-[#D8DED9] bg-[#FAFAF7] pl-3.5 pr-12 text-sm text-[#18221D] focus:border-[#142D25] focus:bg-white focus:outline-none"
                required
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                className="absolute right-1.5 top-1/2 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-md text-[#46534D] hover:bg-[#E3E6E1] cursor-pointer"
              >
                {showPassword ? (
                  <EyeOff className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Eye className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="inline-flex min-h-[48px] w-full items-center justify-center gap-2 rounded-lg bg-[#142D25] px-5 py-2.5 text-sm font-bold text-white hover:bg-[#1C3D32] cursor-pointer disabled:opacity-60"
          >
            <LogIn className="h-4 w-4 text-[#B9F34D]" aria-hidden="true" />
            {submitting ? 'Signing in...' : 'Sign In'}
          </button>

          <div className="border-t border-[#E3E6E1] pt-4 text-center text-xs text-[#46534D]">
            New to ARENA360?{' '}
            <Link
              to={redirectTarget ? `/register?redirect=${encodeURIComponent(redirectTarget)}` : '/register'}
              className="inline-flex items-center gap-1 font-bold text-[#142D25] hover:underline"
            >
              <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
              Create a visitor account
            </Link>
          </div>
      </form>
    </div>
  );
}
