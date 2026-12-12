import { useState } from 'react';
import {
  AlertTriangle,
  Bike,
  Bus,
  ChefHat,
  Compass,
  Home,
  LayoutDashboard,
  Menu,
  MessageSquare,
  QrCode,
  RotateCcw,
  ShoppingBag,
  Ticket,
  UtensilsCrossed,
  X,
} from 'lucide-react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import arenaMark from '../assets/arena360-mark.svg';
import DemoBanner from '../components/DemoBanner';
import ErrorBoundary from '../components/ErrorBoundary';
import ProfileMenu from '../components/ProfileMenu';
import { useAuth } from '../hooks/useAuth';
import { useVenue } from '../hooks/useVenue';

export default function AppShell({ children }) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { user, isAuthenticated, authStatus, sessionExpiredMessage, dismissSessionNotice } = useAuth();
  const {
    selectedVenue,
    venueStatus,
    venueError,
    retryLoad,
    cartTotalCount,
  } = useVenue();
  const location = useLocation();

  const authRole = user?.role || 'visitor';
  const mobileProfileRoute =
    authRole === 'admin'
      ? '/admin'
      : authRole === 'vendor'
        ? '/vendor'
        : authRole === 'runner'
          ? '/runner'
          : authRole === 'gate_staff'
            ? '/gate-validation'
            : '/tickets';
  const mobileRoleLabel =
    authRole === 'gate_staff'
      ? 'Staff'
      : authRole === 'admin'
        ? 'Admin'
        : authRole === 'vendor'
          ? 'Vendor'
          : authRole === 'runner'
            ? 'Runner'
            : 'Visitor';
  const isStaffRole =
    isAuthenticated &&
    (authRole === 'admin' ||
      authRole === 'vendor' ||
      authRole === 'runner' ||
      authRole === 'gate_staff');
  const isOpsRoute =
    location.pathname.startsWith('/admin') ||
    location.pathname.startsWith('/vendor') ||
    location.pathname.startsWith('/runner') ||
    location.pathname.startsWith('/gate-validation');
  const isOpsMode = isOpsRoute || isStaffRole;

  const venueDisplayName = selectedVenue?.name || 'ARENA360';

  const visitorNavItems = [
    { to: '/', label: 'Home', icon: Home, end: true },
    {
      to: '/food',
      label: 'Food & Drinks',
      icon: UtensilsCrossed,
      badge: cartTotalCount > 0 ? cartTotalCount : null,
    },
    { to: '/gates', label: 'Entrances', icon: Compass },
    { to: '/buddy', label: 'Arena Buddy', icon: MessageSquare },
    { to: '/tickets', label: 'My Passes', icon: Ticket },
    { to: '/shuttle-parking', label: 'Shuttle & Parking', icon: Bus },
  ];

  const allOpsNavItems = [
    { to: '/admin', label: 'Venue Admin', icon: LayoutDashboard, roles: ['admin'] },
    { to: '/gate-validation', label: 'Gate Validation', icon: QrCode, roles: ['gate_staff', 'admin'] },
    { to: '/vendor', label: 'Food Vendor Kitchen', icon: ChefHat, roles: ['vendor', 'admin'] },
    { to: '/runner', label: 'Delivery Runner', icon: Bike, roles: ['runner', 'admin'] },
  ];

  const opsNavItems = isAuthenticated
    ? allOpsNavItems.filter((item) => item.roles.includes(authRole))
    : [];

  const mobilePrimaryTabs = [
    { to: '/', label: 'Home', icon: Home, end: true },
    { to: '/food', label: 'Food', icon: ShoppingBag, badge: cartTotalCount },
    { to: '/gates', label: 'Entrances', icon: Compass },
    { to: '/buddy', label: 'Buddy', icon: MessageSquare },
  ];

  const navLinkClass = ({ isActive }) =>
    `flex min-h-[44px] items-center justify-between gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
      isActive
        ? 'bg-[#142D25] text-white'
        : 'text-[#35433D] hover:bg-[#F2F4F0] hover:text-[#18221D]'
    }`;

  const opsNavLinkClass = ({ isActive }) =>
    `flex min-h-[44px] items-center justify-between gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
      isActive
        ? 'bg-[#B9F34D] text-[#142D25]'
        : 'text-[#DCE6E1] hover:bg-[#1F4237] hover:text-white'
    }`;

  const renderMainBody = () => {
    if (venueStatus === 'loading') {
      return (
        <div
          role="status"
          aria-live="polite"
          className="mx-auto my-10 max-w-lg rounded-xl border border-[#E3E6E1] bg-white p-8 text-center"
        >
          <div className="mx-auto h-8 w-8 animate-spin rounded-full border-2 border-[#142D25] border-t-transparent" />
          <h1 className="mt-4 font-display text-lg font-bold text-[#18221D]">
            Loading venue details...
          </h1>
          <p className="mt-1 text-sm text-[#46534D]">
            Fetching entrances, menus, and delivery spots from the backend.
          </p>
        </div>
      );
    }

    if (venueStatus === 'error' || !selectedVenue) {
      return (
        <div
          role="alert"
          className="mx-auto my-10 max-w-lg rounded-xl border border-[#E8C5BA] bg-white p-8 text-center"
        >
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-[#FDF3F0] text-[#7A2A18]">
            <AlertTriangle className="h-6 w-6" strokeWidth={1.75} aria-hidden="true" />
          </div>
          <h1 className="mt-4 font-display text-xl font-bold text-[#18221D]">
            Unable to load venue information
          </h1>
          <p className="mt-2 text-sm text-[#46534D]">
            {venueError || 'The backend API is currently unavailable.'}
          </p>
          <button
            type="button"
            onClick={retryLoad}
            className="mt-5 inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#142D25] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#1C3D32] cursor-pointer"
          >
            <RotateCcw className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
            Try again
          </button>
        </div>
      );
    }

    return <ErrorBoundary>{children}</ErrorBoundary>;
  };

  return (
    <div className="min-h-screen overflow-x-hidden bg-[#FAFAF7] text-[#18221D]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-[#142D25] focus:px-4 focus:py-2.5 focus:text-sm focus:font-semibold focus:text-white"
      >
        Skip to main content
      </a>

      {/* Desktop Sidebar */}
      <aside
        aria-label="Primary navigation"
        className={`hidden lg:fixed lg:inset-y-0 lg:left-0 lg:flex lg:w-64 lg:flex-col lg:border-r ${
          isOpsMode
            ? 'border-[#25473C] bg-[#142D25] text-white'
            : 'border-[#E3E6E1] bg-white text-[#18221D]'
        }`}
      >
        <div
          className={`flex h-16 items-center justify-between border-b px-5 ${
            isOpsMode ? 'border-[#25473C]' : 'border-[#E3E6E1]'
          }`}
        >
          <Link to={isOpsMode ? '/admin' : '/'} className="flex items-center gap-2.5">
            <img src={arenaMark} alt="ARENA360 logo" className="h-8 w-8 rounded-lg" />
            <div>
              <span className="font-display text-base font-extrabold tracking-tight">
                ARENA360
              </span>
              <span
                className={`block text-[11px] font-medium ${
                  isOpsMode ? 'text-[#B9F34D]' : 'text-[#46534D]'
                }`}
              >
                {isOpsMode ? 'Operations' : 'Venue Companion'}
              </span>
            </div>
          </Link>
        </div>

        <div className="flex-1 overflow-y-auto px-3 py-5">
          {isOpsMode ? (
            <div className="space-y-6">
              <div>
                <p className="px-3 text-xs font-semibold uppercase tracking-wider text-[#9BB0A6]">
                  Team Workspaces
                </p>
                <nav className="mt-2 space-y-1">
                  {opsNavItems.map((item) => {
                    const Icon = item.icon;
                    return (
                      <NavLink key={item.to} to={item.to} className={opsNavLinkClass}>
                        <span className="flex items-center gap-3">
                          <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                          {item.label}
                        </span>
                      </NavLink>
                    );
                  })}
                </nav>
              </div>

              <div className="border-t border-[#25473C] pt-4">
                <Link
                  to="/"
                  className="flex min-h-[44px] items-center gap-3 rounded-lg px-3 py-2 text-xs font-medium text-[#B9F34D] hover:bg-[#1F4237]"
                >
                  <Home className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                  Browse Visitor App
                </Link>
              </div>
            </div>
          ) : (
            <nav className="space-y-1">
              {visitorNavItems.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    className={navLinkClass}
                  >
                    <span className="flex items-center gap-3">
                      <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                      {item.label}
                    </span>
                    {item.badge ? (
                      <span className="rounded-full bg-[#B9F34D] px-2 py-0.5 text-xs font-bold text-[#142D25]">
                        {item.badge}
                      </span>
                    ) : null}
                  </NavLink>
                );
              })}
            </nav>
          )}
        </div>

        <div
          className={`border-t p-3 ${
            isOpsMode ? 'border-[#25473C]' : 'border-[#E3E6E1]'
          }`}
        >
          <ProfileMenu
            venueName={venueDisplayName}
            isOpsMode={isOpsMode}
          />
        </div>
      </aside>

      {/* Mobile Compact Header */}
      <header
        className={`sticky top-0 z-30 flex h-16 items-center justify-between border-b px-4 lg:hidden ${
          isOpsMode
            ? 'border-[#25473C] bg-[#142D25] text-white'
            : 'border-[#E3E6E1] bg-white text-[#18221D]'
        }`}
      >
        <Link to={isOpsMode ? '/admin' : '/'} className="flex min-h-[44px] items-center gap-2.5">
          <img src={arenaMark} alt="ARENA360 logo" className="h-8 w-8 rounded-md" />
          <div>
            <span className="font-display text-sm font-extrabold tracking-tight">
              ARENA360
            </span>
            <span
              className={`block text-[11px] leading-tight ${
                isOpsMode ? 'text-[#B9F34D]' : 'text-[#46534D]'
              }`}
            >
              {isOpsMode ? 'Operations' : 'Venue Companion'}
            </span>
          </div>
        </Link>

        <div className="flex items-center gap-2">
          {isAuthenticated && user ? (
            <Link
              to={mobileProfileRoute}
              className={`inline-flex min-h-[38px] max-w-[165px] items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold ${
                isOpsMode
                  ? 'border-[#2B5246] bg-[#1A3B30] text-white'
                  : 'border-[#C9DEC3] bg-[#F1FCE0] text-[#142D25]'
              }`}
            >
              <span className="truncate">{user.display_name}</span>
              <span className="shrink-0 rounded bg-white/90 px-1.5 py-0.5 text-[10px] font-bold uppercase text-[#142D25]">
                {mobileRoleLabel}
              </span>
            </Link>
          ) : authStatus !== 'checking' ? (
            <Link
              to="/login"
              className="inline-flex min-h-[38px] items-center rounded-lg bg-[#142D25] px-3 py-1.5 text-xs font-semibold text-white"
            >
              Sign in
            </Link>
          ) : null}

          <button
            type="button"
            onClick={() => setMobileMenuOpen(true)}
            aria-label="Open navigation menu"
            className={`inline-flex h-11 w-11 items-center justify-center rounded-lg border cursor-pointer ${
              isOpsMode
                ? 'border-[#2B5246] bg-[#1A3B30] text-white'
                : 'border-[#E3E6E1] bg-[#FAFAF7] text-[#18221D]'
            }`}
          >
            <Menu className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
          </button>
        </div>
      </header>

      {/* Mobile Slide-Over Menu Drawer */}
      {mobileMenuOpen ? (
        <div
          className="fixed inset-0 z-50 lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Navigation menu"
        >
          <div
            className="fixed inset-0 bg-[#18221D]/45"
            onClick={() => setMobileMenuOpen(false)}
          />
          <div className="fixed inset-y-0 right-0 flex w-80 max-w-[85vw] flex-col bg-white shadow-xl">
            <div className="flex h-16 items-center justify-between border-b border-[#E3E6E1] px-4">
              <span className="font-display text-base font-bold text-[#18221D]">
                Menu
              </span>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close navigation menu"
                className="inline-flex h-11 w-11 items-center justify-center rounded-lg border border-[#E3E6E1] text-[#18221D] cursor-pointer"
              >
                <X className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
              </button>
            </div>

            <div className="flex-1 space-y-5 overflow-y-auto p-4">
              <nav className="space-y-1">
                {(isOpsMode ? opsNavItems : visitorNavItems).map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.end}
                      onClick={() => setMobileMenuOpen(false)}
                      className={navLinkClass}
                    >
                      <span className="flex items-center gap-3">
                        <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                        {item.label}
                      </span>
                    </NavLink>
                  );
                })}
              </nav>

              {isOpsMode ? (
                <div className="border-t border-[#E3E6E1] pt-3">
                  <Link
                    to="/"
                    onClick={() => setMobileMenuOpen(false)}
                    className="flex min-h-[44px] items-center gap-3 rounded-lg px-3 py-2 text-xs font-semibold text-[#142D25] hover:bg-[#F2F4F0]"
                  >
                    <Home className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                    Browse Visitor App
                  </Link>
                </div>
              ) : null}
            </div>

            <div className="border-t border-[#E3E6E1] p-3">
              <ProfileMenu
                venueName={venueDisplayName}
                isOpsMode={false}
                onSwitched={() => setMobileMenuOpen(false)}
              />
            </div>
          </div>
        </div>
      ) : null}

      {/* Main Content Area */}
      <div className="flex min-h-screen flex-col lg:pl-64">
        <DemoBanner isAdminView={isOpsMode} />
        {sessionExpiredMessage ? (
          <div
            role="status"
            className="mx-auto mt-3 flex w-full max-w-6xl items-center justify-between gap-3 px-4 sm:px-6 lg:px-8"
          >
            <div className="flex w-full items-center justify-between gap-3 rounded-lg border border-[#E6D5A7] bg-[#FDF9EC] px-4 py-2.5 text-xs text-[#5C4612]">
              <span>{sessionExpiredMessage}</span>
              <div className="flex items-center gap-3">
                <Link to="/login" className="font-bold underline">
                  Sign in
                </Link>
                <button
                  type="button"
                  onClick={dismissSessionNotice}
                  className="underline cursor-pointer"
                >
                  Dismiss
                </button>
              </div>
            </div>
          </div>
        ) : null}
        <main
          id="main-content"
          tabIndex={-1}
          className="mx-auto w-full max-w-6xl flex-1 px-4 py-5 pb-24 sm:px-6 lg:px-8 lg:pb-10"
        >
          {renderMainBody()}
        </main>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav
        aria-label="Mobile quick navigation"
        className="fixed inset-x-0 bottom-0 z-30 grid h-[68px] grid-cols-5 border-t border-[#E3E6E1] bg-white lg:hidden"
      >
        {mobilePrimaryTabs.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `flex min-h-[44px] flex-col items-center justify-center gap-1 text-xs font-medium ${
                  isActive ? 'text-[#142D25]' : 'text-[#46534D]'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <span
                    className={`relative flex h-7 w-12 items-center justify-center rounded-full ${
                      isActive ? 'bg-[#B9F34D] text-[#142D25]' : 'bg-transparent'
                    }`}
                  >
                    <Icon className="h-4 w-4" strokeWidth={1.85} aria-hidden="true" />
                    {item.badge > 0 ? (
                      <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[#142D25] px-1 text-[10px] font-bold text-[#B9F34D]">
                        {item.badge}
                      </span>
                    ) : null}
                  </span>
                  <span>{item.label}</span>
                </>
              )}
            </NavLink>
          );
        })}

        <button
          type="button"
          onClick={() => setMobileMenuOpen(true)}
          aria-label="More menu options"
          className="flex min-h-[44px] flex-col items-center justify-center gap-1 text-xs font-medium text-[#46534D] cursor-pointer"
        >
          <span className="flex h-7 w-12 items-center justify-center rounded-full">
            <Menu className="h-4 w-4" strokeWidth={1.85} aria-hidden="true" />
          </span>
          <span>More</span>
        </button>
      </nav>
    </div>
  );
}
