#!/usr/bin/env -S python3

import json, requests, threading, time, urllib

proxies = { 'http':'http://127.0.0.1:8080', 'https':'http://127.0.0.1:8080' }
verify = './mitmproxy-ca-cert.pem'

with open('config.json', 'r') as f:
    config = json.load(f)
#config = {'redacted_api_key':'ab01cd02', 'orpheus_api_key':'fe98dc76'}

def ds(then):
    d = time.time() - then 
    mins = int(d / 60)
    secs = int(d) % 60
    return "%2.2d:%2.2d.%s" % (mins, secs, ('%.6f' % (d - mins * 60 - secs)).split('.')[1])

start_time = time.time()
def ts():
    return ds(start_time)

def get(session, domain, action, args, auth):
    url = 'https://%s/ajax.php?action=%s%s' % (domain, action, args)
    headers = {'Authorization':auth, 'Accept':'application/json'}
    return session.get(url, headers=headers)

def threadMain(i):
    print('%s thread %d started' % (ts(), i))
    session = requests.Session()
    session.proxies = proxies
    session.verify = verify
    if i == 1 or i == 2 or i == 3 or i == 4:
        max = 10
    elif i == 5 or i == 6:
        max = 13
    elif i == 7 or i == 8:
        max = 3
    for j in range(1, max+1):
        t0 = time.time()
        if i == 1 or i == 2 or i == 3 or i == 4:
            desc = 'thread %d redacted user       %2.2d/%2.2d' % (i, j, max)
            print('%s %s  request' % (ts(), desc))
            response = get(session, 'redacted.sh', 'user', '&id=68997', config['redacted_api_key'])
        elif i == 5 or i == 6:
            desc = 'thread %d orpheus  endpoint   %2.2d/%2.2d' % (i, j, max)
            print('%s %s  request' % (ts(), desc))
            response = get(session, 'orpheus.network', 'endpoint', '', config['orpheus_api_key'])
        else:
            desc = 'thread %d orpheus  browse     %2.2d/%2.2d' % (i, j, max)
            print('%s %s  request' % (ts(), desc))
            response = get(session, 'orpheus.network', 'browse', '&filelist=%s' % urllib.parse.quote_plus('CD2/01 Moonshot.flac'), config['orpheus_api_key'])
        err = ''
        if response.status_code != 200:
            err = ' status %s %s' % (response.status_code, response.text)
        else:
            j = json.loads(response.text)
            if 'info' in j and j['info']['overshoot'] > 0:
                err += ' overload %d' % j['info']['overshoot']
            if 'info' in j and j['info']['balance'] < 0:
                err += ' balance %d' % j['info']['balance']
        print('%s %s  response after %s%s' % (ts(), desc, ds(t0), err))
        if err != '':
            return

threads = []
for i in range(1, 9):
    t = threading.Thread(target=threadMain, args=(i,))
    threads.append(t)
for t in threads:
    t.start()
for t in threads:
    t.join()

