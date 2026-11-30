"""Executable spec of the F04 minimal preview frame contract.

No OBS, no GPU, no window, no pipe. This module only decides whether a frame may
be shown to an independent preview consumer; it never issues an OBS command.
"""

SCHEMA = "yx-color-workbench.preview-frame.v0"

STAGES = ("raw", "graded")
FORMATS = ("RGBA8", "BGRA8", "RGBA16F")

DEFAULT_STALE_BUDGET_MS = 250


class Frame:
    """One candidate preview frame with its full identity."""

    REQUIRED = (
        "capture_id",
        "frame_seq",
        "source_uuid",
        "input_signature",
        "stage",
        "revision",
        "binding_generation",
        "produced_at_ms",
        "width",
        "height",
        "format",
    )

    def __init__(self, **values):
        missing = [k for k in self.REQUIRED if k not in values]
        if missing:
            raise ValueError("missing frame fields: " + ",".join(missing))
        for key in self.REQUIRED:
            setattr(self, key, values[key])
        self.schema = values.get("schema", SCHEMA)

    def signature_tuple(self):
        sig = self.input_signature
        return (
            sig.get("width"),
            sig.get("height"),
            sig.get("color_space"),
            sig.get("source_type"),
        )


class PreviewGate:
    """Decides frame delivery for one preview consumer.

    States: unbound -> live <-> stale -> invalidated/closed.
    Every rejection returns no frame at all; nothing is cached for later reuse.
    """

    def __init__(self, stale_budget_ms=DEFAULT_STALE_BUDGET_MS, expected=None):
        if not isinstance(stale_budget_ms, int) or stale_budget_ms <= 0:
            raise ValueError("stale_budget_ms must be a positive int")
        self.stale_budget_ms = stale_budget_ms
        self.expected = dict(expected or {})
        self.closed = False
        self.invalidated = False
        self.bound = False
        self.session_id = None
        self.binding_generation = None
        self.capture_id = None
        self.stages = set(STAGES)
        self.last_seq = None
        self.writes_issued = 0
        self.delivered_frames = 0

    def bind(self, session_id, binding_generation, capture_id, stages=None):
        """Successful bind of one capture session; drops any delivered-frame memory."""
        if self.closed:
            return {"kind": "no_frame", "reason": "closed"}
        if not session_id or not capture_id:
            raise ValueError("session_id and capture_id are required")
        self.session_id = session_id
        self.binding_generation = binding_generation
        self.capture_id = capture_id
        self.stages = set(stages or STAGES)
        self.bound = True
        self.invalidated = False
        self.last_seq = None
        return {"kind": "bound"}

    def offer(self, frame, now_ms):
        """Offer a frame for display; returns a verdict and never a stale frame."""
        if self.closed:
            return self._reject("closed")
        if self.invalidated:
            return self._reject("invalidated")
        if not self.bound:
            return self._reject("unbound")
        if frame is None:
            return self._reject("no_frame_available")
        if not isinstance(frame, Frame):
            raise TypeError("frame must be a Frame or None")
        if frame.capture_id != self.capture_id:
            # A frame from an older capture session is simply dropped; this is a
            # lagging producer, not a binding change. It never invalidates the
            # current binding and never reuses the old frame.
            return self._reject("capture_mismatch")
        if frame.binding_generation != self.binding_generation:
            self.invalidated = True
            return self._reject("generation_mismatch")
        if frame.stage not in self.stages:
            return self._reject("stage_mismatch")
        if frame.format not in FORMATS:
            return self._reject("shape_mismatch")
        if not self._shape_matches(frame):
            return self._reject("shape_mismatch")
        if now_ms - frame.produced_at_ms > self.stale_budget_ms:
            return self._reject("stale")
        if self.last_seq is not None and frame.frame_seq <= self.last_seq:
            return self._reject("duplicate_or_older")
        self.last_seq = frame.frame_seq
        self.delivered_frames += 1
        return {"kind": "frame", "reason": "delivered", "frame_seq": frame.frame_seq}

    def close(self):
        """Closing the preview stops delivery only; no OBS state is touched."""
        self.closed = True
        self.bound = False
        self.last_seq = None
        return {"kind": "closed", "obs_writes": self.writes_issued}

    def snapshot(self):
        return {
            "closed": self.closed,
            "invalidated": self.invalidated,
            "bound": self.bound,
            "capture_id": self.capture_id,
            "binding_generation": self.binding_generation,
            "last_seq": self.last_seq,
            "writes_issued": self.writes_issued,
            "delivered_frames": self.delivered_frames,
            "stale_budget_ms": self.stale_budget_ms,
        }

    def _shape_matches(self, frame):
        width = self.expected.get("width")
        height = self.expected.get("height")
        fmt = self.expected.get("format")
        if width is not None and frame.width != width:
            return False
        if height is not None and frame.height != height:
            return False
        if fmt is not None and frame.format != fmt:
            return False
        sig = self.expected.get("input_signature")
        if sig and frame.signature_tuple() != (
            sig.get("width"),
            sig.get("height"),
            sig.get("color_space"),
            sig.get("source_type"),
        ):
            return False
        return True

    @staticmethod
    def _reject(reason):
        return {"kind": "no_frame", "reason": reason, "frame_seq": None}
