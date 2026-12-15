import {test} from "node:test";
import assert from "node:assert/strict";
import {exactJson, integer, inr} from "../../src/main/resources/static/console/ui.js";

test("JSON amounts retain every digit of posted minor units and unsafe sequence numbers", () => {
  const data = exactJson('{"deltaMinor":-9007199254740993,"observedMinor":9,"expectedMinor":null,"version":9007199254740995,"rows":2}');
  assert.deepEqual(data, {deltaMinor:"-9007199254740993",observedMinor:"9",expectedMinor:null,version:"9007199254740995",rows:2});
  assert.equal(inr(data.deltaMinor), "−₹9,00,71,99,25,47,409.93");
  assert.equal(inr(data.observedMinor), "₹0.09");
  assert.equal(inr(data.expectedMinor), "Unknown");
});

test("INR presentation distinguishes zero, paise, credits, negative deltas and large values", () => {
  for (const [minor, text] of [[0, "₹0.00"],[-1, "−₹0.01"],["100000","₹1,000.00"],
    [10000000n,"₹1,00,000.00"],["9223372036854775807","₹92,23,37,20,36,85,47,758.07"]]) {
    assert.equal(inr(minor, "INR"), text);
  }
});

test("reject rounding or unapproved currency instead of mislabelling evidence", () => {
  for (const bad of [1.1, NaN, "", " 5", "10.00", "3e5", 2 ** 54]) assert.throws(() => integer(bad));
  assert.throws(() => inr(1, "USD"), /INR/);
  assert.throws(() => exactJson('{"amountMinor":1.01}'), /integer/);
});
