"use strict";
// Harness-only negative controls. Actual API evidence comes from verify-console.ps1.
const assert = require("node:assert/strict");
const test = require("node:test");
const pagination = require("./console-pagination.cjs");

async function exercise(fault) {
  let requests = 0, disposed = 0;
  const context = {request: {get: async (uri, options) => {
    requests++;
    const query = new URL(uri).searchParams;
    const invalid = query.get("limit") === "2147483648" ||
      query.get("after") === "invalid" || query.get("before") === "invalid";
    const foreign = options.headers.user === "auditor-two";
    let rows = [1, 2].map(i => ({reference: "p" + i, auditId: i, at: "t" + i, id: "a" + i}));
    if (query.get("limit") === "0" && fault !== "lower") rows = rows.slice(0, 1);
    if (query.get("limit") === "1") {
      assert.ok(query.has("after") || (query.has("before") && query.has("cursor")));
      rows = fault === "repeat" ? rows.slice(0, 1) : rows.slice(1);
    }
    if (foreign && fault !== "leak") rows = [];
    return {status: () => invalid && fault !== "typed" ? 400 : 200,
      json: async () => invalid ? {status: 400, detail: "Invalid reconciliation request",
        ...(fault === "trace" && {trace: "fixture"})} : rows, dispose: async () => { disposed++; }};
  }}};
  try {
    return await pagination(context, user => ({user}), "https://fixture.invalid", "fixture", "payout");
  } finally {
    assert.equal(disposed, requests);
  }
}

test("all pagination probes and disposal", async () => {
  const evidence = await exercise();
  assert.equal(evidence.length, 9);
  assert.equal(evidence.filter(r => r.foreignEmpty).length, 6);
  assert.equal(evidence.filter(r => r.invalidCursor).length, 6);
});
for (const fault of ["lower", "repeat", "leak", "typed", "trace"]) {
  test("reject " + fault, () => assert.rejects(exercise(fault), assert.AssertionError));
}
