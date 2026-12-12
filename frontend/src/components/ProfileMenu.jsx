import { useState } from 'react';
import {
  Bike,
  ChefHat,
  ChevronUp,
  LogIn,
  LogOut,
  QrCode,
  Shield,
  User,
  UserPlus,
} from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';

function RoleIcon({ role, className, strokeWidth = 1.75 }) {
  if (role === 'admin') return <Shield className={className} strokeWidth={strokeWidth} aria-hidden="true" />;
  if (role === 'vendor') return <ChefHat className={className} strokeWidth={strokeWidth} aria-hidden="true" />;
  if (role === 'runner') return <Bike className={className} strokeWidth={strokeWidth} aria-hidden="true" />;
  if (role === 'gate_staff') return <QrCode className={className} strokeWidth={strokeWidth} aria-hidden="true" />;
  return <User className={className} strokeWidth={strokeWidth} aria-hidden="true" />;
}

function getRoleLabel(role) {
  if (role === 'gate_staff') return 'Gate Staff';
  if (role === 'admin') return 'Venue Admin';
  if (role === 'vendor') return 'Food Vendor';
  if (role === 'runner') return 'Delivery Runner';
  return 'Visitor';
}

function getWorkspaceRoute(role) {
  if (role === 'admin') return '/admin';
  if (role === 'vendor') return '/vendor';
  if (role === 'runner') return '/runner';
  if (role === 'gate_staff') return '/gate-validation';
  return '/tickets';
}

export default function ProfileMenu({
  venueName,
  isOpsMode = false,
  onSwitched,
}) {
  const [open, setOpen] = useState(false);
  const { user, isAuthenticated, authStatus, logout } = useAuth();
  const navigate = useNavigate();

  const closeMenu = () => {
    setOpen(false);
    if (onSwitched) onSwitched();
  };

  const handleSignOut = async () => {
    await logout();
    closeMenu();
    navigate('/login');
  };

  const isChecking = authStatus === 'checking' && !isAuthenticated;

  return (
    <div className="relative">
      {open ? (
        <div
          className="absolute bottom-full left-0 right-0 z-40 mb-2 rounded-xl border border-[#E3E6E1] bg-white p-2.5 text-[#18221D] shadow-lg"
          role="menu"
          aria-label="Account menu"
        >
          {isAuthenticated && user ? (
            <div className="space-y-2">
              <div className="border-b border-[#E3E6E1] px-2 pb-2">
                <p className="truncate text-xs font-bold text-[#18221D]">
                  {user.display_name}
                </p>
                <p className="truncate text-[11px] text-[#526059]">
                  {user.email || user.id}
                </p>
                <span className="mt-1 inline-block rounded bg-[#F1FCE0] px-2 py-0.5 text-[10px] font-bold uppercase text-[#142D25]">
                  {getRoleLabel(user.role)}
                </span>
              </div>

              <Link
                to={getWorkspaceRoute(user.role)}
                onClick={closeMenu}
                role="menuitem"
                className="flex min-h-[40px] w-full items-center gap-2 rounded-lg bg-[#FAFAF7] px-2.5 py-2 text-xs font-semibold text-[#142D25] hover:bg-[#F1FCE0]"
              >
                <RoleIcon role={user.role} className="h-4 w-4 text-[#142D25]" />
                {user.role === 'visitor' ? 'My Digital Passes' : 'Open Operations Workspace'}
              </Link>

              <Link
                to="/login"
                onClick={closeMenu}
                role="menuitem"
                className="flex min-h-[40px] w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs font-medium text-[#18221D] hover:bg-[#F2F4F0]"
              >
                <LogIn className="h-4 w-4 text-[#142D25]" aria-hidden="true" />
                Switch Authenticated Account
              </Link>

              <button
                type="button"
                role="menuitem"
                onClick={handleSignOut}
                className="flex min-h-[40px] w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-xs font-semibold text-[#7A2A18] hover:bg-[#FDF3F0] cursor-pointer"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
                Sign Out
              </button>
            </div>
          ) : isChecking ? (
            <div className="px-2 py-2">
              <p className="text-xs font-semibold text-[#18221D]">Checking session...</p>
              <p className="text-[11px] text-[#526059]">Verifying your signed-in access.</p>
            </div>
          ) : (
            <div className="space-y-1.5">
              <div className="px-2 py-1">
                <p className="text-xs font-bold text-[#18221D]">Guest Browsing</p>
                <p className="text-[11px] text-[#526059]">
                  Sign in to order food or view digital passes.
                </p>
              </div>
              <Link
                to="/login"
                onClick={closeMenu}
                role="menuitem"
                className="flex min-h-[40px] items-center gap-2 rounded-lg bg-[#142D25] px-3 py-2 text-xs font-semibold text-white"
              >
                <LogIn className="h-4 w-4 text-[#B9F34D]" aria-hidden="true" />
                Sign In
              </Link>
              <Link
                to="/register"
                onClick={closeMenu}
                role="menuitem"
                className="flex min-h-[40px] items-center gap-2 rounded-lg border border-[#E3E6E1] bg-[#FAFAF7] px-3 py-2 text-xs font-semibold text-[#18221D] hover:bg-[#F2F4F0]"
              >
                <UserPlus className="h-4 w-4 text-[#142D25]" aria-hidden="true" />
                Create Visitor Account
              </Link>
            </div>
          )}
        </div>
      ) : null}

      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        aria-label="Open account profile menu"
        className={`flex min-h-[48px] w-full items-center justify-between gap-2 rounded-xl border px-3 py-2.5 text-left transition-colors cursor-pointer ${
          isOpsMode
            ? 'border-[#25473C] bg-[#19382E] text-white hover:bg-[#1F4237]'
            : 'border-[#E3E6E1] bg-[#FAFAF7] text-[#18221D] hover:bg-[#F2F4F0]'
        }`}
      >
        <div className="flex min-w-0 items-center gap-2.5">
          <div
            className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${
              isOpsMode ? 'bg-[#B9F34D] text-[#142D25]' : 'bg-[#142D25] text-white'
            }`}
          >
            <RoleIcon role={user?.role} className="h-4 w-4" strokeWidth={1.75} />
          </div>
          <div className="min-w-0">
            <p className="truncate text-xs font-semibold">
              {isAuthenticated && user
                ? user.display_name
                : isChecking
                  ? 'Checking session...'
                  : 'Guest · Sign In'}
            </p>
            <p
              className={`truncate text-[11px] ${
                isOpsMode ? 'text-[#B9CBC2]' : 'text-[#526059]'
              }`}
            >
              {isAuthenticated && user
                ? `${getRoleLabel(user.role)} · ${venueName}`
                : isChecking
                  ? venueName
                  : `${venueName} · Tap to sign in`}
            </p>
          </div>
        </div>
        <ChevronUp
          className={`h-4 w-4 shrink-0 transition-transform ${
            open ? 'rotate-180' : ''
          } ${isOpsMode ? 'text-[#B9CBC2]' : 'text-[#526059]'}`}
          strokeWidth={1.75}
          aria-hidden="true"
        />
      </button>
    </div>
  );
}
