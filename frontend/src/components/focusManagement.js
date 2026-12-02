const FOCUSABLE_SELECTOR = [
  'a[href]',
  'area[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(",");

export function getFocusableElements(container) {
  return Array.from(container.querySelectorAll(FOCUSABLE_SELECTOR)).filter(
    (element) => {
      if (
        element.disabled ||
        element.hidden ||
        element.getAttribute("aria-hidden") === "true"
      ) {
        return false;
      }
      if (typeof element.checkVisibility === "function") {
        return element.checkVisibility();
      }
      return (
        typeof element.getClientRects !== "function" ||
        element.getClientRects().length > 0
      );
    }
  );
}

export function getFocusTargetAfterTab({
  container,
  focusableElements,
  activeElement,
  shiftKey,
}) {
  if (focusableElements.length === 0) return container;

  const first = focusableElements[0];
  const last = focusableElements[focusableElements.length - 1];
  const activeIsOutside = !container.contains(activeElement);

  if (shiftKey && (activeElement === first || activeIsOutside)) return last;
  if (!shiftKey && (activeElement === last || activeIsOutside)) return first;
  return null;
}
