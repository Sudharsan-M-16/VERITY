const {siteBrowser, capture} = require('./browser.cjs');
const {mkdirSync} = require('node:fs');
const {join} = require('node:path');
const assert = require('node:assert/strict');

async function baseline() {
  const [, , site, output] = process.argv;
  const {browser, pageFor, meta} = await siteBrowser(site, {before:true});
  try {
    assert.equal(meta.revision, '3630245de3f773c0ed251a48c5421bb66f04a205');
    mkdirSync(output, {recursive: true});
    const page = await pageFor('operator-auditor');
    console.log('Baseline', meta.revision, browser.version());
    for (const [label, wait] of [['Overview','Ledger balances'],['Payments','site-smoke-pay'],['Payouts','site-smoke-batch'],['Ledger','Posted journals']]) {
      await page.locator('nav').getByText(label,{exact:true}).click();
      await page.locator('#body').getByText(wait,{exact:false}).first().waitFor();
      for (const width of [1440, 768, 390]) {
        await page.setViewportSize({width, height: width > 800 ? 960 : 844});
        const name = label.toLowerCase() + '-' + width + '.png';
        console.log(name, await capture(page, join(output,name)));
      }
      await page.setViewportSize({width: 1440, height: 960});
    }
    await page.locator('#sign-out').click();
    await page.locator('#oidc-sign-in').waitFor();
  } finally { await browser.close(); }
}

baseline().catch(error => {
  console.error('Baseline failed', error.name, error.stack?.split('\n').filter(l => /at .*\.cjs:\d+/.test(l)));
  process.exitCode = 1;
});
