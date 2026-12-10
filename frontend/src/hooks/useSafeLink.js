import { useState } from "react";
import api from "../api/client";

export function useSafeLink() {
  const [safeLinkInfo, setSafeLinkInfo] = useState(null);

  const openSafeLink = async (productId) => {
    try {
      const res = await api.get(`/products/${productId}/outbound`);
      setSafeLinkInfo(res.data);
    } catch {
      // Ignore if unavailable
    }
  };

  return {
    safeLinkInfo,
    openSafeLink,
    closeSafeLink: () => setSafeLinkInfo(null),
  };
}
