import ipaddress
import socket
from concurrent.futures import ThreadPoolExecutor, as_completed

import psutil

from monitoring.network_info import get_current_ip


def _local_network():
    local_ip = get_current_ip()
    if local_ip == "Unavailable":
        return None, local_ip

    for addresses in psutil.net_if_addrs().values():
        for address in addresses:
            if address.family == socket.AF_INET and address.address == local_ip and address.netmask:
                network = ipaddress.ip_network(f"{address.address}/{address.netmask}", strict=False)
                return network, local_ip

    return ipaddress.ip_network(f"{local_ip}/24", strict=False), local_ip


def _local_mac(local_ip):
    link_family = getattr(psutil, "AF_LINK", None)
    for addresses in psutil.net_if_addrs().values():
        ipv4_match = any(
            address.family == socket.AF_INET and address.address == local_ip
            for address in addresses
        )
        if not ipv4_match:
            continue

        for address in addresses:
            if link_family is not None and address.family == link_family:
                return address.address.upper()
    return "Unavailable"


def _resolve_name(ip_address, local_ip):
    if ip_address == local_ip:
        return socket.gethostname()

    try:
        return socket.gethostbyaddr(ip_address)[0]
    except OSError:
        return "Unknown"


def _scan_with_scapy(network):
    try:
        from scapy.all import ARP, Ether, conf, srp
    except ImportError as exc:
        raise RuntimeError("Scapy is not installed. Run: pip install -r requirements.txt") from exc

    conf.verb = 0
    packet = Ether(dst="ff:ff:ff:ff:ff:ff") / ARP(pdst=str(network))
    answered, _ = srp(packet, timeout=2, retry=1, verbose=False)

    devices = {}
    for _, received in answered:
        devices[received.psrc] = received.hwsrc.upper()
    return devices


def scan_devices():
    """Scan the local IPv4 subnet using Scapy ARP packets."""
    network, local_ip = _local_network()
    if network is None:
        return []

    if network.num_addresses > 256:
        network = ipaddress.ip_network(f"{local_ip}/24", strict=False)

    arp_devices = _scan_with_scapy(network)
    arp_devices.setdefault(local_ip, _local_mac(local_ip))
    devices = []
    names = {}

    with ThreadPoolExecutor(max_workers=16) as executor:
        future_map = {
            executor.submit(_resolve_name, ip_address, local_ip): ip_address
            for ip_address in arp_devices
        }
        for future in as_completed(future_map):
            ip_address = future_map[future]
            try:
                names[ip_address] = future.result()
            except OSError:
                names[ip_address] = "Unknown"

    for ip_address in sorted(arp_devices, key=lambda value: ipaddress.ip_address(value)):
        devices.append(
            {
                "ip": ip_address,
                "name": names.get(ip_address, "Unknown"),
                "mac": arp_devices[ip_address],
                "status": "Online",
            }
        )
    return devices
