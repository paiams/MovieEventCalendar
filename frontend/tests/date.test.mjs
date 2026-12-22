import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as dates from '../src/date.ts';

const midnight = Date.parse('2026-12-31T15:00:00Z');
const event = { startDate: '2027-01-01 00:00:00' };

test('KST 자정에 오늘과 표시 날짜가 함께 바뀐다', () => {
  assert.equal(dates.kstDay(midnight - 1), '2026-12-31');
  assert.equal(dates.kstDay(midnight), '2027-01-01');
  assert.equal(dates.eventStartTime(event), midnight);
  assert.equal(dates.formatEventDate(event), '1/1(금) 00:00');
});

test('남은 초는 올림하고 정확히 시작 시각에 카운트다운을 끝낸다', () => {
  assert.equal(dates.countdown(event, midnight - 90061000), '1일 1시간 1분 1초 후');
  assert.equal(dates.countdown(event, midnight - 60000), '1분 0초 후');
  assert.equal(dates.countdown(event, midnight - 59999), '1분 0초 후');
  assert.equal(dates.countdown(event, midnight - 1), '1초 후');
  assert.equal(dates.countdown(event, midnight), null);
  assert.equal(dates.countdown(event, midnight + 1), null);
});

test('시각 미확인 일정은 자정에 지나지 않고 해당 일자 내내 카운트다운을 생략한다', () => {
  const unknown = { ...event, timeUnknown: true };
  assert.equal(dates.countdown(unknown, midnight - 1000), null);
  assert.equal(dates.formatEventDate(unknown), '1/1(금) 시간 미확인');
  assert.equal(dates.isPast(unknown, midnight + 86399999), false);
  assert.equal(dates.isPast(unknown, midnight + 86400000), true);
  assert.equal(dates.isPast(event, midnight), true);
});
