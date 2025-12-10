"""Re-defining BarcodeScan + defining MultiDutTaskSequence for backwards compatiblity in sequences imports."""

import kgstand.lib.sequence as seq

BarcodeScan = seq.BarcodeScan


class MultiDutTaskSequence(seq.TaskSequence):
    """Subclass of TaskSequence indicating explicitly that multi-DUT mode is in operation."""
