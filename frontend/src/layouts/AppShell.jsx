import { useState } from 'react';
import {
  Bike,
  Bus,
  ChefHat,
  Compass,
  Home,
  LayoutDashboard,
  Menu,
  MessageSquare,
  Shield,
  ShoppingBag,
  Ticket,
  User,
  UtensilsCrossed,
  X,
} from 'lucide-react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import arenaMark from '../assets/arena360-mark.svg';
import DemoBanner from '../components/DemoBanner';
import RoleSwitcher from '../components/RoleSwitcher';
import { useDemoRole } from '../hooks/useDemoRole';
import { useVenue } from '../hooks/useVenue';

export default function AppShell({ children }) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { demoRole } = useDemoRole();
  const { selectedVenue, cartTotalCount } = useVenue();
  const location = useLocation();

  const isOpsRoute =
    location.pathname.startsWith('/admin') ||
    location.pathname.startsWith('/vendor') ||
    location.pathname.startsWith('/runner');
  const isOpsMode = isOpsRoute || demoRole !== 'visitor';

  const activeOpsRole = location.pathname.startsWith('/vendor')
    ? 'vendor'
    : location.pathname.startsWith('/runner')
      ? 'runner'
      : location.pathname.startsWith('/admin')
        ? 'admin'
        : demoRole;

  const consumerNavItems = [
    { to: '/', label: 'Home', icon: Home, end: true },
    {
      to: '/food',
      label: 'SeatServe · Order',
      icon: UtensilsCrossed,
      badge: cartTotalCount > 0 ? cartTotalCount : null,
    },
    { to: '/gates', label: 'GateFlow · Entry', icon: Compass },
    { to: '/buddy', label: 'Arena Buddy', icon: MessageSquare },
    { to: '/tickets', label: selectedVenue.terminology.passesNavLabel, icon: Ticket },
    { to: '/shuttle-parking', label: selectedVenue.terminology.transitNavLabel, icon: Bus },
  ];

  const opsNavItems = [
    { to: '/admin', label: 'Venue Admin', icon: LayoutDashboard },
    { to: '/vendor', label: 'Food Vendor Kitchen', icon: ChefHat },
    { to: '/runner', label: 'Delivery Runner', icon: Bike },
  ];

  const mobilePrimaryTabs = [
    { to: '/', label: 'Home', icon: Home, end: true },
    { to: '/food', label: 'SeatServe', icon: ShoppingBag, badge: cartTotalCount },
    { to: '/gates', label: 'GateFlow', icon: Compass },
    { to: '/buddy', label: 'Buddy', icon: MessageSquare },
  ];

  const navLinkClass = ({ isActive }) =>
    `flex items-center justify-between gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
      isActive
        ? 'bg-[#142D25] text-white'
        : 'text-[#35433D] hover:bg-[#F2F4F0] hover:text-[#18221D]'
    }`;

  const opsNavLinkClass = ({ isActive }) =>
    `flex items-center justify-between gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
      isActive
        ? 'bg-[#B9F34D] text-[#142D25]'
        : 'text-[#DCE6E1] hover:bg-[#1F4237] hover:text-white'
    }`;

  const opsRoleMeta = {
    admin: { title: 'Venue Operations Lead', icon: Shield },
    vendor: { title: `${selectedVenue.vendors[0]?.name || 'Vendor'} Kitchen`, icon: ChefHat },
    runner: { title: 'SeatServe Runner #04', icon: Bike },
  }[activeOpsRole] || { title: 'Operations Preview', icon: Shield };

  const ActiveProfileIcon = isOpsMode ? opsRoleMeta.icon : User;

  return (
    <div className="min-h-screen bg-[#FAFAF7] text-[#18221D]">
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
                className={`block text-[10px] font-medium ${
                  isOpsMode ? 'text-[#B9F34D]' : 'text-[#526059]'
                }`}
              >
                {isOpsMode ? 'Operations Preview' : 'Enjoy more. Wait less.'}
              </span>
            </div>
          </Link>
        </div>

        <div className="flex-1 overflow-y-auto px-3 py-4">
          {isOpsMode ? (
            <div className="space-y-6">
              <div>
                <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-[#9BB0A6]">
                  Operational Interfaces
                </p>
                <nav className="mt-2 space-y-1">
                  {opsNavItems.map((item) => {
                    const Icon = item.icon;
                    return (
                      <NavLink key={item.to} to={item.to} className={opsNavLinkClass}>
                        <span className="flex items-center gap-3">
                          <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} />
                          {item.label}
                        </span>
                      </NavLink>
                    );
                  })}
                </nav>
              </div>

              <div>
                <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-[#9BB0A6]">
                  Consumer Experience
                </p>
                <nav className="mt-2 space-y-1">
                  {consumerNavItems.map((item) => {
                    const Icon = item.icon;
                    return (
                      <NavLink
                        key={item.to}
                        to={item.to}
                        end={item.end}
                        className={opsNavLinkClass}
                      >
                        <span className="flex items-center gap-3">
                          <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} />
                          {item.label}
                        </span>
                      </NavLink>
                    );
                  })}
                </nav>
              </div>
            </div>
          ) : (
            <div className="space-y-6">
              <div>
                <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-[#526059]">
                  {selectedVenue.typeLabel} Companion
                </p>
                <nav className="mt-2 space-y-1">
                  {consumerNavItems.map((item) => {
                    const Icon = item.icon;
                    return (
                      <NavLink
                        key={item.to}
                        to={item.to}
                        end={item.end}
                        className={navLinkClass}
                      >
                        <span className="flex items-center gap-3">
                          <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} />
                          {item.label}
                        </span>
                        {item.badge ? (
                          <span className="rounded-full bg-[#B9F34D] px-2 py-0.5 text-[10px] font-bold text-[#142D25]">
                            {item.badge}
                          </span>
                        ) : null}
                      </NavLink>
                    );
                  })}
                </nav>
              </div>

              <div>
                <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-[#526059]">
                  Operations Views (Demo)
                </p>
                <nav className="mt-2 space-y-1">
                  {opsNavItems.map((item) => {
                    const Icon = item.icon;
                    return (
                      <NavLink key={item.to} to={item.to} className={navLinkClass}>
                        <span className="flex items-center gap-3">
                          <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} />
                          {item.label}
                        </span>
                      </NavLink>
                    );
                  })}
                </nav>
              </div>
            </div>
          )}
        </div>

        <div
          className={`space-y-3 border-t p-3 ${
            isOpsMode ? 'border-[#25473C]' : 'border-[#E3E6E1]'
          }`}
        >
          <RoleSwitcher />
          <div
            className={`flex items-center gap-3 rounded-lg border px-3 py-2.5 ${
              isOpsMode
                ? 'border-[#25473C] bg-[#19382E]'
                : 'border-[#E3E6E1] bg-[#FAFAF7]'
            }`}
          >
            <div
              className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${
                isOpsMode ? 'bg-[#B9F34D] text-[#142D25]' : 'bg-[#142D25] text-white'
              }`}
            >
              <ActiveProfileIcon className="h-4 w-4" strokeWidth={1.75} />
            </div>
            <div className="min-w-0">
              <p className="truncate text-xs font-semibold">
                {isOpsMode ? opsRoleMeta.title : selectedVenue.visitor.name}
              </p>
              <p
                className={`truncate text-[11px] ${
                  isOpsMode ? 'text-[#B9CBC2]' : 'text-[#526059]'
                }`}
              >
                {selectedVenue.name}
              </p>
            </div>
          </div>
        </div>
      </aside>

      {/* Mobile Compact Header */}
      <header
        className={`sticky top-0 z-30 flex h-14 items-center justify-between border-b px-4 lg:hidden ${
          isOpsMode
            ? 'border-[#25473C] bg-[#142D25] text-white'
            : 'border-[#E3E6E1] bg-white text-[#18221D]'
        }`}
      >
        <Link to={isOpsMode ? '/admin' : '/'} className="flex items-center gap-2">
          <img src={arenaMark} alt="ARENA360 logo" className="h-7 w-7 rounded-md" />
          <div>
            <span className="font-display text-sm font-extrabold tracking-tight">
              ARENA360
            </span>
            <span
              className={`block text-[10px] leading-none ${
                isOpsMode ? 'text-[#B9F34D]' : 'text-[#526059]'
              }`}
            >
              {isOpsMode ? opsRoleMeta.title : 'Enjoy more. Wait less.'}
            </span>
          </div>
        </Link>

        <button
          type="button"
          onClick={() => setMobileMenuOpen(true)}
          aria-label="Open navigation menu"
          className={`inline-flex h-9 w-9 items-center justify-center rounded-lg border ${
            isOpsMode
              ? 'border-[#2B5246] bg-[#1A3B30] text-white'
              : 'border-[#E3E6E1] bg-[#FAFAF7] text-[#18221D]'
          }`}
        >
          <Menu className="h-5 w-5" strokeWidth={1.75} />
        </button>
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
            <div className="flex h-14 items-center justify-between border-b border-[#E3E6E1] px-4">
              <span className="font-display text-sm font-bold text-[#18221D]">
                Navigation & Demo Switch
              </span>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close navigation menu"
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[#E3E6E1] text-[#18221D]"
              >
                <X className="h-4 w-4" strokeWidth={1.75} />
              </button>
            </div>

            <div className="flex-1 space-y-5 overflow-y-auto p-4">
              <RoleSwitcher onSwitched={() => setMobileMenuOpen(false)} />

              <div>
                <p className="px-2 text-[11px] font-semibold uppercase tracking-wider text-[#526059]">
                  {selectedVenue.typeLabel} Pages
                </p>
                <nav className="mt-2 space-y-1">
                  {consumerNavItems.map((item) => {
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
                          <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} />
                          {item.label}
                        </span>
                      </NavLink>
                    );
                  })}
                </nav>
              </div>

              <div>
                <p className="px-2 text-[11px] font-semibold uppercase tracking-wider text-[#526059]">
                  Operations Interfaces
                </p>
                <nav className="mt-2 space-y-1">
                  {opsNavItems.map((item) => {
                    const Icon = item.icon;
                    return (
                      <NavLink
                        key={item.to}
                        to={item.to}
                        onClick={() => setMobileMenuOpen(false)}
                        className={navLinkClass}
                      >
                        <span className="flex items-center gap-3">
                          <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} />
                          {item.label}
                        </span>
                      </NavLink>
                    );
                  })}
                </nav>
              </div>
            </div>

            <div className="border-t border-[#E3E6E1] bg-[#FAFAF7] p-4">
              <p className="text-xs font-semibold text-[#18221D]">
                {selectedVenue.visitor.name}
              </p>
              <p className="text-[11px] text-[#526059]">
                {selectedVenue.name} · {selectedVenue.visitor.tier}
              </p>
            </div>
          </div>
        </div>
      ) : null}

      {/* Main Content Area */}
      <div className="flex min-h-screen flex-col lg:pl-64">
        <DemoBanner isAdminView={isOpsMode} />
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 pb-24 sm:px-6 lg:px-8 lg:pb-10">
          {children}
        </main>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav
        aria-label="Mobile quick navigation"
        className="fixed inset-x-0 bottom-0 z-30 grid h-16 grid-cols-5 border-t border-[#E3E6E1] bg-white lg:hidden"
      >
        {mobilePrimaryTabs.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-1 text-[11px] font-medium ${
                  isActive ? 'text-[#142D25]' : 'text-[#526059]'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <span
                    className={`relative flex h-7 w-11 items-center justify-center rounded-full ${
                      isActive ? 'bg-[#B9F34D] text-[#142D25]' : 'bg-transparent'
                    }`}
                  >
                    <Icon className="h-4 w-4" strokeWidth={1.85} />
                    {item.badge > 0 ? (
                      <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[#142D25] px-1 text-[9px] font-bold text-[#B9F34D]">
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
          className="flex flex-col items-center justify-center gap-1 text-[11px] font-medium text-[#526059]"
        >
          <span className="flex h-7 w-11 items-center justify-center rounded-full">
            <Menu className="h-4 w-4" strokeWidth={1.85} />
          </span>
          <span>More</span>
        </button>
      </nav>
    </div>
  );
}
