"use strict";
const assert = require("node:assert/strict");
const {randomUUID} = require("node:crypto");

module.exports = async function boundaries(admin, other, foreign, subject, base, peer, save) {
  const path = "/api/v1/admin/operators";
  const observations = {};
  const failures = [];
  async function call(label, actor, suffix, body, expected, host = base) {
    const post = body !== undefined;
    const response = await actor.context.request.fetch(host + path + suffix, {
      method: post ? "POST" : "GET", maxRedirects: 0,
      headers: post ? {"X-CSRF-TOKEN": actor.identity.csrfToken, "Content-Type": "application/json"} : {},
      ...(post && {data: body})
    });
    try {
      const code = response.status();
      observations[label] = code;
      if (expected && code !== expected) failures.push(label + " expected " + expected + " got " + code);
      if (code === 200) return await response.json();
      if (code >= 400) assert.doesNotMatch(await response.text(), /stackTrace|Exception|org\.springframework/);
      return code;
    } finally { await response.dispose(); }
  }
  const read = (label, query = "") => call(label, admin, query, undefined, 200);
  const before = await read("list");
  const original = before.find(x => x.subject === subject);
  const own = before.find(x => x.role === "ADMIN");
  const external = foreign.identity.username.replace(/^oidc:/, "");
  assert.match(external, /^[0-9a-f-]{36}$/);
  assert.ok(original && original.revoked && own && !before.some(x => x.id === external));
  assert.deepEqual(await read("first", "?limit=1"), before.slice(0, 1));
  assert.deepEqual(await read("next", "?limit=1&after=" + before[0].id), before.slice(1, 2));
  const draft = {subject: randomUUID(), role: "AUDITOR"};
  const revoke = id => "/" + id + "/revoke";
  for (const [label, value] of Object.entries({
    blank: {subject:" "}, long: {subject:"a".repeat(256)}, control: {subject:"a\nb"},
    missing: {role:null}, privileged: {role:"ADMIN"}, unknown: {role:"NOT_A_ROLE"},
    ordinal: {role:0}, numeric: {subject:123}, tenant: {tenantId:"demo-merchant-02"}
  })) await call(label, admin, "", {...draft, subject:randomUUID(), ...value}, 400);
  await call("duplicateField", admin, "", '{"subject":"a","role":"ANALYST","role":"AUDITOR"}', 400);
  await call("trailing", admin, "", JSON.stringify(draft) + " {}", 400);
  await call("oversize", admin, "", " ".repeat(4097), 413);
  await call("broken", admin, "", "{", 400);
  await call("cursor", admin, "?after=invalid", undefined, 400);
  await call("limit", admin, "?limit=2147483648", undefined, 400);
  await call("invalidId", admin, revoke("invalid"), {}, 400);
  await call("self", admin, revoke(own.id), {}, 404);
  await call("foreign", admin, revoke(external), {}, 404);
  await call("duplicate", admin, "", {subject, role:"AUDITOR"}, 409);
  await call("reassign", admin, "", {subject, role:"REVIEWER"}, 409);
  await call("escalate", other, "", draft, 403);
  await call("remove", other, revoke(own.id), {}, 403);
  await call("foreignList", foreign, "", undefined, 403);
  const hosts = [base, peer || base];
  await Promise.all(hosts.map((host,i) => call("revokeRetry"+i, admin, revoke(original.id), {}, 204, host)));
  const after = await read("after");
  observations.unchanged = JSON.stringify(before) === JSON.stringify(after);
  await save(observations);
  assert.deepEqual(failures, []);
  assert.deepEqual(after, before);
  const codes = await Promise.all(hosts.map((host,i) => call("grantRace"+i, admin, "", draft, null, host)));
  assert.deepEqual(codes.sort(), [201,409]);
  const final = await read("final");
  assert.deepEqual(final.filter(row => row.subject !== draft.subject), before);
  assert.equal(final.length, before.length + 1);
  assert.equal(final.find(row => row.subject === draft.subject).role, draft.role);
  await save(observations);
};
