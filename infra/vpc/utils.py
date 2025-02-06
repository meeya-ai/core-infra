import ipaddress

import requests


def get_provided_dns_ip(cidr_block: str) -> str:
    network = ipaddress.IPv4Network(cidr_block)
    all_ips = list(network)
    return str(all_ips[2])


def fetch_saml_metadata(url: str) -> str:
    response = requests.get(url)
    response.raise_for_status()
    return response.text
