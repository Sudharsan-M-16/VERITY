// Local synthetic sites only. Trust a single public site CA in a fresh Linux home.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {join} = require('node:path');
const {homedir} = require('node:os');
const {createHmac} = require('node:crypto');
const {execFileSync} = require('node:child_process');
const {setTimeout: delay} = require('node:timers/promises');
const {chromium} = require('playwright-core');

process.umask(0o077);

function siteProfile(site) {
  assert.match(site, /^verity-[a-z][a-z0-9-]{2,28}$/);
  assert(!['verity-spruce','verity-orchid'].includes(site), 'Use an isolated qualification site');
  const root = join(homedir(), '.local/share/verity-sites', site);
  const meta = JSON.parse(fs.readFileSync(join(root, 'site.json')));
  assert.equal(meta.project, site);
  assert(Number.isInteger(meta.port) && meta.port >= 1024 && meta.port <= 65532);
  const base = 'https://127.0.0.1:' + meta.port;
  const issuer = 'https://127.0.0.1:' + (meta.port + 2);
  const home = fs.mkdtempSync(join(root, 'browser-'));
  const nss = join(home, '.local/share/pki/nssdb');
  fs.mkdirSync(nss, {recursive: true});
  const cert = (...args) => execFileSync(process.env.CERTUTIL || 'certutil', ['-d', 'sql:' + nss, ...args]);
  cert('-N', '--empty-password');
  cert('-A', '-n', site, '-t', 'C,,', '-i', join(root, 'secrets/ca.crt'));
  const launch = {
    executablePath: '/usr/bin/chromium-browser', headless: true,
    env: {...process.env, HOME: home, XDG_CONFIG_HOME: join(home,'.config'),
      XDG_CACHE_HOME: join(home,'.cache'), XDG_DATA_HOME: join(home,'.local/share')},
    args: ['--disable-background-networking','--disable-sync','--no-first-run',
      '--proxy-server=http://127.0.0.1:1','--proxy-bypass-list=127.0.0.1;localhost']
  };
  const login = async (page,actorName,before=false) => {
    const people = JSON.parse(fs.readFileSync(join(root,'secrets/people.json')));
    const user = people.find(person => person.name === actorName);
    assert(user);
    if (!before) await page.locator('#oidc-sign-in').click();
    await page.waitForSelector('#username');
    assert.equal(new URL(page.url()).origin, issuer);
    await page.locator('#username').fill(user.name);
    await page.locator('#password').fill(user.password);
    await page.locator('#kc-login').click();
    await page.waitForSelector('input[name=otp]');
    assert.equal(new URL(page.url()).origin, issuer);
    const last = join(root, 'last-check-counter-' + user.name);
    const tick = () => Math.floor(Date.now()/30000);
    if ((fs.existsSync(last) && Number(fs.readFileSync(last)) === tick()) || Date.now()%30000 > 24000)
      await delay(31000 - Date.now()%30000);
    const current = tick();
    fs.writeFileSync(last, String(current));
    const bytes = Buffer.alloc(8);
    bytes.writeBigUInt64BE(BigInt(current));
    const hash = createHmac('sha1', user.otp).update(bytes).digest();
    const code = (hash.readUInt32BE(hash.at(-1) & 15) & 0x7fffffff) % 1000000;
    await page.locator('input[name=otp]').fill(String(code).padStart(6,'0'));
    await page.locator('#kc-login').click();
    await page.waitForSelector('#view:not([hidden])');
    assert.equal(new URL(page.url()).origin, base);
  };
  return {launch, login, base, meta, home, nss};
}

async function siteBrowser(site, options = {}) {
  const {launch,login,base,meta,home,nss} = siteProfile(site);
  const browser = await chromium.launch({...launch, chromiumSandbox:true});
  const pageFor = async (actorName, viewport = {width: 1440, height: 960}, setup) => {
    const context = await browser.newContext({viewport, timezoneId: 'Asia/Kolkata', locale:'en-IN',
      serviceWorkers: 'block', reducedMotion: 'reduce'});
    const page = await context.newPage();
    page.setDefaultTimeout(15000);
    if (setup) await setup(page);
    // The published console's first GET /identity prompts Chromium for Basic credentials.
    // Only the before-captures start directly at its real OIDC link.
    if (options.before) await page.goto(base + '/oauth2/authorization/operator');
    else await page.goto(base + '/console/index.html');
    if (!actorName) return page;
    await login(page,actorName,options.before);
    return page;
  };
  return {browser, pageFor, base, meta, home, nss};
}

async function capture(page, path) {
  await page.evaluate(async () => {
    await document.fonts.ready;
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  });
  const [all, inner] = await page.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
  await page.screenshot({path, animations:'disabled'});
  return {width: inner, overflow: all - inner};
}

// Both automation drivers can see the cleared, pre-redirect document. Require
// the provider's round trip and the new document's own anonymous identity check.
async function signOut(page,port) {
  const base = 'https://127.0.0.1:' + port;
  const provider = 'https://127.0.0.1:' + (port+2);
  const [session,redirect,identity] = await Promise.all([
    page.waitForResponse(r=>r.url()===base+'/api/v1/console/logout' && r.request().method()==='POST'),
    page.waitForResponse(r=>{
      const url = new URL(r.url());
      return url.origin===provider && url.pathname==='/realms/verity/protocol/openid-connect/logout';
    }),
    page.waitForResponse(r=>r.url()===base+'/api/v1/console/identity'),
    page.locator('#sign-out').click()
  ]);
  assert.equal(session.status(),200);
  assert.equal(redirect.status(),302);
  assert.equal(identity.status(),401);
  assert(page.url()===base+'/console/index.html');
  await page.waitForFunction(()=>!!document.querySelector('#oidc-sign-in')?.offsetWidth);
  assert(await page.evaluate(()=>document.querySelector('#view').hidden &&
    document.querySelector('#body').textContent==='' && document.querySelector('#oidc-sign-in').offsetWidth>0));
}

module.exports = {siteBrowser, siteProfile, capture, signOut};
