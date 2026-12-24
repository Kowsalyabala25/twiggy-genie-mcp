import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { CartPanel } from "./components/CartPanel";
import { Navbar, type AppRoute } from "./components/Navbar";
import { OrderPreviewModal } from "./components/OrderPreviewModal";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { CartProvider, useCart } from "./context/CartContext";
import { GenieChatPage } from "./pages/GenieChatPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
import { OrdersPage } from "./pages/OrdersPage";
import { ProfilePage } from "./pages/ProfilePage";
import { RegisterPage } from "./pages/RegisterPage";
import { RestaurantDetailPage } from "./pages/RestaurantDetailPage";
import { api, ApiError } from "./services/api";
import type { OrderPreviewResponse } from "./types/api";

function AuthenticatedShell() {
  const { refreshCart } = useCart();
  const [route, setRoute] = useState<AppRoute>("home");
  const [selectedRestaurantId, setSelectedRestaurantId] = useState<string | null>(null);
  const [chatInitialPrompt, setChatInitialPrompt] = useState<string | null>(null);
  const [cartDrawerOpen, setCartDrawerOpen] = useState(false);
  const [previewData, setPreviewData] = useState<OrderPreviewResponse | null>(null);
  const [previewBusy, setPreviewBusy] = useState(false);
  const [globalError, setGlobalError] = useState<string | null>(null);

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
  }, [route, selectedRestaurantId]);

  const handleOpenPreviewFromDrawer = async () => {
    setPreviewBusy(true);
    setGlobalError(null);
    try {
      const preview = await api.previewOrder(false);
      setCartDrawerOpen(false);
      setPreviewData(preview);
    } catch (err) {
      setGlobalError(err instanceof ApiError ? err.message : "Could not preview order.");
    } finally {
      setPreviewBusy(false);
    }
  };

  const handleOrderPlaced = async () => {
    setPreviewData(null);
    await refreshCart();
    setRoute("orders");
  };

  return (
    <div className="min-h-screen bg-[#FDF8F3] text-[#1E1B18]">
      <Navbar
        activeRoute={route}
        onNavigate={(next) => {
          setRoute(next);
          setCartDrawerOpen(false);
        }}
        onOpenCartDrawer={route === "chat" ? undefined : () => setCartDrawerOpen(true)}
      />

      {globalError && (
        <div className="mx-auto mt-3 max-w-7xl px-4 sm:px-6">
          <div className="flex items-center justify-between rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
            <span>{globalError}</span>
            <button type="button" onClick={() => setGlobalError(null)}>
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      <main>
        {route === "home" && (
          <HomePage
            onSelectRestaurant={(id) => {
              setSelectedRestaurantId(id);
              setRoute("restaurant");
            }}
            onOpenGenieChat={(prompt) => {
              if (prompt) setChatInitialPrompt(prompt);
              setRoute("chat");
            }}
          />
        )}

        {route === "restaurant" && selectedRestaurantId && (
          <RestaurantDetailPage
            restaurantId={selectedRestaurantId}
            onBack={() => setRoute("home")}
          />
        )}

        {route === "chat" && (
          <GenieChatPage
            onNavigate={setRoute}
            onOpenPreviewModal={(preview) => setPreviewData(preview)}
            initialPrompt={chatInitialPrompt}
            onConsumeInitialPrompt={() => setChatInitialPrompt(null)}
          />
        )}

        {route === "orders" && <OrdersPage />}
        {route === "profile" && <ProfilePage />}
      </main>

      {/* Slide-over Cart Drawer for Explore / Restaurant / Orders / Profile pages */}
      {cartDrawerOpen && (
        <div className="fixed inset-0 z-40 flex justify-end bg-black/35 backdrop-blur-xs">
          <div className="flex h-full w-full max-w-md flex-col bg-[#FDF8F3] p-4 shadow-2xl">
            <div className="mb-3 flex items-center justify-between">
              <span className="text-sm font-bold text-[#1E1B18]">Your Order Cart</span>
              <button
                type="button"
                onClick={() => setCartDrawerOpen(false)}
                className="rounded-lg p-1.5 text-[#574C43] hover:bg-[#F2E8DC]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="min-h-0 flex-1">
              <CartPanel
                onPreviewOrder={handleOpenPreviewFromDrawer}
                previewBusy={previewBusy}
              />
            </div>
          </div>
        </div>
      )}

      {previewData && (
        <OrderPreviewModal
          preview={previewData}
          onClose={() => setPreviewData(null)}
          onOrderPlaced={handleOrderPlaced}
        />
      )}
    </div>
  );
}

function AppGate() {
  const { user, loading } = useAuth();
  const [authView, setAuthView] = useState<"login" | "register">("login");

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#FDF8F3] text-sm font-medium text-[#6B5E53]">
        Loading Twiggy Genie...
      </div>
    );
  }

  if (!user) {
    return authView === "login" ? (
      <LoginPage onSwitchToRegister={() => setAuthView("register")} />
    ) : (
      <RegisterPage onSwitchToLogin={() => setAuthView("login")} />
    );
  }

  return (
    <CartProvider>
      <AuthenticatedShell />
    </CartProvider>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppGate />
    </AuthProvider>
  );
}
