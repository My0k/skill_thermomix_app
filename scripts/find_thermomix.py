"""Busca Thermomix (TM6/TM7) en la red local por SSDP/UPnP.

  python3 find_thermomix.py [segundos]

La máquina responde a M-SEARCH con deviceType `urn:device:vorwerk:nwotdevice:1` y un description.xml en
el puerto 49152. Sirve para saber si está encendida y conectada; NO expone una API de control local:
todo el control pasa por la nube de Cookidoo.
"""
import re, socket, sys, time

MSEARCH = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\n"
           "MX: 2\r\nST: ssdp:all\r\n\r\n").encode()


def discover(timeout=4):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
    s.settimeout(0.5)
    s.sendto(MSEARCH, ("239.255.255.250", 1900))
    found, end = {}, time.time() + timeout
    while time.time() < end:
        try:
            data, (ip, _) = s.recvfrom(65507)
        except socket.timeout:
            continue
        txt = data.decode(errors="replace")
        if "vorwerk" in txt.lower():
            loc = re.search(r"(?im)^location:\s*(\S+)", txt)
            found[ip] = loc[1] if loc else None
    return found


if __name__ == "__main__":
    res = discover(float(sys.argv[1]) if len(sys.argv) > 1 else 4)
    if not res:
        print("No se encontró ninguna Thermomix (¿encendida y en el mismo WiFi/VLAN?)")
    for ip, loc in res.items():
        print(ip, loc)
