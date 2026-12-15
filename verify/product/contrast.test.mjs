import {readFileSync} from "node:fs";
import {test} from "node:test";
import assert from "node:assert/strict";

const source = file => readFileSync(new URL("../../src/main/resources/static/console/"+file,import.meta.url),"utf8");
const css = source("console.css"), charts = source("insights.js");
const tokens = Object.fromEntries([...css.matchAll(/--([\w-]+):(#[\da-f]{6})\b/g)].map(([,k,v])=>[k,v]));
const swatch = (pattern,sourceText=css) => {
  const match = sourceText.match(pattern);
  assert.ok(match,"No swatch for "+pattern);
  return match[1];
};
function luminance(name) {
  const color = tokens[name] || name;
  assert.match(color,/^#[a-f0-9]{6}$/i);
  const [r,g,b] = color.slice(1).match(/../g).map(hex=>{
    const x = parseInt(hex,16)/255;
    return x<=0.04045 ? x/12.92 : ((x+0.055)/1.055)**2.4;
  });
  return 0.2126*r+0.7152*g+0.0722*b;
}
function check(fg,bg,min=4.5) {
  const f = luminance(fg), b = luminance(bg);
  const ratio = (Math.max(f,b)+.05)/(Math.min(f,b)+.05);
  assert.ok(ratio>=min,fg+" on "+bg+": "+ratio+" < "+min);
}
const white = "#ffffff";
test("chart swatches agree with legends and retain contrast on selected and normal days",()=>{
  const fills = ["day","count"].flatMap(type=> JSON.parse(
    swatch(new RegExp("const "+type+"Colors = (\\[.*?\\]);"),charts)));
  assert.equal(fills.length,5);
  const selected = swatch(/const indicator = .*fill:"(#[\da-f]+)"/,charts);
  for (const [index,fill] of fills.entries()) {
    assert.equal(swatch(new RegExp("\\.s"+index+"\\{background:(#[\\da-f]+)\\}")),fill);
    check(fill,white,3);
    if (index<2) check(fill,selected,3);
  }
  check(swatch(/function label\(.*color = "(#[\da-f]+)"/,charts),white);
});
test("body text, status pairs, primary controls, boundaries and focus rings on their surfaces",()=>{
  for (const bg of [white,"canvas","faint"]) {
    for (const fg of ["ink","sub","muted","link","sea","red"]) check(fg,bg);
    check(swatch(/:focus-visible\{outline:3px solid (#[\da-f]+)/),bg,3);
    check(swatch(/input,select,textarea\{min-width:.*border:1px solid (#[\da-f]+)/),bg,3);
    check(swatch(/border:1px solid (#[\da-f]+);border-radius:var\(--small\)/),bg,3);
  }
  check(swatch(/\.good\{.*color:(#[\da-f]+)/),"mint");
  check(swatch(/\.warn\{.*color:(#[\da-f]+)/),"honey");
  check("red","rose");
  check(swatch(/textarea::placeholder\{color:(#[\da-f]+)/),white);
  check(white,"sea");
  check(swatch(/#rail button\{color:(#[\da-f]+)/),"night");
  check(swatch(/#rail button:focus-visible\{outline-color:(#[\da-f]+)/),"night",3);
});
