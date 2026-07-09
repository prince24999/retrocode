# src/retrocode/main.py
"""RetroCode main entry point."""
from retrocode.app import RetroCode


def main():
    """Run the RetroCode application."""
    app = RetroCode()
    app.run()


if __name__ == "__main__":
    main()
