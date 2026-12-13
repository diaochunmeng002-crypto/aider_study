"""Visual Studio Open Folder F5 launcher for Aider."""

import sys

from aider.main import main


# Default: start a fresh chat on every F5.
DEBUG_ARGS = [
    "--no-restore-chat-history",
]

# With verbose logging.
# DEBUG_ARGS = [
#     "--verbose",
#     "--no-restore-chat-history",
# ]

# Disable repo map and enable verbose logging.
# DEBUG_ARGS = [
#     "--map-tokens",
#     "0",
#     "--verbose",
#     "--no-restore-chat-history",
# ]

# Restore the previous chat history.
# DEBUG_ARGS = [
#     "--verbose",
#     "--restore-chat-history",
# ]


if __name__ == "__main__":
    sys.argv = [sys.argv[0], *DEBUG_ARGS, *sys.argv[1:]]
    main()
