"""Sound -> command, scored straight from the sound.

The model gives the probability of every word piece 12 times a second. Instead of
writing text and guessing what it meant, we score every phrase that exists and compare the
best one with the best unrestricted reading of the same sound. Ordinary talk loses that
comparison, so it is ignored. (CTC word spotting: Andrusenko et al. 2024, arXiv 2406.07096.)
"""
import kaldi_native_fbank as knf
import numpy as np
import onnxruntime as ort

BLANK = 1024


class Net:
    """Sound clip -> log-probability of every word piece, one row per 80 ms. About 70 ms per clip."""
    def __init__(self, folder, threads=4):
        o = ort.SessionOptions()
        o.intra_op_num_threads, o.inter_op_num_threads = threads, 1
        o.add_session_config_entry("session.intra_op.allow_spinning", "0")     # idle threads must not burn CPU
        self.s = ort.InferenceSession(str(folder / "model.int8.onnx"), o, providers=["CPUExecutionProvider"])
        self.names = [i.name for i in self.s.get_inputs()]
        self.tokens = [line.rsplit(" ", 1)[0] for line in (folder / "tokens.txt").read_text().splitlines()]
        f = self.fo = knf.FbankOptions()
        f.frame_opts.dither, f.frame_opts.snip_edges, f.frame_opts.samp_freq = 0, False, 16000
        f.frame_opts.window_type, f.frame_opts.remove_dc_offset = "hann", False
        f.mel_opts.num_bins, f.mel_opts.low_freq, f.mel_opts.is_librosa = 80, 0, True
        self(np.zeros(16000, np.float32))                   # the first run is slow, so do it now

    def __call__(self, x):
        b = knf.OnlineFbank(self.fo)
        b.accept_waveform(16000, x.tolist())
        b.input_finished()
        m = np.stack([b.get_frame(i) for i in range(b.num_frames_ready)]).astype(np.float32)
        m = (m - m.mean(0)) / (m.std(0) + 1e-5)             # loudness and microphone colour drop out here
        return self.s.run(None, dict(zip(self.names, (m.T[None], np.array([len(m)], np.int64)))))[0][0]


class Phrases:
    """All phrases in one prefix tree over letters, with every way to cut them into word pieces.

    Scoring all of them costs one pass over the tree per row, however many there are.
    """
    def __init__(self, phrases, tokens, lead=()):
        """lead: words that may come first and mean nothing, such as 'please'."""
        piece = {}                                          # "Open" and "open" are the same sound
        for i, t in enumerate(tokens[:BLANK]):
            piece.setdefault(t.lower(), []).append(i)
        longest = max(map(len, piece))
        nodes, kids, self.end = [""], [{}], {}
        glue, known = [], set(phrases)
        for p in dict.fromkeys([*phrases, *lead]):
            n = 0
            for c in "▁" + p.replace(" ", "▁"):
                if c not in kids[n]:
                    kids[n][c] = len(nodes)
                    nodes.append(nodes[n] + c)
                    kids.append({})
                n = kids[n][c]
            if p in lead:
                glue.append(n)
                if p not in known:
                    continue
            self.end[n] = p
            for c in ".?!,":                                # the model may add punctuation
                if c in piece:
                    kids[n][c] = len(nodes)
                    self.end[len(nodes)] = p
                    nodes.append(nodes[n] + c)
                    kids.append({})
        edges = []                                          # (to node, from node, word piece)
        for a in range(len(nodes)):
            stack = [(a, "")]
            while stack:
                n, s = stack.pop()
                if s in piece:
                    edges += [(n, a, i) for i in piece[s]]
                if len(s) < longest:
                    stack += [(k, s + c) for c, k in kids[n].items()]
        e = np.array(sorted(edges))
        self.src, self.tok = e[:, 1], e[:, 2]
        self.into, self.first = np.unique(e[:, 0], return_index=True)
        self.ends = np.array(list(self.end))
        self.names = list(self.end.values())
        self.size = len(nodes)
        self.glue = np.array(glue, int)
        self.reset()

    def reset(self):
        self.node = np.full(self.size, -1e9, np.float32)    # best score standing at a node, last row blank
        self.node[0] = 0
        self.best_in = np.full(self.size, -1e9, np.float32)  # same, last row was the piece that led here
        self.edge = np.full(len(self.src), -1e9, np.float32)
        self.free = 0.0                                     # best unrestricted reading of the same sound
        self.rows = self.voiced = 0

    def feed(self, logp):
        for r in logp:
            here = np.maximum(self.node, self.best_in)
            self.edge = np.maximum(self.edge, here[self.src]) + r[self.tok]
            self.node = here + r[BLANK]
            self.best_in = np.full(self.size, -1e9, np.float32)
            self.best_in[self.into] = np.maximum.reduceat(self.edge, self.first)
            if len(self.glue):                              # after a lead word, start again at the root
                self.node[0] = max(self.node[0], self.node[self.glue].max(), self.best_in[self.glue].max())
            self.free += float(r.max())
            self.rows += 1
            self.voiced += int(r.argmax() != BLANK)

    def top(self, k=4):
        """[(phrase, gap)]: gap 0 means the sound is exactly this phrase, more negative is worse."""
        s = np.maximum(self.node, self.best_in)[self.ends] - self.free
        out = {}
        for j in np.argsort(-s)[:k * 6]:
            out.setdefault(self.names[j], float(s[j]))
        return list(out.items())[:k]


def greedy(logp, tokens):
    ids = logp.argmax(1)
    return "".join(tokens[i] for i, p in zip(ids, np.r_[-1, ids[:-1]]) if i != p and i != BLANK).replace("▁", " ").strip()
