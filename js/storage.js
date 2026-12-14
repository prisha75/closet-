// IndexedDB keeps guest wardrobe photographs and structured data on this device.
import { apiFetch, isSignedIn } from "./api.js";

const DATABASE_NAME = "closetmuse-local";
const DATABASE_VERSION = 1;
const STORES = { items: "items", outfits: "outfits", history: "history" };

// Open or create the local database and its object stores.
export function openDatabase() {
  return new Promise((resolve, reject) => {
    if (!("indexedDB" in window)) {
      reject(new Error("This browser does not support local wardrobe storage."));
      return;
    }
    const request = indexedDB.open(DATABASE_NAME, DATABASE_VERSION);
    request.onupgradeneeded = () => {
      const database = request.result;
      Object.values(STORES).forEach((storeName) => {
        if (!database.objectStoreNames.contains(storeName)) {
          database.createObjectStore(storeName, { keyPath: "id" });
        }
      });
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error || new Error("Could not open local storage."));
  });
}

// Run a single IndexedDB request and return its result or an explicit error.
async function requestStore(storeName, mode, action) {
  const database = await openDatabase();
  return new Promise((resolve, reject) => {
    const transaction = database.transaction(storeName, mode);
    const request = action(transaction.objectStore(storeName));
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error || new Error("Local storage request failed."));
    transaction.onabort = () => reject(transaction.error || new Error("Local storage transaction was aborted."));
    transaction.oncomplete = () => database.close();
  });
}

// Add an item to the closet; return the saved record.
export async function addItem(item) {
  if (isSignedIn()) {
    if (!(item.image instanceof Blob)) throw new Error("A JPEG, PNG or WebP photo is required.");
    const form = new FormData();
    form.append("image", item.image, "closet-item.jpg");
    form.append("client_ref", item.id || "");
    form.append("tags", JSON.stringify({
      name: item.name,
      subType: item.subType || item.sub_type || "other",
      category: item.category,
      color: item.color || item.main_colour || "black",
      secondaryColor: item.secondaryColor || item.secondary_colour || null,
      pattern: item.pattern || "solid",
      formality: item.formality || 2,
      season: item.season || "all",
      warmth: item.warmth || 2,
      waterproof: Boolean(item.waterproof),
      metalTone: item.metalTone || item.metal_tone || "none",
      laundry: Boolean(item.laundry || item.in_laundry),
      notes: item.notes || "",
    }));
    const saved = await apiFetch("/items", { method: "POST", body: form });
    return mapItem(saved);
  }
  return requestStore(STORES.items, "readwrite", (store) => store.add(item));
}

// Return every item from the local closet.
export async function getItems() {
  if (isSignedIn()) {
    const result = await apiFetch("/items?limit=100&offset=0");
    return result.items.map(mapItem);
  }
  return requestStore(STORES.items, "readonly", (store) => store.getAll());
}

// Replace the stored version of one closet item.
export async function updateItem(item) {
  if (isSignedIn()) {
    const saved = await apiFetch(`/items/${item.id}`, {
      method: "PATCH",
      body: JSON.stringify({
        sub_type: item.subType,
        main_colour: item.color,
        secondary_colour: item.secondaryColor || null,
        pattern: item.pattern,
        formality: item.formality,
        season: Array.isArray(item.season) ? item.season : [item.season || "all"],
        warmth: item.warmth,
        waterproof: item.waterproof,
        metal_tone: item.metalTone,
        in_laundry: Boolean(item.laundry),
        notes: item.notes || null,
      }),
    });
    return mapItem(saved);
  }
  return requestStore(STORES.items, "readwrite", (store) => store.put(item));
}

// Delete one closet item by its stable identifier.
export async function deleteItem(id) {
  if (isSignedIn()) return apiFetch(`/items/${id}`, { method: "DELETE" });
  return requestStore(STORES.items, "readwrite", (store) => store.delete(id));
}

// Save an outfit as a favorite, preserving the original outfit data.
export async function addOutfit(outfit) {
  if (isSignedIn()) {
    const ids = outfit.items.map((item) => Number(item.id)).filter(Number.isFinite);
    return apiFetch("/outfits", {
      method: "POST",
      body: JSON.stringify({
        name: outfit.name || null,
        occasion: outfit.occasion || "casual day",
        item_ids: ids,
        score: outfit.score,
        explanation: outfit.explanation,
        weather_snapshot: outfit.weatherSnapshot || null,
      }),
    });
  }
  return requestStore(STORES.outfits, "readwrite", (store) => store.put(outfit));
}

// Return saved favorite outfits.
export async function getOutfits() {
  if (isSignedIn()) {
    const result = await apiFetch("/outfits?limit=100&offset=0");
    const closet = await getItems();
    const byId = new Map(closet.map((item) => [Number(item.id), item]));
    return result.outfits.map((outfit) => ({
      ...mapSavedOutfit(outfit),
      items: (outfit.item_ids || []).map((id) => byId.get(Number(id))).filter(Boolean),
    }));
  }
  return requestStore(STORES.outfits, "readonly", (store) => store.getAll());
}

// Remove a saved favorite by its identifier.
export async function deleteOutfit(id) {
  if (isSignedIn()) return apiFetch(`/outfits/${id}`, { method: "DELETE" });
  return requestStore(STORES.outfits, "readwrite", (store) => store.delete(id));
}

// Add an outfit wear event to the local history log.
export async function addWearEvent(event) {
  if (isSignedIn()) {
    return apiFetch("/history/wear", {
      method: "POST",
      body: JSON.stringify({
        item_ids: event.itemIds.map(Number),
        outfit_id: Number.isFinite(Number(event.outfitId)) ? Number(event.outfitId) : null,
        worn_on: event.wornAt ? new Date(event.wornAt).toISOString().slice(0, 10) : null,
      }),
    });
  }
  return requestStore(STORES.history, "readwrite", (store) => store.put(event));
}

// Return the wear log used to reduce repeated outfit suggestions.
export async function getWearHistory() {
  if (isSignedIn()) {
    const result = await apiFetch("/history?limit=100&offset=0");
    return result.history.map((event) => ({
      id: event.id,
      outfitId: event.outfit_id,
      itemIds: event.item_ids,
      items: event.item_ids.map((id) => ({ id })),
      wornAt: `${event.worn_on}T12:00:00.000Z`,
    }));
  }
  return requestStore(STORES.history, "readonly", (store) => store.getAll());
}

// Map backend snake_case item fields back to the existing UI shape.
function mapItem(item) {
  return {
    id: String(item.id),
    name: item.notes || item.sub_type || "Clothing item",
    category: item.category,
    subType: item.sub_type,
    color: item.main_colour,
    secondaryColor: item.secondary_colour || "",
    pattern: item.pattern,
    formality: item.formality,
    season: item.season,
    warmth: item.warmth,
    waterproof: item.waterproof,
    metalTone: item.metal_tone || "none",
    laundry: item.in_laundry,
    notes: item.notes || "",
    needsReview: false,
    createdAt: item.created_at,
    updatedAt: item.updated_at,
    imageUrl: item.thumb_url,
    thumbUrl: item.thumb_url,
  };
}

// Map saved-outfit rows back to the shape used by favorites and outfit cards.
function mapSavedOutfit(outfit) {
  return {
    id: String(outfit.id),
    name: outfit.name,
    occasion: outfit.occasion,
    score: outfit.score,
    explanation: outfit.explanation,
    weatherSnapshot: outfit.weather_snapshot,
    createdAt: outfit.created_at,
    savedAt: outfit.created_at,
    itemIds: outfit.item_ids,
    slots: outfit.slots,
  };
}

// Clear all wardrobe, favorites and wear history from this device.
export async function clearAllData() {
  if (isSignedIn()) throw new Error("Use account deletion in Settings to remove your account.");
  const database = await openDatabase();
  await Promise.all(Object.values(STORES).map((storeName) => new Promise((resolve, reject) => {
    const request = database.transaction(storeName, "readwrite").objectStore(storeName).clear();
    request.onsuccess = () => resolve();
    request.onerror = () => reject(request.error || new Error("Could not delete local data."));
  })));
  database.close();
}
