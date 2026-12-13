import { Suspense, lazy } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './components/AuthProvider';
import { DemoRoleProvider } from './components/DemoRoleProvider';
import { RealtimeProvider } from './components/RealtimeProvider';
import { VenueProvider } from './components/VenueProvider';
import AppShell from './layouts/AppShell';
import ArenaBuddyPage from './pages/ArenaBuddyPage';
import FanHomePage from './pages/FanHomePage';
import FoodDrinksPage from './pages/FoodDrinksPage';
import LoginPage from './pages/LoginPage';
import MyTicketsPage from './pages/MyTicketsPage';
import RegisterPage from './pages/RegisterPage';
import ShuttleParkingPage from './pages/ShuttleParkingPage';

const StadiumGatesPage = lazy(() => import('./pages/StadiumGatesPage'));
const AdminCommandCenterPage = lazy(() => import('./pages/AdminCommandCenterPage'));
const VendorOperationsPage = lazy(() => import('./pages/VendorOperationsPage'));
const RunnerOperationsPage = lazy(() => import('./pages/RunnerOperationsPage'));
const GateValidationPage = lazy(() => import('./pages/GateValidationPage'));

function RouteLoadingFallback() {
  return (
    <div className="rounded-xl border border-[#E3E6E1] bg-white p-6 text-sm text-[#526059]">
      Loading view...
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <DemoRoleProvider>
        <VenueProvider>
          <RealtimeProvider>
            <BrowserRouter>
              <AppShell>
                <Suspense fallback={<RouteLoadingFallback />}>
                  <Routes>
                    <Route path="/" element={<FanHomePage />} />
                    <Route path="/login" element={<LoginPage />} />
                    <Route path="/register" element={<RegisterPage />} />
                    <Route path="/gates" element={<StadiumGatesPage />} />
                    <Route path="/tickets" element={<MyTicketsPage />} />
                    <Route path="/food" element={<FoodDrinksPage />} />
                    <Route path="/seatserve" element={<FoodDrinksPage />} />
                    <Route path="/shuttle-parking" element={<ShuttleParkingPage />} />
                    <Route path="/buddy" element={<ArenaBuddyPage />} />
                    <Route path="/gate-validation" element={<GateValidationPage />} />
                    <Route path="/admin" element={<AdminCommandCenterPage />} />
                    <Route path="/vendor" element={<VendorOperationsPage />} />
                    <Route path="/runner" element={<RunnerOperationsPage />} />
                    <Route path="*" element={<Navigate to="/" replace />} />
                  </Routes>
                </Suspense>
              </AppShell>
            </BrowserRouter>
          </RealtimeProvider>
        </VenueProvider>
      </DemoRoleProvider>
    </AuthProvider>
  );
}
