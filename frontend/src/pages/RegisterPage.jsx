import { useState } from 'react';
import { Accessibility, AlertTriangle, Eye, EyeOff, UserPlus } from 'lucide-react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import PageHeader from '../components/PageHeader';
import { useAuth } from '../hooks/useAuth';
import { useVenue } from '../hooks/useVenue';

export default function RegisterPage() {
  const { register } = useAuth();
  const { venues, selectedVenueId, setSelectedVenueId, cartTotalCount } = useVenue();
  const navigate = useNavigate();
  const location = useLocation();

  const searchParams = new URLSearchParams(location.search);
  const redirectTarget = searchParams.get('redirect') || '/';

  const [displayName, setDisplayName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [venueId, setVenueId] = useState(() => selectedVenueId || 'kaveri-arena');
  const [requiresAccessible, setRequiresAccessible] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (displayName.trim().length < 2) {
      setErrorMessage('Please enter your name (at least 2 characters).');
      return;
    }
    if (!email.includes('@')) {
      setErrorMessage('Please enter a valid email address.');
      return;
    }
    if (password.length < 8) {
      setErrorMessage('Please choose a password with at least 8 characters.');
      return;
    }

    setSubmitting(true);
    setErrorMessage('');
    try {
      await register({
        displayName: displayName.trim(),
        email: email.trim(),
        password,
        venueId,
        requiresAccessible,
      });
      const keepActiveCartVenue =
        cartTotalCount > 0 &&
        (redirectTarget.startsWith('/food') || redirectTarget.startsWith('/seatserve'));
      if (!keepActiveCartVenue) {
        setSelectedVenueId(venueId);
      }
      navigate(redirectTarget, { replace: true });
    } catch (err) {
      setErrorMessage(
        err?.message || 'Unable to create your visitor account right now.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-xl space-y-6">
      <PageHeader
        title="Create a Visitor Account"
        subtitle="Get a scannable digital entry pass and order food straight to your seat or spot."
      />

      <form
        onSubmit={handleSubmit}
        className="space-y-4 rounded-xl border border-[#E3E6E1] bg-white p-6"
        noValidate
      >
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
          <label htmlFor="reg-name" className="block text-xs font-semibold text-[#18221D]">
            Full name
          </label>
          <input
            id="reg-name"
            type="text"
            autoComplete="name"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            placeholder="Your name"
            className="mt-1.5 min-h-[44px] w-full rounded-lg border border-[#D8DED9] bg-[#FAFAF7] px-3.5 text-sm text-[#18221D] focus:border-[#142D25] focus:bg-white focus:outline-none"
            required
          />
        </div>

        <div>
          <label htmlFor="reg-email" className="block text-xs font-semibold text-[#18221D]">
            Email address
          </label>
          <input
            id="reg-email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            className="mt-1.5 min-h-[44px] w-full rounded-lg border border-[#D8DED9] bg-[#FAFAF7] px-3.5 text-sm text-[#18221D] focus:border-[#142D25] focus:bg-white focus:outline-none"
            required
          />
        </div>

        <div>
          <label htmlFor="reg-password" className="block text-xs font-semibold text-[#18221D]">
            Password (minimum 8 characters)
          </label>
          <div className="relative mt-1.5">
            <input
              id="reg-password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 8 characters"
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

        <div>
          <label htmlFor="reg-venue" className="block text-xs font-semibold text-[#18221D]">
            Primary venue for starter pass
          </label>
          <select
            id="reg-venue"
            value={venueId}
            onChange={(e) => setVenueId(e.target.value)}
            className="mt-1.5 min-h-[44px] w-full rounded-lg border border-[#D8DED9] bg-[#FAFAF7] px-3 text-sm text-[#18221D] focus:border-[#142D25] focus:bg-white focus:outline-none"
          >
            {venues.map((v) => (
              <option key={v.id} value={v.id}>
                {v.name} ({v.city})
              </option>
            ))}
          </select>
        </div>

        <label className="flex min-h-[44px] items-center gap-3 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] p-3 text-xs text-[#18221D] cursor-pointer">
          <input
            type="checkbox"
            checked={requiresAccessible}
            onChange={(e) => setRequiresAccessible(e.target.checked)}
            className="h-4 w-4 accent-[#142D25]"
          />
          <Accessibility className="h-4 w-4 shrink-0 text-[#142D25]" aria-hidden="true" />
          <span>Mark my pass for step-free / accessible entrance routing</span>
        </label>

        <button
          type="submit"
          disabled={submitting}
          className="inline-flex min-h-[48px] w-full items-center justify-center gap-2 rounded-lg bg-[#B9F34D] px-5 py-2.5 text-sm font-bold text-[#142D25] hover:brightness-95 cursor-pointer disabled:opacity-60"
        >
          <UserPlus className="h-4 w-4" aria-hidden="true" />
          {submitting ? 'Creating account...' : 'Create Visitor Account'}
        </button>

        <p className="border-t border-[#E3E6E1] pt-4 text-center text-xs text-[#46534D]">
          Already have an account?{' '}
          <Link to="/login" className="font-bold text-[#142D25] hover:underline">
            Sign in
          </Link>
        </p>
      </form>
    </div>
  );
}
