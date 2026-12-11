import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { AuthProvider } from "./context/AuthContext";
import AssistantPage from "./pages/AssistantPage";
import CollectionDetailPage from "./pages/CollectionDetailPage";
import CollectionsPage from "./pages/CollectionsPage";
import ComparePage from "./pages/ComparePage";
import DiscoverPage from "./pages/DiscoverPage";
import HomeFeedPage from "./pages/HomeFeedPage";
import HotDealsPage from "./pages/HotDealsPage";
import LoginPage from "./pages/LoginPage";
import ModerationPage from "./pages/ModerationPage";
import MyListsPage from "./pages/MyListsPage";
import NotificationsPage from "./pages/NotificationsPage";
import ProductDetailPage from "./pages/ProductDetailPage";
import ProfilePage from "./pages/ProfilePage";
import RegisterPage from "./pages/RegisterPage";
import SearchResultsPage from "./pages/SearchResultsPage";
import SharedDealPage from "./pages/SharedDealPage";
import ShareProductPage from "./pages/ShareProductPage";
import ShoppingListDetailPage from "./pages/ShoppingListDetailPage";

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={<HomeFeedPage />} />
            <Route path="/search" element={<SearchResultsPage />} />
            <Route path="/assistant" element={<AssistantPage />} />
            <Route path="/deals" element={<HotDealsPage />} />
            <Route path="/discover" element={<DiscoverPage />} />
            <Route path="/compare" element={<ComparePage />} />
            <Route path="/products/:id/compare" element={<ComparePage />} />
            <Route path="/s/:shareSlug" element={<SharedDealPage />} />
            <Route path="/share" element={<ShareProductPage />} />
            <Route path="/products/:id" element={<ProductDetailPage />} />
            <Route path="/collections" element={<CollectionsPage />} />
            <Route path="/collections/:id" element={<CollectionDetailPage />} />
            <Route path="/lists" element={<MyListsPage />} />
            <Route path="/lists/:id" element={<ShoppingListDetailPage />} />
            <Route path="/notifications" element={<NotificationsPage />} />
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/u/:username" element={<ProfilePage />} />
            <Route path="/moderation" element={<ModerationPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
