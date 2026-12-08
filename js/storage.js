// IndexedDB keeps wardrobe photographs and structured clothing data on this device.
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
  return requestStore(STORES.items, "readwrite", (store) => store.add(item));
}

// Return every item from the local closet.
export async function getItems() {
  return requestStore(STORES.items, "readonly", (store) => store.getAll());
}

// Replace the stored version of one closet item.
export async function updateItem(item) {
  return requestStore(STORES.items, "readwrite", (store) => store.put(item));
}

// Delete one closet item by its stable identifier.
export async function deleteItem(id) {
  return requestStore(STORES.items, "readwrite", (store) => store.delete(id));
}

// Save an outfit as a favorite, preserving the original outfit data.
export async function addOutfit(outfit) {
  return requestStore(STORES.outfits, "readwrite", (store) => store.put(outfit));
}

// Return saved favorite outfits.
export async function getOutfits() {
  return requestStore(STORES.outfits, "readonly", (store) => store.getAll());
}

// Remove a saved favorite by its identifier.
export async function deleteOutfit(id) {
  return requestStore(STORES.outfits, "readwrite", (store) => store.delete(id));
}

// Add an outfit wear event to the local history log.
export async function addWearEvent(event) {
  return requestStore(STORES.history, "readwrite", (store) => store.put(event));
}

// Return the wear log used to reduce repeated outfit suggestions.
export async function getWearHistory() {
  return requestStore(STORES.history, "readonly", (store) => store.getAll());
}

// Clear all wardrobe, favorites and wear history from this device.
export async function clearAllData() {
  const database = await openDatabase();
  await Promise.all(Object.values(STORES).map((storeName) => new Promise((resolve, reject) => {
    const request = database.transaction(storeName, "readwrite").objectStore(storeName).clear();
    request.onsuccess = () => resolve();
    request.onerror = () => reject(request.error || new Error("Could not delete local data."));
  })));
  database.close();
}
