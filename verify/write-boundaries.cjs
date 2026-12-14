"use strict";
const assert = require("node:assert/strict");
const {randomUUID} = require("node:crypto");

module.exports = async function writes(context, auth, base, save) {
  const id = randomUUID();
  const key = {"Idempotency-Key": randomUUID()};
  const run = "reconciliation/runs";
  const cases = [
    ["analyst", "payments/test/investigation/notes"],
    ["analyst", "payments/test/investigation/proposals"],
    ["reviewer", "payments/test/investigation/proposals/" + id + "/review"],
    ["administrator", "reconciliation/payout-policies"],
    ["administrator", "reconciliation/payout-policies/preview"],
    ["analyst", run, key],
    ["analyst", run, {}, "{}"],
    ["analyst", run, {"Idempotency-Key": "invalid"}, "{}"],
    ["analyst", run + "/invalid/cancel"],
    ["administrator", run + "/" + id + "/redrive", {}, "{}"],
    ["administrator", run + "/" + id + "/redrive", {"Idempotency-Key": "invalid"}],
    ["administrator", "admin/dead-letter/" + id + "/redrive", {}, "{}"],
    ["administrator", "admin/dead-letter/invalid/redrive", key],
    ["administrator", "admin/source-keys"],
    ["administrator", "admin/source-keys/test/rotate"],
    ["administrator", "admin/source-keys/rewrap?limit=invalid&targetVersion=test"]
  ];
  for (const [resource, action] of [["resolutions", "review"], ["recommendations", "approval"],
                                    ["allocation-releases", "approve"], ["shortfall-reversals", "approve"]]) {
    const path = "payouts/test/" + resource;
    cases.push(["analyst", path], ["reviewer", path + "/" + id + "/" + action]);
  }
  const results = [];
  for (const [actor, path, headers = {}, data = "{"] of cases) {
    const response = await context.request.post(base + "/api/v1/" + path, {
      headers: {...auth(actor), ...headers, "Content-Type": "application/json"}, data, maxRedirects: 0});
    try {
      const body = await response.text();
      assert.doesNotMatch(body, /stackTrace|Exception|org\.springframework/i);
      results.push({actor, path: path.replace(id, "{id}"), status: response.status(),
        key: headers["Idempotency-Key"] === "invalid" ? "invalid" : headers["Idempotency-Key"] ? "valid" : "absent"});
    } finally {
      await response.dispose();
    }
  }
  await save(results);
  assert.deepEqual(results.filter(row => row.status !== 400), []);
};
