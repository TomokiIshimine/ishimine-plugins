"""Python runtime for print3d-modeler.

The shapes are designed in Claude 3D Builds. The runtime takes the print file 3D Builds writes and adds what a print
needs on the user's printers:

    python -m p3d.builds <model folder> --project <design>/project   # out/builds/print.3mf -> parts.json, out/, analysis.json
    python -m p3d.analyze <model folder>                              # printability measurements again
    python -m p3d.export <model folder>                               # Bambu Studio project / 3MF / STL in out/final/

Positions in parts.json and analysis.json are piece coordinates: millimeters, each printed piece as it lies on the bed
in 3D Builds (its print_bed face down), footprint centered on (0, 0), lowest point at Z = 0.
"""
__all__ = ["load_printer", "PRESETS"]


def __getattr__(name):
    # Load p3d.printer only when asked for, so `python -m p3d.printer` does not find it already
    # imported by the package (runpy then prints a RuntimeWarning).
    if name in ("load_printer", "PRESETS"):
        from . import printer
        return getattr(printer, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
