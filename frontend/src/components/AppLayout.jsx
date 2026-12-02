import { useEffect, useRef, useState } from "react";
import {
  Boxes,
  FileBarChart,
  Building2,
  ChevronRight,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Sparkles,
  Truck,
  Users,
  X,
} from "lucide-react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import {
  getFocusableElements,
  getFocusTargetAfterTab,
} from "./focusManagement";

const navigation = [
  { label: "Dashboard", to: "/", icon: LayoutDashboard },
  { label: "Reports", to: "/reports", icon: FileBarChart },
  { label: "Products", to: "/products", icon: Package },
  { label: "Inventory", to: "/inventory", icon: Boxes },
  { label: "Customers", to: "/customers", icon: Users },
  { label: "Suppliers", to: "/suppliers", icon: Building2 },
  { label: "Sales Orders", to: "/sales-orders", icon: ChevronRight },
  { label: "Purchase Orders", to: "/purchase-orders", icon: Truck },
  { label: "AI Assistant", to: "/assistant", icon: Sparkles },
];

export default function AppLayout() {
  const { user, role, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const mobileMenuButtonRef = useRef(null);
  const mobileMenuRef = useRef(null);
  const currentPage =
    navigation.find((item) => item.to === location.pathname)?.label ?? "Dashboard";

  useEffect(() => {
    if (!mobileMenuOpen) return undefined;
    const menu = mobileMenuRef.current;
    if (!menu) return undefined;

    const previousFocus = document.activeElement;
    const focusableElements = getFocusableElements(menu);
    (focusableElements[0] || menu).focus();

    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        setMobileMenuOpen(false);
        return;
      }
      if (event.key !== "Tab") return;

      const target = getFocusTargetAfterTab({
        container: menu,
        focusableElements: getFocusableElements(menu),
        activeElement: document.activeElement,
        shiftKey: event.shiftKey,
      });
      if (target) {
        event.preventDefault();
        target.focus();
      }
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      const focusTarget = mobileMenuButtonRef.current?.isConnected
        ? mobileMenuButtonRef.current
        : previousFocus;
      if (focusTarget?.isConnected) focusTarget.focus();
    };
  }, [mobileMenuOpen]);

  const handleLogout = () => {
    logout();
    navigate("/login", { replace: true });
  };

  const navContent = (
    <>
      <div className="flex items-center gap-3 px-5 py-5">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-lg font-bold text-white">
          O
        </div>
        <div>
          <p className="font-bold tracking-tight text-slate-950">ORBIT AI</p>
          <p className="text-xs text-slate-500">Business operations</p>
        </div>
      </div>
      <nav
        className="min-h-0 flex-1 space-y-1 overflow-y-auto px-3 py-3"
        aria-label="Main navigation"
      >
        {navigation.map(({ label, to, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            onClick={() => setMobileMenuOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                isActive
                  ? "bg-indigo-50 text-indigo-700"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-950"
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="mt-auto border-t border-slate-200 p-4">
        <div className="mb-3 min-w-0">
          <p className="truncate text-sm font-semibold text-slate-800">
            {user?.full_name || user?.email}
          </p>
          <p className="mt-0.5 text-xs capitalize text-slate-500">{role}</p>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center gap-2 rounded-lg px-2 py-2 text-sm text-slate-600 hover:bg-slate-100 hover:text-slate-950"
        >
          <LogOut className="h-4 w-4" />
          Sign out
        </button>
      </div>
    </>
  );

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 md:flex">
      <aside className="hidden h-screen w-64 shrink-0 flex-col border-r border-slate-200 bg-white md:flex">
        {navContent}
      </aside>

      {mobileMenuOpen && (
        <div className="fixed inset-0 z-40 md:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-slate-950/40"
            aria-label="Close navigation menu"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside
            ref={mobileMenuRef}
            id="mobile-navigation"
            className="relative flex h-full w-72 max-w-[85vw] flex-col bg-white shadow-xl"
            role="dialog"
            aria-modal="true"
            aria-label="Main navigation"
            tabIndex={-1}
          >
            <button
              type="button"
              onClick={() => setMobileMenuOpen(false)}
              aria-label="Close navigation"
              className="absolute right-3 top-4 rounded-lg p-2 text-slate-500 hover:bg-slate-100"
            >
              <X className="h-5 w-5" />
            </button>
            {navContent}
          </aside>
        </div>
      )}

      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur md:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              ref={mobileMenuButtonRef}
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation"
              aria-expanded={mobileMenuOpen}
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 md:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <p className="text-xs font-medium text-slate-500">Workspace</p>
              <h1 className="text-sm font-semibold text-slate-900">{currentPage}</h1>
            </div>
          </div>
          <p className="hidden text-sm text-slate-600 sm:block">
            {user?.full_name || user?.email}
          </p>
        </header>
        <main className="mx-auto w-full max-w-7xl p-4 md:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
