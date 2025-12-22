"""
Version information for uz0/comfy.
"""

__version__ = "0.1.0"
__version_info__ = (0, 1, 0)


def get_version():
    """Get the current version string."""
    return __version__


def get_version_info():
    """Get the current version as a tuple."""
    return __version_info__


def is_compatible(required_version):
    """Check if current version is compatible with required version.

    Args:
        required_version (tuple): Required version as (major, minor, patch)

    Returns:
        bool: True if current version is compatible
    """
    current = __version_info__

    # Major version must match
    if current[0] != required_version[0]:
        return False

    # Current minor version must be >= required
    if current[1] < required_version[1]:
        return False

    # If minor versions match, patch must be >= required
    if current[1] == required_version[1] and current[2] < required_version[2]:
        return False

    return True