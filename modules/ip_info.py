"""Inspect only an IP address that the operator explicitly supplies."""

import ipaddress


def inspect_ip(value):
    try:
        address = ipaddress.ip_address(value.strip())
    except (AttributeError, ValueError):
        raise ValueError("Enter a valid IPv4 or IPv6 address.") from None
    return {
        "address": str(address),
        "version": "IPv{}".format(address.version),
        "scope": "public" if address.is_global else "private/reserved",
        "is_global": address.is_global,
        "network_note": "No network lookup or geolocation was performed.",
    }
