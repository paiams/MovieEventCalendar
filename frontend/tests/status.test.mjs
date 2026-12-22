import { test } from 'node:test';
import assert from 'node:assert/strict';
import { theaterStatus } from '../src/status.ts';

const checkedAt = '2026-12-31T15:30:00+00:00';
const now = Date.parse('2027-01-01T01:00:00+09:00');
const data = {
  checkedAt,
  theaters: {
    CGV: { ok: true, lastSuccessAt: checkedAt },
    MEGABOX: { ok: false, lastSuccessAt: '2026-12-30T21:00:00+09:00' },
    LOTTECINEMA: { ok: true, lastSuccessAt: '2026-12-31T21:00:00+09:00' },
  },
};

test('영화관별 성공 시각은 KST로 표시하고 실패 시 과거 성공 기록을 보존한다', () => {
  assert.deepEqual(theaterStatus(data, 'CGV', now), { label: '정상', lastSuccess: '2027-01-01 00:30' });
  assert.deepEqual(theaterStatus(data, 'MEGABOX', now), { label: '실패', lastSuccess: '2026-12-30 21:00' });
  const noHistory = { checkedAt, theaters: { CGV: { ok: false, lastSuccessAt: null } } };
  assert.deepEqual(theaterStatus(noHistory, 'CGV', now), { label: '실패', lastSuccess: null });
});

test('마지막 성공 또는 전체 확인 후 4시간이 지나면 지연으로 표시한다', () => {
  assert.equal(theaterStatus(data, 'LOTTECINEMA', now - 1).label, '정상');
  assert.equal(theaterStatus(data, 'LOTTECINEMA', now).label, '지연');
  assert.equal(theaterStatus({ ...data, checkedAt: '2026-12-31T10:00:00Z' }, 'CGV', now).label, '지연');
});

test('상태 파일 누락, 손상, 일부 영화관 누락은 정상으로 오인하지 않는다', () => {
  for (const value of [null, {}, { checkedAt, theaters: {} }, { ...data, checkedAt: 'invalid' },
    { checkedAt, theaters: { CGV: { ok: true, lastSuccessAt: null } } },
    { checkedAt, theaters: { CGV: { ok: true, lastSuccessAt: '2027-01-01T00:30:00' } } }]) {
    assert.deepEqual(theaterStatus(value, 'CGV', now), { label: '상태 없음', lastSuccess: null });
  }
});
