const headers = {'User-Agent':'MovieEventCalendar/1.0 (+https://github.com/paiams/MovieEventCalendar)'};
export default {
  async fetch(request, env) {
    const path = new URL(request.url).pathname;
    if (path === '/health') return Response.json({colo:request.cf?.colo});
    if (!env.MEGA_KEY || request.headers.get('Authorization') !== `Bearer ${env.MEGA_KEY}`)
      return new Response(null, {status:403});
    if (request.method !== 'GET') return new Response(null, {status:405});
    const id = /^\/detail\/(\d{1,15})$/.exec(path)?.[1];
    if (!id && path !== '/list') return new Response(null, {status:404});
    const opts = {headers, redirect:'manual', signal:AbortSignal.timeout(20000)};
    const url = id ? `https://megabox.co.kr/event/detail?eventNo=${id}` :
        'https://m.megabox.co.kr/on/oh/ohe/Event/eventMngDiv.do';
    if (!id) {
      opts.method = 'POST';
      opts.body = new URLSearchParams({currentPage:'1',recordCountPerPage:'100',eventTitle:'빵원',eventStatCd:'ONG',orderReqCd:'ONGlist'});
    }
    let r = await fetch(url, opts);
    if (id && [301,302,307,308].includes(r.status)) {
      const target = new URL(r.headers.get('Location'), url);
      if (target.href === `https://www.megabox.co.kr/event/detail?eventNo=${id}`) r = await fetch(target, opts);
    }
    if (r.status !== 200) return new Response(null,{status:r.status >= 400 ? r.status : 502});
    return new Response(r.body, {headers:{'Content-Type':'text/plain; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
  }
};
