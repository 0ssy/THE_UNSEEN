import argparse
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description="Download an available TESS light curve via Lightkurve.")
    parser.add_argument("--target", required=True, help='Verified TIC identifier or target name, e.g. "TIC 25155310"')
    parser.add_argument("--author", default=None, help="Optional pipeline author, e.g. SPOC or QLP")
    args = parser.parse_args()

    try:
        import lightkurve as lk
    except ImportError as exc:
        raise SystemExit("Install dependencies first: pip install -r requirements.txt") from exc

    print(f"Searching MAST for TESS light curves: {args.target}")
    search = lk.search_lightcurve(args.target, mission="TESS", author=args.author)
    if len(search) == 0:
        raise SystemExit("No matching TESS light curves found. Verify the target and search MAST.")

    print(search[:10])
    downloaded = search.download_all()
    if downloaded is None or len(downloaded) == 0:
        raise SystemExit("Search results existed, but no light-curve files could be downloaded.")

    lc = downloaded[0].remove_nans()
    out_dir = Path(__file__).resolve().parents[2] / "data" / "raw"
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = args.target.replace(" ", "_").replace("/", "_")
    out_path = out_dir / f"{safe}_tess_lightcurve.csv"
    lc.to_pandas().to_csv(out_path, index_label="time")
    print(f"Saved first downloaded light curve to: {out_path}")
    print("Record the MAST product URI, sector, author/pipeline, and download date in your provenance log.")

if __name__ == "__main__":
    main()
