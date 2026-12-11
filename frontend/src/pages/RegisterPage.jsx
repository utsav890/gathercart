import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { BookmarkCheck, Mail, User, Lock, Eye, EyeOff, CheckCircle2 } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const { error: showError, warning: showWarning } = useToast();
  const [form, setForm] = useState({
    email: "",
    username: "",
    display_name: "",
    password: "",
  });
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await register(form);
      navigate("/");
    } catch (err) {
      const detail = err.response?.data?.detail;
      let message = "Could not create account.";
      if (Array.isArray(detail)) {
        message = detail.map((d) => d.msg).join(" ");
      } else if (typeof detail === "string") {
        message = detail;
      }
      setError(message);
      showError(message);
    } finally {
      setLoading(false);
    }
  };

  const validateField = (field, value) => {
    switch (field) {
      case "email":
        return value && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value) ? "Invalid email format" : "";
      case "username":
        return value && !/^[a-zA-Z0-9_]{3,}$/.test(value) ? "Username must be 3+ chars (letters, numbers, underscore)" : "";
      case "password":
        return value && value.length < 8 ? "Password must be at least 8 characters" : "";
      default:
        return "";
    }
  };

  return (
    <div className="mx-auto flex min-h-[80vh] max-w-md flex-col justify-center px-4">
      <div className="rounded-3xl border border-surface-200 bg-white p-7 shadow-sm">
        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-700 text-white">
            <BookmarkCheck className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h1 className="font-display text-xl font-bold text-surface-900">Join GatherCart</h1>
            <p className="text-xs text-surface-500">Discover products. Share good finds. Shop together.</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="label" htmlFor="email">Email</label>
            <div className="relative mt-1">
              <Mail className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" aria-hidden="true" />
              <input
                id="email"
                type="email"
                required
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                onBlur={(e) => {
                  const err = validateField("email", e.target.value);
                  if (err) showWarning(err);
                }}
                placeholder="you@example.com"
                className="input pl-10"
                autoComplete="email"
              />
            </div>
          </div>
          <div>
            <label className="label" htmlFor="username">Username</label>
            <div className="relative mt-1">
              <User className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" aria-hidden="true" />
              <input
                id="username"
                type="text"
                required
                pattern="^[a-zA-Z0-9_]+$"
                minLength={3}
                value={form.username}
                onChange={(e) => setForm({ ...form, username: e.target.value })}
                onBlur={(e) => {
                  const err = validateField("username", e.target.value);
                  if (err) showWarning(err);
                }}
                placeholder="alex_finds"
                className="input pl-10"
                autoComplete="username"
              />
            </div>
            <p className="mt-1 text-[11px] text-surface-500">Letters, numbers, underscores only (3+ chars)</p>
          </div>
          <div>
            <label className="label" htmlFor="display_name">Display Name</label>
            <div className="relative mt-1">
              <User className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" aria-hidden="true" />
              <input
                id="display_name"
                type="text"
                value={form.display_name}
                onChange={(e) => setForm({ ...form, display_name: e.target.value })}
                placeholder="Alex"
                className="input pl-10"
                autoComplete="name"
              />
            </div>
          </div>
          <div>
            <label className="label" htmlFor="password">Password</label>
            <div className="relative mt-1">
              <Lock className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" aria-hidden="true" />
              <input
                id="password"
                type={showPassword ? "text" : "password"}
                required
                minLength={8}
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                onBlur={(e) => {
                  const err = validateField("password", e.target.value);
                  if (err) showWarning(err);
                }}
                placeholder="At least 8 characters"
                className="input pl-10 pr-10"
                autoComplete="new-password"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute right-3.5 top-1/2 -translate-y-1/2 text-surface-400 hover:text-surface-600"
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            <p className="mt-1 text-[11px] text-surface-500">Minimum 8 characters</p>
          </div>

          {error && (
            <div className="rounded-xl border border-danger-200 bg-danger-50 px-3.5 py-2.5 text-xs text-danger-700" role="alert">
              <p>{error}</p>
              {error.toLowerCase().includes("already registered") && (
                <Link
                  to="/login"
                  className="mt-1 inline-block font-semibold text-brand-700 underline"
                >
                  Go to Sign in →
                </Link>
              )}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-brand-700 py-2.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-brand-800 active:bg-brand-900 disabled:opacity-50"
          >
            {loading ? "Creating account..." : "Create account"}
          </button>
        </form>

        <p className="mt-5 text-center text-xs text-surface-500">
          Already have an account?{" "}
          <Link to="/login" className="font-semibold text-brand-700 hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}