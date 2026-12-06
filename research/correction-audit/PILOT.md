# Runner preflight failure retained

The first runner retained origin_kind=synthetic on corrections, which the public API correctly rejects: user corrections must be self_report. The corrected runner declares correction provenance; the source histories remain explicitly synthetic.

The complete first attempt is in pilot-results.json. It is excluded from the completed experiment denominator because the declared intervention was not reached. No production code or protocol thresholds changed.
