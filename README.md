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

```
import requests

session = requests.Session()
session.proxies = { 'http':'http://127.0.0.1:8080', 'https':'http://127.0.0.1:8080' }
session.verify = './mitmproxy-ca-cert.pem'
response = session.get(url)
```

or

```
import requests

response = requests.get(url, proxies={ 'http':'http://127.0.0.1:8080', 'https':'http://127.0.0.1:8080' }, \
                        verify='./mitmproxy-ca-cert.pem')
```

Web browsers need a proxy configuration. Instead of forcing **all** traffic through mitmproxy with a manual single proxy setting,
a slightly more complex configuration involving a *proxy.pac* file (see below) ensures only requests to specific domains get routed through
the proxy. While this needs to be deployed to all computers and browsers, it also covers any userscripts running in the browser.

### Security considerations

Do not allow external peers to connect to the proxy, make sure the proxy is not exposed. Allow only local, trusted clients to connect.

## mitmproxy installation

There are several options for [installing mitmproxy](https://docs.mitmproxy.org/stable/overview/installation/), including a [Docker image](https://hub.docker.com/r/mitmproxy/mitmproxy/) which we're going to install on a Synology NAS with DSM 7.4.1 as an example.

First decide on a folder that will get mapped to */home/mitmproxy/.mitmproxy/* for the Docker image, and put the *addon.py* script and configuration file *config.yaml* inside. Edit *config.yaml* with a text editor and set a password:

```
---
web_password: "secret"
web_open_browser: False
scripts: [
        '/home/mitmproxy/.mitmproxy/addon.py',
]
```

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

Open URL *http://ip-of-your-nas:8081/* in your browser

<img width="640" src="https://github.com/user-attachments/assets/c785d9d6-6331-4ec8-972e-2777b5641838" />

Login with your web password from *config.yaml*. Alternatively, the *token printed in the console* mentioned can be found in the container *Details* *Log*.

<img width="1000" src="https://github.com/user-attachments/assets/86845f14-0db2-40a3-b5b0-5112e21794f5" />

Click *Options*, turn on *Display Event Log* and the *debug* checkbox at the bottom right. You should see messages from *addon.py* like *summary: queue empty*.

Congratulations, your mitmproxy is up and running! Next step is to get your web browser to use it.

## Browser proxy configuration

Create a file *proxy.pac* and edit it with a text editor, replacing *ip-of-your-nas*

```
function FindProxyForURL(url, host) {
	if (host == "mitm.it") {
		return "PROXY ip-of-your-nas:8080";
	}
	if ((host == "orpheus.network") || (host != "style.orpheus.network" && shExpMatch(host, "*.orpheus.network"))) {
		return "PROXY ip-of-your-nas:8080";
	}
	if (host == "redacted.sh") {
		return "PROXY ip-of-your-nas:8080";
	}
	return "DIRECT";
}
```

More details [about the contents](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Proxy_servers_and_tunneling/Proxy_Auto-Configuration_PAC_file).

Edit your browser's proxy settings. For Firefox, it's under *Tools*, *Settings*, *Privacy and security*, *Connection and software security*, *Advanced settings*, *Proxy settings*, *Configure proxy*.
Select *Automatic proxy configuration URL* and enter your *proxy.pac* as an URL like *file:///C:/Users/You/proxy.pac*, then click *Reload* and *OK*. 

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
