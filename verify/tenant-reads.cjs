"use strict";
const assert = require("node:assert/strict");

// Valid synthetic keys must resolve in the home tenant before using them as negative controls.
module.exports = async function verifyReads(context, auth, base, ids, save) {
  const checks = [];
  const failures = [];
  async function get(name, path, expected = 200, actor = "auditor") {
    const res = await context.request.get(base + "/api/v1/" + path, {headers: auth(actor), maxRedirects: 0});
    try {
      const status = res.status();
      checks.push({name, actor, expected, status});
      if (status !== expected) failures.push(name + " " + actor + " expected " + expected + " received " + status);
      if (status === 200) return path.includes(".csv") ? await res.text() : await res.json();
      if (status === 400) {
        const problem = await res.json();
        assert.equal(problem.status, 400);
        assert.ok(!("trace" in problem) && !("exception" in problem));
      }
    } finally {
      await res.dispose();
    }
  }
  const accounts = await get("accounts", "ledger/accounts");
  assert.ok(accounts.length);
  const balance = "ledger/accounts/" + encodeURIComponent(accounts[0].accountCode) + "/balance";
  const pay = "payments/" + ids.reference;
  const payout = "payouts/" + ids.payout;
  const allocated = "payouts/" + ids.alloc;
  const rec = allocated + "/recommendations/" + ids.recommendation;
  const run = "reconciliation/runs/" + ids.run;
  const cutoff = encodeURIComponent(new Date().toISOString());
  const matches = "matches?asOf=" + cutoff;
  const reversal = payout + "/shortfall-reversals/" + ids.reversal;
  const release = allocated + "/allocation-releases/" + ids.release;
  for (const [name, path] of Object.entries({
    receipt: "events/" + ids.receipt, payment: pay, payout, recommendation: rec,
    replay: rec + "/replay", approval: rec + "/approval", reversal, release, run
  })) {
    await get(name, path);
    await get(name, path, 404, "auditor-two");
  }
  for (const [name, path] of Object.entries({
    cases: "cases", journals: "ledger/journals", notes: pay + "/investigation/notes",
    proposals: pay + "/investigation/proposals", resolutions: payout + "/resolutions", matches
  })) {
    const rows = await get(name, path);
    if (!Array.isArray(rows) || !rows.length) failures.push(name + " needs populated control");
    const foreign = await get(name, path, 200, "auditor-two");
    if (!Array.isArray(foreign) || foreign.length) failures.push(name + " foreign list should be empty");
  }
  await get("balance", balance);
  const emptyBalance = await get("balance", balance, 200, "auditor-two");
  assert.equal(Number(emptyBalance.balanceMinor), 0);
  const report = await get("report", "reports/integrity");
  const empty = await get("report", "reports/integrity", 200, "auditor-two");
  for (const field of ["sources", "balances", "adjustments", "payouts"]) {
    assert.ok(report[field].length > 0, field);
    assert.deepEqual(empty[field], []);
  }
  const csv = await get("csv", "reports/integrity.csv");
  const foreignCsv = await get("csv", "reports/integrity.csv", 200, "auditor-two");
  assert.ok(csv.trim().split("\n").length > 1);
  assert.equal(foreignCsv.trim(), "asOf,section,dimension,currency,metric,value");
  await get("queue", "admin/dead-letter", 200, "administrator");
  await get("policy", "reconciliation/payout-policies/2");
  await get("policyReplay", "reconciliation/payout-replay?payoutRef=" + ids.alloc + "&version=2&asOf=" + cutoff);
  for (const [name, path] of Object.entries({
    receipt: "events/invalid", cases: "cases?limit=invalid", caseHistory: "cases/" + ids.reference + "?after=invalid",
    journals: "ledger/journals?after=invalid", balance: balance + "?cutoff=invalid",
    notes: pay + "/investigation/notes?after=invalid", proposals: pay + "/investigation/proposals?after=invalid",
    resolutions: payout + "/resolutions?cursor=invalid", run: run + "?after=invalid",
    report: "reports/integrity?asOf=invalid", csv: "reports/integrity.csv?asOf=invalid",
    matches: "matches", policy: "reconciliation/payout-policies/invalid", replay: "reconciliation/payout-replay",
    queue: "admin/dead-letter?after=invalid"
  })) await get(name + "-invalid", path, 400, name === "queue" ? "administrator" : "auditor");
  await save(checks);
  assert.deepEqual(failures, []);
};
