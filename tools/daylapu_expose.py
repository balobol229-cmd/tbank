#!/usr/bin/env python3
"""UPnP IGD port mapping helper for the DayLapu site running on the phone.

Usage:
    python3 daylapu_expose.py list
    python3 daylapu_expose.py status
    python3 daylapu_expose.py open [external_port] [internal_port]
    python3 daylapu_expose.py close [external_port]
"""
from __future__ import annotations

import socket
import sys
import urllib.request
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

DESCRIPTION = "DayLapu hackathon site"
LEASE_SEC = 3600


def soap(ctrl_url: str, service_type: str, action: str, body_xml: str) -> str:
    envelope = (
        '<?xml version="1.0"?>'
        '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
        's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
        f'<s:Body><u:{action} xmlns:u="{service_type}">{body_xml}</u:{action}></s:Body>'
        '</s:Envelope>'
    ).encode("utf-8")
    req = urllib.request.Request(
        ctrl_url,
        data=envelope,
        headers={
            "Content-Type": 'text/xml; charset="utf-8"',
            "SOAPAction": f'"{service_type}#{action}"',
        },
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=5.0) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def discover() -> tuple[str, str, str] | None:
    locs: list[str] = []
    for st in (
        "urn:schemas-upnp-org:device:InternetGatewayDevice:2",
        "urn:schemas-upnp-org:device:InternetGatewayDevice:1",
    ):
        msg = (
            "M-SEARCH * HTTP/1.1\r\n"
            "HOST: 239.255.255.250:1900\r\n"
            'MAN: "ssdp:discover"\r\n'
            "MX: 2\r\n"
            f"ST: {st}\r\n\r\n"
        ).encode("ascii")
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(2.2)
        try:
            sock.sendto(msg, ("239.255.255.250", 1900))
            while True:
                data, _ = sock.recvfrom(4096)
                for line in data.decode("utf-8", errors="ignore").splitlines():
                    if line.lower().startswith("location:"):
                        loc = line.split(":", 1)[1].strip()
                        if loc not in locs:
                            locs.append(loc)
        except Exception:
            pass
        finally:
            sock.close()
        if locs:
            break

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for loc in locs:
        try:
            with opener.open(loc, timeout=5.0) as resp:
                root = ET.fromstring(resp.read().decode("utf-8", errors="ignore"))
            parsed = urlparse(loc)
            base_url = f"{parsed.scheme}://{parsed.netloc}"
            probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                probe.connect((parsed.hostname, parsed.port or 80))
                local_ip = probe.getsockname()[0]
            finally:
                probe.close()
            for el in root.iter():
                if not el.tag.endswith("serviceType"):
                    continue
                st_val = el.text or ""
                if "WANIPConnection" not in st_val and "WANPPPConnection" not in st_val:
                    continue
                parent = next((p for p in root.iter() if el in list(p)), None)
                if parent is None:
                    continue
                ctrl = next((c.text for c in parent if c.tag.endswith("controlURL") and c.text), None)
                if not ctrl:
                    continue
                ctrl_url = ctrl if ctrl.startswith("http") else f"{base_url}{ctrl if ctrl.startswith('/') else '/' + ctrl}"
                return ctrl_url, st_val, local_ip
        except Exception:
            continue
    return None


def tag_text(xml: str, suffix: str) -> str | None:
    root = ET.fromstring(xml)
    return next((e.text.strip() for e in root.iter() if e.tag.endswith(suffix) and e.text), None)


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    disc = discover()
    if not disc:
        print("UPnP IGD not found")
        return 1
    ctrl_url, service_type, local_ip = disc
    print(f"control: {ctrl_url} ({service_type}), local ip: {local_ip}")

    if cmd == "list":
        for idx in range(64):
            try:
                resp = soap(
                    ctrl_url, service_type, "GetGenericPortMappingEntry",
                    f"<NewPortMappingIndex>{idx}</NewPortMappingIndex>",
                )
            except Exception:
                break
            fields = {
                key: tag_text(resp, key) for key in (
                    "NewExternalPort", "NewProtocol", "NewInternalPort",
                    "NewInternalClient", "NewEnabled", "NewDescription", "NewLeaseDuration",
                )
            }
            print(
                f"{fields['NewExternalPort']}/{fields['NewProtocol']} -> "
                f"{fields['NewInternalClient']}:{fields['NewInternalPort']} "
                f"enabled={fields['NewEnabled']} lease={fields['NewLeaseDuration']} "
                f"desc={fields['NewDescription']}"
            )
        return 0

    if cmd == "status":
        resp = soap(ctrl_url, service_type, "GetExternalIPAddress", "")
        print("external ip:", tag_text(resp, "NewExternalIPAddress"))
        print("mapped to:", local_ip)
        return 0

    if cmd == "open":
        ext_port = int(sys.argv[2]) if len(sys.argv) > 2 else 8000
        int_port = int(sys.argv[3]) if len(sys.argv) > 3 else 8000
        soap(
            ctrl_url, service_type, "AddPortMapping",
            "<NewRemoteHost></NewRemoteHost>"
            f"<NewExternalPort>{ext_port}</NewExternalPort>"
            "<NewProtocol>TCP</NewProtocol>"
            f"<NewInternalPort>{int_port}</NewInternalPort>"
            f"<NewInternalClient>{local_ip}</NewInternalClient>"
            "<NewEnabled>1</NewEnabled>"
            f"<NewPortMappingDescription>{DESCRIPTION}</NewPortMappingDescription>"
            f"<NewLeaseDuration>{LEASE_SEC}</NewLeaseDuration>",
        )
        ext_ip = tag_text(soap(ctrl_url, service_type, "GetExternalIPAddress", ""), "NewExternalIPAddress")
        print(f"opened http://{ext_ip}:{ext_port} -> {local_ip}:{int_port}")
        return 0

    if cmd == "close":
        ext_port = int(sys.argv[2]) if len(sys.argv) > 2 else 8000
        soap(
            ctrl_url, service_type, "DeletePortMapping",
            "<NewRemoteHost></NewRemoteHost>"
            f"<NewExternalPort>{ext_port}</NewExternalPort>"
            "<NewProtocol>TCP</NewProtocol>",
        )
        print(f"closed {ext_port}/TCP")
        return 0

    print("unknown command:", cmd)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
