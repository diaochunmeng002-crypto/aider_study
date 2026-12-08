from aider.encoding import configure_utf8_stdio

configure_utf8_stdio()

from .main import main  # noqa: E402

if __name__ == "__main__":
    main()
