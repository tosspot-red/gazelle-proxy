function FindProxyForURL(url, host) {
	if (host == "orpheus.network" || host == "redacted.sh" || host == "mitm.it") {
		return "PROXY 192.168.178.2:8080";
	}
	return "DIRECT";
}
