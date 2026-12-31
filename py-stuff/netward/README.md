

# NetWard

Minimal nftables firewall GUI for Linux.

    pip install PyQt6
    python -m netward            # demo mode, changes nothing
    sudo -E python3 -m netward   # live mode

To filter the whole LAN, this machine must be the network gateway
(IP forwarding and NAT configured separately); use "forward" rules.
Otherwise the rules protect this computer only.

Emergency removal: sudo nft delete table inet netward

License: GPL-3.0 (PyQt6).
