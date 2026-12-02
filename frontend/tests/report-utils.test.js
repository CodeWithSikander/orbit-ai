import assert from "node:assert/strict";
import { test } from "node:test";

import {
  buildReportDateParams,
  getReportsViewState,
  triggerCsvDownload,
} from "../src/api/reportUtils.js";

test("report date filters are optional and reject reversed ranges", () => {
  assert.deepEqual(buildReportDateParams("", ""), {});
  assert.deepEqual(
    buildReportDateParams("2025-01-01", "2025-01-31"),
    { date_from: "2025-01-01", date_to: "2025-01-31" }
  );
  assert.throws(
    () => buildReportDateParams("2025-02-01", "2025-01-31"),
    /Start date must not be after end date/
  );
});

test("report view state distinguishes loading, error, empty, and ready", () => {
  assert.equal(
    getReportsViewState({ loading: true, error: "", reports: null }),
    "loading"
  );
  assert.equal(
    getReportsViewState({ loading: false, error: "failed", reports: null }),
    "error"
  );
  assert.equal(
    getReportsViewState({ loading: false, error: "", reports: null }),
    "empty"
  );
  assert.equal(
    getReportsViewState({
      loading: false,
      error: "",
      reports: { inventory: { total_products: 0 } },
    }),
    "ready"
  );
});

test("CSV download creates and revokes an object URL", () => {
  const originalDocument = globalThis.document;
  const originalSetTimeout = globalThis.setTimeout;
  const originalCreateObjectUrl = URL.createObjectURL;
  const originalRevokeObjectUrl = URL.revokeObjectURL;
  const events = [];
  const link = {
    click() {
      events.push(["click", this.download, this.href]);
    },
    remove() {
      events.push(["remove"]);
    },
  };
  globalThis.document = {
    createElement(tag) {
      assert.equal(tag, "a");
      return link;
    },
    body: {
      appendChild(element) {
        assert.equal(element, link);
        events.push(["append"]);
      },
    },
  };
  URL.createObjectURL = (blob) => {
    assert.equal(blob.type, "text/csv");
    events.push(["create", blob]);
    return "blob:test-url";
  };
  URL.revokeObjectURL = (url) => events.push(["revoke", url]);
  globalThis.setTimeout = (callback) => {
    callback();
    return 0;
  };

  try {
    triggerCsvDownload(new Blob(["a,b"], { type: "text/csv" }), "report.csv");
    assert.deepEqual(events.slice(0, 3).map(([event]) => event), [
      "create",
      "append",
      "click",
    ]);
    assert.equal(events[2][1], "report.csv");
    assert.equal(events[2][2], "blob:test-url");
    assert.deepEqual(events[3], ["remove"]);
    assert.deepEqual(events[4], ["revoke", "blob:test-url"]);
  } finally {
    globalThis.document = originalDocument;
    globalThis.setTimeout = originalSetTimeout;
    URL.createObjectURL = originalCreateObjectUrl;
    URL.revokeObjectURL = originalRevokeObjectUrl;
  }
});
