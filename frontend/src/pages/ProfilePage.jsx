import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Bookmark, Lock, Save, UserCheck, UserPlus } from "lucide-react";
import api from "../api/client";
import ProductCard from "../components/ProductCard";
import SafeLinkModal from "../components/SafeLinkModal";
import { useAuth } from "../context/AuthContext";
import { useSafeLink } from "../hooks/useSafeLink";

export default function ProfilePage() {
  const { username } = useParams();
  const { user, refreshUser } = useAuth();
  const { safeLinkInfo, openSafeLink, closeSafeLink } = useSafeLink();

  const targetUsername = username || user?.username;
  const isOwnProfile = !username || (user && user.username.toLowerCase() === username.toLowerCase());

  const [profile, setProfile] = useState(null);
  const [savedProducts, setSavedProducts] = useState([]);
  const [userPosts, setUserPosts] = useState([]);
  const [editForm, setEditForm] = useState({
    display_name: "",
    bio: "",
    location: "",
    is_private: false,
  });
  const [editing, setEditing] = useState(false);
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState("");

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 2500);
  };

  const loadProfile = useCallback(async () => {
    if (!targetUsername) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const [profRes, postsRes] = await Promise.all([
        api.get(`/users/${targetUsername}`),
        api.get(`/users/${targetUsername}/posts`),
      ]);
      setProfile(profRes.data);
      setUserPosts(postsRes.data);
      setEditForm({
        display_name: profRes.data.display_name || "",
        bio: profRes.data.bio || "",
        location: profRes.data.location || "",
        is_private: profRes.data.is_private || false,
      });
      if (isOwnProfile && user) {
        const savedRes = await api.get("/products/saved");
        setSavedProducts(savedRes.data);
      }
    } catch {
      setProfile(null);
    } finally {
      setLoading(false);
    }
  }, [targetUsername, isOwnProfile, user]);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  if (!targetUsername) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-stone-200 bg-white p-8 text-center shadow-sm">
        <h1 className="font-display text-xl font-bold text-stone-900">Your Profile</h1>
        <p className="mt-2 text-sm text-stone-500">
          Sign in to manage your profile, saved products, and privacy settings.
        </p>
        <Link
          to="/login"
          className="mt-5 inline-block rounded-xl bg-emerald-800 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-900"
        >
          Sign in
        </Link>
      </div>
    );
  }

  if (loading) return <div className="h-60 animate-pulse rounded-3xl bg-stone-200/70" />;
  if (!profile) {
    return (
      <div className="rounded-3xl border border-stone-200 bg-white p-8 text-center">
        <p className="font-display text-lg font-bold text-stone-800">User not found</p>
      </div>
    );
  }

  const handleFollowToggle = async () => {
    if (!user) return showToast("Sign in to follow contributors.");
    const res = await api.post(`/users/${profile.id}/follow`);
    setProfile((prev) => ({
      ...prev,
      is_following: res.data.following,
      followers_count: res.data.followers_count,
    }));
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    await api.patch("/auth/me/profile", editForm);
    await refreshUser();
    setEditing(false);
    showToast("Profile updated!");
    loadProfile();
  };

  return (
    <div className="space-y-6">
      {toast && (
        <div className="fixed right-4 top-20 z-50 rounded-xl bg-emerald-900 px-4 py-2.5 text-sm font-medium text-white shadow-lg">
          {toast}
        </div>
      )}

      {/* Profile Header */}
      <section className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div className="flex items-center gap-4">
            <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-emerald-800 font-display text-2xl font-bold text-white">
              {profile.display_name?.charAt(0)?.toUpperCase() || "U"}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="font-display text-2xl font-bold text-stone-900">
                  {profile.display_name}
                </h1>
                {profile.is_private && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-stone-100 px-2.5 py-0.5 text-xs text-stone-600">
                    <Lock className="h-3 w-3" /> Private
                  </span>
                )}
              </div>
              <p className="text-sm text-stone-500">@{profile.username}</p>
              {profile.bio && <p className="mt-1.5 text-sm text-stone-700">{profile.bio}</p>}
              <div className="mt-2 flex gap-4 text-xs font-medium text-stone-600">
                <span>
                  <strong className="text-stone-900">{profile.followers_count}</strong> followers
                </span>
                <span>
                  <strong className="text-stone-900">{profile.following_count}</strong> following
                </span>
                {profile.location && <span>📍 {profile.location}</span>}
              </div>
            </div>
          </div>

          {isOwnProfile ? (
            <button
              onClick={() => setEditing((v) => !v)}
              className="rounded-xl border border-stone-200 px-4 py-2 text-sm font-semibold text-stone-700 hover:bg-stone-50"
            >
              {editing ? "Cancel" : "Edit Profile"}
            </button>
          ) : (
            <button
              onClick={handleFollowToggle}
              className={`flex items-center gap-1.5 rounded-xl px-4 py-2 text-sm font-semibold transition ${
                profile.is_following
                  ? "border border-stone-200 bg-white text-stone-800 hover:bg-stone-50"
                  : "bg-emerald-800 text-white hover:bg-emerald-900"
              }`}
            >
              {profile.is_following ? (
                <>
                  <UserCheck className="h-4 w-4" />
                  <span>Following</span>
                </>
              ) : (
                <>
                  <UserPlus className="h-4 w-4" />
                  <span>Follow</span>
                </>
              )}
            </button>
          )}
        </div>

        {editing && (
          <form onSubmit={handleSaveProfile} className="mt-5 space-y-3 border-t border-stone-100 pt-5">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-stone-700">Display Name</label>
                <input
                  type="text"
                  required
                  value={editForm.display_name}
                  onChange={(e) => setEditForm({ ...editForm, display_name: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-stone-700">City / Area</label>
                <input
                  type="text"
                  value={editForm.location}
                  onChange={(e) => setEditForm({ ...editForm, location: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-stone-700">Bio</label>
              <textarea
                rows={2}
                value={editForm.bio}
                onChange={(e) => setEditForm({ ...editForm, bio: e.target.value })}
                className="mt-1 w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
              />
            </div>
            <label className="flex items-center gap-2 text-sm text-stone-700">
              <input
                type="checkbox"
                checked={editForm.is_private}
                onChange={(e) => setEditForm({ ...editForm, is_private: e.target.checked })}
                className="h-4 w-4 rounded border-stone-300 text-emerald-800"
              />
              <span>Keep my location private from other users</span>
            </label>
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900"
            >
              <Save className="h-4 w-4" />
              <span>Save Changes</span>
            </button>
          </form>
        )}
      </section>

      {/* Saved Products (Own Profile) */}
      {isOwnProfile && (
        <section className="space-y-3">
          <h2 className="flex items-center gap-2 font-display text-lg font-bold text-stone-900">
            <Bookmark className="h-5 w-5 text-emerald-800" />
            <span>Saved Products ({savedProducts.length})</span>
          </h2>
          {savedProducts.length === 0 ? (
            <p className="text-sm text-stone-500">You haven't saved any products yet.</p>
          ) : (
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {savedProducts.map((p) => (
                <ProductCard key={p.id} product={p} onOpenSafeLink={openSafeLink} />
              ))}
            </div>
          )}
        </section>
      )}

      {/* Shared Finds */}
      <section className="space-y-3">
        <h2 className="font-display text-lg font-bold text-stone-900">
          Shared Finds ({userPosts.length})
        </h2>
        {userPosts.length === 0 ? (
          <p className="text-sm text-stone-500">No shared finds yet.</p>
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {userPosts.map((post) => (
              <ProductCard key={post.id} product={post.product} onOpenSafeLink={openSafeLink} />
            ))}
          </div>
        )}
      </section>

      <SafeLinkModal linkInfo={safeLinkInfo} onClose={closeSafeLink} />
    </div>
  );
}
