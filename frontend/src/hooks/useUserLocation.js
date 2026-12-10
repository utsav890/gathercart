import { useCallback, useState } from "react";

const STORAGE_KEY = "gc_user_location";

function readStoredLocation() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : { pin: "", city: "", label: "" };
  } catch {
    return { pin: "", city: "", label: "" };
  }
}

export function useUserLocation() {
  const [location, setLocationState] = useState(readStoredLocation);
  const [detecting, setDetecting] = useState(false);
  const [locationError, setLocationError] = useState("");

  const saveLocation = useCallback((next) => {
    setLocationState(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage quota errors
    }
  }, []);

  const clearLocation = useCallback(() => {
    const empty = { pin: "", city: "", label: "" };
    setLocationState(empty);
    setLocationError("");
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      // Ignore
    }
  }, []);

  const detectLocation = useCallback(async () => {
    setLocationError("");
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setLocationError("Geolocation is not supported in this browser. Enter your PIN manually.");
      return null;
    }

    setDetecting(true);
    try {
      const coords = await new Promise((resolve, reject) => {
        navigator.geolocation.getCurrentPosition(
          (pos) => resolve(pos.coords),
          (err) => reject(err),
          { enableHighAccuracy: false, timeout: 8000, maximumAge: 300000 }
        );
      });

      const resp = await fetch(
        `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${coords.latitude}&lon=${coords.longitude}`,
        { headers: { Accept: "application/json" } }
      );
      if (!resp.ok) {
        throw new Error("Reverse geocoding failed");
      }
      const data = await resp.json();
      const addr = data.address || {};
      const pin = addr.postcode || "";
      const city = addr.city || addr.town || addr.suburb || addr.state_district || "";
      const label = [pin, city].filter(Boolean).join(" · ") || "Detected area";
      const next = { pin, city, label };
      saveLocation(next);
      return next;
    } catch {
      setLocationError("Could not detect location automatically. Enter your PIN or city manually.");
      return null;
    } finally {
      setDetecting(false);
    }
  }, [saveLocation]);

  return {
    location,
    detecting,
    locationError,
    detectLocation,
    saveLocation,
    clearLocation,
  };
}
