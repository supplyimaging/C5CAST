"""Framing for the C5 USB link: each 64-byte USB packet = 1 sequence byte + 63 TS bytes, sent REP times in a row.
The board loses about every second 64-byte packet while transmitting; the repeat fills the hole."""
import os
REP = int(os.environ.get('C5REP', '1'))
class Framer:
    def __init__(self, rep=REP): self.rep = rep; self.seq = 0; self.buf = bytearray()
    def frame(self, data):
        self.buf += data; out = bytearray()
        while len(self.buf) >= 63:
            f = bytes([self.seq]) + bytes(self.buf[:63]); del self.buf[:63]
            out += f * self.rep; self.seq = (self.seq + 1) & 255
        return bytes(out)
