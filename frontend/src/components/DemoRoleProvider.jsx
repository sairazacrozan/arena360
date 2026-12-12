import { useState } from 'react';
import { DemoRoleContext } from '../hooks/demoRoleContext';

export function DemoRoleProvider({ children }) {
  // UI-only preview role switch for Milestone 1 ('visitor' | 'admin' | 'vendor' | 'runner').
  // Not real authentication.
  const [demoRole, setDemoRole] = useState('visitor');

  return (
    <DemoRoleContext.Provider value={{ demoRole, setDemoRole }}>
      {children}
    </DemoRoleContext.Provider>
  );
}
