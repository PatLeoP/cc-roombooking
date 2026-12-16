#!/usr/bin/env node
'use strict';

// Preparation only unless --record is explicit. All credentials stay in memory.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const ROOT = path.resolve(__dirname, '..');
const secrets = new Set();
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const APPROVED_ROOMS = {
  'demo-library-quiet': {name: 'Demo Library Quiet Area', capacity: 12, booking_mode: 'shared_seats'},
  'demo-library-study': {name: 'Demo Library Study Area', capacity: 4, booking_mode: 'shared_seats'},
  'demo-group-small': {name: 'Demo Group Room A', capacity: 4, booking_mode: 'exclusive_room'},
  'demo-group-large': {name: 'Demo Group Room B', capacity: 8, booking_mode: 'exclusive_room'},
};
function requireApprovedCatalog(rooms) {
  if (!Array.isArray(rooms) || rooms.length !== 4 || new Set(rooms.map(item => item?.id)).size !== 4 ||
      !rooms.every(item => item && typeof item.id === 'string' && Object.hasOwn(APPROVED_ROOMS, item.id) && item.campus === 'Demo Campus' &&
        Object.entries(APPROVED_ROOMS[item.id]).every(([key, value]) => item[key] === value))) {
    throw new Error('The exact approved four-room fictional catalog does not match; no recording accounts or bookings may be created.');
  }
}

function options(argv) {
  const result = {config: path.join(ROOT, 'infra/target.local.json'), state: path.join(ROOT, '.deployment_state.json'),
    outputDir: path.join(ROOT, 'docs/evidence/azure'), slot: '15:00', day: null, pollSeconds: 0, record: false, headed: false};
  for (let index = 0; index < argv.length; index++) {
    const flag = argv[index];
    if (flag === '--record') result.record = true;
    else if (flag === '--headed') result.headed = true;
    else if (flag === '--help') result.help = true;
    else {
      const names = {'--config': 'config', '--state': 'state', '--output-dir': 'outputDir', '--slot': 'slot', '--date': 'day', '--poll-seconds': 'pollSeconds'};
      if (!names[flag] || index + 1 >= argv.length) throw new Error('Unknown or incomplete recording option. Use --help.');
      result[names[flag]] = argv[++index];
    }
  }
  result.pollSeconds = Number(result.pollSeconds);
  if (!Number.isInteger(result.pollSeconds) || result.pollSeconds < 0 || result.pollSeconds > 180) throw new Error('poll-seconds must be an integer from 0 through 180.');
  if (!/^\d{2}:00$/.test(result.slot)) throw new Error('slot must be one exact hourly slot.');
  if (result.day && !/^\d{4}-\d{2}-\d{2}$/.test(result.day)) throw new Error('date must be YYYY-MM-DD.');
  result.config = path.resolve(result.config); result.state = path.resolve(result.state);
  result.outputDir = path.resolve(result.outputDir);
  const evidenceRoot = path.join(ROOT, 'docs/evidence/azure');
  if (result.outputDir !== evidenceRoot && !result.outputDir.startsWith(evidenceRoot + path.sep)) throw new Error('Recording output must stay inside docs/evidence/azure.');
  return result;
}
function readJson(file, label) {
  try { return JSON.parse(fs.readFileSync(file, 'utf8')); }
  catch { throw new Error(`Cannot read/parse ${label}; no recording request was made.`); }
}
function target(opt) {
  const cfg = readJson(opt.config, 'approved local target');
  const state = readJson(opt.state, 'deployment recovery state');
  for (const item of [cfg.subscription_id, cfg.alert_email, cfg.tenant_id, state.resource_group_id]) if (typeof item === 'string') secrets.add(item);
  if (cfg.authorization_confirmed !== true) throw new Error('Cloud recording requires the already-approved target.');
  if (cfg.subscription_offer !== 'Azure for Students') throw new Error('Unexpected subscription offer.');
  const expectedGroup = `/subscriptions/${cfg.subscription_id}/resourceGroups/${cfg.resource_group}`;
  if (String(state.resource_group_id).toLowerCase() !== expectedGroup.toLowerCase()) throw new Error('Target and recovery state name different resources.');
  if (state.resource_group_mode !== cfg.resource_group_mode) throw new Error('Group modes differ.');
  if (state.budget_currency_verified !== cfg.budget_currency) throw new Error('The deployment budget currency gate is not verified.');
  if (state.status !== 'DEPLOYED_UNVERIFIED') throw new Error('Recording requires the retained active deployed run.');
  // Reuse the deployment's exact Python JSON/float/source hashing rules; no
  // approximate cross-language canonicalization and no cloud action/import.
  const validation = spawnSync(path.join(ROOT, '.venv312/bin/python'), ['-I', '-B', '-c',
    'import hashlib,importlib.util,json,pathlib,sys; p=pathlib.Path(sys.argv[1]); s=importlib.util.spec_from_file_location("recording_deploy",p/"infra/deploy.py"); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); cfg=json.loads(pathlib.Path(sys.argv[2]).read_text()); print(json.dumps({"target":m.fingerprint(cfg),"source":m.source_identity()}))',
    ROOT, opt.config], {cwd: ROOT, encoding: 'utf8', timeout: 30000, maxBuffer: 65536});
  let hashes;
  try { if (validation.status !== 0 || validation.error) throw new Error(); hashes = JSON.parse(validation.stdout); }
  catch { throw new Error('Could not validate the local approved target/source identities; no recording request was made.'); }
  if (hashes.target !== state.target_fingerprint || hashes.source !== state.source_sha256) throw new Error('Approved target or application source differs from the retained deployed run.');
  const origin = new URL(state.public_origin);
  if (origin.protocol !== 'https:' || origin.username || origin.password || origin.origin !== state.public_origin ||
      !origin.hostname.endsWith('.azurecontainerapps.io')) throw new Error('Recording requires the exact canonical HTTPS Container Apps origin.');
  const verified = state.last_infrastructure_verification;
  if (!verified?.observed_at || !verified.web?.revision || verified.web.ingress?.fqdn !== origin.hostname ||
      verified.web.ingress?.external !== true || verified.web.ingress?.allowInsecure !== false ||
      verified.web.containers?.length !== 1 || verified.web.containers[0].image !== state.image ||
      verified.health?.['/health/ready']?.status !== 200 || verified.health?.['/health/ready']?.body?.storage !== 'azure') {
    throw new Error('Run the read-only infrastructure verification first; origin/revision/managed readiness must match the current state.');
  }
  if (typeof state.registry_server !== 'string' || !state.image?.startsWith(state.registry_server + '/campus-booking:')) throw new Error('The recorded image is not the run’s own registry image.');
  return {origin: origin.origin, state, verified};
}
function cleanError(error) {
  let text = String(error?.message || error || 'Unknown recording failure');
  for (const secret of secrets) if (secret) text = text.split(secret).join('[redacted]');
  text = text.split(ROOT + path.sep).join('[project]/');
  text = text.replace(/(?:\/Users\/|\/home\/)[^/\s]+\//g, '[home]/');
  return text.slice(0, 4000);
}
function retainSecrets(storage) { for (const cookie of storage.cookies || []) secrets.add(cookie.value); }
function safeBooking(row, alias) {
  return Object.fromEntries([['account_alias', alias], ...['booking_id', 'room_id', 'date', 'slot', 'party_size', 'allocation', 'booking_mode', 'status', 'notification_status', 'cancellation_notification_status']
    .filter(key => row[key] !== undefined).map(key => [key, row[key]])]);
}
function nextDate(day) { const date = new Date(day + 'T12:00:00Z'); date.setUTCDate(date.getUTCDate() + 1); return date.toISOString().slice(0, 10); }

async function run(opt, active) {
  const {chromium, request} = require('playwright');
  const {expect} = require('@playwright/test');
  const origin = active.origin;
  const runId = new Date().toISOString().replace(/[-:.TZ]/g, '') + '-' + crypto.randomBytes(3).toString('hex');
  const prefix = `Demo recording ${runId}:`;
  const account = alias => ({alias, name: `Demo recorder ${alias}`, email: `cloud-record-${alias.toLowerCase()}-${runId}@example.test`,
    password: crypto.randomBytes(24).toString('base64url'), userId: null, api: null, csrf: null, created: new Set()});
  const a = account('A'), b = account('B');
  for (const owner of [a, b]) { secrets.add(owner.email); secrets.add(owner.password); }
  fs.mkdirSync(opt.outputDir, {recursive: true});
  const suffix = ['deployed-journey.webm', 'deployed-journey-failed.webm', 'DEPLOYED_JOURNEY.json']
    .some(name => fs.existsSync(path.join(opt.outputDir, name))) ? '-' + runId : '';
  const artifact = name => path.join(opt.outputDir, name.replace(/(\.[^.]+)$/, suffix + '$1'));
  const summaryPath = artifact('DEPLOYED_JOURNEY.json');
  const report = {status: 'RUNNING', started_at: new Date().toISOString(), actual_origin: origin,
    deployment_run_id: active.state.deployment_id, image: active.state.image, image_digest: active.verified.own_acr_digest || null,
    ready_revision: active.verified.web.revision, infrastructure_verified_at: active.verified.observed_at,
    fictional_data_only: true, slot: opt.slot, day: null, steps: [], created_bookings: [],
    notification: {requested_poll_seconds: opt.pollSeconds, outcome: 'NOT_OBSERVED', delivery_claim: 'Simulation status only; no email delivery claim.'},
    cleanup: {attempted: false, cancelled_own_booking_ids: [], already_cancelled_booking_ids: [],
      remaining_active_own_booking_ids: [], verification: {}, errors: [], logout: {}},
    limitations: ['Browser reload persistence is not a revision restart.', 'An observed receipt status is not the Azure invocation log.',
      'The main video contains the live page viewport; its exact URL and revision are retained in this JSON, not a fabricated address bar.',
      'Fictional accounts/history remain until the already-authorized managed-data teardown.']};
  const save = () => { fs.writeFileSync(summaryPath + '.tmp', JSON.stringify(report, null, 2) + '\n'); fs.renameSync(summaryPath + '.tmp', summaryPath); };
  const phase = (name, details = {}) => { const row = {name, observed_at: new Date().toISOString(), ...details}; report.steps.push(row); save(); process.stdout.write(JSON.stringify({phase: name}) + '\n'); };
  const api = async (client, method, route, values = {}) => {
    if (!route.startsWith('/api/') && !route.startsWith('/health/')) throw new Error('Refused a request outside the recording API/health contract.');
    const response = await client.fetch(origin + route, {method, maxRedirects: 0, ...values});
    return response;
  };
  const json = async (response, wanted, label) => {
    if (response.status() !== wanted) throw new Error(`${label} returned HTTP ${response.status()} instead of ${wanted}.`);
    try { return await response.json(); } catch { throw new Error(`${label} returned unreadable JSON.`); }
  };
  let browser, publicApi, contextA, contextB, pageA, pageB, video, pendingJourney, mainStarted = null, recordingEnded = null;
  const rawVideoDir = path.join(opt.outputDir, '.raw-video-' + runId);
  const saveVideo = async destination => {
    await video.saveAs(destination); report.video_path = destination;
    try { await video.delete(); fs.rmdirSync(rawVideoDir); } catch { report.raw_video_cleanup = 'Inspect any retained raw directory; final video was saved.'; }
  };
  let mainError = null;
  let selectedRooms = [];
  const room = (page, entry) => page.locator('.room-card').filter({has: page.getByRole('heading', {name: entry.name, exact: true})});
  const query = extra => new URLSearchParams({date: report.day, slot: opt.slot, party_size: '1', sort: 'availability', ...extra}).toString();
  const ready = async page => { await expect(page.locator('#rooms-list')).toHaveAttribute('aria-busy', 'false', {timeout: 30000}); await expect(page.locator('#results-error')).not.toBeVisible(); };
  const navigate = async (page, extra = {}) => { await page.goto(origin + '/?' + query(extra), {waitUntil: 'domcontentloaded'}); await ready(page); assert.equal(new URL(page.url()).origin, origin); };
  const pause = async (milliseconds = 2000) => { if (mainStarted && Date.now() - mainStarted > 110000) throw new Error('The main live recording exceeded its bounded journey window.'); await sleep(milliseconds); };
  const bindSession = async (context, owner) => {
    const storage = await context.storageState(); retainSecrets(storage);
    owner.api = await request.newContext({baseURL: origin, storageState: storage, timeout: 30000, ignoreHTTPSErrors: false});
    const session = await json(await api(owner.api, 'GET', '/api/auth/session'), 200, 'Own session');
    owner.userId = session.user.user_id; owner.csrf = session.csrf_token; secrets.add(owner.csrf); secrets.add(owner.userId);
  };
  const signUp = async (page, context, owner) => {
    await page.locator('#sign-in-button').click(); await page.locator('#auth-register-tab').click();
    await page.locator('#auth-name').fill(owner.name); await page.locator('#auth-email').fill(owner.email);
    await page.locator('#auth-password').fill(owner.password); await page.locator('#auth-submit').click();
    await expect(page.locator('#auth-dialog')).not.toBeVisible({timeout: 30000});
    await expect(page.locator('#sign-out-button')).toBeVisible(); await bindSession(context, owner);
  };
  const submitReservation = async (page, owner, entry, purposeSuffix, {opened = false, expected = 201} = {}) => {
    if (!opened) await room(page, entry).getByRole('button').click();
    await page.locator('#booking-purpose').fill(`${prefix} ${purposeSuffix}`);
    const pending = page.waitForResponse(response => new URL(response.url()).origin === origin &&
      new URL(response.url()).pathname === '/api/bookings' && response.request().method() === 'POST');
    await page.locator('#booking-submit').click();
    const response = await pending;
    assert.equal(response.status(), expected, 'The recorded reservation returned an unexpected status.');
    if (expected === 409) {
      await expect(page.locator('#booking-error')).toContainText('no longer available');
      return null;
    }
    const booking = await response.json();
    if (booking.user_id !== owner.userId) throw new Error('A reservation response did not belong to its authenticated recorder.');
    assert.equal(booking.date, report.day); assert.equal(booking.slot, opt.slot);
    owner.created.add(booking.booking_id); report.created_bookings.push(safeBooking(booking, owner.alias)); save();
    await expect(page.locator('#confirmation-dialog')).toBeVisible(); await page.locator('#view-bookings').click();
    await ready(page); return booking;
  };
  const listOwn = async owner => (await json(await api(owner.api, 'GET', '/api/bookings?' + new URLSearchParams({date: report.day})), 200, 'Own bookings')).bookings;
  const guardContext = async context => {
    await context.route('**/*', route => {
      const url = new URL(route.request().url());
      return url.origin === origin || ['data:', 'about:'].includes(url.protocol) ? route.continue() : route.abort('blockedbyclient');
    });
  };
  try {
    publicApi = await request.newContext({baseURL: origin, timeout: 30000, ignoreHTTPSErrors: false});
    const readiness = await json(await api(publicApi, 'GET', '/health/ready'), 200, 'Hosted readiness');
    assert.equal(readiness.storage, 'azure');
    const metadata = await json(await api(publicApi, 'GET', '/api/rooms'), 200, 'Fictional catalog');
    assert.equal(metadata.sample_data, true); assert.equal(metadata.time_zone, 'Europe/Madrid');
    requireApprovedCatalog(metadata.rooms);
    assert.ok(metadata.time_slots.includes(opt.slot), 'The reserved recording slot is absent.');
    report.day = opt.day || nextDate(metadata.local_today);
    assert.ok(report.day > metadata.local_today && report.day <= metadata.max_booking_date, 'Choose a future date within the server’s horizon.');
    const baseline = await json(await api(publicApi, 'GET', '/api/rooms/search?' + query({sort: 'capacity_asc'})), 200, 'Clean recording-slot search');
    assert.equal(baseline.sample_data, true);
    requireApprovedCatalog(baseline.rooms);
    const library = baseline.rooms.find(item => item.booking_mode === 'shared_seats' && item.capacity >= 2 && item.available && item.remaining_seats === item.capacity);
    const group = baseline.rooms.find(item => item.booking_mode === 'exclusive_room' && item.available);
    const alternativeLibrary = baseline.rooms.find(item => item.booking_mode === 'shared_seats' && item.id !== library?.id && item.available);
    assert.ok(library && group && alternativeLibrary, 'Recording slot has pre-existing usage or insufficient suitable fictional rooms; choose another reserved slot, never clear other users’ data.');
    selectedRooms = [library.id, group.id]; report.selected_room_ids = selectedRooms; save();
    browser = await chromium.launch({channel: 'chrome', headless: !opt.headed, slowMo: 100});
    report.browser = {channel: 'chrome', version: browser.version(), primary_viewport: {width: 1440, height: 960}, mobile_width: 375};
    contextB = await browser.newContext({viewport: {width: 1440, height: 960}, ignoreHTTPSErrors: false});
    await guardContext(contextB); pageB = await contextB.newPage(); await navigate(pageB); await signUp(pageB, contextB, b);
    // Start the primary recording only after the second fictional session is ready.
    contextA = await browser.newContext({viewport: {width: 1440, height: 960}, ignoreHTTPSErrors: false,
      recordVideo: {dir: rawVideoDir, size: {width: 1440, height: 960}}});
    await guardContext(contextA); pageA = await contextA.newPage(); video = pageA.video(); mainStarted = Date.now();
    let deadline;
    const journey = async () => {
      await navigate(pageA, {sort: 'capacity_desc'});
      const expectedDesc = metadata.rooms.slice().sort((x, y) => y.capacity - x.capacity || x.id.localeCompare(y.id)).map(item => String(item.capacity));
      await expect(pageA.locator('.capacity-number')).toHaveText(expectedDesc);
      phase('live_azure_numeric_capacity_desc', {ordered_capacities: expectedDesc.map(Number)}); await pause(3500);
      await pageA.locator('#search-sort').selectOption('capacity_asc'); await ready(pageA);
      const expectedAsc = metadata.rooms.slice().sort((x, y) => x.capacity - y.capacity || x.id.localeCompare(y.id)).map(item => String(item.capacity));
      await expect(pageA.locator('.capacity-number')).toHaveText(expectedAsc);
      await pageA.screenshot({path: artifact('journey-desktop-capacity.png'), fullPage: true}); await pause(2500);
      await signUp(pageA, contextA, a); phase('two_fresh_fictional_sessions');
      await pageA.locator('#search-mode').selectOption('shared_seats');
      await pageA.locator('#search-party').fill(String(library.capacity - 1)); await pageA.locator('#search-submit').click(); await ready(pageA);
      const first = await submitReservation(pageA, a, library, 'shared library A');
      assert.equal(first.allocation, library.capacity - 1); await pause(2500);
      await pageA.locator('#search-party').fill('1'); await pageA.locator('#search-submit').click(); await ready(pageA);
      await room(pageA, library).getByRole('button').click(); // Keep the real final-seat result stale.
      await navigate(pageB, {booking_mode: 'shared_seats'}); const last = await submitReservation(pageB, b, library, 'shared library B');
      assert.equal(last.allocation, 1);
      await submitReservation(pageA, a, library, 'stale final-seat attempt', {opened: true, expected: 409});
      await pageA.screenshot({path: artifact('journey-stale-conflict.png'), fullPage: true});
      phase('shared_capacity_and_real_stale_conflict', {capacity: library.capacity, allocations: [first.allocation, last.allocation], stale_status: 409});
      await pause(4000); await pageA.getByRole('button', {name: 'Close reservation', exact: true}).click(); await ready(pageA);
      await pageA.locator('#search-sort').selectOption('availability'); await ready(pageA);
      await expect(room(pageA, library).getByRole('button')).toBeDisabled();
      const ranked = await json(await api(publicApi, 'GET', '/api/rooms/search?' + query({booking_mode: 'shared_seats'})), 200, 'Live availability-first order');
      assert.equal(ranked.rooms[0].available, true);
      assert.equal(ranked.rooms.find(item => item.id === library.id)?.remaining_seats, 0);
      await expect(pageA.locator('.room-title')).toHaveText(ranked.rooms.map(item => item.name));
      phase('availability_first_order_matches_live_api', {ordered_room_ids: ranked.rooms.map(item => item.id)}); await pause(2500);
      const ownA = await listOwn(a), ownB = await listOwn(b);
      assert.ok(ownA.some(item => item.booking_id === first.booking_id) && !ownA.some(item => item.booking_id === last.booking_id));
      assert.ok(ownB.some(item => item.booking_id === last.booking_id) && !ownB.some(item => item.booking_id === first.booking_id));
      const libraryRow = pageA.locator('.booking-row').filter({has: pageA.getByRole('heading', {name: library.name, exact: true})});
      await libraryRow.getByRole('button', {name: /Cancel booking/}).click();
      await expect(libraryRow.locator('.booking-status')).toHaveText('Cancelled'); await ready(pageA); await pause(2500);
      phase('owner_cancellation_releases_only_own_seats');
      await navigate(pageB, {booking_mode: 'exclusive_room'}); await room(pageB, group).getByRole('button').click();
      await pageA.locator('#search-mode').selectOption('exclusive_room'); await pageA.locator('#search-sort').selectOption('availability'); await ready(pageA);
      await room(pageA, group).scrollIntoViewIfNeeded(); await pause(2000);
      const exclusive = await submitReservation(pageA, a, group, 'exclusive group A');
      assert.equal(exclusive.party_size, 1); assert.equal(exclusive.allocation, group.capacity);
      await submitReservation(pageB, b, group, 'second group attempt', {opened: true, expected: 409});
      await pageB.screenshot({path: artifact('journey-exclusive-conflict.png'), fullPage: true});
      await pageB.getByRole('button', {name: 'Close reservation', exact: true}).click();
      phase('exclusive_group_uses_whole_capacity', {party_size: 1, allocation: exclusive.allocation, second_group_status: 409}); await pause(2500);
      await pageA.reload({waitUntil: 'domcontentloaded'}); await ready(pageA); await expect(pageA.locator('#sign-out-button')).toBeVisible();
      const persisted = (await listOwn(a)).find(item => item.booking_id === exclusive.booking_id);
      assert.equal(persisted?.status, 'CONFIRMED'); report.saved_own_booking = safeBooking(persisted, 'A');
      report.actual_page_url = pageA.url();
      await pageA.locator('#my-bookings').scrollIntoViewIfNeeded();
      await expect(pageA.locator('.booking-row').filter({hasText: group.name}).locator('.booking-status')).toHaveText('Confirmed');
      await pageA.screenshot({path: artifact('journey-saved-own-booking.png'), fullPage: true});
      phase('browser_reload_retains_saved_own_booking', {booking_id: persisted.booking_id, notification_status: persisted.notification_status});
      const mobile = await contextB.newPage(); await mobile.setViewportSize({width: 375, height: 812});
      await navigate(mobile, {booking_mode: 'exclusive_room', sort: 'capacity_asc'});
      assert.equal(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'Mobile viewport overflows horizontally.');
      await mobile.screenshot({path: artifact('journey-mobile375-group.png'), fullPage: true}); await mobile.close();
      // Keep a readable real saved-booking frame; no video compositing/speed changes.
      while (Date.now() - mainStarted < 65000) await pause(Math.min(5000, 65000 - (Date.now() - mainStarted)));
      phase('main_live_journey_complete');
    };
    try {
      pendingJourney = journey();
      await Promise.race([pendingJourney, new Promise((_, reject) => {deadline = setTimeout(() => reject(new Error('Main video exceeded its 115-second real-time window.')), 115000);})]);
    } catch (error) {
      try { await pageA.screenshot({path: artifact('journey-failure.png'), fullPage: true, timeout: 3000}); } catch {}
      // Stop both actors and settle the UI task before cleanup lists records.
      // Otherwise B could issue a late reservation after the cleanup snapshot.
      await Promise.allSettled([contextA?.close(), contextB?.close()]);
      contextA = null; contextB = null; recordingEnded = Date.now();
      await pendingJourney?.catch(() => {});
      throw error;
    } finally {
      clearTimeout(deadline);
      if (contextA) { await contextA.close(); contextA = null; }
      recordingEnded ??= Date.now();
      report.main_recording_elapsed_seconds = Number(((recordingEnded - mainStarted) / 1000).toFixed(2));
    }
    const videoPath = artifact('deployed-journey.webm'); await saveVideo(videoPath);
    // Optional worker wait is outside the bounded primary recording, with its own session.
    const pollContext = await browser.newContext({viewport: {width: 1440, height: 960}, storageState: await a.api.storageState(), ignoreHTTPSErrors: false});
    await guardContext(pollContext);
    let pollTimer, pollingClosed = false;
    try {
      const pollPage = await pollContext.newPage(); const until = Date.now() + opt.pollSeconds * 1000;
      const observe = async () => { do {
        await navigate(pollPage, {booking_mode: 'exclusive_room'}); await expect(pollPage.locator('#sign-out-button')).toBeVisible();
        const saved = (await listOwn(a)).find(item => item.booking_id === report.saved_own_booking.booking_id);
        if (pollingClosed) return;
        assert.equal(saved?.status, 'CONFIRMED', 'Saved recording booking disappeared or changed before cleanup.');
        const status = saved.notification_status;
        report.notification = {...report.notification, outcome: status, observed_at: new Date().toISOString(),
          timed_out: !['SIMULATED', 'FAILED', 'SUPPRESSED'].includes(status) && Date.now() >= until};
        if (['SIMULATED', 'FAILED', 'SUPPRESSED'].includes(status) || Date.now() >= until) {
          await pollPage.locator('#my-bookings').scrollIntoViewIfNeeded();
          await pollPage.screenshot({path: artifact('journey-background-status.png'), fullPage: true}); break;
        }
        await sleep(Math.min(5000, Math.max(0, until - Date.now())));
      } while (!pollingClosed); };
      if (opt.pollSeconds) {
        await Promise.race([observe(), new Promise(resolve => {pollTimer = setTimeout(() => {
          pollingClosed = true; report.notification.timed_out = true; resolve();
        }, opt.pollSeconds * 1000);})]);
        if (report.notification.timed_out) {
          try { await pollPage.screenshot({path: artifact('journey-background-status.png'), fullPage: true, timeout: 2000}); } catch {}
        }
      } else await observe();
    } finally { pollingClosed = true; clearTimeout(pollTimer); await pollContext.close(); }
    report.status = 'PASSED';
  } catch (error) {
    mainError = error; report.status = 'FAILED'; report.failure = cleanError(error);
    if (pageA && !pageA.isClosed()) {
      try { await pageA.screenshot({path: artifact('journey-failure.png'), fullPage: true}); } catch {}
    }
  } finally {
    // Flush any failed primary recording before slower cleanup operations.
    if (contextA) { try { await contextA.close(); } catch {} contextA = null; }
    if (contextB) { try { await contextB.close(); } catch {} contextB = null; }
    if (pendingJourney) await pendingJourney.catch(() => {});
    if (video && !report.video_path) {
      try { await saveVideo(artifact('deployed-journey-failed.webm')); } catch (error) { report.video_error = cleanError(error); }
    }
    report.cleanup.attempted = true;
    for (const owner of [a, b]) {
      if (!owner.api) { report.cleanup.verification[owner.alias] = 'NO_AUTHENTICATED_SESSION'; continue; }
      try {
        const rows = await listOwn(owner);
        for (const row of rows) {
          if (row.date !== report.day || row.slot !== opt.slot || !selectedRooms.includes(row.room_id) || !String(row.purpose).startsWith(prefix)) continue;
          if (row.user_id !== owner.userId) throw new Error('Cleanup received a record owned by another session.');
          if (row.status === 'CANCELLED') { report.cleanup.already_cancelled_booking_ids.push(row.booking_id); continue; }
          const cancelled = await json(await api(owner.api, 'DELETE', '/api/bookings/' + encodeURIComponent(row.booking_id) + '?' + new URLSearchParams({date: report.day}),
            {headers: {'X-CSRF-Token': owner.csrf}}), 200, 'Own recording cancellation');
          assert.equal(cancelled.status, 'CANCELLED'); report.cleanup.cancelled_own_booking_ids.push(row.booking_id);
        }
        const remaining = (await listOwn(owner)).filter(row => row.date === report.day && row.slot === opt.slot &&
          selectedRooms.includes(row.room_id) && String(row.purpose).startsWith(prefix) && row.status !== 'CANCELLED');
        report.cleanup.remaining_active_own_booking_ids.push(...remaining.map(row => row.booking_id));
        report.cleanup.verification[owner.alias] = remaining.length ? 'ACTIVE_RECORDS_REMAIN' : 'VERIFIED_NO_ACTIVE_RECORDING_BOOKINGS';
        if (remaining.length) throw new Error('Own recording bookings remain active after cancellation; retain evidence and finish authorized cleanup.');
      } catch (error) {
        report.cleanup.verification[owner.alias] ??= 'UNVERIFIED_AFTER_FAILURE';
        report.cleanup.errors.push({account_alias: owner.alias, error: cleanError(error)});
      }
      try {
        const response = await api(owner.api, 'POST', '/api/auth/logout', {headers: {'X-CSRF-Token': owner.csrf}});
        assert.ok([204, 401].includes(response.status()), 'Own session logout did not succeed.'); report.cleanup.logout[owner.alias] = response.status();
      } catch (error) { report.cleanup.errors.push({account_alias: owner.alias, error: cleanError(error)}); }
      try { await owner.api.dispose(); } catch (error) { report.cleanup.errors.push({account_alias: owner.alias, error: cleanError(error)}); }
    }
    if (browser) { try { await browser.close(); } catch (error) { report.cleanup.errors.push({resource: 'browser', error: cleanError(error)}); } }
    if (publicApi) { try { await publicApi.dispose(); } catch (error) { report.cleanup.errors.push({resource: 'public API context', error: cleanError(error)}); } }
    if (report.cleanup.errors.length) report.status = 'FAILED';
    report.completed_at = new Date().toISOString(); save();
    process.stdout.write(JSON.stringify({status: report.status, evidence: summaryPath, video: report.video_path || null,
      notification_status: report.notification.outcome, cleanup_errors: report.cleanup.errors.length}) + '\n');
  }
  if (mainError || report.status !== 'PASSED') throw new Error('Cloud journey or own-record cleanup did not pass; inspect the redacted JSON evidence.');
}

async function main() {
  const opt = options(process.argv.slice(2));
  if (opt.help) {
    process.stdout.write('node scripts/record_cloud_journey.js [--config PATH] [--state PATH] [--record] [--slot 15:00] [--date YYYY-MM-DD] [--poll-seconds 0..180] [--headed]\nWithout --record: local plan only. With --record: actual approved fictional cloud bookings, short browser video, then own-record cancellation/logout.\n'); return;
  }
  const active = target(opt);
  if (!opt.record) {
    process.stdout.write(JSON.stringify({mode: 'OFFLINE RECORDING PLAN; no network/browser', actual_origin: active.origin,
      image: active.state.image, ready_revision: active.verified.web.revision, selected_slot: opt.slot,
      date: opt.day || 'tomorrow from live fictional catalog metadata', main_video_seconds: '65–115',
      optional_worker_poll_seconds: opt.pollSeconds, output_directory: opt.outputDir,
      cleanup: 'Only fresh recorder-owned, purpose-marked records; sessions revoked; original resource group untouched.'}, null, 2) + '\n'); return;
  }
  await run(opt, active);
}
if (require.main === module) main().catch(error => { process.stderr.write(cleanError(error) + '\n'); process.exitCode = 1; });
