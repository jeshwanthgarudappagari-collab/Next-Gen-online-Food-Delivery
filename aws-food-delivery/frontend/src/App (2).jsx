import { useState } from "react";
import Navbar from "./components/Navbar";
import { AuthProvider, useAuth } from "./context/AuthContext";
import AuthPage from "./pages/AuthPage";
import CustomerDashboard from "./pages/CustomerDashboard";
import DeliveryDashboard from "./pages/DeliveryDashboard";
import RestaurantDashboard from "./pages/RestaurantDashboard";

function AppShell() {
  const { user, loading } = useAuth();
  const [notifications, setNotifications] = useState([]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm font-medium text-slate-500">
        Loading CloudBite...
      </div>
    );
  }

  if (!user) {
    return <AuthPage />;
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar notifications={notifications} />
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {user.role === "customer" && (
          <CustomerDashboard onNotificationsUpdate={setNotifications} />
        )}
        {user.role === "restaurant" && (
          <RestaurantDashboard onNotificationsUpdate={setNotifications} />
        )}
        {user.role === "delivery" && (
          <DeliveryDashboard onNotificationsUpdate={setNotifications} />
        )}
      </main>
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppShell />
    </AuthProvider>
  );
}
