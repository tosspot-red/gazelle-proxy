# gazelle-proxy
mitmproxy addon that prevents violations of Gazelle API rate limits

If you're a user of Gazelle-based trackers like RED or OPS, you might be making calls to
their [Gazelle API](https://github.com/OPSnet/Gazelle/blob/master/docs/07-API.md),
either by running tools, like [smoked-salmon](https://github.com/smokin-salmon/smoked-salmon) or [caesura](https://github.com/RogueOneEcho/caesura), or scripts of your own.
You might also be using [userscripts](https://en.wikipedia.org/wiki/Userscript) like [RED Collector](https://gist.github.com/zotabee/acf39cf5fca0d17263f394b7bf60d8c5/raw/RED-Collector.user.js) in the browser, which can be making API calls.
Even if you're just browsing the site with a vanilla browser, some pages make API call themselves (like to get similar artists on OPS).

If you ever made too many API calls too quickly, you might have run into the rate limit imposed by the site.
Either you got calls refused with an error 429, or even got your IP address temporarily banned.
A script of yours might have failed in the middle of a multi-step operation you'd rather had either failed
or succeeded as a whole.

Even if you studied the specifications (newly [balance-based](https://orpheus.network/forums.php?action=viewthread&threadid=30398) on OPS, [count-per-10s](https://redacted.sh/wiki.php?action=article&id=455) on RED), you might be wondering how you should get the **sum** of all your activity safely below each limit, while still getting scripts run efficiently, schedule scripts to run automatically, possibly from different computers, **and** browsing the site without a worry.

If you place a single [proxy](https://en.wikipedia.org/wiki/Proxy_server) between all your clients and the Gazelle API,
and make sure all clients (tools, scripts, browsers) use it, then the proxy is able to prevent any violations of rate limits by delaying requests when needed.
You don't have to add any rate-limiting logic to any of the scripts, they can make requests as they please, and don't have to cooperate or coordinate in any way.

In this case, [mitmproxy](https://www.mitmproxy.org/) is a good candidate, because the rate-limiting rules can be added with a Python script.
A single instance works for multiple Gazelle-based tracker APIs (RED and OPS tested).

## Client modifications needed

Tools and scripts need go through the proxy, and need to trust the CA certificate of the proxy.
Mature tools (like [curl](https://curl.se/docs/manpage.html)) that already have configuration options for proxies and CA certificates need only slight configuration adjustments.
Custom scripts like Python using the [requests](https://docs.python-requests.org/en/latest/user/advanced/) module need slight changes like

```diff
import requests

-response = requests.get(url)
+response = requests.get(url, proxies={ 'http':'http://ip:8080', 'https':'http://ip:8080' }, \
+                             verify='/path/to/mitmproxy-ca-cert.pem')
```

or

```diff
session = requests.Session()
+session.proxies = { 'http':'http://ip:8080', 'https':'http://ip:8080' }
+session.verify = '/path/to/mitmproxy-ca-cert.pem'
response = session.get(url)
```

Web browsers need a proxy configuration (see [below](#browser-proxy-configuration)).
Instead of forcing **all** traffic through mitmproxy with a manual single proxy setting,
a slightly more complex configuration involving a *proxy.pac* file (see below) ensures only requests to specific domains get routed through
the proxy. While this needs to be deployed to all computers and browsers, it also covers any userscripts running in the browser.

### Security considerations

Do not allow external peers to connect to the proxy, make sure the proxy is not exposed. Allow only local, trusted clients to connect.
The default for option [block_global](https://docs.mitmproxy.org/stable/concepts/options/) (Block connections from public IP addresses) is True already.

## Demonstration

The script *hammer.py* creates eight threads running in parallel.
Each thread executes its requests sequentially, waiting for a response before sending the next request.
The initial balance for a ttl=60s window on OPS is 60,000. The OPS calls total `26*500 + 6*10,000 = 73,000` and don't fit one window.

<details>
<summary>thread 1: fetching <i>action=user</i> from RED 10 times</summary>
<pre>
00:00.000979 thread 1 started
00:00.001233 thread 1 redacted user       01/10  request
00:03.243436 thread 1 redacted user       01/10  response after 00:03.242222
00:03.243492 thread 1 redacted user       02/10  request
00:11.016567 thread 1 redacted user       02/10  response after 00:07.773091
00:11.016613 thread 1 redacted user       03/10  request
00:19.071114 thread 1 redacted user       03/10  response after 00:08.054519
00:19.071167 thread 1 redacted user       04/10  request
00:27.146590 thread 1 redacted user       04/10  response after 00:08.075440
00:27.146651 thread 1 redacted user       05/10  request
00:35.163029 thread 1 redacted user       05/10  response after 00:08.016394
00:35.163075 thread 1 redacted user       06/10  request
00:43.184848 thread 1 redacted user       06/10  response after 00:08.021787
00:43.184891 thread 1 redacted user       07/10  request
00:51.242517 thread 1 redacted user       07/10  response after 00:08.057640
00:51.242562 thread 1 redacted user       08/10  request
00:59.291396 thread 1 redacted user       08/10  response after 00:08.048849
00:59.291441 thread 1 redacted user       09/10  request
01:07.359592 thread 1 redacted user       09/10  response after 00:08.068165
01:07.359646 thread 1 redacted user       10/10  request
01:15.326921 thread 1 redacted user       10/10  response after 00:07.967289
</pre>
</details>
<details>
<summary>thread 2: fetching <i>action=user</i> from RED 10 times</summary>
<pre>
00:00.001448 thread 2 started
00:00.001619 thread 2 redacted user       01/10  request
00:06.998214 thread 2 redacted user       01/10  response after 00:06.996615
00:06.998269 thread 2 redacted user       02/10  request
00:15.068845 thread 2 redacted user       02/10  response after 00:08.070592
00:15.068892 thread 2 redacted user       03/10  request
00:23.090067 thread 2 redacted user       03/10  response after 00:08.021192
00:23.090109 thread 2 redacted user       04/10  request
00:31.113106 thread 2 redacted user       04/10  response after 00:08.023012
00:31.113151 thread 2 redacted user       05/10  request
00:39.162700 thread 2 redacted user       05/10  response after 00:08.049565
00:39.162747 thread 2 redacted user       06/10  request
00:47.168927 thread 2 redacted user       06/10  response after 00:08.006196
00:47.168972 thread 2 redacted user       07/10  request
00:55.271967 thread 2 redacted user       07/10  response after 00:08.103010
00:55.272016 thread 2 redacted user       08/10  request
01:03.283920 thread 2 redacted user       08/10  response after 00:08.011919
01:03.283967 thread 2 redacted user       09/10  request
01:11.319869 thread 2 redacted user       09/10  response after 00:08.035917
01:11.319913 thread 2 redacted user       10/10  request
01:19.360741 thread 2 redacted user       10/10  response after 00:08.040843
</pre>
</details>
<details>
<summary>thread 3: fetching <i>action=user</i> from RED 10 times</summary>
<pre>
00:00.001945 thread 3 started
00:00.002077 thread 3 redacted user       01/10  request
00:00.908862 thread 3 redacted user       01/10  response after 00:00.906801
00:00.908907 thread 3 redacted user       02/10  request
00:09.021527 thread 3 redacted user       02/10  response after 00:08.112635
00:09.021574 thread 3 redacted user       03/10  request
00:17.066201 thread 3 redacted user       03/10  response after 00:08.044642
00:17.066247 thread 3 redacted user       04/10  request
00:25.088896 thread 3 redacted user       04/10  response after 00:08.022665
00:25.088944 thread 3 redacted user       05/10  request
00:33.137562 thread 3 redacted user       05/10  response after 00:08.048635
00:33.137609 thread 3 redacted user       06/10  request
00:41.143480 thread 3 redacted user       06/10  response after 00:08.005889
00:41.143536 thread 3 redacted user       07/10  request
00:49.270015 thread 3 redacted user       07/10  response after 00:08.126495
00:49.270060 thread 3 redacted user       08/10  request
00:57.272627 thread 3 redacted user       08/10  response after 00:08.002596
00:57.272687 thread 3 redacted user       09/10  request
01:05.287827 thread 3 redacted user       09/10  response after 00:08.015154
01:05.287872 thread 3 redacted user       10/10  request
01:13.325471 thread 3 redacted user       10/10  response after 00:08.037613
</pre>
</details>
<details>
<summary>thread 4: fetching <i>action=user</i> from RED 10 times</summary>
<pre>
00:00.002577 thread 4 started
00:00.002775 thread 4 redacted user       01/10  request
00:05.018333 thread 4 redacted user       01/10  response after 00:05.015577
00:05.018375 thread 4 redacted user       02/10  request
00:13.038750 thread 4 redacted user       02/10  response after 00:08.020391
00:13.038794 thread 4 redacted user       03/10  request
00:21.105909 thread 4 redacted user       03/10  response after 00:08.067130
00:21.105955 thread 4 redacted user       04/10  request
00:29.108454 thread 4 redacted user       04/10  response after 00:08.002514
00:29.108500 thread 4 redacted user       05/10  request
00:37.154728 thread 4 redacted user       05/10  response after 00:08.046243
00:37.154773 thread 4 redacted user       06/10  request
00:45.154238 thread 4 redacted user       06/10  response after 00:07.999479
00:45.154283 thread 4 redacted user       07/10  request
00:53.214444 thread 4 redacted user       07/10  response after 00:08.060178
00:53.214492 thread 4 redacted user       08/10  request
01:01.257409 thread 4 redacted user       08/10  response after 00:08.042933
01:01.257456 thread 4 redacted user       09/10  request
01:09.344133 thread 4 redacted user       09/10  response after 00:08.086696
01:09.344188 thread 4 redacted user       10/10  request
01:17.341294 thread 4 redacted user       10/10  response after 00:07.997121
</pre>
</details>
<details>
<summary>thread 5: fetching <i>action=endpoint</i> from OPS (cost 500) 13 times</summary>
<pre>
00:00.002968 thread 5 started
00:00.003125 thread 5 orpheus  endpoint   01/13  request
00:00.608609 thread 5 orpheus  endpoint   01/13  response after 00:00.605502
00:00.608664 thread 5 orpheus  endpoint   02/13  request
00:00.817081 thread 5 orpheus  endpoint   02/13  response after 00:00.208433
00:00.817129 thread 5 orpheus  endpoint   03/13  request
00:01.050562 thread 5 orpheus  endpoint   03/13  response after 00:00.233448
00:01.050611 thread 5 orpheus  endpoint   04/13  request
00:01.235846 thread 5 orpheus  endpoint   04/13  response after 00:00.185250
00:01.235896 thread 5 orpheus  endpoint   05/13  request
00:01.417806 thread 5 orpheus  endpoint   05/13  response after 00:00.181929
00:01.417868 thread 5 orpheus  endpoint   06/13  request
00:01.640857 thread 5 orpheus  endpoint   06/13  response after 00:00.223007
00:01.640909 thread 5 orpheus  endpoint   07/13  request
00:01.839337 thread 5 orpheus  endpoint   07/13  response after 00:00.198447
00:01.839399 thread 5 orpheus  endpoint   08/13  request
00:02.052026 thread 5 orpheus  endpoint   08/13  response after 00:00.212644
00:02.052075 thread 5 orpheus  endpoint   09/13  request
00:02.247020 thread 5 orpheus  endpoint   09/13  response after 00:00.194961
00:02.247068 thread 5 orpheus  endpoint   10/13  request
00:02.451339 thread 5 orpheus  endpoint   10/13  response after 00:00.204288
00:02.451391 thread 5 orpheus  endpoint   11/13  request
01:00.847606 thread 5 orpheus  endpoint   11/13  response after 00:58.396231
01:00.847673 thread 5 orpheus  endpoint   12/13  request
01:01.072384 thread 5 orpheus  endpoint   12/13  response after 00:00.224726
01:01.072432 thread 5 orpheus  endpoint   13/13  request
01:01.280942 thread 5 orpheus  endpoint   13/13  response after 00:00.208527
</pre>
</details>
<details>
<summary>thread 6: fetching <i>action=endpoint</i> from OPS (cost 500) 13 times</summary>
<pre>
00:00.003450 thread 6 started
00:00.003658 thread 6 orpheus  endpoint   01/13  request
00:00.694239 thread 6 orpheus  endpoint   01/13  response after 00:00.690597
00:00.694287 thread 6 orpheus  endpoint   02/13  request
00:00.914305 thread 6 orpheus  endpoint   02/13  response after 00:00.220038
00:00.914368 thread 6 orpheus  endpoint   03/13  request
00:01.136689 thread 6 orpheus  endpoint   03/13  response after 00:00.222339
00:01.136741 thread 6 orpheus  endpoint   04/13  request
00:01.335489 thread 6 orpheus  endpoint   04/13  response after 00:00.198767
00:01.335555 thread 6 orpheus  endpoint   05/13  request
00:01.555289 thread 6 orpheus  endpoint   05/13  response after 00:00.219752
00:01.555345 thread 6 orpheus  endpoint   06/13  request
00:01.739548 thread 6 orpheus  endpoint   06/13  response after 00:00.184220
00:01.739600 thread 6 orpheus  endpoint   07/13  request
00:01.942144 thread 6 orpheus  endpoint   07/13  response after 00:00.202561
00:01.942194 thread 6 orpheus  endpoint   08/13  request
00:02.147604 thread 6 orpheus  endpoint   08/13  response after 00:00.205426
00:02.147663 thread 6 orpheus  endpoint   09/13  request
00:02.357402 thread 6 orpheus  endpoint   09/13  response after 00:00.209755
00:02.357451 thread 6 orpheus  endpoint   10/13  request
00:02.563017 thread 6 orpheus  endpoint   10/13  response after 00:00.205582
00:02.563065 thread 6 orpheus  endpoint   11/13  request
01:00.852351 thread 6 orpheus  endpoint   11/13  response after 00:58.289302
01:00.852403 thread 6 orpheus  endpoint   12/13  request
01:01.077045 thread 6 orpheus  endpoint   12/13  response after 00:00.224658
01:01.077097 thread 6 orpheus  endpoint   13/13  request
01:01.282054 thread 6 orpheus  endpoint   13/13  response after 00:00.204974
</pre>
</details>
<details>
<summary>thread 7: fetching <i>action=browse</i> from OPS (cost 10000) 3 times</summary>
<pre>
00:00.003549 thread 7 started
00:00.005914 thread 7 orpheus  browse     01/03  request
00:00.688315 thread 7 orpheus  browse     01/03  response after 00:00.682417
00:00.688357 thread 7 orpheus  browse     02/03  request
00:00.931926 thread 7 orpheus  browse     02/03  response after 00:00.243586
00:00.931978 thread 7 orpheus  browse     03/03  request
01:00.773066 thread 7 orpheus  browse     03/03  response after 00:59.841104
</pre>
</details>
<details>
<summary>thread 8: fetching <i>action=browse</i> from OPS (cost 10,000) 3 times</summary>
<pre>
00:00.003761 thread 8 started
00:00.006176 thread 8 orpheus  browse     01/03  request
00:00.603538 thread 8 orpheus  browse     01/03  response after 00:00.597379
00:00.603581 thread 8 orpheus  browse     02/03  request
00:00.811509 thread 8 orpheus  browse     02/03  response after 00:00.207943
00:00.811553 thread 8 orpheus  browse     03/03  request
00:01.016389 thread 8 orpheus  browse     03/03  response after 00:00.204853
</pre>
</details>

## mitmproxy installation

There are several options for [installing mitmproxy](https://docs.mitmproxy.org/stable/overview/installation/), including a [Docker image](https://hub.docker.com/r/mitmproxy/mitmproxy/), which we're going to install on Windows and Synology as examples.

First decide on a folder that will get mapped to */home/mitmproxy/.mitmproxy/* for the Docker image, and put the *addon.py* script and configuration file *config.yaml* inside. Edit *config.yaml* with a text editor and set a password:

```
---
web_password: "secret"
web_open_browser: False
scripts: [
        '/home/mitmproxy/.mitmproxy/addon.py',
]
```

<details>
<summary>Docker Desktop on Windows</summary>

Install [Docker Desktop](https://docs.docker.com/get-docker/desktop/). Open the Start menu, type *PowerShell*, then select *Windows PowerShell*.

Run the following commands, replacing *C:/Users/name/.mitmproxy* with your own folder containing *config.yaml* and *addon.py*:

```
docker pull mitmproxy/mitmproxy:latest
docker run --rm -it -v C:/Users/name/.mitmproxy:/home/mitmproxy/.mitmproxy -p 127.0.0.1:8080:8080 -p 127.0.0.1:8081:8081 mitmproxy/mitmproxy mitmweb --web-host 0.0.0.0
```
</details>

<details>
<summary>Synology DSM 7.x Container Manager</summary>

Open *Container Manager*, select *Registry*, type *mitmproxy* in the search box, select the official *mitmproxy/mitmproxy*, then click *Download* and choose tag *latest*.

<img width="1493" height="733" alt="dsm-container-manager-registry" src="https://github.com/user-attachments/assets/34abcfee-0bc5-4cc0-9537-00757f434118" />

Select *Container* and click *Create*

<img width="1280" src="https://github.com/user-attachments/assets/ec9b954c-28ce-4764-9c53-125fa4d3e392" />

Select image *mitmproxy/mitmproxy:latest*, choose a name, optionally limit resources, then click *Next*

Choose two ports which are still available on the NAS, I'm using the defaults *8080* and *8081*, and put them in the two fields on the left.

Map the volume */home/mitmproxy/.mitmproxy* of the container to a folder on the NAS that contains *config.yaml* and *addon.py".

<img width="640" src="https://github.com/user-attachments/assets/8ffc8775-ce3c-46ca-98c7-4c22cd854465" />

Set *Network* to *host* and *Command* to *mitmweb --web-host 0.0.0.0* 

<img width="640" src="https://github.com/user-attachments/assets/4265ffea-fff5-48f1-b694-907ac7e061f9" />

Click *Done* to create and start the container.

If the container doesn't start or unexpectedly stops after starting, check under *Details* then *Log*.
</details>

## mitmweb

You can access **mitmweb**, the web interface to **mitmproxy**, by opening the URL *http://ip-of-your-proxy:8081/* in your browser:

<img width="640" src="https://github.com/user-attachments/assets/c785d9d6-6331-4ec8-972e-2777b5641838" />

Login with your web password from *config.yaml*.

<img width="1000" src="https://github.com/user-attachments/assets/86845f14-0db2-40a3-b5b0-5112e21794f5" />

Click *Options*, turn on *Display Event Log* and the *debug* checkbox at the bottom right. You should see messages from *addon.py* like *summary: queue empty*.

Congratulations, your mitmproxy is up and running! Next step is to get your web browser to use it.

## Browser proxy configuration

Create a file *proxy.pac* and edit it with a text editor, replacing *ip-of-your-proxy*

```
function FindProxyForURL(url, host) {
	if (host == "orpheus.network" || host == "redacted.sh" || host == "mitm.it") {
		return "PROXY ip-of-your-proxy:8080";
	}
	return "DIRECT";
}
```

More details [about the contents](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Proxy_servers_and_tunneling/Proxy_Auto-Configuration_PAC_file).
Note that at least Firefox will pass empty *url* for https requests, so we can't use that to only send *ajax.php* requests through the proxy.
But the proxy will directly pass non-API requests through without throttling.

Edit your browser's proxy settings. For Firefox, it's under *Tools*, *Settings*, *Privacy and security*, *Connection and software security*, *Advanced settings*, *Proxy settings*, *Configure proxy*.
Select *Automatic proxy configuration URL* and enter your *proxy.pac* as an URL like *file:///C:/Users/name/proxy.pac*, then click *Reload* and *OK*.

Other browsers may use the system's proxy settings, on Windows see *Settings*, *Network & internet*, *Proxy*, *Use setup script* with your *file://C:/Users/name/proxy.pac*.

## Importing the CA certificate

Did you notice the *mitm.it* in the *proxy.pac*? This is a special domain used by mitmproxy to aid in downloading its CA certificate.

Open the URL *https://mitm.it/* in your browser. Get around any warnings about the self-signed certificate. You should get a page like this:

<img width="500" src="https://github.com/user-attachments/assets/93246481-b4c8-4ae8-b389-47890bc3c413" />

Download the certificate and follow the instructions appropriate for your environment. You may have to restart your browser.

Try to visit RED/OPS with the browser, you should get no certificate errors anymore, and the debug log in mitmweb should show activity like

```
[15:43:54.375] fetching directly orpheus.network/forums.php?action=viewthread&threadid=30398&postid=404784
[15:43:54.529] summary: queue empty
[15:43:54.713] response orpheus.network/forums.php?action=viewthread&threadid=30398&postid=404784 200 
[15:43:55.673] fetching directly orpheus.network/apple-touch-icon.png
[15:43:55.678] fetching directly orpheus.network/favicon.ico
[15:43:55.723] response orpheus.network/apple-touch-icon.png 200 
[15:43:55.728] response orpheus.network/favicon.ico 200
```

You should now also find a text file *addon.log* in the folder where *addon.py* resides, with similar content.
