function FindProxyForURL(url, host) {
	if (host == "orpheus.network" || host == "redacted.sh" || host == "mitm.it") {
		return "PROXY ip-of-your-proxy:8080";
	}
	return "DIRECT";
}
