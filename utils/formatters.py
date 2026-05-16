def format_bytes(value):
    """Convert a byte value into B, KB, MB, GB, or TB text."""
    units = ["B", "KB", "MB", "GB", "TB"]
    size = max(float(value), 0.0)

    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.2f} {unit}"
        size /= 1024

    return f"{size:.2f} TB"


def format_rate(bytes_per_second):
    """Format network speed using automatic KB/s and MB/s conversion."""
    return f"{format_bytes(bytes_per_second)}/s"


def trend_label(current_value, previous_value, tolerance=0.05):
    """Return a small trend label for changing traffic values."""
    if previous_value <= 0 and current_value <= 0:
        return "Stable"

    baseline = max(previous_value, 1)
    change = (current_value - previous_value) / baseline

    if change > tolerance:
        return "Increasing"
    if change < -tolerance:
        return "Decreasing"
    return "Stable"
