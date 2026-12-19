import ipaddress


def inspect_operator_supplied_address(value):
    """Return local address metadata only; this never performs geolocation or network lookups."""
    address = ipaddress.ip_address(value.strip())
    return {
        "address": str(address),
        "version": address.version,
        "is_global": address.is_global,
        "is_private": address.is_private,
        "is_loopback": address.is_loopback,
        "network": str(ipaddress.ip_network(f"{address}/{address.max_prefixlen}", strict=False)),
    }