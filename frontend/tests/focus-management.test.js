import assert from "node:assert/strict";
import { test } from "node:test";

import {
  getFocusableElements,
  getFocusTargetAfterTab,
} from "../src/components/focusManagement.js";

function makeElement({
  disabled = false,
  hidden = false,
  ariaHidden = null,
  visible = true,
} = {}) {
  return {
    disabled,
    hidden,
    getAttribute(name) {
      return name === "aria-hidden" ? ariaHidden : null;
    },
    checkVisibility() {
      return visible;
    },
  };
}

function makeContainer(children) {
  return {
    children,
    contains(element) {
      return children.includes(element);
    },
    querySelectorAll() {
      return children;
    },
  };
}

test("focusable controls exclude disabled and hidden elements", () => {
  const visible = makeElement();
  const disabled = makeElement({ disabled: true });
  const hidden = makeElement({ hidden: true });
  const ariaHidden = makeElement({ ariaHidden: "true" });
  const visuallyHidden = makeElement({ visible: false });
  const container = makeContainer([
    visible,
    disabled,
    hidden,
    ariaHidden,
    visuallyHidden,
  ]);

  assert.deepEqual(getFocusableElements(container), [visible]);
});

test("Tab and Shift+Tab wrap focus at the modal boundaries", () => {
  const first = makeElement();
  const middle = makeElement();
  const last = makeElement();
  const container = makeContainer([first, middle, last]);
  const focusableElements = [first, middle, last];

  assert.equal(
    getFocusTargetAfterTab({
      container,
      focusableElements,
      activeElement: last,
      shiftKey: false,
    }),
    first
  );
  assert.equal(
    getFocusTargetAfterTab({
      container,
      focusableElements,
      activeElement: first,
      shiftKey: true,
    }),
    last
  );
  assert.equal(
    getFocusTargetAfterTab({
      container,
      focusableElements,
      activeElement: middle,
      shiftKey: false,
    }),
    null
  );
  const outside = makeElement();
  assert.equal(
    getFocusTargetAfterTab({
      container,
      focusableElements,
      activeElement: outside,
      shiftKey: false,
    }),
    first
  );
  assert.equal(
    getFocusTargetAfterTab({
      container,
      focusableElements,
      activeElement: outside,
      shiftKey: true,
    }),
    last
  );
});

test("tab focus falls back to the dialog when it has no focusable controls", () => {
  const container = makeContainer([]);

  assert.equal(
    getFocusTargetAfterTab({
      container,
      focusableElements: [],
      activeElement: null,
      shiftKey: false,
    }),
    container
  );
});
