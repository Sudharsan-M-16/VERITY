import {test} from "node:test";
import assert from "node:assert/strict";
import {scaleFor,payoutCounts} from "../../src/main/resources/static/console/insights.js";

test("an empty time slice stays empty while a small real observation is drawn proportionally", () => {
  assert.equal(scaleFor([null,null]),null);
  const scale = scaleFor([null,"1","2"]);
  assert.equal(scale.height(null),0);
  assert.equal(scale.height("1"),scale.height("2")/2);
  assert.ok(scale.height("2")<=180);
});
test("the axis contains the largest exact amount even beyond 64-bit sums", () => {
  const peak = 99999999999999999999999999n;
  const scale = scaleFor(["1",peak]);
  assert.ok(scale.unit * 4n >= peak);
  assert.ok(scale.height(peak)<=180 && scale.height(peak)>0);
  assert.throws(()=>scaleFor(["10.2"]),/integer/);
});
test("payout mix counts each recorded status once, separates awaiting evidence, and refuses mixed currencies", () => {
  const rows = [["PENDING",2],["MATCHED",5],["MISSING_BANK",9],["AMBIGUOUS",1],["AMOUNT_MISMATCH",12]]
    .map(([status,payouts])=>({status,payouts,currency:"INR"}));
  assert.deepEqual(payoutCounts(rows),[5n,22n,2n]);
  assert.deepEqual(payoutCounts([]),[0n,0n,0n]);
  assert.throws(()=>payoutCounts([...rows,{payouts:5,status:"MATCHED",currency:"USD"}]),/INR/);
});
