const {test, expect} = require('@playwright/test');
const fs = require('node:fs');
const base = 'http://127.0.0.1:8765';
const password = 'fictional browser passphrase';
const stamp = Date.now();
let day;
const path = 'docs/evidence/browser';
fs.mkdirSync(path, {recursive:true});

test.beforeAll(async ({request}) => {
  const metadata = await (await request.get(base+'/api/rooms')).json();
  const value = new Date(metadata.local_today+'T12:00:00Z'); value.setUTCDate(value.getUTCDate()+1);
  day = value.toISOString().slice(0,10);
});
function url(extra='') {return '/?date='+day+'&slot=10%3A00&party_size=1&sort=availability'+extra;}
async function ready(page) {await expect(page.locator('#rooms-list')).toHaveAttribute('aria-busy','false'); await expect(page.locator('.room-card')).toHaveCount(4);}
async function register(page, who) {
  await page.locator('#sign-in-button').click(); await page.locator('#auth-register-tab').click();
  await page.locator('#auth-name').fill(who+' <img src=x onerror=alert(1)>');
  await page.locator('#auth-email').fill(who+stamp+'@example.test');
  await page.locator('#auth-password').fill(password); await page.locator('#auth-submit').click();
  await expect(page.locator('#auth-dialog')).not.toBeVisible();
}
async function reserve(page, room, purpose='Browser study') {
  await page.locator('.room-card').filter({hasText:room}).getByRole('button').click();
  await page.locator('#booking-purpose').fill(purpose); await page.locator('#booking-submit').click();
  await expect(page.locator('#confirmation-dialog')).toBeVisible();
  await page.locator('#view-bookings').click();
}

test('desktop/mobile filters, numeric sort, states, and keyboard', async ({page}) => {
  await page.goto(url()); await ready(page);
  await page.locator('#search-sort').selectOption('capacity_desc');
  await expect(page.locator('.capacity-number')).toHaveText(['12','8','4','4']);
  await page.screenshot({path:path+'/desktop-capacity.png',fullPage:true});
  await page.reload(); await ready(page); await expect(page.locator('#search-sort')).toHaveValue('capacity_desc');
  const later = new Date(day+'T12:00:00Z'); later.setUTCDate(later.getUTCDate()+1);
  const laterDay = later.toISOString().slice(0,10);
  await page.locator('#search-date').fill(laterDay); await page.locator('#search-slot').selectOption('11:00');
  await page.locator('#search-party').fill('2'); await page.locator('#search-mode').selectOption('shared_seats');
  await page.locator('#search-available').check(); await page.locator('#search-submit').click();
  await expect(page).toHaveURL(new RegExp('date='+laterDay));
  await expect(page.locator('#search-summary')).toContainText('11:00–12:00');
  await page.reload();
  await expect(page.locator('#rooms-list')).toHaveAttribute('aria-busy','false');
  await expect(page.locator('#search-date')).toHaveValue(laterDay);
  await expect(page.locator('#search-slot')).toHaveValue('11:00');
  await expect(page.locator('#search-party')).toHaveValue('2');
  await expect(page.locator('#search-mode')).toHaveValue('shared_seats');
  await expect(page.locator('#search-available')).toBeChecked();
  await expect(page.locator('#search-sort')).toHaveValue('capacity_desc');
  await page.goto(url().replace('sort=availability','sort=capacity_desc')); await ready(page);
  await page.locator('#search-mode').selectOption('exclusive_room'); await expect(page.locator('.room-card')).toHaveCount(2);
  await expect(page.locator('.room-type').first()).toHaveText('GROUP ROOM · EXCLUSIVE');
  await page.screenshot({path:path+'/desktop-group.png',fullPage:true});
  await page.locator('#search-mode').selectOption('shared_seats'); await expect(page.locator('.room-card')).toHaveCount(2);
  await expect(page.locator('.availability-badge').first()).toContainText('seats remaining');
  await page.locator('#search-party').fill('99'); await page.locator('#search-available').check();
  await expect(page.locator('#results-empty')).toBeVisible();
  await page.screenshot({path:path+'/empty.png',fullPage:true});
  await page.locator('#search-party').fill('0'); await page.locator('#search-submit').click();
  expect(await page.locator('#search-party').evaluate(e=>e.validity.valid)).toBe(false);
  await page.locator('#search-party').fill('1'); await page.locator('#search-available').uncheck();
  await page.route('**/api/rooms/search?**', route=>route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Storage is unavailable. Please retry later.'})}));
  await page.locator('#search-submit').click(); await expect(page.locator('#results-error')).toBeVisible();
  await page.screenshot({path:path+'/server-error.png',fullPage:true});
  await page.unroute('**/api/rooms/search?**');
  let release; const hold = new Promise(r=>release=r);
  await page.route('**/api/rooms/search?**', async route=>{await hold; await route.continue();});
  await page.locator('#retry-search').click(); await expect(page.locator('#rooms-list')).toHaveAttribute('aria-busy','true');
  await expect(page.locator('#results-status')).toHaveText('Checking availability…');
  release(); await expect(page.locator('#rooms-list')).toHaveAttribute('aria-busy','false');
  await page.unrouteAll({behavior:'wait'});
  await page.setViewportSize({width:375,height:812});
  await page.locator('#search-sort').selectOption('capacity_asc');
  await expect(page.locator('.capacity-number')).toHaveText(['4','12']);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({path:path+'/mobile-library.png',fullPage:true});
  await page.locator('#search-mode').selectOption('exclusive_room'); await expect(page.locator('.room-card')).toHaveCount(2);
  await page.screenshot({path:path+'/mobile-group.png',fullPage:true});
  await page.locator('#search-sort').focus(); await page.keyboard.press('ArrowDown'); await page.keyboard.press('Tab');
  expect(await page.evaluate(()=>document.activeElement !== document.body)).toBe(true);
  await page.locator('#sign-in-button').click(); await expect(page.locator('#auth-dialog')).toBeVisible();
  await page.keyboard.press('Escape'); await expect(page.locator('#auth-dialog')).not.toBeVisible();
});

test('two users, lost response retry, stale capacity, privacy, cancellation and logout', async ({browser}) => {
  const a = await browser.newContext({viewport:{width:1440,height:1000},recordVideo:{dir:'.cache/journey-video',size:{width:1440,height:1000}}});
  const b = await browser.newContext({viewport:{width:1440,height:1000}});
  const alice=await a.newPage(), bob=await b.newPage();
  let video;
  try {
    await alice.goto(url()); await ready(alice); await register(alice,'alice');
    await bob.goto(url()); await ready(bob); await register(bob,'bob');
    // Bob keeps a stale final-seat result open while Alice consumes all seats.
    await bob.locator('.room-card').filter({hasText:'Demo Library Study Area'}).getByRole('button').click();
    await alice.locator('#search-party').fill('4'); await alice.locator('#search-submit').click();
    await expect(alice.locator('.room-card').filter({hasText:'Demo Library Study Area'}).getByRole('button')).toContainText('Reserve 4 seats');
    let dropped=false; let firstKey;
    await alice.route('**/api/bookings',async route=>{
      if(route.request().method()==='POST'&&!dropped){dropped=true;firstKey=route.request().headers()['idempotency-key'];await route.fetch();await route.abort('connectionfailed');}
      else {if(route.request().method()==='POST') expect(route.request().headers()['idempotency-key']).toBe(firstKey);await route.continue();}
    });
    await alice.locator('.room-card').filter({hasText:'Demo Library Study Area'}).getByRole('button').click();
    const unsafe='<img src=x onerror=alert(1)>';
    await alice.locator('#booking-purpose').fill(unsafe); await alice.locator('#booking-submit').click();
    await expect(alice.locator('#booking-error')).toBeVisible();
    await alice.locator('#booking-submit').click(); await expect(alice.locator('#confirmation-dialog')).toBeVisible();
    await alice.locator('#view-bookings').click(); await alice.unroute('**/api/bookings');
    await expect(alice.locator('.booking-row')).toHaveCount(1);
    await expect(alice.locator('.booking-purpose')).toHaveText(unsafe); await expect(alice.locator('.booking-purpose img')).toHaveCount(0);
    await bob.locator('#booking-submit').click(); await expect(bob.locator('#booking-error')).toContainText('no longer available');
    await bob.getByRole('button',{name:'Close reservation'}).click();
    await expect(bob.locator('.booking-row')).toHaveCount(0);
    await expect(bob.locator('.room-title').last()).toHaveText('Demo Library Study Area');
    await alice.locator('.booking-row').getByRole('button',{name:/Cancel booking/}).click();
    await expect(alice.locator('.booking-status')).toHaveText('Cancelled');
    await bob.locator('#search-submit').click();
    await expect(bob.locator('.room-card').filter({hasText:'Demo Library Study Area'}).getByRole('button')).toBeEnabled();
    await expect(bob.locator('.room-title')).toHaveText(['Demo Group Room A','Demo Library Study Area','Demo Group Room B','Demo Library Quiet Area']);
    // Shared rooms allow independent users to consume the capacity.
    await alice.locator('#search-party').fill('3'); await alice.locator('#search-submit').click();
    await reserve(alice,'Demo Library Study Area');
    await bob.locator('#search-submit').click(); await reserve(bob,'Demo Library Study Area');
    await expect(bob.locator('.room-card').filter({hasText:'Demo Library Study Area'}).getByRole('button')).toBeDisabled();
    // Whole-room reservation remains exclusive even for a party of one.
    await bob.locator('.room-card').filter({hasText:'Demo Group Room A'}).getByRole('button').click();
    await reserve(alice,'Demo Group Room A');
    await bob.locator('#booking-submit').click(); await expect(bob.locator('#booking-error')).toContainText('no longer available');
    await bob.getByRole('button',{name:'Close reservation'}).click();
    await expect(bob.locator('.booking-row')).toHaveCount(1);
    await alice.screenshot({path:path+'/own-bookings.png',fullPage:true});
    await alice.reload(); await expect(alice.locator('#sign-out-button')).toBeVisible(); await expect(alice.locator('.booking-row')).toHaveCount(3);
    await alice.locator('#sign-out-button').click(); await expect(alice.locator('.booking-row')).toHaveCount(0);
    await alice.reload(); await expect(alice.locator('#sign-in-button')).toBeVisible(); await expect(alice.locator('.booking-row')).toHaveCount(0);
    video=alice.video();
  } finally {
    await a.close(); await b.close();
    if(video) await video.saveAs(path+'/fictional-booking-journey.webm');
  }
});

test('375px screenshots and keyboard reservation action', async ({browser}) => {
  const context=await browser.newContext({viewport:{width:375,height:812}});
  const page=await context.newPage();
  try {
    await page.goto(url()); await ready(page);
    await page.locator('#search-mode').selectOption('shared_seats');
    await page.locator('#search-sort').selectOption('capacity_asc');
    await expect(page.locator('.capacity-number')).toHaveText(['4','12']);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    await page.screenshot({path:path+'/mobile-library.png',fullPage:true});
    await page.locator('#search-mode').selectOption('exclusive_room');
    await expect(page.locator('.room-type')).toHaveText(['GROUP ROOM · EXCLUSIVE','GROUP ROOM · EXCLUSIVE']);
    await page.screenshot({path:path+'/mobile-group.png',fullPage:true});
    const button=page.locator('.room-card').filter({hasText:'Demo Group Room B'}).getByRole('button');
    await button.focus(); await page.keyboard.press('Enter');
    await expect(page.locator('#auth-dialog')).toBeVisible();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    await page.keyboard.press('Escape'); await expect(page.locator('#auth-dialog')).not.toBeVisible();
  } finally {await context.close();}
});

test('actual server process restart preserves session and booking', async ({browser}) => {
  const {spawn}=require('node:child_process'); const {once}=require('node:events'); const pathutil=require('node:path');
  const folder=fs.mkdtempSync('.cache/browser-restart-');
  const env={...process.env,APP_ENV:'test',SQLITE_PATH:pathutil.resolve(folder,'bookings.sqlite')};
  let child; let output='';
  const start=async()=>{
    child=spawn('.venv312/bin/python',['-m','uvicorn','booking_app.main:create_app','--factory','--host','127.0.0.1','--port','8766','--no-proxy-headers','--timeout-graceful-shutdown','2'],{env,stdio:['ignore','pipe','pipe']});
    child.stdout.on('data',d=>output+=d); child.stderr.on('data',d=>output+=d);
    for(let i=0;i<100;i++){try {const r=await fetch('http://127.0.0.1:8766/health/ready',{signal:AbortSignal.timeout(1000)});if(r.ok)return;}catch{}await new Promise(r=>setTimeout(r,50));}
    throw new Error('Restart server did not become ready: '+output);
  };
  const stop=async()=>{
    if(!child||child.exitCode!==null||child.signalCode!==null)return;
    const exited=once(child,'exit');
    child.kill('SIGTERM');
    let timer;
    const bounded=new Promise(resolve=>timer=setTimeout(resolve,5000));
    await Promise.race([exited,bounded]); clearTimeout(timer);
    if(child.exitCode===null&&child.signalCode===null){child.kill('SIGKILL');await Promise.race([exited,new Promise(resolve=>setTimeout(resolve,2000))]);throw new Error('Test server needed forced shutdown: '+output.slice(-2000));}
    fs.writeFileSync(path+'/restart-server.log',output);
  };
  const context=await browser.newContext(); const page=await context.newPage();
  try {
    await start(); await page.goto('http://127.0.0.1:8766'+url()); await ready(page); await register(page,'restart');
    await reserve(page,'Demo Group Room B','Restart persistence');
    await expect(page.locator('.booking-row')).toHaveCount(1);
    await stop(); await start(); await page.reload();
    await expect(page.locator('#sign-out-button')).toBeVisible(); await expect(page.locator('.booking-purpose')).toHaveText('Restart persistence');
    await page.locator('.booking-row').getByRole('button',{name:/Cancel booking/}).click();
    await expect(page.locator('.booking-status')).toHaveText('Cancelled');
    await page.screenshot({path:path+'/after-process-restart.png',fullPage:true});
  } finally {await context.close();await stop();fs.rmSync(folder,{recursive:true,force:true});}
});
