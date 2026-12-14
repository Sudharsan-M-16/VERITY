"use strict";
const assert = require("node:assert/strict");

module.exports = async function paginationChecks(context, auth, base, reference, payout) {
  // Exercise populated, tenant-scoped read models independently of page navigation.
  const pagination = [];
  for (const [resource, user, cursor, invalidCursor] of [
    ["payments", "auditor", "reference"], ["payouts", "auditor", "reference"],
    ["payments/" + reference + "/lifecycle", "auditor", "auditId", "after=invalid"],
    ["payouts/" + payout + "/lifecycle", "auditor", "auditId", "after=invalid"],
    ["audit", "auditor", "auditId", "after=invalid"],
    ["operator-audit", "auditor", "id", "before=invalid"],
    ["payment-approvals", "reviewer", null, "after=invalid"],
    ["payout-approvals", "reviewer", null, "after=invalid"],
    ["admin/signing-keys", "administrator"]
  ]) {
    async function readPage(query, expected = 200, actor = user) {
      const response = await context.request.get(base + "/api/v1/console/" + resource + "?" + query,
        {headers: auth(actor), maxRedirects: 0});
      try {
        assert.equal(response.status(), expected, resource + " " + query + " as " + actor);
        if (expected === 200) {
          const rows = await response.json();
          assert.ok(Array.isArray(rows), resource);
          return rows;
        } else if (expected === 400) {
          const problem = await response.json();
          assert.equal(problem.status, 400);
          assert.equal(problem.detail, "Invalid reconciliation request");
          assert.ok(!("trace" in problem) && !("exception" in problem));
        }
      } finally {
        await response.dispose();
      }
    }
    await readPage("limit=2147483648", 400);
    if (invalidCursor) await readPage(invalidCursor, 400);
    const wide = await readPage("limit=101");
    const first = await readPage("limit=0");
    assert.ok(wide.length <= 100);
    assert.deepEqual(first, wide.slice(0, 1));
    if (cursor) {
      assert.ok(wide.length >= 2, resource + " requires populated pages");
      const row = first[0];
      const params = resource === "operator-audit" ? {before: row.at, cursor: row.id} : {after: row[cursor]};
      const second = await readPage(new URLSearchParams({...params, limit: "1"}));
      assert.deepEqual(second, wide.slice(1, 2));
      assert.deepEqual(await readPage("limit=100", 200, "auditor-two"), []);
    }
    pagination.push({resource, user, rows: wide.length, continuation: !!cursor,
      foreignEmpty: !!cursor, overflow: 400, invalidCursor: invalidCursor ? 400 : null});
  }
  return pagination;
}
