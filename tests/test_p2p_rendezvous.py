"""NAT 홀펀칭 중개 (서버 2.2, RTS-Arena 통합런처 wgp2p 와 짝): 같은 방끼리만 주소를 알려 주고 중계한다."""
import os
import socket
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dummyserver as ds  # noqa: E402


class Sock:
    def __init__(self):
        self.sent = []

    def sendto(self, data, addr):
        self.sent.append((data, addr))


def pkt(kind, body=b""):
    return ds.P2P_MAGIC + bytes([kind]) + body


class RendezvousTests(unittest.TestCase):
    def setUp(self):
        ds.sessions.clear()
        ds.rooms.clear()
        ds.p2p_endpoints.clear()
        ds.sessions.update({"big": {"addr": ("116.46.25.191", 5000)}, "japanox": {"addr": ("180.83.130.102", 6000)},
                            "other": {"addr": ("9.9.9.9", 7000)}})
        ds.rooms.append({"creator": "big", "players": ["big", "japanox"], "addr": ("116.46.25.191", 5000)})
        self.s = Sock()

    def hello(self, ep):
        ds.p2p_handle(self.s, pkt(ds.P2P_HELLO, b"\x01"), ep)
        data, addr = self.s.sent[-1]
        self.assertEqual(data, pkt(ds.P2P_HELLO_ACK, socket.inet_aton(ep[0]) + struct.pack("!H", ep[1])))

    def test_punch_between_room_members(self):
        host, joiner = ("116.46.25.191", 6112), ("180.83.130.102", 40001)        # 참가자 공유기가 포트를 바꿈
        self.hello(host)
        self.hello(joiner)
        self.s.sent.clear()
        ds.p2p_handle(self.s, pkt(ds.P2P_QUERY, socket.inet_aton("116.46.25.191")), joiner)
        (to_joiner, a1), (to_host, a2) = self.s.sent
        self.assertEqual(a1, joiner)
        self.assertEqual(to_joiner, pkt(ds.P2P_ENDPOINT, socket.inet_aton("116.46.25.191")
                                         + socket.inet_aton(host[0]) + struct.pack("!H", host[1])))
        self.assertEqual(a2, host)
        self.assertEqual(to_host, pkt(ds.P2P_PUNCH_REQ, socket.inet_aton("180.83.130.102")
                                      + socket.inet_aton(joiner[0]) + struct.pack("!H", joiner[1])))

    def test_relay_only_inside_room(self):
        host, joiner = ("116.46.25.191", 6112), ("180.83.130.102", 6112)
        self.hello(host)
        self.hello(joiner)
        self.s.sent.clear()
        ds.p2p_handle(self.s, pkt(ds.P2P_RELAY, socket.inet_aton("116.46.25.191") + b"game"), joiner)
        self.assertEqual(self.s.sent, [(pkt(ds.P2P_DELIVER, socket.inet_aton("180.83.130.102") + b"game"), host)])
        self.s.sent.clear()
        ds.p2p_handle(self.s, pkt(ds.P2P_QUERY, socket.inet_aton("116.46.25.191")), ("9.9.9.9", 6112))
        self.assertEqual(self.s.sent[0][0][4], ds.P2P_UNKNOWN)              # 다른 방 사람에게는 알려 주지 않음
        self.s.sent.clear()
        ds.p2p_handle(self.s, pkt(ds.P2P_RELAY, socket.inet_aton("116.46.25.191") + b"x"), ("9.9.9.9", 6112))
        self.assertEqual(self.s.sent, [])

    def test_unknown_until_peer_said_hello(self):
        self.hello(("180.83.130.102", 6112))
        self.s.sent.clear()
        ds.p2p_handle(self.s, pkt(ds.P2P_QUERY, socket.inet_aton("116.46.25.191")), ("180.83.130.102", 6112))
        self.assertEqual(self.s.sent[0][0], pkt(ds.P2P_UNKNOWN, socket.inet_aton("116.46.25.191")))


if __name__ == "__main__":
    unittest.main()
