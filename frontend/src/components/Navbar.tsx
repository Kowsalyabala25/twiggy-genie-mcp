import {
  ClipboardList,
  Compass,
  LogOut,
  ShoppingBag,
  Sparkles,
  User as UserIcon,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useCart } from "../context/CartContext";

export type AppRoute = "home" | "restaurant" | "chat" | "orders" | "profile";

interface NavbarProps {
  activeRoute: AppRoute;
  onNavigate: (route: AppRoute) => void;
  onOpenCartDrawer?: () => void;
}

export function Navbar({ activeRoute, onNavigate, onOpenCartDrawer }: NavbarProps) {
  const { user, logout } = useAuth();
  const { cart } = useCart();

  const navItems: { id: AppRoute; label: string; icon: typeof Compass }[] = [
    { id: "home", label: "Explore", icon: Compass },
    { id: "chat", label: "Genie AI", icon: Sparkles },
    { id: "orders", label: "My Orders", icon: ClipboardList },
    { id: "profile", label: "Profile", icon: UserIcon },
  ];

  return (
    <header className="sticky top-0 z-30 border-b border-[#EFE3D5] bg-[#FFFDF9]/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <button
          type="button"
          onClick={() => onNavigate("home")}
          className="flex items-center gap-2.5 text-left"
        >
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#EA580C] text-white shadow-sm">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <div className="text-base font-bold tracking-tight text-[#1E1B18] sm:text-lg">
              Twiggy Genie
            </div>
            {user && (
              <div className="hidden text-xs text-[#6B5E53] sm:block">
                {user.city} · <span className="uppercase">{user.diet}</span>
                {user.allergens.length > 0 ? ` · No ${user.allergens.join(", ")}` : ""}
              </div>
            )}
          </div>
        </button>

        <nav className="hidden items-center gap-1 md:flex">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive =
              activeRoute === item.id || (activeRoute === "restaurant" && item.id === "home");
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onNavigate(item.id)}
                className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-[#FFF0E5] text-[#C2410C]"
                    : "text-[#574C43] hover:bg-[#F7EFE6] hover:text-[#1E1B18]"
                }`}
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </button>
            );
          })}
        </nav>

        <div className="flex items-center gap-2">
          {onOpenCartDrawer && (
            <button
              type="button"
              onClick={onOpenCartDrawer}
              className="relative flex items-center gap-1.5 rounded-xl border border-[#E8D8C8] bg-white px-3 py-2 text-sm font-medium text-[#1E1B18] shadow-xs hover:border-[#EA580C] hover:text-[#C2410C]"
            >
              <ShoppingBag className="h-4 w-4 text-[#EA580C]" />
              <span className="hidden sm:inline">Cart</span>
              {cart.total_items > 0 && (
                <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-[#EA580C] px-1.5 text-xs font-semibold text-white">
                  {cart.total_items}
                </span>
              )}
            </button>
          )}
          <button
            type="button"
            onClick={() => logout()}
            title="Sign out"
            className="flex items-center gap-1.5 rounded-xl border border-[#E8D8C8] bg-white px-3 py-2 text-sm font-medium text-[#574C43] hover:bg-[#F7EFE6] hover:text-[#1E1B18]"
          >
            <LogOut className="h-4 w-4" />
            <span className="hidden sm:inline">Sign out</span>
          </button>
        </div>
      </div>

      {/* Mobile navigation bar */}
      <div className="grid grid-cols-4 border-t border-[#EFE3D5] bg-[#FFFDF9] md:hidden">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive =
            activeRoute === item.id || (activeRoute === "restaurant" && item.id === "home");
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onNavigate(item.id)}
              className={`flex flex-col items-center gap-1 py-2 text-xs font-medium ${
                isActive ? "text-[#C2410C]" : "text-[#6B5E53]"
              }`}
            >
              <Icon className="h-4 w-4" />
              {item.label}
            </button>
          );
        })}
      </div>
    </header>
  );
}
