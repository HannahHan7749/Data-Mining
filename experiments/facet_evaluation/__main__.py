"""Evaluate facet recommendations and generate summary figures."""
import argparse
from pathlib import Path

from .tune_web_facets import report_selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", type=Path, default=Path("C:/Windows/Fonts/msyh.ttc"),
                        help="Path to a font with Simplified Chinese glyphs.")
    args = parser.parse_args()
    from .plot_ranking_diagnostics import plot_results

    report_selected()
    plot_results(args.font)


if __name__ == "__main__":
    main()
