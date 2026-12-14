# SPDX-License-Identifier: GPL-3.0-or-later
#
# Flowgraph derived from examples/rx_1seg_demo.grc in gr-isdbt
# (https://github.com/dragoon2014/gr-isdbt, branch revival-1seg),
# licensed under the GNU General Public License v3 or later.
# The block chain and parameters (mode 3, sample rate 6.4e6*80/63/8,
# gains 10/20/20, 250 kHz low-pass) follow that example; the .grc file
# itself carries no author/copyright fields, so attribution follows the
# repository's LICENSE file:
#   Copyright 2015-2025 Federico "Larroca" La Rocca
#     <flarroca@fing.edu.uy>, Pablo Belzarena, Gabriel Gomez Sena,
#     Pablo Flores Guridi, Victor Gonzalez Barbone
#   Copyright 2021 Lucas Inglés
#   Instituto de Ingenieria Electrica, Facultad de Ingenieria,
#   Universidad de la Republica, Uruguay.
# See GPL-3.0.txt for the full license text.
#
# Additions by Muse (零式), Meta's personal AI agent — the parent-process
# watchdog, FIFO/argv handling, run-until-killed loop, and the
# GNU Radio 3.10 file_sink note — are dedicated to the public domain
# under CC0 1.0 Universal (see CC0-1.0.txt). As a derivative of
# GPL-licensed code, this file as a whole is distributed under
# GPL-3.0-or-later. See NOTICE.md.
"""Live 1seg receiver: gr-isdbt flowgraph writing TS to a FIFO.

Usage: python3 rx1seg_live.py <freq_hz> <cp_length> <fifo_path>
Runs until killed (SIGTERM/SIGKILL from the Rust side).
TMCC analysis is printed to stdout; the Rust side watches for "TMCC OK".
Adapted from /tmp/rx1seg_test.py (mirror of examples/rx_1seg_demo.grc).
"""
import os, sys, time
from gnuradio import gr, blocks, filter as grfilter
import osmosdr
from gnuradio import isdbt

mode = 3
samp_rate = 6.4e6*80/63/8
center_freq = float(sys.argv[1]) if len(sys.argv) > 1 else 557142857.0
cp = float(sys.argv[2]) if len(sys.argv) > 2 else 0.125
outfile = sys.argv[3] if len(sys.argv) > 3 else "/tmp/isdbt-live.ts"

class rx_1seg(gr.top_block):
    def __init__(self):
        gr.top_block.__init__(self, "rx_1seg")
        self.src = osmosdr.source(args="numchan=1")
        self.src.set_sample_rate(samp_rate)
        self.src.set_center_freq(center_freq, 0)
        self.src.set_freq_corr(0, 0)
        self.src.set_gain(10, 0)
        self.src.set_if_gain(20, 0)
        self.src.set_bb_gain(20, 0)
        self.src.set_antenna("", 0)
        self.src.set_bandwidth(0, 0)
        self.lpf = grfilter.fir_filter_ccf(1, grfilter.firdes.low_pass(1, samp_rate, 250e3, 50e3, grfilter.window.WIN_HAMMING, 6.76))
        self.sync = isdbt.ofdm_synchronization_1seg(mode, cp)
        self.tmcc = isdbt.tmcc_decoder_1seg(mode, True)
        self.freq_deint = isdbt.frequency_deinterleaver_1seg(mode)
        self.time_deint = isdbt.time_deinterleaver_1seg(mode, 4)
        self.demapper = isdbt.symbol_demapper_1seg(mode, 4)
        self.bit_deint = isdbt.bit_deinterleaver(mode, 1, 4)
        self.viterbi = isdbt.viterbi_decoder(4, 1)
        self.byte_deint = isdbt.byte_deinterleaver()
        self.descrambler = isdbt.energy_descrambler()
        self.rs = isdbt.reed_solomon_dec_isdbt()
        self.v2s = blocks.vector_to_stream(gr.sizeof_char, 188)
        # NOTE: GNU Radio 3.10's file_sink takes only (itemsize, filename,
        # append) -- there is no `unbuffered` parameter (added in 3.11).
        # Writes still reach the FIFO promptly (stdio flushes per work call
        # at ~52 kB/s, so worst-case added latency is one 4 kB buffer).
        self.sink = blocks.file_sink(gr.sizeof_char, outfile, False)
        self.connect(self.src, self.lpf, self.sync, self.tmcc, self.freq_deint, self.time_deint, self.demapper, self.bit_deint, self.viterbi, self.byte_deint, self.descrambler, self.rs, self.v2s, self.sink)

tb = rx_1seg()
tb.start()
print(f"RUNNING freq={center_freq} cp={cp} -> {outfile}", flush=True)
try:
    while True:
        time.sleep(1)
        # Parent (Rust app) died -> we are reparented to init (pid 1).
        # Exit so the dongle is released instead of orphaning.
        if os.getppid() == 1:
            print("parent gone, exiting", flush=True)
            break
except KeyboardInterrupt:
    pass
finally:
    tb.stop()
    tb.wait()
    print("DONE", flush=True)
