"""Install pinned optional encoders for evaluation."""

from splicairn import neural
from splicairn.portable import Encoder

__all__ = ["EXTRA", "Encoder"]
EXTRA = ("code", "multi", "int8")

if __name__ == "__main__":
    neural.install(EXTRA)
