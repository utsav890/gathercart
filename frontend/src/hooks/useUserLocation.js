import { useCallback, useEffect, useState } from "react";

const STORAGE_KEY = "gc_user_location";
const AUTO_ATTEMPTED_KEY = "gc_location_auto_attempted";
const LOCATION_EVENT = "gc-location-updated";

function readStoredLocation() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : { pin: "", city: "", label: "" };
  } catch {
    return { pin: "", city: "", label: "" };
  }
}

async function fetchIpLocationFallback() {
  try {
    const resp = await fetch("https://ipwho.is/", { headers: { Accept: "application/json" } });
    if (!resp.ok) return null;
    const data = await resp.json();
    if (!data || data.success === false) return null;
    const pin = data.postal ? String(data.postal) : "";
    const city = data.city || data.region || "";
    if (!pin && !city) return null;
    const label = [pin, city].filter(Boolean).join(" · ");
    return { pin, city, label };
  } catch {
    return null;
  }
}

export function useUserLocation({ autoDetect = true } = {}) {
  const [location, setLocationState] = useState(readStoredLocation);
  const [detecting, setDetecting] = useState(false);
  const [locationError, setLocationError] = useState("");

  useEffect(() => {
    const onSync = () => setLocationState(readStoredLocation());
    window.addEventListener(LOCATION_EVENT, onSync);
    return () => window.removeEventListener(LOCATION_EVENT, onSync);
  }, []);

  const saveLocation = useCallback((next) => {
    setLocationState(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      window.dispatchEvent(new Event(LOCATION_EVENT));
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
      window.dispatchEvent(new Event(LOCATION_EVENT));
    } catch {
      // Ignore
    }
  }, []);

  const detectLocation = useCallback(
    async ({ silent = false } = {}) => {
      if (!silent) setLocationError("");
      setDetecting(true);
      try {
        if (typeof navigator !== "undefined" && navigator.geolocation) {
          try {
            const coords = await new Promise((resolve, reject) => {
              navigator.geolocation.getCurrentPosition(
                (pos) => resolve(pos.coords),
                (err) => reject(err),
                { enableHighAccuracy: false, timeout: 6000, maximumAge: 300000 }
              );
            });
            const resp = await fetch(
              `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${coords.latitude}&lon=${coords.longitude}`,
              { headers: { Accept: "application/json" } }
            );
            if (resp.ok) {
              const data = await resp.json();
              const addr = data.address || {};
              const pin = addr.postcode || "";
              const city = addr.city || addr.town || addr.suburb || addr.state_district || "";
              const label = [pin, city].filter(Boolean).join(" · ") || "Detected area";
              const next = { pin, city, label };
              saveLocation(next);
              return next;
            }
          } catch {
            // Fall through to IP-based fallback
          }
        }

        const ipLoc = await fetchIpLocationFallback();
        if (ipLoc) {
          saveLocation(ipLoc);
          return ipLoc;
        }

        if (!silent) {
          setLocationError("Could not detect location automatically. Enter your PIN or city manually.");
        }
        return null;
      } finally {
        setDetecting(false);
      }
    },
    [saveLocation]
  );

  useEffect(() => {
    if (!autoDetect) return;
    const current = readStoredLocation();
    if (current.pin || current.city) return;
    try {
      if (sessionStorage.getItem(AUTO_ATTEMPTED_KEY)) return;
      sessionStorage.setItem(AUTO_ATTEMPTED_KEY, "1");
    } catch {
      // Ignore sessionStorage errors
    }

    let cancelled = false;
    (async () => {
      if (typeof navigator !== "undefined" && navigator.permissions?.query) {
        try {
          const perm = await navigator.permissions.query({ name: "geolocation" });
          if (cancelled) return;
          if (perm.state === "granted") {
            await detectLocation({ silent: true });
            return;
          }
        } catch {
          // Permissions API not available, use silent IP fallback
        }
      }
      if (!cancelled) {
        setDetecting(true);
        const ipLoc = await fetchIpLocationFallback();
        if (!cancelled && ipLoc) {
          saveLocation(ipLoc);
        }
        if (!cancelled) setDetecting(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [autoDetect, detectLocation, saveLocation]);

  return {
    location,
    detecting,
    locationError,
    detectLocation,
    saveLocation,
    clearLocation,
  };
}
