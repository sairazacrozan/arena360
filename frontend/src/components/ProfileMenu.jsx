import { useState } from 'react';
import { Bike, ChefHat, ChevronUp, Shield, User } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useDemoRole } from '../hooks/useDemoRole';

const ROLE_OPTIONS = [
  { id: 'visitor', label: 'Visitor App', sub: 'Guest companion', route: '/', icon: User },
  { id: 'admin', label: 'Venue Admin', sub: 'Congestion & ops', route: '/admin', icon: Shield },
  { id: 'vendor', label: 'Food Vendor', sub: 'Kitchen board', route: '/vendor', icon: ChefHat },
  { id: 'runner', label: 'Delivery Runner', sub: 'Drop-off queue', route: '/runner', icon: Bike },
];

export default function ProfileMenu({
  userName,
  venueName,
  isOpsMode = false,
  onSwitched,
}) {
  const [open, setOpen] = useState(false);
  const { demoRole, setDemoRole } = useDemoRole();
  const navigate = useNavigate();
  const location = useLocation();

  const resolvedRole = location.pathname.startsWith('/admin')
    ? 'admin'
    : location.pathname.startsWith('/vendor')
      ? 'vendor'
      : location.pathname.startsWith('/runner')
        ? 'runner'
        : demoRole;

  const activeOption =
    ROLE_OPTIONS.find((opt) => opt.id === resolvedRole) || ROLE_OPTIONS[0];
  const ActiveIcon = activeOption.icon;

  const handleSelect = (option) => {
    setDemoRole(option.id);
    navigate(option.route);
    setOpen(false);
    if (onSwitched) {
      onSwitched();
    }
  };

  return (
    <div className="relative">
      {open ? (
        <div
          className="absolute bottom-full left-0 right-0 z-40 mb-2 rounded-xl border border-[#E3E6E1] bg-white p-2 text-[#18221D] shadow-lg"
          role="menu"
          aria-label="Demo workspace selector"
        >
          <div className="px-2 py-1.5">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#526059]">
              Demo Workspace
            </p>
            <p className="text-[11px] text-[#526059]">
              Switch between guest and team views
            </p>
          </div>
          <div className="mt-1 space-y-1">
            {ROLE_OPTIONS.map((option) => {
              const Icon = option.icon;
              const isActive = resolvedRole === option.id;
              return (
                <button
                  key={option.id}
                  type="button"
                  role="menuitemradio"
                  aria-checked={isActive}
                  onClick={() => handleSelect(option)}
                  className={`flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs transition-colors cursor-pointer ${
                    isActive
                      ? 'bg-[#142D25] text-white'
                      : 'text-[#18221D] hover:bg-[#F2F4F0]'
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon
                      className={`h-4 w-4 ${
                        isActive ? 'text-[#B9F34D]' : 'text-[#526059]'
                      }`}
                      strokeWidth={1.75}
                    />
                    <span>
                      <span className="block font-semibold">{option.label}</span>
                      <span
                        className={`block text-[10px] ${
                          isActive ? 'text-[#C6D5CE]' : 'text-[#526059]'
                        }`}
                      >
                        {option.sub}
                      </span>
                    </span>
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      ) : null}

      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        aria-label="Open profile and demo workspace switch"
        className={`flex w-full items-center justify-between gap-2 rounded-xl border px-3 py-2.5 text-left transition-colors cursor-pointer ${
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
            <ActiveIcon className="h-4 w-4" strokeWidth={1.75} />
          </div>
          <div className="min-w-0">
            <p className="truncate text-xs font-semibold">
              {isOpsMode ? activeOption.label : userName}
            </p>
            <p
              className={`truncate text-[11px] ${
                isOpsMode ? 'text-[#B9CBC2]' : 'text-[#526059]'
              }`}
            >
              {venueName} · {isOpsMode ? 'Demo' : 'Profile & Switch'}
            </p>
          </div>
        </div>
        <ChevronUp
          className={`h-4 w-4 shrink-0 transition-transform ${
            open ? 'rotate-180' : ''
          } ${isOpsMode ? 'text-[#B9CBC2]' : 'text-[#526059]'}`}
          strokeWidth={1.75}
        />
      </button>
    </div>
  );
}
