"use strict";
const assert = require("node:assert/strict");
const {randomUUID} = require("node:crypto");

// Exercise a competing proposal before the real browser reviewer approves the original.
module.exports = async function checkQueue(context, auth, base, kind, request) {
  const url = request.url();
  const extra = {...request.postDataJSON(), proposalId: randomUUID(), reason: "Alternate evidence review"};
  async function post(target, actor, data, expected) {
    const reply = await context.request.post(target, {headers: auth(actor), data, maxRedirects: 0});
    try {
      assert.equal(reply.status(), expected, kind + " proposal by " + actor);
      if (expected === 200) assert.equal((await reply.json()).proposalId, extra.proposalId);
    } finally {
      await reply.dispose();
    }
  }
  async function list(query) {
    const reply = await context.request.get(base + "/api/v1/console/" + kind + "-approvals?" + query,
      {headers: auth("reviewer"), maxRedirects: 0});
    try {
      assert.equal(reply.status(), 200);
      return await reply.json();
    } finally {
      await reply.dispose();
    }
  }
  await post(url, "analyst", extra, 200);
  await post(url, "analyst", extra, 200);
  await post(url, "analyst", {...extra, reason: "Changed evidence"}, 409);
  const rows = await list("limit=100");
  assert.deepEqual(rows.map(r => r.proposalId), [extra.proposalId, request.postDataJSON().proposalId].sort());
  assert.deepEqual(await list("limit=1"), rows.slice(0, 1));
  assert.deepEqual(await list("limit=1&after=" + rows[0].proposalId), rows.slice(1));
  assert.deepEqual(await list("after=" + rows[1].proposalId), []);
  const review = {expectedVersion: extra.expectedVersion, verdict: "REJECTED", reason: "Prefer original evidence"};
  const target = url + "/" + extra.proposalId + "/review";
  await post(target, "analyst", review, 403);
  await post(target, "reviewer", review, 200);
  assert.deepEqual(await list("limit=100"), rows.filter(r => r.proposalId !== extra.proposalId));
  return {kind, pending: rows.length, conflict: 409, maker: 403, afterRejection: 1};
};
