import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Bell,
  BookmarkCheck,
  Bot,
  Compass,
  Flame,
  FolderHeart,
  Home,
  LogOut,
  Menu,
  PlusCircle,
  Scale,
  ShieldAlert,
  ShoppingBag,
  User,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

const NAV_ITEMS = [
  { to: "/", label: "Home", icon: Home },
  { to: "/assistant", label: "Ask AI", icon: Bot },
  { to: "/deals", label: "Hot Deals", icon: Flame },
  { to: "/discover", label: "Discover", icon: Compass },
  { to: "/compare", label: "Compare", icon: Scale },
  { to: "/share", label: "Share", icon: PlusCircle },
  { to: "/collections", label: "Collections", icon: FolderHeart },
  { to: "/lists", label: "My Lists", icon: ShoppingBag },
  { to: "/notifications", label: "Alerts", icon: Bell },
  { to: "/profile", label: "Profile", icon: User },
];

const MOBILE_NAV_ITEMS = [
  { to: "/", label: "Home", icon: Home },
  { to: "/assistant", label: "Ask AI", icon: Bot },
  { to: "/deals", label: "Deals", icon: Flame },
  { to: "/discover", label: "Explore", icon: Compass },
  { to: "/share", label: "Share", icon: PlusCircle },
  { to: "/compare", label: "Compare", icon: Scale },
  { to: "/lists", label: "Lists", icon: ShoppingBag },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen overflow-x-hidden bg-[#FAF8F5] pb-20 text-stone-900 md:pb-10">
      {/* Sticky Floating Navigation */}
      <header className="sticky top-0 z-30 w-full px-3 pt-3 sm:px-4">
        <div className="mx-auto flex h-16 max-w-[1200px] items-center justify-between gap-3 rounded-2xl border border-stone-200/90 bg-white/95 px-4 shadow-[0_4px_20px_rgba(17,24,39,0.04)] backdrop-blur-md md:px-5">
          <NavLink to="/" className="flex shrink-0 items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#075B46] text-white shadow-sm">
              <BookmarkCheck className="h-4.5 w-4.5" />
            </div>
            <div className="min-w-0">
              <span className="block whitespace-nowrap font-display text-lg font-bold tracking-tight text-stone-900">
                GatherCart
              </span>
            </div>
          </NavLink>

          {/* Desktop Navigation (xl+ to prevent clipping on 900px-1200px viewports) */}
          <nav className="hidden items-center gap-0.5 xl:flex" aria-label="Main navigation">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `flex shrink-0 items-center gap-1 whitespace-nowrap rounded-lg px-2.5 py-1.5 text-[13px] font-medium transition-colors ${
                    isActive
                      ? "bg-[#E8EFE9] font-semibold text-[#075B46]"
                      : "text-stone-600 hover:bg-stone-100 hover:text-stone-900"
                  }`
                }
              >
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span>{label}</span>
              </NavLink>
            ))}
            {user && ["admin", "moderator"].includes(user.role) && (
              <NavLink
                to="/moderation"
                className={({ isActive }) =>
                  `flex shrink-0 items-center gap-1 whitespace-nowrap rounded-lg px-2.5 py-1.5 text-[13px] font-medium transition-colors ${
                    isActive
                      ? "bg-amber-700 text-white"
                      : "text-amber-800 hover:bg-amber-50"
                  }`
                }
              >
                <ShieldAlert className="h-3.5 w-3.5 shrink-0" />
                <span>Moderate</span>
              </NavLink>
            )}
          </nav>

          {/* Auth Actions + Medium/Mobile Drawer Toggle */}
          <div className="flex shrink-0 items-center gap-1.5 overflow-x-hidden sm:gap-2">
            {user ? (
              <div className="flex items-center gap-2">
                <span className="hidden whitespace-nowrap text-xs font-medium text-stone-500 xl:inline">
                  @{user.username}
                </span>
                <button
                  onClick={handleLogout}
                  className="flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg border border-stone-200 px-3 py-1.5 text-xs font-medium text-stone-700 transition hover:bg-stone-100"
                  title="Sign out"
                >
                  <LogOut className="h-3.5 w-3.5 shrink-0" />
                  <span className="hidden sm:inline">Sign out</span>
                </button>
              </div>
            ) : (
              <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
                <NavLink
                  to="/login"
                  className="shrink-0 whitespace-nowrap rounded-lg border border-stone-300 bg-white px-2.5 py-1.5 text-xs font-medium text-stone-800 transition hover:bg-stone-50 sm:px-3 sm:text-sm"
                >
                  Sign in
                </NavLink>
                <NavLink
                  to="/register"
                  className="shrink-0 whitespace-nowrap rounded-lg bg-[#075B46] px-2.5 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-950 sm:px-3.5 sm:text-sm"
                >
                  Get started
                </NavLink>
              </div>
            )}
            <button
              type="button"
              onClick={() => setMenuOpen((prev) => !prev)}
              aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
              aria-expanded={menuOpen}
              className="inline-flex h-9 w-9 max-w-[44px] flex-shrink-0 items-center justify-center rounded-lg border border-stone-300 text-stone-800 transition hover:bg-stone-50 xl:hidden"
            >
              {menuOpen ? (
                <X className="h-5 w-5 flex-shrink-0" />
              ) : (
                <Menu className="h-5 w-5 flex-shrink-0" />
              )}
            </button>
          </div>
        </div>

        {/* Responsive Drawer Menu for < 1280px viewports */}
        {menuOpen && (
          <div className="mx-auto mt-2 max-w-[1200px] rounded-2xl border border-stone-200 bg-white p-3 shadow-lg xl:hidden">
            <nav className="grid grid-cols-2 gap-1.5 sm:grid-cols-3 md:grid-cols-5" aria-label="Menu navigation">
              {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === "/"}
                  onClick={() => setMenuOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium transition-colors ${
                      isActive
                        ? "bg-[#E8EFE9] font-semibold text-[#075B46]"
                        : "text-stone-700 hover:bg-stone-100"
                    }`
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span className="truncate">{label}</span>
                </NavLink>
              ))}
              {user && ["admin", "moderator"].includes(user.role) && (
                <NavLink
                  to="/moderation"
                  onClick={() => setMenuOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium transition-colors ${
                      isActive
                        ? "bg-amber-700 text-white"
                        : "text-amber-800 hover:bg-amber-50"
                    }`
                  }
                >
                  <ShieldAlert className="h-4 w-4 shrink-0" />
                  <span className="truncate">Moderate</span>
                </NavLink>
              )}
            </nav>
          </div>
        )}
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-[1200px] px-4 py-5 sm:py-7">
        <Outlet />
      </main>

      {/* Mobile Bottom Navigation */}
      <nav
        className="fixed bottom-0 left-0 right-0 z-30 border-t border-stone-200 bg-white/95 backdrop-blur-md md:hidden"
        aria-label="Mobile navigation"
      >
        <div className="grid grid-cols-7 px-1 py-1.5">
          {MOBILE_NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-0.5 rounded-lg py-1 text-[10px] font-medium transition-colors ${
                  isActive ? "text-emerald-800" : "text-stone-500 hover:text-stone-900"
                }`
              }
            >
              <Icon className="h-5 w-5" />
              <span className="truncate max-w-full">{label}</span>
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}
