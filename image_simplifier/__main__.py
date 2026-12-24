"""Entry point: opens the user interface or converts a file directly."""

import argparse
import sys
import webbrowser
from pathlib import Path

from image_simplifier.png_codec import decode_png, encode_png
from image_simplifier.simplifier import SimplifierSettings, simplify
from image_simplifier.web_server import SimplifierServer


def main(arguments: list[str] | None = None) -> int:
    options = _parse_arguments(arguments)
    if options.input is None:
        _run_user_interface(options.port)
        return 0
    try:
        _convert_file(options)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


def _parse_arguments(arguments: list[str] | None) -> argparse.Namespace:
    defaults = SimplifierSettings()
    parser = argparse.ArgumentParser(
        prog="python -m image_simplifier",
        description="Simplifies the colors of PNG images. "
        "Opens the graphical user interface if no input file is given.",
    )
    parser.add_argument("input", type=Path, nargs="?", help="PNG file")
    parser.add_argument(
        "output",
        type=Path,
        nargs="?",
        help="target file (default: <input>_simplified.png)",
    )
    parser.add_argument(
        "--tolerance",
        type=float,
        default=defaults.tolerance,
        help="how different merged colors may be, 1-100 "
        "(default: %(default)s)",
    )
    parser.add_argument(
        "--edge-reach",
        type=int,
        default=defaults.edge_reach,
        help="edge cleanup in pixels, 0-5 (default: %(default)s)",
    )
    parser.add_argument(
        "--min-region-size",
        type=int,
        default=defaults.min_region_size,
        help="smaller specks (in pixels) join their surroundings, 0-1000 "
        "(default: %(default)s)",
    )
    parser.add_argument(
        "--alpha-threshold",
        type=int,
        default=defaults.alpha_threshold,
        help="opacity from which a pixel stays visible, 1-255 "
        "(default: %(default)s)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=0,
        help="port of the user interface (default: any free port)",
    )
    return parser.parse_args(arguments)


def _run_user_interface(port: int) -> None:
    with SimplifierServer(port) as server:
        print(f"Image Simplifier is running at {server.url}", flush=True)
        print("Press Ctrl+C to quit", flush=True)
        webbrowser.open(server.url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Stopped.")


def _convert_file(options: argparse.Namespace) -> None:
    settings = SimplifierSettings(
        tolerance=options.tolerance,
        edge_reach=options.edge_reach,
        min_region_size=options.min_region_size,
        alpha_threshold=options.alpha_threshold,
    )
    source: Path = options.input
    target: Path = options.output or source.with_name(f"{source.stem}_simplified.png")
    result = simplify(decode_png(source.read_bytes()), settings)
    target.write_bytes(encode_png(result.render()))
    print(f"Saved {target} (colors: {result.color_count})")


if __name__ == "__main__":
    sys.exit(main())
