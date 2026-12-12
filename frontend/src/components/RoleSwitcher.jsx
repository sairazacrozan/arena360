import { Bike, ChefHat, Shield, User } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useDemoRole } from '../hooks/useDemoRole';

const ROLE_OPTIONS = [
  { id: 'visitor', label: 'Visitor', route: '/', icon: User },
  { id: 'admin', label: 'Admin', route: '/admin', icon: Shield },
  { id: 'vendor', label: 'Vendor', route: '/vendor', icon: ChefHat },
  { id: 'runner', label: 'Runner', route: '/runner', icon: Bike },
];

export default function RoleSwitcher({ onSwitched }) {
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

  const handleSelect = (option) => {
    setDemoRole(option.id);
    navigate(option.route);
    if (onSwitched) {
      onSwitched();
    }
  };

  return (
    <div className="rounded-xl border border-[#E3E6E1] bg-[#FAFAF7] p-3 text-[#18221D]">
      <div className="mb-2 flex items-center justify-between">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#526059]">
          Demo Role Switch
        </span>
        <span className="text-[10px] font-medium text-[#526059]">UI Preview</span>
      </div>
      <div
        className="grid grid-cols-2 gap-1 rounded-lg border border-[#E3E6E1] bg-white p-1"
        role="group"
        aria-label="Demo role switch between visitor, admin, vendor, and runner interfaces"
      >
        {ROLE_OPTIONS.map((option) => {
          const Icon = option.icon;
          const isActive = resolvedRole === option.id;
          return (
            <button
              key={option.id}
              type="button"
              onClick={() => handleSelect(option)}
              aria-pressed={isActive}
              className={`flex items-center justify-center gap-1.5 rounded-md px-2 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                isActive
                  ? option.id === 'visitor'
                    ? 'bg-[#142D25] text-white'
                    : 'bg-[#142D25] text-[#B9F34D]'
                  : 'text-[#526059] hover:bg-[#F2F4F0] hover:text-[#18221D]'
              }`}
            >
              <Icon className="h-3.5 w-3.5" strokeWidth={1.75} />
              {option.label}
            </button>
          );
        })}
      </div>
      <p className="mt-2 text-[11px] leading-snug text-[#526059]">
        Preview consumer or operational interfaces. Not real authentication.
      </p>
    </div>
  );
}
