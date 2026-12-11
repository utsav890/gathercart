import { useState, useEffect } from "react";
import { NavLink, Outlet, useNavigate, useLocation } from "react-router-dom";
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
  ChevronDown,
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
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const handleScroll = () => setScrolled(window.scrollY > 8);
    window.addEventListener("scroll", handleScroll, { passive: true });
    return () => window.removeEventListener("scroll", handleScroll);
  }, []);

  useEffect(() => {
    setMenuOpen(false);
    setProfileOpen(false);
  }, [location.pathname]);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const isActivePath = (path) => {
    if (path === "/") return location.pathname === "/";
    return location.pathname.startsWith(path);
  };

  return (
    <div className="min-h-screen overflow-x-hidden bg-surface-50 text-surface-900 transition-colors duration-300">
      {/* Sticky Navigation */}
      <header
        className={`sticky top-0 z-50 w-full transition-all duration-300 ${
          scrolled ? "shadow-md bg-white/95 backdrop-blur-md" : "bg-transparent"
        }`}
      >
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
          {/* Logo */}
          <NavLink to="/" className="flex shrink-0 items-center gap-2.5" aria-label="GatherCart Home">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-700 text-white shadow-sm">
              <BookmarkCheck className="h-5 w-5" />
            </div>
            <span className="hidden font-display text-xl font-bold tracking-tight text-surface-900 sm:inline">
              GatherCart
            </span>
          </NavLink>

          {/* Desktop Navigation */}
          <nav className="hidden items-center gap-0.5 lg:flex" aria-label="Main navigation">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-xl px-3 py-1.5 text-sm font-medium transition-all duration-150 ${
                    isActive
                      ? "bg-brand-50 text-brand-700 shadow-sm"
                      : "text-surface-600 hover:bg-surface-100 hover:text-surface-900"
                  }`
                }
                aria-current={isActivePath(to) ? "page" : undefined}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            ))}
            {user && ["admin", "moderator"].includes(user.role) && (
              <NavLink
                to="/moderation"
                className={({ isActive }) =>
                  `flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-xl px-3 py-1.5 text-sm font-medium transition-all duration-150 ${
                    isActive
                      ? "bg-warning-600 text-white"
                      : "text-warning-700 hover:bg-warning-50 hover:text-warning-800"
                  }`
                }
              >
                <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>Moderate</span>
              </NavLink>
            )}
          </nav>

          {/* Right Side Actions */}
          <div className="flex items-center gap-2">
            {/* Theme Toggle */}
            <button
              type="button"
              onClick={() => document.documentElement.classList.toggle("dark")}
              className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-surface-200 text-surface-600 transition-all hover:bg-surface-100 hover:text-surface-900 lg:hidden"
              aria-label="Toggle theme"
            >
              <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364 6.364l-.707-.707M6.343 6.343l-.707-.707m12.728 0l-.707.707M6.343 17.657l-.707.707M16 12a4 4 0 11-8 0 4 4 0 018 0z" />
              </svg>
            </button>

            {user ? (
              <div className="relative flex items-center gap-2">
                <span className="hidden whitespace-nowrap text-sm font-medium text-surface-500 lg:inline">
                  @{user.username}
                </span>

                {/* Profile Dropdown */}
                <div className="relative">
                  <button
                    type="button"
                    onClick={() => setProfileOpen(!profileOpen)}
                    className="flex items-center gap-1.5 rounded-xl border border-surface-200 bg-white px-3 py-1.5 text-sm font-medium text-surface-700 transition-all hover:bg-surface-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-2"
                    aria-expanded={profileOpen}
                    aria-haspopup="true"
                  >
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-100 font-display text-sm font-bold text-brand-900">
                      {user.display_name?.charAt(0)?.toUpperCase() || "U"}
                    </div>
                    <span className="hidden sm:inline">Account</span>
                    <ChevronDown className="h-4 w-4 shrink-0 text-surface-400" aria-hidden="true" />
                  </button>

                  {profileOpen && (
                    <>
                      <div
                        className="fixed inset-0 z-40"
                        onClick={() => setProfileOpen(false)}
                        aria-hidden="true"
                      />
                      <div className="absolute right-0 z-50 mt-2 min-w-[200px] rounded-2xl border border-surface-200 bg-white py-1.5 shadow-xl animate-scale-in">
                        <NavLink
                          to="/profile"
                          onClick={() => setProfileOpen(false)}
                          className="flex items-center gap-2.5 px-3.5 py-2 text-sm text-surface-700 hover:bg-surface-50"
                        >
                          <User className="h-4 w-4 shrink-0" aria-hidden="true" />
                          <span>Profile</span>
                        </NavLink>
                        <NavLink
                          to="/lists"
                          onClick={() => setProfileOpen(false)}
                          className="flex items-center gap-2.5 px-3.5 py-2 text-sm text-surface-700 hover:bg-surface-50"
                        >
                          <ShoppingBag className="h-4 w-4 shrink-0" aria-hidden="true" />
                          <span>My Lists</span>
                        </NavLink>
                        <NavLink
                          to="/collections"
                          onClick={() => setProfileOpen(false)}
                          className="flex items-center gap-2.5 px-3.5 py-2 text-sm text-surface-700 hover:bg-surface-50"
                        >
                          <FolderHeart className="h-4 w-4 shrink-0" aria-hidden="true" />
                          <span>Collections</span>
                        </NavLink>
                        <NavLink
                          to="/notifications"
                          onClick={() => setProfileOpen(false)}
                          className="flex items-center gap-2.5 px-3.5 py-2 text-sm text-surface-700 hover:bg-surface-50"
                        >
                          <Bell className="h-4 w-4 shrink-0" aria-hidden="true" />
                          <span>Notifications</span>
                        </NavLink>
                        <hr className="my-1.5 border-surface-200" />
                        <button
                          onClick={handleLogout}
                          className="flex w-full items-center gap-2.5 px-3.5 py-2 text-sm font-medium text-danger-600 hover:bg-danger-50"
                        >
                          <LogOut className="h-4 w-4 shrink-0" aria-hidden="true" />
                          <span>Sign out</span>
                        </button>
                      </div>
                    </>
                  )}
                </div>

                {/* Mobile Menu Button */}
                <button
                  type="button"
                  onClick={() => setMenuOpen(!menuOpen)}
                  aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
                  aria-expanded={menuOpen}
                  className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-surface-200 text-surface-600 transition-all hover:bg-surface-100 hover:text-surface-900 lg:hidden"
                >
                  {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
                </button>
              </div>
            ) : (
              <div className="flex shrink-0 items-center gap-2 lg:gap-3">
                <NavLink
                  to="/login"
                  className="hidden shrink-0 whitespace-nowrap rounded-xl border border-surface-300 bg-white px-4 py-2 text-sm font-medium text-surface-800 transition-all hover:bg-surface-50 lg:inline-flex"
                >
                  Sign in
                </NavLink>
                <NavLink
                  to="/register"
                  className="inline-flex shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white shadow-sm transition-all hover:bg-brand-800 active:bg-brand-900"
                >
                  <PlusCircle className="h-4 w-4" aria-hidden="true" />
                  <span className="hidden sm:inline">Get Started</span>
                </NavLink>
                <button
                  type="button"
                  onClick={() => setMenuOpen(!menuOpen)}
                  aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
                  aria-expanded={menuOpen}
                  className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-surface-200 text-surface-600 transition-all hover:bg-surface-100 hover:text-surface-900 lg:hidden"
                >
                  {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Responsive Drawer Menu */}
        {menuOpen && (
          <div className="mx-auto mt-2 max-w-7xl px-4 pb-4 animate-slide-down lg:hidden">
            <div className="rounded-2xl border border-surface-200 bg-white p-3 shadow-lg">
              <nav className="grid grid-cols-2 gap-1.5 sm:grid-cols-3 md:grid-cols-5" aria-label="Menu navigation">
                {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={to === "/"}
                    onClick={() => setMenuOpen(false)}
                    className={({ isActive }) =>
                      `flex flex-col items-center gap-1.5 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                        isActive
                          ? "bg-brand-50 text-brand-700"
                          : "text-surface-700 hover:bg-surface-100"
                      }`
                    }
                  >
                    <Icon className="h-5 w-5 shrink-0" aria-hidden="true" />
                    <span className="truncate">{label}</span>
                  </NavLink>
                ))}
                {user && ["admin", "moderator"].includes(user.role) && (
                  <NavLink
                    to="/moderation"
                    onClick={() => setMenuOpen(false)}
                    className={({ isActive }) =>
                      `flex flex-col items-center gap-1.5 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                        isActive
                          ? "bg-warning-600 text-white"
                          : "text-warning-700 hover:bg-warning-50"
                      }`
                    }
                  >
                    <ShieldAlert className="h-5 w-5 shrink-0" aria-hidden="true" />
                    <span className="truncate">Moderate</span>
                  </NavLink>
                )}
              </nav>
            </div>
          </div>
        )}
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 sm:py-8 lg:px-8">
        <Outlet />
      </main>

      {/* Mobile Bottom Navigation */}
      <nav
        className="fixed bottom-0 left-0 right-0 z-50 border-t border-surface-200 bg-white/95 backdrop-blur-md md:hidden"
        aria-label="Mobile navigation"
      >
        <div className="grid grid-cols-7 px-1 py-1.5">
          {MOBILE_NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-0.5 rounded-xl py-1.5 text-[10px] font-medium transition-all ${
                  isActive ? "text-brand-700" : "text-surface-500 hover:text-surface-900"
                }`
              }
            >
              <Icon className="h-5 w-5" aria-hidden="true" />
              <span className="truncate max-w-full">{label}</span>
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}