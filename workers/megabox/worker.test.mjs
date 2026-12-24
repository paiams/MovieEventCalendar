import {test} from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.mjs';

test('only authenticated fixed requests, no secret forwarding or denial replay', async t => {
  const env = {MEGA_KEY:'unit-test'};
  const call = (path, headers={Authorization:'Bearer unit-test'}) =>
    worker.fetch(new Request('https://test.invalid/'+path,{headers}),env);
  const net = t.mock.method(globalThis,'fetch',async () => new Response('ok'));
  assert.equal((await call('list',{})).status,403);
  assert.equal((await call('detail/invalid')).status,404);
  assert.equal(net.mock.callCount(),0);
  assert.equal((await call('list')).status,200);
  const [url, opts] = net.mock.calls[0].arguments;
  assert.equal(new URL(url).hostname,'m.megabox.co.kr');
  assert.equal(opts.method,'POST');
  assert.equal(opts.headers.Authorization,undefined);
  net.mock.mockImplementation(async () => new Response(null,{status:403}));
  assert.equal((await call('detail/123')).status,403);
  assert.equal(net.mock.calls[1].arguments[0],'https://megabox.co.kr/event/detail?eventNo=123');
  assert.equal(net.mock.callCount(),2);
});
