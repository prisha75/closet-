// Shared API wrapper with bearer auth and single-flight refresh retries.
import { API_BASE_URL } from "./config.js";

const ACCESS_KEY = "closetmuse-access-token";
const REFRESH_KEY = "closetmuse-refresh-token";
const USER_KEY = "closetmuse-user";

const friendlyErrors = {
  INVALID_CREDENTIALS: "Email or password is incorrect.",
  INVALID_REFRESH_TOKEN: "Please sign in again.",
  EMAIL_TAKEN: "An account with this email already exists.",
  VALIDATION_ERROR: "Please check the details and try again.",
  NOT_FOUND: "That item could not be found.",
  CLOSET_TOO_SMALL: "Add a top with a bottom or a dress before generating outfits.",
  UPLOAD_TOO_LARGE: "That photo is larger than the upload limit.",
  INVALID_IMAGE: "Please choose a real JPEG, PNG or WebP image.",
  IMAGE_TOO_LARGE: "That image is too large to process.",
};

let refreshPromise = null;

export function getAccessToken() {
  return localStorage.getItem(ACCESS_KEY);
}

export function isSignedIn() {
  return Boolean(getAccessToken());
}

export function getStoredUser() {
  try { return JSON.parse(localStorage.getItem(USER_KEY) || "null"); }
  catch (error) { console.error("Could not read the saved account.", error); return null; }
}

export function signOut() {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(USER_KEY);
  window.dispatchEvent(new CustomEvent("closetmuse:signed-out"));
}

function saveSession(payload) {
  localStorage.setItem(ACCESS_KEY, payload.access_token);
  localStorage.setItem(REFRESH_KEY, payload.refresh_token);
  localStorage.setItem(USER_KEY, JSON.stringify(payload.user));
  window.dispatchEvent(new CustomEvent("closetmuse:signed-in", { detail: payload.user }));
}

export async function register(email, password, displayName = "") {
  const body = { email, password };
  if (displayName) body.display_name = displayName;
  const result = await apiFetch("/auth/register", { method: "POST", body: JSON.stringify(body) });
  saveSession(result);
  return result;
}

export async function login(email, password) {
  const result = await apiFetch("/auth/login", { method: "POST", body: JSON.stringify(bodySafe(email, password)) });
  saveSession(result);
  return result;
}

function bodySafe(email, password) {
  return { email, password };
}

export async function logout() {
  const refreshToken = localStorage.getItem(REFRESH_KEY);
  if (refreshToken) {
    try { await apiFetch("/auth/logout", { method: "POST", body: JSON.stringify({ refresh_token: refreshToken }) }); }
    catch (error) { console.error("Logout request failed.", error); }
  }
  signOut();
}

async function refreshSession() {
  if (!refreshPromise) {
    const refreshToken = localStorage.getItem(REFRESH_KEY);
    refreshPromise = (async () => {
      if (!refreshToken) throw new Error("Please sign in again.");
      const result = await apiFetch("/auth/refresh", {
        method: "POST",
        body: JSON.stringify({ refresh_token: refreshToken }),
        retryRefresh: false,
      });
      saveSession(result);
      return result.access_token;
    })().finally(() => { refreshPromise = null; });
  }
  return refreshPromise;
}

export async function apiFetch(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const token = getAccessToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
  } catch (error) {
    console.error("ClosetMuse API request failed.", error);
    throw new Error("The server could not be reached. Check that it is running.");
  }
  if (response.status === 401 && isSignedIn() && options.retryRefresh !== false) {
    try {
      await refreshSession();
      const retryHeaders = new Headers(options.headers || {});
      if (!(options.body instanceof FormData)) retryHeaders.set("Content-Type", "application/json");
      retryHeaders.set("Authorization", `Bearer ${getAccessToken()}`);
      response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers: retryHeaders });
    } catch (error) {
      signOut();
      throw new Error("Please sign in again.");
    }
  }
  if (response.status === 204) return null;
  const contentType = response.headers.get("content-type") || "";
  if (!response.ok) {
    let payload = null;
    try { payload = await response.json(); } catch (error) { console.error("Invalid API error body.", error); }
    const code = payload?.error?.code;
    throw new Error(friendlyErrors[code] || payload?.error?.message || `Request failed (${response.status}).`);
  }
  if (contentType.includes("application/json")) return response.json();
  return response;
}
