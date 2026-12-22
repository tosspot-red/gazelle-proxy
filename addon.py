#!/usr/bin/env -S python3

import asyncio, json, time, traceback
from datetime import datetime
from mitmproxy import ctx, http
from mitmproxy.flow import Flow
import logging

# print() replacement that logs to file (with timestamps) and mitmweb eventlog (debug level)
log_file_name = '/home/mitmproxy/.mitmproxy/addon.log'
real_print = print
def print(*args, **kwargs):
    with open(log_file_name, 'a', encoding='utf-8') as f:
        real_print(datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f "), file=f, end='')
        real_print(*args, **kwargs, file=f)
        f.flush()
    logging.debug(*args, **kwargs)

# globals possibly accessed concurrently need locks (one per group)
endpoints_lock = asyncio.Lock()
endpoints = {}
last_info_lock = asyncio.Lock()
last_info = {}
last_info_time = {}
injected_lock = asyncio.Lock()
injected = {}
queue_lock = asyncio.Lock()
queue = []
inflight_lock = asyncio.Lock()
inflight = []
window = {}

# globals accessed non-concurrently
last_summary = 0
task = None

with open(log_file_name, 'w', encoding='utf-8') as f:
    pass
print('module loaded')

def running():
    global task
    print('running')
    task = asyncio.create_task(worker())

def done():
    global task
    if task != None:
        task.cancel()
        task = None
    print('done')

async def startAllCostly():
    global endpoints, last_info, last_info_time, injected, queue, inflight, last_summary, window
    async with last_info_lock:
        async with queue_lock:
            async with inflight_lock:
                inflight_sum = {}
                for item in inflight:
                    if not item['domain'] in inflight_sum:
                        inflight_sum[item['domain']] = 0
                    inflight_sum[item['domain']] += item['cost']
            async with endpoints_lock:
                if time.time() > last_summary + 10:
                    last_summary = time.time()
                    print('summary: queue length %d, inflight %s' % (len(queue), inflight_sum))
                    print('  queue:')
                    for item in queue:
                        print('    %s' % item)
                    print('  inflight:')
                    async with inflight_lock:
                        for item in inflight:
                            print('    %s' % item)
                remaining = []
                for item in queue:
                    domain = item['domain']
                    if not domain in inflight_sum:
                        inflight_sum[domain] = 0
                    if item['action'] != None and endpoints[domain] == 404:
                        # domain does not support endpoints, use 5/10-per-10s rule (e.g. RED)
                        action = item['action']
                        if not domain in window:
                            window[domain] = []
                        window[domain] = list(filter(lambda x: x >= time.time()-10, window[domain]))
                        limit = 10 if item['auth'] else 5
                        if len(window[domain]) < limit:
                            print('ready %s action=%s (window %d < limit %d)' % (domain, action, len(window[domain]), limit))
                            window[domain].append(time.time())
                            item['event'].set()
                            continue
                    if item['action'] != None and last_info[domain] != None and endpoints[domain] != None and \
                            item['action'] in endpoints[domain] and endpoints[domain][item['action']] > 0:
                        action = item['action']
                        cost = endpoints[domain][item['action']]
                        if time.time() > last_info_time[domain] + last_info[domain]['ttl']:
                            print('%s last info expired %.1f ago: %s' % (domain, \
                                    time.time() - (last_info_time[domain] + last_info[domain]['ttl']), last_info[domain]))
                            balance = 60000
                        else:
                            balance = last_info[domain]['balance']
                        balance -= inflight_sum[domain]
                        if cost <= balance:
                            print('ready %s action=%s cost %d (balance %d, inflight %d)' % (domain, action, cost, balance, inflight_sum[domain]))
                            async with inflight_lock:
                                inflight.append({'flowid':item['flowid'], 'domain':domain, 'action':action, 'cost':cost})
                                inflight_sum[domain] += cost
                            item['event'].set()
                            continue
                    remaining.append(item)
                queue = remaining

async def worker():
    global queue, last_summary, log_file_name
    try:
        while True:
            async with queue_lock:
                queue_length = len(queue)
            if queue_length == 0:
                if time.time() > last_summary + 10:
                    last_summary = time.time()
                    print('summary: queue empty')
                await asyncio.sleep(0.5)
                continue
            await startAllCostly()
            await asyncio.sleep(0.1)
    except asyncio.CancelledError:
        pass
    except:
        print('worker: exception caught:')
        with open(log_file_name, 'a', encoding='utf-8') as f:
            traceback.print_exc(file=f)

async def request(flow: Flow):
    global endpoints, last_info, last_info_time, injected, queue, inflight
    try:
        if flow.is_replay == 'request' or not flow.request.path.startswith('/ajax.php?action='):
            print('fetching directly %s%s' % (flow.request.host, flow.request.path))
            return
        domain = '.'.join(flow.request.host.split('.')[-2:])
        action = flow.request.path[17:].split('&')[0]
        cost = 0
        async with last_info_lock:
            if not domain in last_info:
                last_info[domain] = None
                last_info_time[domain] = 0
        async with endpoints_lock:
            if not domain in endpoints:
                endpoints[domain] = None
            if endpoints[domain] != None and endpoints[domain] != 404 and action in endpoints[domain]:
                cost = endpoints[domain][action]
            if endpoints[domain] == None:
                # if there is no endpoint yet, inject a request for one (do this here so we can clone flow for auth)
                async with injected_lock:
                    if not domain in injected:
                        injected[domain] = 1
                        url = 'https://%s/ajax.php?action=endpoint' % domain
                        inject = flow.copy()
                        inject.request = http.Request.make(method='GET', url=url, headers=flow.request.headers)
                        ctx.master.commands.call('replay.client', [inject])
                        print('request %s%s triggering inject %s/ajax.php?action=endpoint' % (flow.request.host, flow.request.path, domain))
        print('request %s action=%s queued and waiting' % (domain, action))
        event = asyncio.Event()
        async with queue_lock:
            queue_time = time.time()
            queue.append({'flowid':flow.id, 'client':flow.client_conn.address, 'host':flow.request.host, 'path':flow.request.path, \
                    'domain':domain, 'action':action, 'cost':cost, 'time':queue_time, 'event':event, \
                    'auth':(b'Authorization' in flow.request.headers)})
        await event.wait()
        print('fetch %s%s cost %d delayed %.1fs' % (flow.request.host, flow.request.path, cost, time.time()-queue_time))
    except asyncio.CancelledError:
        pass
    except:
        print('request: exception caught:')
        with open(log_file_name, 'a', encoding='utf-8') as f:
            traceback.print_exc(file=f)

async def response(flow: Flow):
    global endpoints, last_info, last_info_time, injected, queue, inflight
    try:
        if not flow.request.path.startswith('/ajax.php?action='):
            print('response %s%s %d %s' % (flow.request.host, flow.request.path, flow.response.status_code, flow.response.reason))
            return
        domain = '.'.join(flow.request.host.split('.')[-2:])
        action = flow.request.path[17:].split('&')[0]
        async with inflight_lock:
            inflight = list(filter(lambda x: x['flowid'] != flow.id, inflight))
        if flow.response.status_code != 200:
            if action == 'endpoint' and flow.response.status_code == 404:
                print('response %s does not support action=endpoint' % domain)
                async with endpoints_lock:
                    endpoints[domain] = 404
            else:
                print('response %s action=%s %d %s %s' % (domain, action, flow.response.status_code, flow.response.reason, flow.response.content))
                if flow.response.status_code == 429 and 'Retry-After' in flow.response.headers:
                    print('response %s action=%s %d Retry-After: %s' % (domain, action, flow.response.status_code, flow.response.headers['Retry-After']))
            return
        print('response %s action=%s %d' % (domain, action, flow.response.status_code))
        if flow.response.headers['content-type'] != 'application/json' and \
                not flow.response.headers['content-type'].startswith('application/json;'):
            print('response %s action=%s content-type %s' % (domain, action, flow.response.headers['content-type']))
            return
        if action in ['upload_section', 'preview', 'clear_user_notification']:
            # those actually return HTML, even though content-type: application/json
            return
        try:
            j = json.loads(flow.response.content.decode('utf-8'))
        except:
            print('response: %s action=%s json parsing %s' % (domain, action, flow.response.content.decode('utf-8')))
            return
        if 'info' in j:
            if j['info']['overshoot'] > 0 or j['info']['balance'] < 0:
                print('warning: %s info balance %d overshoot %d' % (domain, j['info']['balance'], j['info']['overshoot']))
            async with last_info_lock:
                if last_info[domain] != None and (j['info']['total'] < last_info[domain]['total'] or \
                        j['info']['balance'] > last_info[domain]['balance']) and \
                        time.time() <= last_info_time[domain] + last_info[domain]['ttl']:
                    print('ignoring info %s %s' % (domain, j['info']))
                else:
                    print('accepting info %s %s' % (domain, j['info']))
                    last_info[domain] = j['info']
                    last_info_time[domain] = time.time()
        if action == 'endpoint':
            if 'status' in j and j['status'] == 'success' and 'response' in j:
                async with endpoints_lock:
                    if endpoints[domain] == None:
                        print('got first endpoint list for %s' % domain)
                    endpoints[domain] = {}
                    for e in j['response']:
                        endpoints[domain][e['endpoint']] = e['cost']
                        for a in e['alias']:
                            endpoints[domain][a] = e['cost']
    except asyncio.CancelledError:
        pass
    except:
        print('response: exception caught:')
        with open(log_file_name, 'a', encoding='utf-8') as f:
            traceback.print_exc(file=f)

