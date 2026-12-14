// Shared, small UI helpers keep page modules consistent and accessible.
import { APP_NAME } from "./config.js";
let activeCollageUrls = [];

// Escape user-provided strings before placing them inside HTML templates.
export function escapeHTML(value = "") {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[character]);
}

// Build a small collage using local item photos or an emoji fallback.
export function renderCollage(items, label) {
  const contents = items.slice(0, 4).map((item) => {
    if (item.thumbUrl) {
      return `<img src="${escapeHTML(item.thumbUrl)}" alt="${escapeHTML(item.name)}">`;
    }
    if (item.image instanceof Blob) {
      const url = URL.createObjectURL(item.image);
      activeCollageUrls.push(url);
      return `<img src="${url}" alt="${escapeHTML(item.name)}">`;
    }
    return `<span aria-label="${escapeHTML(item.name)}">${categoryEmoji(item.category)}</span>`;
  }).join("");
  return `<div class="outfit-image outfit-collage" role="group" aria-label="${escapeHTML(label)}">${contents}</div>`;
}

// Release preview URLs before rebuilding a page's collage cards.
export function releaseCollageImages() {
  activeCollageUrls.forEach((url) => URL.revokeObjectURL(url));
  activeCollageUrls = [];
}

// Add a temporary status message that screen readers can announce.
export function toast(message, type = "success") {
  let region = document.querySelector(".toast-region");
  if (!region) {
    region = document.createElement("div");
    region.className = "toast-region";
    region.setAttribute("aria-live", "polite");
    region.setAttribute("aria-atomic", "false");
    document.body.append(region);
  }
  const messageNode = document.createElement("div");
  messageNode.className = `toast${type === "error" ? " toast--error" : ""}`;
  messageNode.setAttribute("role", type === "error" ? "alert" : "status");
  messageNode.textContent = message;
  region.append(messageNode);
  window.setTimeout(() => messageNode.remove(), 4800);
}

// Add the shared page header, responsive navigation and footer.
export function renderShell(page, content, navItems) {
  const pathPrefix = page === "home" ? "" : "../";
  const navigation = navItems.map((item) => {
    const href = page === "home" ? item.href : item.page === "home" ? "../index.html" : `${item.page}.html`;
    const active = page === item.page ? ' aria-current="page"' : "";
    return `<a href="${href}"${active}><span aria-hidden="true">${item.icon}</span> ${item.label}</a>`;
  }).join("");
  const mobileNavigation = navItems.map((item) => {
    const href = item.page === "home" ? `${pathPrefix}index.html` : page === "home" ? item.href : `${item.page}.html`;
    const active = page === item.page ? ' aria-current="page"' : "";
    return `<a href="${href}"${active}><span aria-hidden="true">${item.icon}</span><span>${item.label}</span></a>`;
  }).join("");
  document.querySelector("#app").innerHTML = `
    <a class="skip-link" href="#main-content">Skip to content</a>
    <header class="topbar"><div class="container topbar-inner">
      <a class="brand" href="${pathPrefix}index.html"><span class="brand-mark" aria-hidden="true">✿</span><span>${escapeHTML(APP_NAME)}</span></a>
      <nav class="nav-links" aria-label="Main navigation">${navigation}</nav>
      <div class="row wrap"><button class="button button--small button--secondary" type="button" data-auth-action>${window.__closetmuseSignedIn ? "Sign out" : "Sign in"}</button><a class="button button--small button--secondary" href="${pathPrefix}pages/settings.html">My style</a></div>
    </div></header>
    ${content}
    <nav class="mobile-tabs" aria-label="Mobile navigation">${mobileNavigation}</nav>
    <footer class="footer"><div class="container">Made for getting dressed with what you already own. Your closet stays on this device.</div></footer>`;
}

// Display a simple modal and resolve with its form values, or null when dismissed.
export function showModal(title, body, submitLabel = "Save") {
  return new Promise((resolve) => {
    const previousFocus = document.activeElement;
    const backdrop = document.createElement("div");
    backdrop.className = "modal-backdrop";
    backdrop.innerHTML = `<section class="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
      <div class="section-heading"><h2 id="modal-title">${escapeHTML(title)}</h2>
      <button class="icon-button" type="button" aria-label="Close dialog" data-close>×</button></div>
      <form data-modal-form>${body}<div class="row wrap modal-actions">
      <button class="button button--secondary" type="button" data-close>Cancel</button>
      <button class="button" type="submit">${escapeHTML(submitLabel)}</button></div></form></section>`;
    const close = () => {
      backdrop.remove();
      previousFocus?.focus();
      resolve(null);
    };
    backdrop.addEventListener("click", (event) => {
      if (event.target === backdrop || event.target.closest("[data-close]")) close();
    });
    backdrop.querySelector("form").addEventListener("submit", (event) => {
      event.preventDefault();
      const formData = new FormData(event.currentTarget);
      const values = {};
      for (const name of new Set(formData.keys())) {
        const entries = formData.getAll(name);
        values[name] = entries.length === 1 ? entries[0] : entries;
      }
      resolve(values);
      backdrop.remove();
      previousFocus?.focus();
    });
    document.body.append(backdrop);
    backdrop.querySelector("input, select, button")?.focus();
    backdrop.addEventListener("keydown", (event) => {
      if (event.key === "Escape") close();
      if (event.key === "Tab") {
        const focusable = [...backdrop.querySelectorAll('button, input, select, textarea, [tabindex]:not([tabindex="-1"])')];
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    });
  });
}

// Create the loading skeletons used while local data or remote weather is loading.
export function renderSkeletons(target, count = 3) {
  target.innerHTML = Array.from({ length: count }, () => '<div class="skeleton" aria-label="Loading"></div>').join("");
}

// Choose a simple symbol for a piece whose photo is not available.
function categoryEmoji(category) {
  return ({ top: "👕", bottom: "👖", dress: "👗", "ethnic wear": "🧣", outerwear: "🧥", shoes: "👟", bag: "👜", jewellery: "💍" })[category] || "🧺";
}
