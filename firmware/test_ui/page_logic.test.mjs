// Tests the pure logic of the device page: field checks, verdicts and texts.
// Run with: node --test firmware/test_ui/page_logic.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const pagePath = fileURLToPath(new URL('../main/web_ui_page.html', import.meta.url));
const html = readFileSync(pagePath, 'utf8');
const start = html.indexOf('/* logic:start */');
const end = html.indexOf('/* logic:end */');
assert.ok(start >= 0 && end > start, 'the page has a logic block');

const page = new Function(
  `${html.slice(start, end)}\nreturn {FIELDS,AIR,problem,toStored,verdict,advice,dustNote,ageText,VOC_TEXT};`,
)();
const field = (name) => page.FIELDS.find((f) => f[0] === name);

const DEFAULTS = {
  co2_moderate: '800', co2_poor: '1000', pm25_moderate: '15', pm25_poor: '35',
  co2_hold_s: '2', pm25_hold_s: '5', cycle_s: '5', temp_offset: '4',
};
const problemOf = (name, overrides = {}) => {
  const values = { ...DEFAULTS, ...overrides };
  return page.problem(field(name), (n) => values[n]);
};

test('the defaults have no problems', () => {
  for (const f of page.FIELDS) assert.equal(problemOf(f[0]), '', f[0]);
});

test('a PM2.5 moderate threshold must be positive', () => {
  assert.notEqual(problemOf('pm25_moderate', { pm25_moderate: '0' }), '');
  assert.notEqual(problemOf('pm25_moderate', { pm25_moderate: '0.4' }), '');
  assert.equal(problemOf('pm25_moderate', { pm25_moderate: '0.5' }), '');
  assert.equal(problemOf('pm25_moderate', { pm25_moderate: '1' }), '');
});

test('a moderate threshold must be strictly below its poor threshold, for both channels', () => {
  assert.equal(problemOf('co2_moderate', { co2_moderate: '999' }), '');
  assert.notEqual(problemOf('co2_moderate', { co2_moderate: '1000' }), '');
  assert.notEqual(problemOf('co2_poor', { co2_poor: '800' }), '');
  assert.equal(problemOf('co2_poor', { co2_poor: '801' }), '');
  assert.notEqual(problemOf('pm25_moderate', { pm25_moderate: '35' }), '');
  assert.notEqual(problemOf('pm25_poor', { pm25_poor: '15' }), '');
  assert.equal(problemOf('pm25_poor', { pm25_poor: '16' }), '');
});

test('the order is checked on the rounded values, as the device stores them', () => {
  assert.notEqual(problemOf('pm25_moderate', { pm25_moderate: '14.6', pm25_poor: '15.4' }), '');
  assert.notEqual(problemOf('pm25_poor', { pm25_moderate: '14.6', pm25_poor: '15.4' }), '');
  assert.equal(problemOf('pm25_poor', { pm25_moderate: '14.4', pm25_poor: '15.6' }), '');
  assert.notEqual(problemOf('co2_moderate', { co2_moderate: '999.5', co2_poor: '1000' }), '');
});

test('the shortest hold the device accepts, 10 seconds, can be shown and saved again', () => {
  const hold = field('co2_hold_s');
  const shown = +(10 / hold[4]).toFixed(2);
  assert.equal(page.toStored(hold, shown), 10);
  assert.equal(problemOf('co2_hold_s', { co2_hold_s: String(shown) }), '');
  assert.notEqual(problemOf('co2_hold_s', { co2_hold_s: '0.1' }), '');
});

test('a comma works as the decimal mark', () => {
  assert.notEqual(problemOf('pm25_moderate', { pm25_moderate: '14,6', pm25_poor: '15,4' }), '');
  assert.equal(problemOf('pm25_moderate', { pm25_moderate: '14,4', pm25_poor: '35' }), '');
});

test('empty and non-numeric values are rejected', () => {
  assert.notEqual(problemOf('co2_poor', { co2_poor: '' }), '');
  assert.notEqual(problemOf('co2_poor', { co2_poor: 'abc' }), '');
});

test('range limits are checked after rounding', () => {
  assert.notEqual(problemOf('co2_moderate', { co2_moderate: '399.4' }), '');
  assert.equal(problemOf('co2_moderate', { co2_moderate: '399.6' }), '');
  assert.notEqual(problemOf('pm25_poor', { pm25_poor: '1000.6' }), '');
});

test('sent thresholds are whole numbers, holds are seconds', () => {
  assert.equal(page.toStored(field('pm25_moderate'), 14.6), 15);
  assert.equal(page.toStored(field('co2_hold_s'), 2), 120);
  assert.equal(page.toStored(field('temp_offset'), 2.54), 2.5);
});

test('the verdict follows the engine level, including the hysteresis', () => {
  const base = { value: 900, mod: 800, poor: 1000, waiting: 'wait', pending: false };
  assert.equal(page.verdict({ ...base, level: 'moderate' }), 'Середньо');
  assert.equal(page.verdict({ ...base, level: 'good', value: 400 }), 'Добре');
  assert.equal(page.verdict({ ...base, level: 'poor', value: 1100 }), 'Погано');
  // Between the thresholds after a Poor level: still Poor, and the page says why.
  assert.match(page.verdict({ ...base, level: 'poor' }), /^Погано, доки .* 800$/);
});

test('a value at the poor threshold is not called poor until the engine says so', () => {
  const pending = { value: 1000, mod: 800, poor: 1000, level: 'moderate', pending: true, waiting: 'чекаю' };
  assert.equal(page.verdict(pending), 'чекаю');
  assert.notEqual(page.verdict({ ...pending, pending: false }), 'Погано');
});

test('a channel without a valid reading has no verdict', () => {
  assert.equal(page.verdict({ value: null, level: 'unknown', mod: 800, poor: 1000 }), '');
  assert.equal(page.verdict({ value: 900, level: 'unknown', mod: 800, poor: 1000 }), '');
});

const status = (over = {}) => ({
  level: 'good', co2_level: 'good', pm25_level: 'good', co2_pending: false, pm25_pending: false,
  fault: false, voc_state: 'ok', ...over,
});

test('the advice names the raised channel', () => {
  assert.equal(page.advice(status()), page.AIR.good[1]);
  assert.match(page.advice(status({ level: 'moderate', co2_level: 'moderate' })), /Підвищений рівень CO₂/);
  assert.match(page.advice(status({ level: 'poor', pm25_level: 'poor' })), /багато пилу/);
  assert.match(page.advice(status({ co2_pending: true, co2_level: 'moderate' })), /чекаю підтвердження/);
  assert.match(page.advice(status({ pm25_pending: true, pm25_level: 'moderate' })), /чекаю наступного виміру/);
});

test('a surviving Poor channel is shown together with the sensor fault', () => {
  const text = page.advice(status({ level: 'poor', co2_level: 'poor', pm25_level: 'unknown', fault: true }));
  assert.match(text, /Забагато CO₂/);
  assert.match(text, /перевірте підключення/);
});

test('an ENS160 fault is stated and does not claim to change the air level', () => {
  for (const state of ['lost', 'invalid']) {
    const text = page.advice(status({ voc_state: state }));
    assert.match(text, /VOC/);
    assert.match(text, /не впливає/);
  }
  assert.doesNotMatch(page.advice(status({ voc_state: 'absent' })), /VOC/);
  assert.doesNotMatch(page.advice(status({ voc_state: 'warming' })), /VOC/);
});

test('each ENS160 state has its own text', () => {
  const texts = ['warming', 'absent', 'lost', 'invalid'].map((s) => page.VOC_TEXT[s]);
  assert.equal(new Set(texts).size, 4);
  assert.equal(page.VOC_TEXT.ok, null);
});

test('the PM age text tells a fresh reading from an expired one', () => {
  assert.equal(page.ageText(null, false), '');
  assert.equal(page.ageText(45, true), 'Виміряно 45 с тому');
  assert.equal(page.ageText(600, true), 'Виміряно 10 хв тому');
  assert.equal(page.ageText(3700, false), 'Останній вимір був 61 хв тому');
});

test('the dust note states the real detection window and number of readings', () => {
  const note = page.dustNote({ settings: { cycle_s: 300 }, pm_detect_min_s: 300, pm_detect_max_s: 600 });
  assert.match(note, /раз на 5 хв/);
  assert.match(note, /5 хв–10 хв/);
  assert.match(note, /вимірів поспіль на рівні «погане»: 2\./);
  const long = page.dustNote({ settings: { cycle_s: 120 }, pm_detect_min_s: 3600, pm_detect_max_s: 3720 });
  // A wording that reads right for any count, 21 and 31 included.
  assert.match(long, /вимірів поспіль на рівні «погане»: 31\./);
});
